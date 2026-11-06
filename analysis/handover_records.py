#!/usr/bin/env python3
"""Per-handover records of ItNtnSlicingNetwork runs.

For every handover attempt of every UE: the procedure events (measurement
report, execution start, completion), its category (TN->TN, TN->NTN, NTN->TN,
NTN->NTN), source and target cell and network type, outcome, ping-pong, the
UE's carrier before and after (with the evidence for it), and, as separate
metrics, the DL radio and application interruptions, handover-related packet
loss, goodput before and after, delay, delivery ratio and throughput recovery.
Definitions, and what the simulator observes versus abstracts, are in
analysis/handover_metrics.py.

  python3 analysis/handover_records.py simulations/results/Integrated_64UE
  python3 analysis/handover_records.py simulations/results/Integrated_64UE/3.sca ...

Writes next to each <run>.sca:
  <run>.handovers.csv          one row per handover attempt
  <run>.connections.csv        attachments and detachments (connection events)
  <run>.continuity.csv         per-UE delivery ratio, loss, delay, p95 delay
  <run>.ho_aligned.csv         goodput around the completion, averaged per slice
                               and category (event-aligned, 100 ms bins)
  <run>.goodput_1s.csv         per-UE goodput in 1 s bins (broad visualization)
and prints a summary per run. Results recorded before the handover procedure
events existed get the earlier records only (start time derived, marked so).
"""

import argparse
import csv
import glob
import os
import statistics
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ntn_results import HANDOVER_FIELDS, Run, handover_records  # noqa: E402
import handover_metrics as hm  # noqa: E402


def write_csv(records, path, fieldnames=None):
    if fieldnames is None:
        fieldnames = HANDOVER_FIELDS if not records or "outcome" not in records[0] else HANDOVER_FIELDS + hm.METRIC_FIELDS
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)


def percentile(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(round(q * (len(values) - 1))))]


def summarize(records):
    lines = []
    categories = Counter(r["category"] for r in records)
    lines.append("handovers: " + ", ".join(f"{c} {n}" for c, n in sorted(categories.items())) + f" (total {len(records)})")
    preserved = sum(r["carrier_preserved"] for r in records)
    evidence = sum(r["carrier_after_evidence"] == "dl_frame" for r in records)
    lines.append(f"carrier preservation: {preserved}/{len(records)} handovers kept the UE's carrier "
                 f"({evidence} with a DL frame received on it from the target)")
    late = sum(r["target_covers_at_start"] and not r["target_covers_at_completion"] for r in records)
    if late:
        lines.append(f"target left the UE's coverage during the handover execution: {late}")
    for slice_name in sorted({r["slice"] for r in records}):
        gaps = [r["app_gap_s"] for r in records if r["slice"] == slice_name and r["app_gap_s"] != ""]
        n = sum(r["slice"] == slice_name for r in records)
        if gaps:
            lines.append(f"application continuity, {slice_name}: reception gap around {len(gaps)}/{n} handovers: "
                         f"median {statistics.median(gaps) * 1e3:.1f} ms, p95 {percentile(gaps, 0.95) * 1e3:.1f} ms, "
                         f"max {max(gaps) * 1e3:.1f} ms")
        else:
            lines.append(f"application continuity, {slice_name}: no packet received on both sides of any of {n} handovers")
    return lines


def process_run(sca, echo=print):
    """Writes the per-run handover CSVs next to <sca> and returns the handover
    records (with the outcome and continuity metrics when the run recorded the
    procedure events). `echo` receives the summary lines."""
    base = sca[:-len(".sca")]
    run = Run(sca, base + ".vec")
    records = handover_records(run)
    echo(f"{run.config} repetition {run.repetition} ({run.duration:g} s) -> {base}.handovers.csv")
    if not run.has_procedure_events:
        write_csv(records, base + ".handovers.csv")
        echo("  (no handover procedure events recorded: start times derived from completion - handoverLatency)")
        for line in summarize(records):
            echo("  " + line)
        return records
    records, connection, per_ue = hm.handover_metrics(run, records)
    write_csv(records, base + ".handovers.csv")
    if connection:
        write_csv(connection, base + ".connections.csv", list(connection[0]))
    else:
        write_csv([], base + ".connections.csv", ["config", "repetition", "ue", "slice", "kind", "t_start_s",
                                                  "t_complete_s", "source_cell", "target_cell"])
    write_csv(per_ue, base + ".continuity.csv", list(per_ue[0]))
    aligned = hm.aligned_goodput(run, records)
    if aligned:
        write_csv(aligned, base + ".ho_aligned.csv", list(aligned[0]))
    series = hm.goodput_series(run)
    write_csv(series, base + ".goodput_1s.csv", list(series[0]))
    completed = [r for r in records if r["t_complete_s"] != ""]
    for line in summarize(completed):
        echo("  " + line)
    declined = sum(hm.declined_reports(run, ue) for ue in run.ues)
    for line in hm.summarize(records, connection, per_ue, declined):
        echo("  " + line)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("paths", nargs="+", help="result directories or .sca files")
    args = parser.parse_args()
    scas = []
    for path in args.paths:
        scas += sorted(glob.glob(os.path.join(path, "*.sca"))) if os.path.isdir(path) else [path]
    if not scas:
        sys.exit("no .sca files found")
    for sca in scas:
        process_run(sca)


if __name__ == "__main__":
    main()
