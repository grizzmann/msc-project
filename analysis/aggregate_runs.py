#!/usr/bin/env python3
"""Aggregates the repetitions of each configuration: mean, standard deviation,
95% confidence interval, per-run results, handover counts and outcomes,
per-service and per-carrier metrics.

  python3 analysis/aggregate_runs.py simulations/results/Integrated_64UE
  python3 analysis/aggregate_runs.py simulations/results/Isolation_SingleCell_* -o simulations/results/aggregate
  python3 analysis/aggregate_runs.py simulations/results/Integrated_64UE --refresh --workers 8

Statistical unit. One repetition (run, its own seed set) is one independent
sample. Every number that is averaged, and every interval, is taken over
run-level values. The handover events of one run are not independent
observations (the UEs share cells, carriers and satellites; a UE can hand over
several times), so they are never pooled into one sample:

  * counts (attempts, successes, failures, ping-pongs) are per-run counts; the
    statistics are over the runs, including runs with zero events;
  * continuous handover metrics (interruption, reception gap, packet loss,
    recovery) are first averaged within the run, per handover category; the
    statistics are over the runs that had at least one such event, and n_runs
    says how many that is;
  * the pooled success ratio (all successes / all attempts) carries a
    cluster-bootstrap interval that resamples whole runs (fixed seed, below).

Sampling guard. A handover group (all, a category, a slice) is marked
INSUFFICIENT when it has fewer than --min-events attempts in total or fewer
than --min-runs runs with at least one attempt (defaults 30 and 10). Its
numbers are still written, with the observed event count, and must not be
interpreted. This is a practical guard against over-reading a short run, not a
statistical test.

Intervals. t-based, mean +- t(0.975, n-1) * sd / sqrt(n), with sd the sample
standard deviation. With one run there is no interval (the columns are empty).

Windows. Service and carrier metrics are computed by carrier_cell_metrics.py
over the measurement interval [5 s, end of run] (at most 90 s): the first 5 s (traffic starts at 1 s;
initial attachment, the first on-demand DL connections, queue and scheduler
warm-up) are excluded, and the application metrics count packets sent in
[5 s, end - 1 s], so every counted packet has a 1 s grace to arrive. Handover metrics
cover the whole run (a handover is an event, not a rate); attempts still in
progress at the end of the run are counted as `pending`, neither success nor
failure.

Per-run inputs are the CSVs written by carrier_cell_metrics.py
(<run>.carriers.csv, <run>.services.csv) and handover_records.py
(<run>.handovers.csv); they are produced here when missing, or out of date
(--refresh forces it).

Writes, per configuration (or per iteration-variable combination), to the
output directory (default: <results>/aggregate):
  <name>.per_run.csv   every run-level value: one row per run, level, key, metric
  <name>.summary.csv   n_runs, mean, sd, 95% CI, min, max, total (and the
                       sampling flag) per level, key and metric
  <name>.summary.txt   the report printed on the terminal
  <name>.seeds.csv     the seed configuration of each run and the command that
                       reruns it
The seed sets are a fixed function of the repetition (omnetpp.ini: seed-set =
${repetition}), identical in every configuration, so repetition r of two
configurations differs only in the configured load or variant (paired
comparison). A stored seeds file is compared with the runs found, and a
difference (a changed seed set, a missing repetition) is reported; to adopt the
new one, pass --reset-seeds.
"""

import argparse
import csv
import glob
import math
import multiprocessing
import os
import random
import re
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BOOTSTRAP_SEED = 20260101      # fixed: the cluster-bootstrap intervals are reproducible
BOOTSTRAP_RESAMPLES = 2000
CARRIER_NAME = {3900: "CC0", 2595: "CC1"}
SLICE_NAME = {"ueEmbb": "eMBB", "ueMmtc": "mMTC", "eMBB": "eMBB", "mMTC": "mMTC"}
CATEGORIES = ["TN->TN", "TN->NTN", "NTN->TN", "NTN->NTN"]

T_975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
         11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093,
         20: 2.086, 21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060, 26: 2.056, 27: 2.052, 28: 2.048,
         29: 2.045, 30: 2.042, 40: 2.021, 60: 2.000, 120: 1.980}

