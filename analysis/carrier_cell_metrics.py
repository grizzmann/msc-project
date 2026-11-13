#!/usr/bin/env python3
"""Per-carrier and per-cell load and service metrics, and the cross-slice comparison.

  python3 analysis/carrier_cell_metrics.py simulations/results/Isolation_mMtcSweep simulations/results/Isolation_eMbbSweep
  python3 analysis/carrier_cell_metrics.py simulations/results/Load_L6_eMbbOnly simulations/results/Load_L1_LowLow ...
  python3 analysis/carrier_cell_metrics.py simulations/results/Isolation_mMtcSweep/mmtcLoad=0.4,...-0.sca

Works on ItNtnSlicingNetwork (omnetpp.ini) and SingleCellSlicingNetwork
(isolation.ini) runs. In the window from 5 s to the end of the run (at most
90 s), for each cell and each component carrier (CC0 3900 MHz = eMBB, CC1
2595 MHz = mMTC), from the gNodeB MAC's per-carrier DL statistics (100 ms
samples, Simu5G LteMacEnb.ned):

  connected_ues / active_ues  mean UEs with a DL connection / with DL backlog
                              (on-demand DL bearers: a connection exists from the
                              UE's first DL packet in the cell until its release)
  mac_offered_mbps            bytes entering the cell's DL buffers (PDCP PDUs;
                              includes data forwarded over X2 at a handover)
  rbs, utilization            mean allocated RBs per slot, and / numBands
  acked_mbps                  MAC PDU bytes acknowledged by H-ARQ (incl. headers)
  harq_drop_B, buffer_drop_B  MAC PDUs discarded after the last H-ARQ
                              retransmission; bytes dropped at a full MAC queue
  release_drop_B, release_harq_B
                              backlog and unacknowledged H-ARQ PDUs discarded
                              when the cell released a UE (handover, detach)
  backlog_mean_B, backlog_max_B
                              DL backlog (MAC virtual buffers, mirroring RLC;
                              the NR RLC buffer is unbounded, so the backlog
                              grows without drops under overload)

and per service (slice) and serving cell, from the per-packet application
records (packets sent in [5 s, end - 1 s), attributed to the cell serving the
UE when the packet was sent):

  app_offered_mbps, app_delivered_mbps, pdr, lost_pkts,
  delay_mean_ms, delay_median_ms, delay_p95_ms

Writes <run>.carriers.csv and <run>.services.csv next to each <run>.sca.

Then the cross-slice comparison. Runs are grouped by network and by the load
fraction of the observed slice; within a group only the other slice's load
differs. The observed slice's metrics are compared with those at the lowest
other-slice load present (0 = idle when available), per repetition (same seed,
hence the same UE positions), as mean and 95% confidence interval over the
repetitions present. Writes cross_slice.csv next to the first result
directory. A difference whose interval contains 0 is not a measured effect;
an interval excluding 0 is one, whatever its size. Different carriers alone
do not establish isolation: the slices still share the gNodeB's scheduler
process, H-ARQ feedback, uplink control, the backhaul, core and, in the
integrated network, the handovers; this comparison measures, it does not
assume.
"""

import argparse
import bisect
import csv
import glob
import math
import os
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ntn_results import Run, parse_vec, to_number  # noqa: E402
import handover_metrics as hm  # noqa: E402

T_START = 5.0
T_END_MAX = 90.0          # s: the 90 s stress runs; shorter runs end the window at their end
SEND_GRACE = 1.0
SLICE_CARRIER = {"eMBB": 3900, "mMTC": 2595}
SLICE_OF_UE = {"ueEmbb": "eMBB", "ueMmtc": "mMTC"}
LOAD_VAR = {"eMBB": "embbLoad", "mMTC": "mmtcLoad"}
OTHER = {"eMBB": "mMTC", "mMTC": "eMBB"}

MEAN_STATS = {"servedBlocksDl": "rbs", "dlConnectedUes": "connected_ues", "dlActiveUes": "active_ues",
              "dlBacklogBytes": "backlog_mean_B"}
