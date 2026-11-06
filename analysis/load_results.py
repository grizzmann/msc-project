#!/usr/bin/env python3
"""Cross-slice effects in the Load_* experiments.

  python3 analysis/load_results.py simulations/results          # every Load_* directory in it
  python3 analysis/load_results.py simulations/results/Load_L1_LowLow simulations/results/Load_L2_mMtcHigh

For each load case and repetition, measured in the window 5-60 s: each slice's
offered and delivered throughput, delivery ratio (overall and for traffic
offered while TN- or satellite-served), application delay, and the resource
blocks allocated on each slice's carrier (per terrestrial cell and on the
busiest satellite). Then, for every pair of cases that differ only in one
slice's load, the change in the other slice's metrics: the cross-slice effect.
The paired difference is taken per repetition (same seed, hence the same UE
positions) and reported as mean and 95% confidence interval over the
repetitions present; with a single repetition it is the observed difference
only. Writes load_results.csv next to the case directories.
"""

import argparse
import csv
import glob
import math
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slice_metrics import CARRIER_RBS, WINDOW, rb_summary, run_metrics  # noqa: E402

# load case: (eMBB load, mMTC load), as fractions of the measured carrier capacities
CASES = {
    "Load_L1_LowLow": (0.4, 0.4),
    "Load_L2_mMtcHigh": (0.4, 1.4),
    "Load_L3_eMbbHigh": (1.4, 0.4),
    "Load_L4_HighHigh": (1.4, 1.4),
    "Load_L5_MediumMedium": (0.8, 0.8),
    "Load_L6_eMbbOnly": (0.4, 0.0),
    "Load_L7_mMtcOnly": (0.0, 0.4),
}
# pairs differing only in the other slice's load: (affected slice, case with the other slice low, high)
PAIRS = [
    ("eMBB", "Load_L6_eMbbOnly", "Load_L1_LowLow"),
    ("eMBB", "Load_L6_eMbbOnly", "Load_L2_mMtcHigh"),
    ("eMBB", "Load_L1_LowLow", "Load_L2_mMtcHigh"),
    ("eMBB", "Load_L3_eMbbHigh", "Load_L4_HighHigh"),
    ("mMTC", "Load_L7_mMtcOnly", "Load_L1_LowLow"),
    ("mMTC", "Load_L7_mMtcOnly", "Load_L3_eMbbHigh"),
    ("mMTC", "Load_L1_LowLow", "Load_L3_eMbbHigh"),
    ("mMTC", "Load_L2_mMtcHigh", "Load_L4_HighHigh"),
]
CARRIER = {"eMBB": 3900, "mMTC": 2595}
METRICS = [
    # key, label, scale, unit
    ("ratio", "delivery ratio", 1, ""),
    ("tn_ratio", "delivery ratio, TN-served", 1, ""),
    ("ntn_ratio", "delivery ratio, satellite-served", 1, ""),
    ("delivered_mbps", "delivered throughput", 1, " Mbit/s"),
    ("delay_median_ms", "median delay", 1, " ms"),
    ("delay_p95_ms", "95th-percentile delay", 1, " ms"),
    ("rbs_tn", "own-carrier RBs/slot, mean TN cell", 1, ""),
    ("rbs_ntn_busiest", "own-carrier RBs/slot, busiest satellite", 1, ""),
]
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
       11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093}


def case_rows(directory):
    rows = {}
    for sca in sorted(glob.glob(os.path.join(directory, "*.sca"))):
        m = run_metrics(sca, sca[:-4] + ".vec")
        rep = int(m["repetition"])
        for slice_name, s in m["slices"].items():
            tn, ntn_total, ntn_busiest = rb_summary(m, CARRIER[slice_name])
            rows[(rep, slice_name)] = {**{k: v for k, v in s.items() if k != "per_ue"},
                                       "rbs_tn": statistics.fmean(tn.values()) if tn else 0.0,
                                       "rbs_ntn_busiest": ntn_busiest, "rbs_ntn_total": ntn_total,
                                       "rbs_tn_cells": tn}
    return rows