SERVICE_METRICS = ["app_offered_mbps", "app_delivered_mbps", "pdr", "lost_pkts",
                   "delay_mean_ms", "delay_median_ms", "delay_p95_ms"]
CARRIER_METRICS = ["connected_ues", "active_ues", "mac_offered_mbps", "rbs", "utilization", "acked_mbps",
                   "harq_drop_B", "buffer_drop_B", "release_drop_B", "release_harq_B", "backlog_mean_B",
                   "backlog_max_B"]
# network-wide, per carrier: summed over the cells, except the utilization (busiest cell)
CARRIER_SUMMED = ["connected_ues", "active_ues", "mac_offered_mbps", "rbs", "acked_mbps", "harq_drop_B",
                  "buffer_drop_B", "release_drop_B", "release_harq_B", "backlog_mean_B"]
HANDOVER_COUNTS = ["attempts", "success", "failure", "failure_not_completed", "failure_connection_lost",
                   "failure_target_out_of_coverage", "pending", "ping_pong"]
HANDOVER_CONTINUOUS = ["execution_s", "dl_interruption_s", "app_gap_s", "ho_window_pdr", "ho_excess_lost",
                       "recovery_s", "goodput_before_mbps", "goodput_after_mbps"]

SUMMARY_FIELDS = ["config", "level", "key", "metric", "n_runs", "mean", "sd", "ci95_half", "ci95_low", "ci95_high",
                  "min", "max", "total", "note"]


# ------------------------------------------------------------------ statistics

def t_quantile(df):
    """Two-sided 95% Student t quantile; between table entries the smaller degrees of
    freedom are used (slightly wider interval)."""
    if df < 1:
        return float("nan")
    if df <= 30:
        return T_975[int(df)]
    for k in (120, 60, 40):
        if df >= k:
            return T_975[k]
    return T_975[30]


def number(text):
    """CSV cell to float; empty and non-numeric cells (nan, '') to None."""
    if text is None:
        return None
    text = str(text).strip()
    if text in ("", "nan", "NaN", "None"):
        return None
    if text in ("True", "False"):
        return 1.0 if text == "True" else 0.0
    try:
        v = float(text)
    except ValueError:
        return None
    return None if math.isnan(v) else v


def describe(values):
    """n, mean, sd, ci half-width, min, max, total of run-level values."""
    values = [v for v in values if v is not None]
    n = len(values)
    if n == 0:
        return {"n": 0}
    mean = statistics.fmean(values)
    out = {"n": n, "mean": mean, "min": min(values), "max": max(values), "total": sum(values)}
    if n > 1:
        sd = statistics.stdev(values)
        out["sd"] = sd
        out["half"] = t_quantile(n - 1) * sd / math.sqrt(n)
    return out


def cluster_bootstrap_ratio(successes, attempts):
    """95% interval of sum(successes)/sum(attempts), resampling whole runs."""
    runs = list(zip(successes, attempts))
    if len(runs) < 2 or sum(a for _, a in runs) == 0:
        return None
    rng = random.Random(BOOTSTRAP_SEED)
    ratios = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        sample = [runs[rng.randrange(len(runs))] for _ in runs]
        a = sum(x for _, x in sample)
        if a:
            ratios.append(sum(s for s, _ in sample) / a)
    if not ratios:
        return None
    ratios.sort()
    return ratios[int(0.025 * (len(ratios) - 1))], ratios[int(round(0.975 * (len(ratios) - 1)))]


def pm(d, digits=3, unit=""):
    """'mean +-half (sd x)' of a describe() result."""
    if d.get("n", 0) == 0:
        return "n/a"
    s = f"{d['mean']:.{digits}f}"
    if "half" in d:
        s += f" +-{d['half']:.{digits}f} (sd {d['sd']:.{digits}f})"
    return s + unit


# ------------------------------------------------------------- per-run inputs

