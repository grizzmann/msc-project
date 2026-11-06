#!/usr/bin/env python3
"""Sustainable downlink capacity of each slice carrier, from the capacity.ini sweeps.

  python3 analysis/capacity.py simulations/results/Capacity_CC0 simulations/results/Capacity_CC1
  python3 analysis/capacity.py simulations/results/Capacity_Calibration      # the pilot (both carriers)

For each swept per-UE rate: the offered and delivered slice throughput in the
measurement window (5-60 s), the delivery ratio overall, for traffic offered
while the UE was served by a terrestrial (TN) or a satellite (NTN) cell, the
10th-percentile UE, the application delay and the carrier's allocated
resource blocks (per terrestrial cell; the busiest satellite of each 100 ms;
all satellites together).

Some traffic is lost at any load: the mobile UEs' handovers interrupt it
(see handover_records.py), most of all on the satellites, whose cells change
every few seconds. The sustainable capacity is therefore the offered slice
load at which the delivery ratio falls to 95% of its value at the lowest
swept load, i.e. 5% of the traffic lost to congestion in addition to the
load-independent losses; interpolated linearly between the swept rates.
Writes capacity.json in the parent of the first directory, or the file given
with -o (e.g. -o simulations/results/isolation_capacity.json for the
single-cell sweeps of isolation.ini).
"""

import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slice_metrics import CARRIER_RBS, WINDOW, rb_summary, run_metrics  # noqa: E402

THRESHOLD = 0.95      # delivery ratio, relative to its value at the lowest swept load


def sweep(directory):
    rows = []
    for sca in sorted(glob.glob(os.path.join(directory, "*.sca"))):
        m = run_metrics(sca, sca[:-4] + ".vec")
        # Capacity_CC0/CC1, Isolation_Capacity_CC0/CC1: one slice per directory;
        # Capacity_Calibration (pilot): both, told apart by ${calCarrier}
        carrier = itervar(sca, "calCarrier")
        if carrier is not None:
            slice_name = "eMBB" if carrier == "0" else "mMTC"
        else:
            slice_name = "eMBB" if "Capacity_CC0" in m["config"] else "mMTC"
        s = m["slices"][slice_name]
        tn, ntn_total, ntn_max = rb_summary(m, s["carrier_mhz"])
        # the idle slice's carrier: isolation check (only the idle slice's signalling may use it)
        other_tn, other_ntn_total, _ = rb_summary(m, 2595 if s["carrier_mhz"] == 3900 else 3900)
        rows.append({"slice": slice_name, "carrier_mhz": s["carrier_mhz"],
                     "rate_mbps": s["offered_mbps"] / s["ues"], **{k: v for k, v in s.items() if k != "per_ue"},
                     "tn_rbs": tn, "ntn_rbs_total": ntn_total, "ntn_rbs_max": ntn_max,
                     "other_carrier_rbs": max(list(other_tn.values()) + [other_ntn_total])})
    return sorted(rows, key=lambda r: r["offered_mbps"])


def itervar(sca, name):
    with open(sca) as f:
        for line in f:
            if line.startswith(f"itervar {name} "):
                return line.split()[2].strip('"')
            if line.startswith(("scalar ", "statistic ")):
                return None
    return None


def crossing(rows, key="ratio"):
    """Offered slice load at which rows[key] falls below THRESHOLD times its value at the
    lowest swept load (linear interpolation between the swept loads)."""
    level = THRESHOLD * rows[0][key]
    previous = None
    for r in rows:
        if r[key] < level:
            if previous is None:
                return None, "below the threshold at the lowest swept rate"
            f = (previous[key] - level) / (previous[key] - r[key])
            return previous["offered_mbps"] + f * (r["offered_mbps"] - previous["offered_mbps"]), None
        previous = r
    return None, "above the threshold at the highest swept rate"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("dirs", nargs="+")
    parser.add_argument("-o", "--output", help="output JSON (default: capacity.json next to the first directory)")
    args = parser.parse_args()
    out = {"window_s": WINDOW, "threshold": THRESHOLD, "carriers": {}}
    groups = []
    for directory in args.dirs:
        all_rows = sweep(directory)
        if not all_rows:
            sys.exit(f"no runs in {directory}")
        for slice_name in ("eMBB", "mMTC"):
            rows = [r for r in all_rows if r["slice"] == slice_name]
            if rows:
                groups.append(rows)
    for rows in groups:
        slice_name, mhz, n = rows[0]["slice"], rows[0]["carrier_mhz"], rows[0]["ues"]
        print(f"\n{slice_name} on {mhz} MHz ({n} UEs, other slice idle), window {WINDOW[0]:g}-{WINDOW[1]:g} s")
        print(f"{'rate/UE':>8} {'offered':>8} {'deliv.':>8} {'ratio':>6} {'TN':>6} {'NTN':>6} {'UE p10':>6} "
              f"{'delay med':>9} {'p95':>8}  RBs/slot of {CARRIER_RBS}: TN1/TN2/TN3, busiest sat., all sats")
        for r in rows:
            tn = "/".join(f"{r['tn_rbs'].get(k, 0):.1f}" for k in ("TN1", "TN2", "TN3"))
            print(f"{r['rate_mbps']:8.3f} {r['offered_mbps']:8.2f} {r['delivered_mbps']:8.2f} {r['ratio']:6.3f} "
                  f"{r['tn_ratio']:6.3f} {r['ntn_ratio']:6.3f} {r['ue_ratio_p10']:6.3f} "
                  f"{r['delay_median_ms']:7.1f}ms {r['delay_p95_ms']:6.1f}ms  {tn}, {r['ntn_rbs_max']:.1f}, "
                  f"{r['ntn_rbs_total']:.1f}")
        capacity, note = crossing(rows)
        tn_capacity, tn_note = crossing(rows, "tn_ratio")
        ntn_capacity, ntn_note = crossing(rows, "ntn_ratio")
        saturation = max(r["delivered_mbps"] for r in rows)

        def show(value, why):
            return f"{value:.2f} Mbit/s ({value / n:.3f} per UE)" if value is not None else f"not resolved: {why}"
        print(f"sustainable capacity (delivery ratio >= {THRESHOLD:.0%} of its {rows[0]['ratio']:.3f} at the "
              f"lowest load): {show(capacity, note)}")
        print(f"  TN-served traffic alone (low-load ratio {rows[0]['tn_ratio']:.3f}): {show(tn_capacity, tn_note)}")
        print(f"  NTN-served traffic alone (low-load ratio {rows[0]['ntn_ratio']:.3f}): {show(ntn_capacity, ntn_note)}")
        print(f"highest delivered slice throughput: {saturation:.2f} Mbit/s")
        print(f"isolation: RBs/slot on the idle slice's carrier, at most "
              f"{max(r['other_carrier_rbs'] for r in rows):.3f} (largest TN cell or all satellites together)")
        out["carriers"][slice_name] = {"carrier_mhz": mhz, "ues": n, "capacity_mbps": capacity,
                                       "capacity_per_ue_mbps": capacity / n if capacity else None,
                                       "tn_capacity_mbps": tn_capacity, "ntn_capacity_mbps": ntn_capacity,
                                       "max_delivered_mbps": saturation, "sweep": rows}
    path = args.output or os.path.join(os.path.dirname(os.path.abspath(args.dirs[0].rstrip("/"))), "capacity.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print(f"\nwritten {path}")


if __name__ == "__main__":
    main()