def mean_ci(values):
    values = [v for v in values if not math.isnan(v)]
    if not values:
        return float("nan"), None
    if len(values) == 1:
        return values[0], None
    m = statistics.fmean(values)
    return m, T95.get(len(values) - 1, 1.96) * statistics.stdev(values) / math.sqrt(len(values))


def fmt(value, half=None, digits=3):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "-"
    return f"{value:.{digits}f}" + (f" ± {half:.{digits}f}" if half is not None else "")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("paths", nargs="+")
    args = parser.parse_args()
    dirs = []
    for p in args.paths:
        name = os.path.basename(os.path.normpath(p))
        dirs += [p] if name in CASES else sorted(d for d in glob.glob(os.path.join(p, "Load_*")) if os.path.isdir(d))
    data = {os.path.basename(os.path.normpath(d)): case_rows(d) for d in dirs}
    data = {k: v for k, v in data.items() if v}
    if not data:
        sys.exit("no Load_* results found")

    print(f"Window {WINDOW[0]:g}-{WINDOW[1]:g} s. Loads are fractions of the measured carrier capacities "
          f"(analysis/capacity.py); RBs out of {CARRIER_RBS} per carrier.")
    out_rows = []
    for case, rows in data.items():
        reps = sorted({r for r, _ in rows})
        print(f"\n{case}: eMBB load {CASES.get(case, ('?', '?'))[0]}, mMTC load {CASES.get(case, ('?', '?'))[1]} "
              f"({len(reps)} repetition{'s' if len(reps) != 1 else ''})")
        for slice_name in ("eMBB", "mMTC"):
            values = {key: mean_ci([rows[(r, slice_name)][key] for r in reps if (r, slice_name) in rows])
                      for key, *_ in METRICS + [("offered_mbps", "", 1, "")]}
            print(f"  {slice_name}: offered {fmt(*values['offered_mbps'], 2)} Mbit/s, delivered "
                  f"{fmt(*values['delivered_mbps'], 2)} Mbit/s, ratio {fmt(*values['ratio'])} "
                  f"(TN {fmt(*values['tn_ratio'])}, satellite {fmt(*values['ntn_ratio'])}), delay median "
                  f"{fmt(*values['delay_median_ms'], 1)} ms, p95 {fmt(*values['delay_p95_ms'], 1)} ms; "
                  f"{CARRIER[slice_name]} MHz RBs/slot: TN {fmt(*values['rbs_tn'], 1)}, busiest satellite "
                  f"{fmt(*values['rbs_ntn_busiest'], 1)}")
            for r in reps:
                if (r, slice_name) in rows:
                    out_rows.append({"case": case, "repetition": r, "slice": slice_name,
                                     **{k: v for k, v in rows[(r, slice_name)].items() if k != "rbs_tn_cells"}})

    print("\nCross-slice effect: change in one slice when only the other slice's load rises")
    print("(paired by repetition; mean ± 95% CI when there are several repetitions)")
    for slice_name, low, high in PAIRS:
        if low not in data or high not in data:
            continue
        reps = sorted({r for r, s in data[low] if s == slice_name} & {r for r, s in data[high] if s == slice_name})
        other = "mMTC" if slice_name == "eMBB" else "eMBB"
        index = 1 if slice_name == "eMBB" else 0
        print(f"\n  {slice_name} ({other} {CASES[low][index]:.0%} -> {CASES[high][index]:.0%}: {low} -> {high}, "
              f"{len(reps)} paired repetition"
              f"{'s' if len(reps) != 1 else ''})")
        for key, label, scale, unit in METRICS:
            a = [data[low][(r, slice_name)][key] for r in reps]
            b = [data[high][(r, slice_name)][key] for r in reps]
            diff = mean_ci([y - x for x, y in zip(a, b)])
            ma, mb = mean_ci(a)[0], mean_ci(b)[0]
            print(f"    {label:42s} {fmt(ma)}{unit} -> {fmt(mb)}{unit}, change {fmt(*diff)}{unit}")

    path = os.path.join(os.path.dirname(os.path.abspath(os.path.normpath(dirs[0]))), "load_results.csv")
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        writer.writeheader()
        writer.writerows(out_rows)
    print(f"\nwritten {path}")


if __name__ == "__main__":
    main()