def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def run_attrs(sca):
    """Attributes, iteration variables and seed configuration from the .sca header."""
    attrs, itervars, config = {}, {}, {}
    with open(sca) as f:
        for line in f:
            if line.startswith(("scalar ", "statistic ", "par ")):
                break
            if line.startswith("run "):
                attrs["runID"] = line.split(" ", 1)[1].strip()
            elif line.startswith("attr "):
                _, key, value = line.rstrip("\n").split(" ", 2)
                attrs[key] = value.strip('"')
            elif line.startswith("itervar "):
                _, name, value = line.rstrip("\n").split(" ", 2)
                itervars[name] = value.strip('"')
            elif line.startswith("config "):
                _, key, value = line.rstrip("\n").split(" ", 2)
                config[key] = value
    return attrs, itervars, config


def needs_refresh(sca, refresh):
    base = sca[:-len(".sca")]
    needed = [base + ".carriers.csv", base + ".services.csv", base + ".handovers.csv"]
    if refresh or not all(os.path.exists(p) and os.path.getmtime(p) >= os.path.getmtime(sca) for p in needed):
        return True
    with open(base + ".handovers.csv") as f:
        return "outcome" not in f.readline()     # written before the outcome metrics existed


def load_run(job):
    """Ensures and reads the per-run CSVs of one run. Returns a plain dict (picklable)."""
    sca, refresh = job
    import carrier_cell_metrics as ccm
    import handover_records as hr
    from ntn_results import Run
    base = sca[:-len(".sca")]
    notes = []
    if needs_refresh(sca, refresh):
        run = Run(sca, base + ".vec")
        t1 = min(ccm.T_END_MAX, run.duration)
        ccm.write_csv(ccm.carrier_rows(run, ccm.T_START, t1), base + ".carriers.csv", ccm.CARRIER_FIELDS)
        ccm.write_csv(ccm.service_rows(run, ccm.T_START, t1), base + ".services.csv", ccm.SERVICE_FIELDS)
        try:
            hr.process_run(sca, echo=lambda *_: None)
        except Exception as exc:     # e.g. a network without the handover structures
            hr.write_csv([], base + ".handovers.csv", hr.HANDOVER_FIELDS + hr.hm.METRIC_FIELDS)
            notes.append(f"handover analysis failed ({type(exc).__name__}: {exc}); no handover records")
    attrs, itervars, config = run_attrs(sca)
    return {"sca": sca, "attrs": attrs, "itervars": itervars, "config": config, "notes": notes,
            "carriers": read_csv(base + ".carriers.csv"), "services": read_csv(base + ".services.csv"),
            "handovers": read_csv(base + ".handovers.csv")}


# ------------------------------------------------------------ run-level values

def run_values(run):
    """The run-level values of one run: a list of (level, key, metric, value)."""
    out = []
    # services: per slice, over all cells and per serving cell
    for row in run["services"]:
        key = f"{row['slice']}|{row['cell']}"
        for m in SERVICE_METRICS:
            out.append(("service", key, m, number(row[m])))
    # carriers: per cell and carrier, and network-wide per carrier
    totals = defaultdict(lambda: defaultdict(float))
    busiest = defaultdict(float)
    for row in run["carriers"]:
        mhz = int(float(row["carrier_mhz"]))
        cc = f"{CARRIER_NAME.get(mhz, 'CC?')}({mhz})"
        if all((number(row[m]) or 0) == 0 for m in CARRIER_METRICS):
            continue     # a cell that carried nothing on this carrier
        for m in CARRIER_METRICS:
            out.append(("carrier", f"{row['cell']}|{cc}", m, number(row[m])))
        for m in CARRIER_SUMMED:
            totals[cc][m] += number(row[m]) or 0.0
        busiest[cc] = max(busiest[cc], number(row["utilization"]) or 0.0)
    for cc, t in totals.items():
        for m in CARRIER_SUMMED:
            out.append(("carrier", f"all cells|{cc}", m, t[m]))
        out.append(("carrier", f"all cells|{cc}", "utilization_busiest_cell", busiest[cc]))
    # handovers: counts per group (every run counts, with zero when none), run means of the continuous metrics
    groups = {"all": run["handovers"]}
    for c in CATEGORIES:
        groups[f"cat:{c}"] = [r for r in run["handovers"] if r["category"] == c]
    for sl in ("eMBB", "mMTC"):
        groups[f"slice:{sl}"] = [r for r in run["handovers"] if SLICE_NAME.get(r["slice"], r["slice"]) == sl]
    for key, recs in groups.items():
        outcomes = [r.get("outcome", "unknown") for r in recs]
        count = lambda name: sum(o == name for o in outcomes)
        out.append(("handover", key, "attempts", float(sum(o != "pending" for o in outcomes))))
        out.append(("handover", key, "success", float(count("success"))))
        out.append(("handover", key, "failure", float(sum(o.startswith("failure") for o in outcomes))))
        out.append(("handover", key, "failure_not_completed", float(count("failure_not_completed"))))
        out.append(("handover", key, "failure_connection_lost", float(count("failure_connection_lost"))))
        out.append(("handover", key, "failure_target_out_of_coverage", float(count("failure_target_out_of_coverage"))))
        out.append(("handover", key, "pending", float(count("pending"))))
        out.append(("handover", key, "ping_pong", float(sum(number(r.get("ping_pong")) == 1.0 for r in recs))))
        completed = [r for r in recs if r.get("t_complete_s", "") != ""]
        for m in HANDOVER_CONTINUOUS:
            vals = [number(r.get(m)) for r in completed]
            if m == "dl_interruption_s":     # only interruptions that ended inside the run
                vals = [number(r.get(m)) for r in completed if number(r.get("dl_interruption_resolved")) == 1.0]
            vals = [v for v in vals if v is not None]
            if m == "ho_excess_lost":
                out.append(("handover", key, m, float(sum(vals)) if recs else None))   # per-run total
            elif vals:
                out.append(("handover", key, m, statistics.fmean(vals)))
    return out


