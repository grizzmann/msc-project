#!/usr/bin/env python3
"""Audit NtnSinrObserver CSVs without clipping weak links or hiding coverage loss.

Statistics describe feedback *samples*, not time-weighted outage probability,
successful receptions, independent observations, or repeated-run confidence.
The band arithmetic mean in dB matches Simu5G's legacy measuredSinrDl.
"""

import argparse
import csv
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def percentile(values, probability):
    if not values:
        return None
    x = (len(values) - 1) * probability
    lo, hi = math.floor(x), math.ceil(x)
    return values[lo] + (values[hi] - values[lo]) * (x - lo)


class Samples:
    def __init__(self):
        self.counts = Counter()
        self.raw = []
        self.valid = []
        self.minimum_row = None

    def add(self, row):
        c = self.counts
        covered, finite, valid, sentinel = (bool(int(row[k])) for k in ("covered", "finite", "valid", "sentinel"))
        sinr = float(row["sinr_band_mean_db"])
        attenuation = float(row["attenuation_db"])
        received = float(row["rsrp_band_mean_dbm"])
        denominator = float(row["denominator_band_mean_dbm"])
        noise = float(row["noise_dbm"])
        c["samples"] += 1
        c["uncovered"] += not covered
        c["nonfinite"] += not finite
        c["invalid"] += not valid
        c["sentinel"] += sentinel
        c["evaluated_cell_differs_from_serving"] += row["cell"] != row["serving_cell"]
        # -200 dB is a diagnostic screen only; it NEVER defines validity.
        extreme = math.isfinite(sinr) and sinr < -200
        c["below_minus_200_db"] += extreme
        c["below_minus_200_and_uncovered_sentinel"] += extreme and not covered and sentinel
        c["below_minus_200_and_valid"] += extreme and valid
        c["validity_inconsistent"] += valid != (covered and finite)
        c["sentinel_inconsistent"] += sentinel != (attenuation == 999.0)
        c["covered_with_sentinel"] += covered and sentinel
        c["uncovered_without_sentinel"] += not covered and not sentinel
        actual_finite = all(math.isfinite(x) for x in (sinr, attenuation, received, denominator, noise))
        c["finite_flag_inconsistent"] += finite != actual_finite
        c["denominator_below_noise"] += actual_finite and denominator < noise - 1e-8
        if math.isfinite(sinr):
            self.raw.append(sinr)
            if self.minimum_row is None or sinr < float(self.minimum_row["sinr_band_mean_db"]):
                self.minimum_row = dict(row)
        if valid:
            self.valid.append(sinr)

    def summary(self):
        def describe(values):
            values = sorted(values)
            return {"n": len(values), "mean_db": statistics.fmean(values) if values else None,
                    "min_db": values[0] if values else None,
                    "p05_db": percentile(values, .05), "median_db": percentile(values, .5),
                    "p95_db": percentile(values, .95), "max_db": values[-1] if values else None}
        result = dict(sorted(self.counts.items()))
        result["invalid_feedback_sample_fraction"] = self.counts["invalid"] / self.counts["samples"]
        result["raw_finite_feedback"] = describe(self.raw)
        result["valid_link_feedback"] = describe(self.valid)
        result["minimum_sample"] = self.minimum_row
        return result


INVARIANTS = ("validity_inconsistent", "sentinel_inconsistent", "covered_with_sentinel",
              "uncovered_without_sentinel", "finite_flag_inconsistent", "denominator_below_noise")


def audit(path, start=0.0, end=None):
    groups = defaultdict(Samples)
    with Path(path).open(newline="") as stream:
        for row in csv.DictReader(stream):
            time = float(row["time_s"])
            if time < start or (end is not None and time >= end):
                continue
            service = row["ue"].split("[")[0]
            for group in ("all", service, f"{service}/{row['domain']}"):
                groups[group].add(row)
    if not groups:
        raise ValueError(f"No feedback samples in {path}")
    result = {"source": str(Path(path).resolve()),
              "measurement_window_s": {"start_inclusive": start, "end_exclusive": end},
              "definition": "Feedback samples; validity = geometric coverage AND finite link budget. No SINR threshold filter.",
              "groups": {name: samples.summary() for name, samples in sorted(groups.items())}}
    result["invariants_pass"] = all(result["groups"]["all"][name] == 0 for name in INVARIANTS)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="+", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--start", type=float, default=0.0)
    parser.add_argument("--end", type=float, default=None)
    args = parser.parse_args()
    if not math.isfinite(args.start) or args.start < 0 or (args.end is not None and
            (not math.isfinite(args.end) or args.end <= args.start)):
        parser.error("Require finite 0 <= start < end (or omit end for the whole recorded tail)")
    results = [audit(path, args.start, args.end) for path in args.csv]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
    for result in results:
        g = result["groups"]["all"]
        print(f"{result['source']}: {g['samples']} samples, {g['uncovered']} uncovered, "
              f"{g['below_minus_200_db']} below -200 dB, invariants {'PASS' if result['invariants_pass'] else 'FAIL'}")
        print("  Sample fractions are not time-weighted outage probabilities. "
              "Keep the raw and invalid counts alongside valid-link SINR.")
    return 0 if all(result["invariants_pass"] for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