SUM_STATS = {"dlOfferedBytes": "mac_offered", "dlAckedBytes": "acked", "dlHarqDropBytes": "harq_drop_B",
             "dlBufferDropBytes": "buffer_drop_B", "dlReleaseDropBytes": "release_drop_B",
             "dlReleaseHarqBytes": "release_harq_B"}

CARRIER_FIELDS = ["config", "repetition", "cell", "cell_id", "type", "carrier_mhz", "connected_ues", "active_ues",
                  "mac_offered_mbps", "rbs", "utilization", "acked_mbps", "harq_drop_B", "buffer_drop_B",
                  "release_drop_B", "release_harq_B", "backlog_mean_B", "backlog_max_B"]
SERVICE_FIELDS = ["config", "repetition", "slice", "cell", "cell_id", "type", "carrier_mhz", "ues",
                  "app_offered_mbps", "app_delivered_mbps", "pdr", "sent_pkts", "lost_pkts",
                  "delay_mean_ms", "delay_median_ms", "delay_p95_ms"]

# observed-slice metrics of the cross-slice comparison: (key, label, unit)
COMPARE = [
    ("pdr", "delivery ratio", ""),
    ("app_delivered_mbps", "delivered throughput", " Mbit/s"),
    ("delay_median_ms", "median delay", " ms"),
    ("delay_p95_ms", "p95 delay", " ms"),
    ("own_rbs", "own-carrier RBs/slot, all cells", ""),
    ("own_utilization_max", "own-carrier utilization, busiest cell", ""),
    ("own_active_ues", "own-carrier UEs with backlog, all cells", ""),
    ("own_backlog_kB", "own-carrier backlog, all cells", " kB"),
    ("own_harq_drop_kB", "own-carrier H-ARQ drops", " kB"),
    ("own_release_drop_kB", "own-carrier release drops", " kB"),
    ("other_rbs", "other carrier RBs/slot, all cells (load check)", ""),
]
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
       11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093}