# --------------------------------------------------------------- aggregation

def summarize(name, per_run, min_events, min_runs):
    """per_run: {repetition: [(level, key, metric, value)]}. Returns the summary rows."""
    series = defaultdict(list)       # (level, key, metric) -> [(repetition, value)]
    for rep, values in per_run.items():
        for level, key, metric, value in values:
            series[(level, key, metric)].append((rep, value))
    n_runs = len(per_run)
    events = {}                      # handover group -> (total attempts, runs with attempts, per-run successes/attempts)
    for (level, key, metric), vals in series.items():
        if level == "handover" and metric == "attempts":
            att = {rep: v or 0.0 for rep, v in vals}
            suc = {rep: v or 0.0 for rep, v in series[(level, key, "success")]}
            events[key] = (sum(att.values()), sum(a > 0 for a in att.values()),
                           [suc.get(rep, 0.0) for rep in sorted(att)], [att[rep] for rep in sorted(att)])
    rows = []
    for (level, key, metric), vals in sorted(series.items()):
        d = describe([v for _, v in vals])
        if d["n"] == 0:
            continue
        note = ""
        if level == "handover":
            total, with_events, _, _ = events[key]
            if total == 0:
                note = "no events observed"
            elif total < min_events or with_events < min_runs:
                note = f"INSUFFICIENT: {total:g} attempts in {with_events} of {n_runs} runs"
            elif metric not in HANDOVER_COUNTS and d["n"] < min_runs:
                note = f"INSUFFICIENT: metric available in only {d['n']} of {n_runs} runs"
        rows.append({"config": name, "level": level, "key": key, "metric": metric, "n_runs": d["n"],
                     "mean": d["mean"], "sd": d.get("sd", ""), "ci95_half": d.get("half", ""),
                     "ci95_low": d["mean"] - d["half"] if "half" in d else "",
                     "ci95_high": d["mean"] + d["half"] if "half" in d else "",
                     "min": d["min"], "max": d["max"], "total": d["total"], "note": note})
    # pooled success ratio with a cluster (run) bootstrap interval
    for key, (total, with_events, suc, att) in sorted(events.items()):
        if total == 0:
            continue
        ratio = sum(suc) / total
        ci = cluster_bootstrap_ratio(suc, att)
        note = "pooled over runs; interval: cluster bootstrap over runs"
        if total < min_events or with_events < min_runs:
            note = f"INSUFFICIENT: {total:g} attempts in {with_events} of {n_runs} runs; " + note
        rows.append({"config": name, "level": "handover", "key": key, "metric": "success_ratio_pooled",
                     "n_runs": with_events, "mean": ratio, "sd": "", "ci95_half": "",
                     "ci95_low": ci[0] if ci else "", "ci95_high": ci[1] if ci else "",
                     "min": "", "max": "", "total": total, "note": note})
    return rows


def write_csv(path, rows, fields):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in row.items()})


# ------------------------------------------------------------------- reports

def report(name, runs, per_run, rows, window):
    index = {(r["level"], r["key"], r["metric"]): r for r in rows}
    lines = [f"=== {name} ===",
             f"{len(runs)} runs (repetitions {min(per_run)}-{max(per_run)}); network "
             f"{runs[0]['attrs'].get('network', '?').split('.')[-1]}; seed sets "
             + ",".join(str(r['attrs'].get('seedset', '?')) for r in runs),
             f"measurement interval for service and carrier metrics: {window}; handover metrics: whole run",
             "unit of analysis: one run; mean +-95% CI half-width (t) (sd); intervals need >= 2 runs", ""]

    def get(level, key, metric):
        r = index.get((level, key, metric))
        if not r:
            return "n/a"
        d = {"n": r["n_runs"], "mean": r["mean"]}
        if r["ci95_half"] != "":
            d.update(half=r["ci95_half"], sd=r["sd"])
        return pm(d, 3 if metric in ("pdr", "utilization") else 2)

    lines.append("Per-service (all cells; cells = the cell serving the UE when each packet was sent)")
    for sl in ("eMBB", "mMTC"):
        if ("service", f"{sl}|all", "app_offered_mbps") not in index:
            continue
        lines.append(f"  {sl}")
        for m, label in [("app_offered_mbps", "offered Mbit/s"), ("app_delivered_mbps", "delivered Mbit/s"),
                         ("pdr", "delivery ratio"), ("delay_median_ms", "median delay ms"),
                         ("delay_p95_ms", "p95 delay ms"), ("lost_pkts", "lost packets")]:
            lines.append(f"    {label:20} {get('service', f'{sl}|all', m)}")
    lines.append("")
    lines.append("Per-carrier (summed over all cells; utilization = busiest cell)")
    for cc in sorted({k.split("|")[1] for (lv, k, _) in index if lv == "carrier"}):
        key = f"all cells|{cc}"
        if ("carrier", key, "acked_mbps") not in index:
            continue
        lines.append(f"  {cc}")
        for m, label in [("mac_offered_mbps", "offered to MAC Mbit/s"), ("acked_mbps", "acked Mbit/s"),
                         ("rbs", "allocated RBs/slot"), ("utilization_busiest_cell", "utilization"),
                         ("connected_ues", "connected UEs"), ("backlog_mean_B", "backlog bytes"),
                         ("harq_drop_B", "H-ARQ drops bytes"), ("buffer_drop_B", "buffer drops bytes"),
                         ("release_drop_B", "release drops bytes")]:
            lines.append(f"    {label:22} {get('carrier', key, m)}")
    lines.append("")
    lines.append("Handovers (counts per run, over all runs; continuous metrics: run means over runs with events)")
    lines.append(f"  {'group':14} {'attempts':>9} {'runs':>5} {'success':>8} {'failed':>7} {'pend':>5} {'pingpong':>9}  "
                 f"success ratio [95% CI]            sampling")
    for key in ["all"] + [f"cat:{c}" for c in CATEGORIES] + sorted({k for (lv, k, _) in index
                                                                      if lv == "handover" and k.startswith("slice:")}):
        att = index.get(("handover", key, "attempts"))
        if not att:
            continue

        def tot(metric):
            r = index.get(("handover", key, metric))
            return r["total"] if r else 0
        ratio = index.get(("handover", key, "success_ratio_pooled"))
        ratio_txt = "n/a"
        if ratio:
            ratio_txt = f"{ratio['mean']:.3f}"
            if ratio["ci95_low"] != "":
                ratio_txt += f" [{ratio['ci95_low']:.3f}, {ratio['ci95_high']:.3f}]"
        flag = att["note"] or "ok"
        runs_with = ratio["n_runs"] if ratio else 0
        lines.append(f"  {key:14} {att['total']:9.0f} {runs_with:5d} {tot('success'):8.0f} {tot('failure'):7.0f} "
                     f"{tot('pending'):5.0f} {tot('ping_pong'):9.0f}  {ratio_txt:32} {flag}")
    lines.append("  (attempts exclude those still in progress at the end of the run = pending)")
    for key in ["all"] + [f"cat:{c}" for c in CATEGORIES]:
        att = index.get(("handover", key, "attempts"))
        if not att or att["total"] == 0:
            continue
        lines.append(f"  {key}: attempts per run {get('handover', key, 'attempts')}")
        for m, label in [("dl_interruption_s", "DL interruption s"), ("app_gap_s", "reception gap s"),
                         ("ho_window_pdr", "delivery ratio in window"), ("recovery_s", "throughput recovery s")]:
            r = index.get(("handover", key, m))
            if r:
                lines.append(f"      {label:26} {get('handover', key, m)}  [runs with events: {r['n_runs']}]"
                             + (f"  {r['note']}" if r['note'] else ""))
    lines.append("")
    # per-run table
    lines.append("Per-run results")
    lines.append(f"  {'rep':>3} {'seedset':>7} {'eMBB deliv':>11} {'eMBB pdr':>9} {'mMTC deliv':>11} {'mMTC pdr':>9} "
                 f"{'HO attempts':>11} {'success':>8} {'failed':>7} {'pending':>8}")
    by_rep = {}
    for run in runs:
        by_rep[int(run["attrs"].get("repetition", 0))] = run
    for rep in sorted(per_run):
        v = {(lv, k, m): x for lv, k, m, x in per_run[rep]}

        def f(key, digits=2):
            x = v.get(key)
            return "n/a" if x is None else f"{x:.{digits}f}"
        lines.append(f"  {rep:3d} {by_rep[rep]['attrs'].get('seedset', '?'):>7} "
                     f"{f(('service', 'eMBB|all', 'app_delivered_mbps')):>11} {f(('service', 'eMBB|all', 'pdr'), 3):>9} "
                     f"{f(('service', 'mMTC|all', 'app_delivered_mbps')):>11} {f(('service', 'mMTC|all', 'pdr'), 3):>9} "
                     f"{f(('handover', 'all', 'attempts'), 0):>11} {f(('handover', 'all', 'success'), 0):>8} "
                     f"{f(('handover', 'all', 'failure'), 0):>7} {f(('handover', 'all', 'pending'), 0):>8}")
    return lines