def percentile(values, q):
    values = sorted(values)
    if not values:
        return float("nan")
    k = (len(values) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def r(x, digits=4):
    return round(x, digits) if isinstance(x, float) and not math.isnan(x) else x


def itervars(sca):
    out = {}
    with open(sca) as f:
        for line in f:
            if line.startswith("itervar "):
                _, name, value = line.rstrip("\n").split(" ", 2)
                out[name] = value.strip('"')
            elif line.startswith(("scalar ", "statistic ")):
                break
    return out


def attr(sca, key):
    with open(sca) as f:
        for line in f:
            if line.startswith(f"attr {key} "):
                return line.rstrip("\n").split(" ", 2)[2]
            if line.startswith(("scalar ", "statistic ")):
                break
    return ""


class Serving:
    def __init__(self, samples):
        self.t = [t for t, _ in samples]
        self.c = [int(c) for _, c in samples]

    def at(self, t):
        i = bisect.bisect_right(self.t, t) - 1
        return self.c[i] if i >= 0 else 0


def carrier_rows(run, t0, t1):
    """One row per cell and carrier, from the MAC per-carrier statistics."""
    names = set()
    for mhz in SLICE_CARRIER.values():
        names |= {f"{s}_{mhz}MHz:vector" for s in list(MEAN_STATS) + list(SUM_STATS)}
    vectors = parse_vec(run.vec, names)
    bands = {}
    for (mod, name), value in run.params.items():
        if name == "numBands" and mod.startswith("carrierAggregation.componentCarrier["):
            freq = run.params.get((mod, "carrierFrequency"))
            if freq is not None:
                bands[int(round(to_number(freq) * 1e3))] = int(to_number(value))   # to_number: GHz
    by_cell = {c.name: c for c in run.cells.values()}
    acc = defaultdict(dict)
    for (mod, name), samples in vectors.items():
        cell = mod.split(".")[0]
        stat, rest = name.split("_", 1)
        mhz = int(rest[:rest.index("MHz")])
        values = [v for t, v in samples if t0 < t <= t1 + 1e-9]
        row = acc[(cell, mhz)]
        if stat in MEAN_STATS:
            row[MEAN_STATS[stat]] = statistics.fmean(values) if values else 0.0
            if stat == "dlBacklogBytes":
                row["backlog_max_B"] = max(values) if values else 0.0
        else:
            row[SUM_STATS[stat]] = sum(values)
    span = t1 - t0
    rows = []
    for (cell, mhz), a in sorted(acc.items(), key=lambda kv: (kv[0][1], by_cell[kv[0][0]].id if kv[0][0] in by_cell else 0)):
        c = by_cell.get(cell)
        cid = c.id if c else 0
        rows.append({
            "config": run.config, "repetition": run.repetition, "cell": cell, "cell_id": cid,
            "type": "TN" if cid in run.tn_ids else "NTN", "carrier_mhz": mhz,
            "connected_ues": r(a.get("connected_ues", 0.0)), "active_ues": r(a.get("active_ues", 0.0)),
            "mac_offered_mbps": r(a.get("mac_offered", 0.0) * 8 / span / 1e6),
            "rbs": r(a.get("rbs", 0.0)), "utilization": r(a.get("rbs", 0.0) / bands.get(mhz, 1)),
            "acked_mbps": r(a.get("acked", 0.0) * 8 / span / 1e6),
            "harq_drop_B": a.get("harq_drop_B", 0.0), "buffer_drop_B": a.get("buffer_drop_B", 0.0),
            "release_drop_B": a.get("release_drop_B", 0.0), "release_harq_B": a.get("release_harq_B", 0.0),
            "backlog_mean_B": r(a.get("backlog_mean_B", 0.0), 1), "backlog_max_B": r(a.get("backlog_max_B", 0.0), 1),
        })
    return rows


def service_rows(run, t0, t1):
    """Per slice and serving cell (at send time), from the per-packet records; plus one
    row per slice over all cells (cell 'all')."""
    tables = hm.packet_tables(run)
    s0, s1 = t0, t1 - SEND_GRACE
    span = s1 - s0
    groups = defaultdict(lambda: {"sent": 0, "sent_B": 0.0, "rcvd": 0, "rcvd_B": 0.0, "delays": [], "ues": set()})
    for ue, packets in tables.items():
        if ue not in run.ues:
            continue
        slice_name = SLICE_OF_UE[run.ues[ue].slice]
        serving = Serving(run.serving.get(ue, []))
        for p in packets:
            if not s0 <= p.send < s1:
                continue
            for cell in (serving.at(p.send), "all"):
                g = groups[(slice_name, cell)]
                g["sent"] += 1
                g["sent_B"] += p.size
                g["ues"].add(ue)
                if p.recv is not None:
                    g["rcvd"] += 1
                    g["rcvd_B"] += p.size
                    g["delays"].append(p.delay)
    rows = []
    for (slice_name, cell), g in sorted(groups.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        if cell == "all":
            name, cid, kind = "all", "", "all"
        else:
            name = run.cells[cell].name if cell in run.cells else "unattached"
            cid, kind = cell, ("TN" if cell in run.tn_ids else "NTN" if cell in run.cells else "none")
        d = g["delays"]
        rows.append({
            "config": run.config, "repetition": run.repetition, "slice": slice_name, "cell": name, "cell_id": cid,
            "type": kind, "carrier_mhz": SLICE_CARRIER[slice_name], "ues": len(g["ues"]),
            "app_offered_mbps": r(g["sent_B"] * 8 / span / 1e6), "app_delivered_mbps": r(g["rcvd_B"] * 8 / span / 1e6),
            "pdr": r(g["rcvd"] / g["sent"]) if g["sent"] else float("nan"),
            "sent_pkts": g["sent"], "lost_pkts": g["sent"] - g["rcvd"],
            "delay_mean_ms": r(statistics.fmean(d) * 1e3, 3) if d else float("nan"),
            "delay_median_ms": r(percentile(d, 0.5) * 1e3, 3), "delay_p95_ms": r(percentile(d, 0.95) * 1e3, 3),
        })
    return rows


def write_csv(rows, path, fields):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def run_summary(run, carriers, services, loads):
    """The comparison metrics of each slice of one run."""
    out = {}
    for slice_name, mhz in SLICE_CARRIER.items():
        own = [c for c in carriers if c["carrier_mhz"] == mhz]
        other = [c for c in carriers if c["carrier_mhz"] != mhz]
        svc = next((s for s in services if s["slice"] == slice_name and s["cell"] == "all"), None)
        m = {
            "pdr": svc["pdr"] if svc else float("nan"),
            "app_delivered_mbps": svc["app_delivered_mbps"] if svc else float("nan"),
            "app_offered_mbps": svc["app_offered_mbps"] if svc else 0.0,
            "delay_median_ms": svc["delay_median_ms"] if svc else float("nan"),
            "delay_p95_ms": svc["delay_p95_ms"] if svc else float("nan"),
            "own_rbs": sum(c["rbs"] for c in own),
            "own_utilization_max": max((c["utilization"] for c in own), default=0.0),
            "own_active_ues": sum(c["active_ues"] for c in own),
            "own_backlog_kB": sum(c["backlog_mean_B"] for c in own) / 1e3,
            "own_harq_drop_kB": sum(c["harq_drop_B"] for c in own) / 1e3,
            "own_release_drop_kB": sum(c["release_drop_B"] + c["release_harq_B"] for c in own) / 1e3,
            "other_rbs": sum(c["rbs"] for c in other),
        }
        out[slice_name] = m
    return out


def mean_ci(values):
    values = [v for v in values if not (isinstance(v, float) and math.isnan(v))]
    if not values:
        return float("nan"), None
    if len(values) == 1:
        return values[0], None
    return statistics.fmean(values), T95.get(len(values) - 1, 1.96) * statistics.stdev(values) / math.sqrt(len(values))


def fmt(m, h=None, digits=3):
    if isinstance(m, float) and math.isnan(m):
        return "n/a"
    return f"{m:.{digits}f}" + (f" +-{h:.{digits}f}" if h is not None else "")


def cross_slice(results):
    """results: list of (network, loads {slice: fraction}, repetition, summary). Prints the
    comparison and returns the CSV rows."""
    rows, lines = [], []
    for observed in SLICE_CARRIER:
        other = OTHER[observed]
        groups = defaultdict(lambda: defaultdict(dict))   # (network, own load) -> other load -> rep -> summary
        for network, loads, rep, summary in results:
            if observed not in loads or other not in loads or loads[observed] <= 0:
                continue
            groups[(network, loads[observed])][loads[other]][rep] = summary[observed]
        for (network, own_load), by_other in sorted(groups.items()):
            if len(by_other) < 2:
                continue
            ref_load = min(by_other)
            ref = by_other[ref_load]
            lines.append(f"\n{observed} on CC{0 if observed == 'eMBB' else 1} ({SLICE_CARRIER[observed]} MHz) at "
                         f"{own_load:g} x capacity, {network}; {other} load varied; reference {other} {ref_load:g}")
            header = f"  {'metric':48}" + "".join(f"  {other + ' ' + format(o, 'g'):>26}" for o in sorted(by_other))
            lines.append(header)
            for key, label, unit in COMPARE:
                cells = []
                for o in sorted(by_other):
                    m, h = mean_ci([s[key] for s in by_other[o].values()])
                    if o == ref_load:
                        cells.append(fmt(m))
                    else:
                        reps = sorted(set(by_other[o]) & set(ref))
                        dm, dh = mean_ci([by_other[o][k][key] - ref[k][key] for k in reps])
                        cells.append(f"{fmt(m)} ({'+' if dm >= 0 else ''}{fmt(dm, dh)})" if not math.isnan(dm) else fmt(m))
                        rows.append({"observed": observed, "network": network, "own_load": own_load,
                                     "other_load": o, "reference_other_load": ref_load, "metric": key,
                                     "value": r(m, 6), "difference": r(dm, 6), "ci95": r(dh, 6) if dh is not None else "",
                                     "repetitions": len(reps)})
                lines.append(f"  {label + unit:48}" + "".join(f"  {c:>26}" for c in cells))
            offered = [mean_ci([s["app_offered_mbps"] for s in by_other[o].values()])[0] for o in sorted(by_other)]
            lines.append(f"  {observed + ' offered (Mbit/s)':48}" + "".join(f"  {fmt(x, None, 2):>26}" for x in offered))
    lines.append("\n(value (difference to the reference +- 95% CI over paired repetitions; no interval with one "
                 "repetition)). Different carriers alone do not establish isolation: shared scheduler process, "
                 "H-ARQ feedback, uplink control, backhaul/core and, in the integrated network, handovers.")
    return rows, lines


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("paths", nargs="+", help="result directories or .sca files")
    args = parser.parse_args()
    scas = []
    for path in args.paths:
        scas += sorted(glob.glob(os.path.join(path, "*.sca"))) if os.path.isdir(path) else [path]
    if not scas:
        sys.exit("no .sca files found")
    results = []
    for sca in scas:
        base = sca[:-len(".sca")]
        run = Run(sca, base + ".vec")
        t1 = min(T_END_MAX, run.duration)
        carriers = carrier_rows(run, T_START, t1)
        services = service_rows(run, T_START, t1)
        write_csv(carriers, base + ".carriers.csv", CARRIER_FIELDS)
        write_csv(services, base + ".services.csv", SERVICE_FIELDS)
        iv = itervars(sca)
        loads = {s: float(iv[v]) for s, v in LOAD_VAR.items() if v in iv}
        network = attr(sca, "network").split(".")[-1]
        print(f"{run.config} repetition {run.repetition} ({network}, window {T_START:g}-{t1:g} s"
              + (", loads " + ", ".join(f"{s} {x:g}" for s, x in loads.items()) if loads else "") + ")")
        print(f"  {'cell':18} {'CC':>5} {'conn':>5} {'activ':>5} {'offer':>7} {'acked':>7} {'RBs':>5} {'util':>5} "
              f"{'HARQdrop':>9} {'bufdrop':>8} {'reldrop':>9} {'backlog':>9} {'max':>9}")
        for c in carriers:
            if c["connected_ues"] == 0 and c["rbs"] == 0 and c["acked_mbps"] == 0:
                continue
            print(f"  {c['cell']:18} {c['carrier_mhz']:>5} {c['connected_ues']:5.1f} {c['active_ues']:5.1f} "
                  f"{c['mac_offered_mbps']:7.2f} {c['acked_mbps']:7.2f} {c['rbs']:5.1f} {c['utilization']:5.2f} "
                  f"{c['harq_drop_B']:9.0f} {c['buffer_drop_B']:8.0f} {c['release_drop_B'] + c['release_harq_B']:9.0f} "
                  f"{c['backlog_mean_B']:9.0f} {c['backlog_max_B']:9.0f}")
        print("  (Mbit/s; drops and backlog in bytes; reldrop = backlog + unacknowledged H-ARQ at UE release)")
        for s in services:
            if s["cell"] != "all" and s["type"] == "NTN":
                continue
            print(f"  {s['slice']:5} {s['cell']:14} offered {s['app_offered_mbps']:7.2f} delivered "
                  f"{s['app_delivered_mbps']:7.2f} Mbit/s  PDR {fmt(s['pdr'], None, 4)}  lost {s['lost_pkts']:6d}  "
                  f"delay median {fmt(s['delay_median_ms'], None, 1)} p95 {fmt(s['delay_p95_ms'], None, 1)} ms")
        ntn = [s for s in services if s["type"] == "NTN"]
        if ntn:
            print(f"  (+ {len(ntn)} satellite-cell service rows in {base}.services.csv)")
        results.append((network, loads, run.repetition, run_summary(run, carriers, services, loads)))
    rows, lines = cross_slice(results)
    if rows:
        for line in lines:
            print(line)
        first = args.paths[0].rstrip("/")
        directory = os.path.dirname(os.path.abspath(first if os.path.isdir(first) else os.path.dirname(first)))
        path = os.path.join(directory, "cross_slice.csv")
        write_csv(rows, path, list(rows[0]))
        print(f"\nwritten {path}")


if __name__ == "__main__":
    main()