def seed_rows(runs):
    rows = []
    for run in runs:
        a, c = run["attrs"], run["config"]
        rows.append({"config": a.get("configname", ""), "repetition": a.get("repetition", ""),
                     "runnumber": a.get("runnumber", ""), "seed_set": a.get("seedset", c.get("seed-set", "")),
                     "num_rngs": c.get("num-rngs", "1"), "rng_class": c.get("rng-class", "default"),
                     "iterationvars": a.get("iterationvars", ""), "runID": a.get("runID", ""),
                     "rerun": f"./run -u Cmdenv -c {a.get('configname', '')} -r {a.get('runnumber', '')}"})
    return rows


SEED_FIELDS = ["config", "repetition", "runnumber", "seed_set", "num_rngs", "rng_class", "iterationvars", "runID",
               "rerun"]


def check_seeds(path, rows, reset):
    """Compares the seed configuration with the stored file; returns messages."""
    if reset or not os.path.exists(path):
        write_csv(path, rows, SEED_FIELDS)
        return ["seed configuration stored in " + path]
    stored = {(r["repetition"], r["runnumber"]): (r["seed_set"], r["num_rngs"], r["rng_class"]) for r in read_csv(path)}
    now = {(r["repetition"], r["runnumber"]): (str(r["seed_set"]), str(r["num_rngs"]), r["rng_class"]) for r in rows}
    msgs = []
    for k in sorted(set(stored) | set(now)):
        if k not in stored:
            msgs.append(f"run {k} not in the stored seed file")
        elif k not in now:
            msgs.append(f"stored run {k} not found among the results")
        elif stored[k] != now[k]:
            msgs.append(f"run {k}: seed configuration {now[k]} differs from the stored {stored[k]}")
    if msgs:
        msgs.insert(0, f"WARNING: seed configuration differs from {path} (use --reset-seeds to adopt the new one)")
    else:
        msgs.append(f"seed configuration identical to the stored {path}")
    return msgs


def window_label(scas):
    """The service/carrier window of these runs: 5 s to the run end (the first sim-time-limit of the
    .sca header, i.e. the most specific ini section), at most carrier_cell_metrics.T_END_MAX."""
    import carrier_cell_metrics as ccm
    from ntn_results import to_number
    ends = set()
    for sca in scas:
        end = 60.0
        with open(sca) as f:
            for line in f:
                if line.startswith("config sim-time-limit "):
                    end = to_number(line.split()[2])
                    break
                if line.startswith(("scalar ", "statistic ", "par ")):
                    break
        ends.add(min(ccm.T_END_MAX, end))
    return ", ".join(f"{ccm.T_START:g}-{t:g} s (packets sent {ccm.T_START:g}-{t - ccm.SEND_GRACE:g} s)" for t in sorted(ends))


def group_name(config, itervars, varying):
    parts = [f"{k}={v}" for k, v in sorted(itervars.items()) if k != "repetition" and k in varying]
    return config + ("." + ",".join(parts) if parts else "")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("paths", nargs="+", help="result directories (one per configuration) or .sca files")
    parser.add_argument("-o", "--output", help="output directory (default: <results>/aggregate)")
    parser.add_argument("--refresh", action="store_true", help="recompute the per-run CSVs")
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument("--min-events", type=int, default=30, help="handover attempts below which a group is INSUFFICIENT")
    parser.add_argument("--min-runs", type=int, default=10, help="runs with attempts below which a group is INSUFFICIENT")
    parser.add_argument("--reset-seeds", action="store_true", help="replace the stored seed file")
    args = parser.parse_args()
    scas = []
    for path in args.paths:
        scas += sorted(glob.glob(os.path.join(path, "*.sca"))) if os.path.isdir(path) else [path]
    if not scas:
        sys.exit("no .sca files found")
    with multiprocessing.Pool(max(1, args.workers)) as pool:
        loaded = pool.map(load_run, [(s, args.refresh) for s in scas])
    # one group per directory (configuration) and iteration-variable combination
    groups = defaultdict(list)
    for run in loaded:
        iv = tuple(sorted((k, v) for k, v in run["itervars"].items() if k != "repetition"))
        groups[(os.path.dirname(os.path.abspath(run["sca"])), run["attrs"].get("configname", "?"), iv)].append(run)
    varying = defaultdict(set)
    for (d, cfg, iv), _ in groups.items():
        for k, v in iv:
            varying[(d, cfg, k)].add(v)
    for (d, cfg, iv), runs in sorted(groups.items()):
        vary = {k for (dd, cc, k), vs in varying.items() if dd == d and cc == cfg and len(vs) > 1}
        name = group_name(cfg, dict(iv), vary)
        out_dir = args.output or os.path.join(os.path.dirname(d), "aggregate")
        os.makedirs(out_dir, exist_ok=True)
        runs.sort(key=lambda r: int(r["attrs"].get("repetition", 0)))
        per_run = {int(r["attrs"].get("repetition", i)): run_values(r) for i, r in enumerate(runs)}
        rows = summarize(name, per_run, args.min_events, args.min_runs)
        long_rows = [{"config": name, "repetition": rep, "level": lv, "key": k, "metric": m, "value": v}
                     for rep, vals in sorted(per_run.items()) for lv, k, m, v in vals if v is not None]
        write_csv(os.path.join(out_dir, name + ".per_run.csv"), long_rows,
                  ["config", "repetition", "level", "key", "metric", "value"])
        write_csv(os.path.join(out_dir, name + ".summary.csv"), rows, SUMMARY_FIELDS)
        seeds = seed_rows(runs)
        msgs = check_seeds(os.path.join(out_dir, name + ".seeds.csv"), seeds, args.reset_seeds)
        lines = report(name, runs, per_run, rows, window_label([r["sca"] for r in runs]))
        lines += [""] + msgs + [n for r in runs for n in r["notes"]]
        text = "\n".join(lines)
        with open(os.path.join(out_dir, name + ".summary.txt"), "w") as f:
            f.write(text + "\n")
        print(text + "\n")
        print(f"written {os.path.join(out_dir, name)}.{{per_run,summary}}.csv, .summary.txt, .seeds.csv\n")


if __name__ == "__main__":
    main()
