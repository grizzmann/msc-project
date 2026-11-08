"""Handover procedure and application-continuity metrics of ItNtnSlicingNetwork runs.

Builds on ntn_results (Run, handover_records) and the per-packet records of the
run. Standard library only.

What the simulator observes, and what it abstracts
--------------------------------------------------
Recorded events, one timestamp each (simulator events, not reconstructions):
  handoverReport  the UE sends a measurement report to its serving cell
  handoverStart   the UE starts executing the handover (on the handover command),
                  an attachment, or a detachment (target 0)
  servingCell     the execution completes: the UE now has the target as serving cell
Abstracted by Simu5G, so not measured here:
  - preparation (handover request, admission, acknowledgement, command) is a chain
    of direct calls at the report's instant: it takes no simulated time and
    always admits the UE, so report time == start time;
  - the execution lasts exactly handoverDetachmentTime + handoverAttachmentTime
    (no RACH or RRC message is simulated on the air), so the execution time is a
    configured constant, not a measured one;
  - during the execution the source keeps serving the UE with the data it has
    buffered (new DL data is forwarded to the target and held there), so the
    user plane is not necessarily interrupted for the whole execution.
Measured from data (depends on traffic, so reported with its resolution):
  - the DL radio interruption: the last DL frame from the source and the first
    from the target, from the UE's per-frame reception trace (rcvdSinrDl, one
    sample per DL frame of the serving cell). It is resolved only when DL frames
    were dense before the handover (median spacing <= execution time / 5);
  - the application interruption, loss, goodput, delay and recovery, from the
    per-packet send and receive records (exact packet ids).

Definitions (parameters in DEFAULTS, all in seconds)
---------------------------------------------------
attempt     a handover execution start between two cells (handoverStart with a
            source and a target cell). Attachments and detachments are
            connection events, counted separately.
success     the attempt completed (servingCell became the target) and the UE did
            not lose its connection (detach) within failure_window after it.
failure     the attempt did not complete, the UE lost its connection within
            failure_window after completion, or the target did not cover the UE
            at completion (the decision can rest on a beacon up to 2 s old and
            nothing rechecks coverage; the simulator completes the handover, a
            real network would not). Attempts started too late to complete
            before the end of the run are "pending" and excluded. In this model
            preparation cannot fail and an execution always completes, so the
            other failures reflect the model, not robustness.
declined    a measurement report not followed by an execution start (network
            policy declined it; the default policy never declines).
ping-pong   a completed handover A->B followed by a handover B->A that starts
            within ping_pong_window of the completion (the stay in B).
packet loss a packet is lost when it was sent and never received. Packets
            sent within tail of the end of the run and not received are
            "unresolved" (possibly still in flight) and excluded.
HO window   [t_start - loss_window, t_complete + loss_window]; handover-related
            loss = the packets sent in it and lost, and the excess over the
            UE's loss ratio outside all its handover windows.
goodput     received application bytes per second, by arrival time, before:
            [t_start - goodput_window, t_start), after: [t_complete,
            t_complete + goodput_window), each clipped to the neighbouring
            handovers of the UE.
recovery    the time from completion to the start of the first recovery_window
            whose goodput reaches recovery_fraction of the goodput before;
            "n/a" when fewer than min_packets arrived before (sparse traffic),
            "not_recovered" when not reached before the next handover or the end.
"""

import bisect
import math
import statistics
from collections import defaultdict

from ntn_results import NET, NODEID_NONE, parse_vec, to_string

DEFAULTS = {
    "ping_pong_window": 1.0,
    "failure_window": 1.0,
    "goodput_window": 1.0,
    "loss_window": 0.5,
    "recovery_window": 0.1,
    "recovery_fraction": 0.9,
    "min_packets": 10,
    "tail": 1.0,
    "aligned_from": -2.0,
    "aligned_to": 3.0,
    "aligned_bin": 0.1,
}

CATEGORIES = ["TN->TN", "TN->NTN", "NTN->TN", "NTN->NTN"]

# per-packet vectors: sender (one sample per packet, ids 0, 1, ...) and receiver
EMBB_SENT, EMBB_RCVD_ID, EMBB_DELAY = "cbrGeneratedBytes:vector", "cbrRcvdPkt:vector", "cbrFrameDelay:vector"
MMTC_SENT, MMTC_RCVD_ID, MMTC_DELAY = "packetSent:vector(packetBytes)", "rcvdPkSeqNo:vector", "endToEndDelay:vector"

METRIC_FIELDS = [
    "outcome", "execution_s", "preparation_s", "stay_in_target_s", "ping_pong", "returns_to_previous",
    "detach_after_s",
    # DL radio interruption from the per-frame trace
    "dl_last_frame_before_s", "dl_first_frame_after_s", "dl_interruption_s", "dl_frames_during_execution",
    "dl_median_spacing_before_s", "dl_interruption_resolved",
    # application continuity
    "goodput_before_mbps", "goodput_after_mbps", "goodput_before_window_s", "goodput_after_window_s",
    "pkts_rcvd_before", "pkts_rcvd_after",
    "pdr_before", "pdr_after", "delay_mean_before_ms", "delay_mean_after_ms", "delay_p95_before_ms", "delay_p95_after_ms",
    "ho_window_sent", "ho_window_lost", "ho_window_unresolved", "ho_window_pdr", "ho_excess_lost",
    "recovery_s",
]


class Packet:
    __slots__ = ("send", "size", "recv", "delay")

    def __init__(self, send, size):
        self.send, self.size, self.recv, self.delay = send, size, None, None


def percentile(values, q):
    values = sorted(values)
    if not values:
        return None
    return values[min(len(values) - 1, int(round(q * (len(values) - 1))))]


def _r(x, digits=6):
    return "" if x is None else round(x, digits)


# --------------------------------------------------------------------------
# per-packet records

def packet_tables(run):
    """{ue: [Packet, ...] in send order}: every packet sent to the UE, with its arrival
    time and delay when it was received. Sender i is matched to its UE by its
    destination address parameter, packets by their id (CBR frame id, UDP sequence
    number), which the senders number 0, 1, ... in send order."""
    names = {EMBB_SENT, EMBB_RCVD_ID, EMBB_DELAY, MMTC_SENT, MMTC_RCVD_ID, MMTC_DELAY}
    vectors = parse_vec(run.vec, names)
    dest = {}
    for (mod, name), value in run.params.items():
        if name in ("destAddress", "destAddresses") and (mod.startswith("serverOne.app[") or mod.startswith("serverMmtc.app[")):
            dest[mod] = to_string(value).split()[0]
    tables = {}
    for (mod, name), samples in vectors.items():
        if name in (EMBB_SENT, MMTC_SENT) and mod in dest:
            tables[dest[mod]] = [Packet(t, v) for t, v in samples]
    for ue in run.ues:
        sent = tables.setdefault(ue, [])
        app = ue + ".app[0]"
        if run.ues[ue].slice == "ueEmbb":
            ids, delays = vectors.get((app, EMBB_RCVD_ID), []), vectors.get((app, EMBB_DELAY), [])
        else:
            ids, delays = vectors.get((app, MMTC_RCVD_ID), []), vectors.get((app, MMTC_DELAY), [])
        if len(ids) != len(delays):
            raise RuntimeError(f"{ue}: {len(ids)} received ids but {len(delays)} delays")
        for (t, pid), (_, d) in zip(ids, delays):
            k = int(pid)
            if 0 <= k < len(sent) and sent[k].recv is None:
                sent[k].recv, sent[k].delay = t, d
    return tables


class Arrivals:
    """Received packets of one UE sorted by arrival time, with prefix sums of bytes."""

    def __init__(self, packets):
        rx = sorted((p.recv, p.size, p.delay) for p in packets if p.recv is not None)
        self.t = [x[0] for x in rx]
        self.delay = [x[2] for x in rx]
        self.cum = [0.0]
        for x in rx:
            self.cum.append(self.cum[-1] + x[1])

    def span(self, a, b):
        return bisect.bisect_left(self.t, a), bisect.bisect_left(self.t, b)

    def bytes(self, a, b):
        i, j = self.span(a, b)
        return self.cum[j] - self.cum[i]

    def count(self, a, b):
        i, j = self.span(a, b)
        return j - i

    def delays(self, a, b):
        i, j = self.span(a, b)
        return self.delay[i:j]


# --------------------------------------------------------------------------
# procedure events

def procedure_events(run, ue):
    """Every execution start of the UE, in time order: dicts with kind (handover,
    attach, detach), t_report, t_start, t_complete (None if it never completed),
    source, target, pending (started too late to complete within the run)."""
    serving = run.serving.get(ue, [])
    st = [t for t, _ in serving]
    starts = run.ho_start.get(ue, [])
    reports = run.ho_report.get(ue, [])
    events = []
    for i, (ts, tgt) in enumerate(starts):
        k = bisect.bisect_right(st, ts) - 1
        src = int(serving[k][1]) if k >= 0 else NODEID_NONE
        t_next = starts[i + 1][0] if i + 1 < len(starts) else math.inf
        tc = next((t for t, v in serving[k + 1:] if ts < t <= t_next and int(v) == tgt), None)
        prev = starts[i - 1][0] if i > 0 else -math.inf
        rep = [t for t, v in reports if prev < t <= ts and v == tgt]
        kind = "detach" if tgt == NODEID_NONE else ("attach" if src == NODEID_NONE else "handover")
        events.append({"kind": kind, "t_report": rep[-1] if rep else None, "t_start": ts, "t_complete": tc,
                       "source": src, "target": tgt,
                       "pending": tc is None and ts + run.handover_latency > run.duration - 1e-9})
    return events


def declined_reports(run, ue):
    starts = {round(t, 9) for t, _ in run.ho_start.get(ue, [])}
    return sum(round(t, 9) not in starts for t, _ in run.ho_report.get(ue, []))


# --------------------------------------------------------------------------
# per-handover metrics

def handover_metrics(run, base_records, opts=None):
    """Handover records with procedure and continuity metrics (METRIC_FIELDS) added,
    including attempts that did not complete; plus the connection events (attach,
    detach) and per-UE continuity rows. Returns (records, connection_events, per_ue)."""
    o = dict(DEFAULTS, **(opts or {}))
    if not run.has_procedure_events:
        raise RuntimeError(f"{run.config} #{run.repetition}: no handoverStart/handoverReport events recorded "
                           "(results from before the Simu5G handover signals); rerun the simulation")
    packets = packet_tables(run)
    base = {(r["ue"], r["t_complete_s"]): r for r in base_records}
    records, connection, per_ue = [], [], []
    for ue in sorted(run.ues):
        uobj = run.ues[ue]
        events = procedure_events(run, ue)
        pk = packets.get(ue, [])
        arr = Arrivals(pk)
        frames = run.rx.get(ue, [])
        end_resolved = run.duration - o["tail"]

        def resolved(p):
            return p.recv is not None or p.send <= end_resolved

        # handover windows of the UE, for the baseline loss outside them
        windows = [(e["t_start"] - o["loss_window"],
                    (e["t_complete"] if e["t_complete"] is not None else e["t_start"] + run.handover_latency) + o["loss_window"])
                   for e in events]
        outside = [p for p in pk if resolved(p) and not any(a <= p.send <= b for a, b in windows)]
        base_loss = (sum(p.recv is None for p in outside) / len(outside)) if outside else None

        hos = [e for e in events if e["kind"] == "handover"]
        detaches = [e["t_start"] for e in events if e["kind"] == "detach"]
        for e in events:
            if e["kind"] != "handover":
                connection.append({"config": run.config, "repetition": run.repetition, "ue": ue, "slice": uobj.slice,
                                   "kind": e["kind"], "t_start_s": _r(e["t_start"]), "t_complete_s": _r(e["t_complete"]),
                                   "source_cell": e["source"], "target_cell": e["target"]})
        for i, e in enumerate(hos):
            ts, tc, src, tgt = e["t_start"], e["t_complete"], e["source"], e["target"]
            prev_tc = hos[i - 1]["t_complete"] if i > 0 and hos[i - 1]["t_complete"] is not None else 0.0
            next_ts = hos[i + 1]["t_start"] if i + 1 < len(hos) else run.duration
            rec = dict(base.get((ue, _r(tc)), {})) if tc is not None else {}
            if not rec:   # an attempt without completion: the base fields that are known
                rec = {"config": run.config, "repetition": run.repetition, "ue": ue, "slice": uobj.slice,
                       "category": f"{run.kind(src)}->{run.kind(tgt)}",
                       "t_report_s": _r(e["t_report"]), "t_start_s": _r(ts), "t_complete_s": "", "start_evidence": "event",
                       "source_cell": src, "source_name": run.cells[src].name, "source_type": run.kind(src),
                       "target_cell": tgt, "target_name": run.cells[tgt].name, "target_type": run.kind(tgt)}
            m = {}
            detach_after = next((d - tc for d in detaches if tc is not None and tc < d <= tc + o["failure_window"]), None)
            if e["pending"]:
                m["outcome"] = "pending"
            elif tc is None:
                m["outcome"] = "failure_not_completed"
            elif detach_after is not None:
                m["outcome"] = "failure_connection_lost"
            elif rec.get("target_covers_at_completion") is False:
                m["outcome"] = "failure_target_out_of_coverage"
            else:
                m["outcome"] = "success"
            m["execution_s"] = _r(None if tc is None else tc - ts)
            m["preparation_s"] = _r(None if e["t_report"] is None else ts - e["t_report"])
            m["stay_in_target_s"] = _r(None if tc is None else next_ts - tc)
            nxt = hos[i + 1] if i + 1 < len(hos) else None
            prv = hos[i - 1] if i > 0 else None
            m["ping_pong"] = bool(tc is not None and nxt is not None and nxt["target"] == src
                                  and nxt["t_start"] - tc <= o["ping_pong_window"])
            m["returns_to_previous"] = bool(prv is not None and prv["t_complete"] is not None and prv["source"] == tgt
                                            and ts - prv["t_complete"] <= o["ping_pong_window"])
            m["detach_after_s"] = _r(detach_after)

            # DL radio interruption (per-frame trace; frames before completion are the source's)
            if tc is not None:
                j = bisect.bisect_left(frames, tc)
                last_b = frames[j - 1] if j > 0 and frames[j - 1] >= prev_tc else None
                first_a = frames[j] if j < len(frames) and frames[j] < next_ts else None
                i0, i1 = bisect.bisect_left(frames, max(prev_tc, ts - 1.0)), bisect.bisect_left(frames, ts)
                sp = [b - a for a, b in zip(frames[i0:i1], frames[i0 + 1:i1])]
                spacing = statistics.median(sp) if sp else None
                m["dl_last_frame_before_s"], m["dl_first_frame_after_s"] = _r(last_b), _r(first_a)
                m["dl_interruption_s"] = _r(None if last_b is None or first_a is None else first_a - last_b)
                m["dl_frames_during_execution"] = bisect.bisect_left(frames, tc) - bisect.bisect_left(frames, ts)
                m["dl_median_spacing_before_s"] = _r(spacing)
                m["dl_interruption_resolved"] = bool(spacing is not None and m["dl_interruption_s"] != ""
                                                     and spacing <= (tc - ts) / 5)

            # application continuity
            a0, a1 = max(prev_tc, ts - o["goodput_window"]), ts
            b0 = tc
            b1 = None if tc is None else min(next_ts, tc + o["goodput_window"])
            gb = arr.bytes(a0, a1) * 8 / (a1 - a0) / 1e6 if a1 - a0 > 0.2 * o["goodput_window"] else None
            ga = (arr.bytes(b0, b1) * 8 / (b1 - b0) / 1e6
                  if tc is not None and b1 - b0 > 0.2 * o["goodput_window"] else None)
            m["goodput_before_mbps"], m["goodput_after_mbps"] = _r(gb), _r(ga)
            m["goodput_before_window_s"] = _r(a1 - a0)
            m["goodput_after_window_s"] = _r(None if tc is None else b1 - b0)
            m["pkts_rcvd_before"] = arr.count(a0, a1)
            m["pkts_rcvd_after"] = "" if tc is None else arr.count(b0, b1)

            def pdr(lo, hi):
                s = [p for p in pk if lo <= p.send < hi and resolved(p)]
                return (sum(p.recv is not None for p in s) / len(s)) if s else None
            m["pdr_before"] = _r(pdr(a0, a1), 4)
            m["pdr_after"] = _r(None if tc is None else pdr(b0, b1), 4)
            db, da = arr.delays(a0, a1), ([] if tc is None else arr.delays(b0, b1))
            m["delay_mean_before_ms"] = _r(statistics.fmean(db) * 1e3 if db else None, 3)
            m["delay_mean_after_ms"] = _r(statistics.fmean(da) * 1e3 if da else None, 3)
            m["delay_p95_before_ms"] = _r(percentile(db, 0.95) * 1e3 if db else None, 3)
            m["delay_p95_after_ms"] = _r(percentile(da, 0.95) * 1e3 if da else None, 3)
            w0, w1 = ts - o["loss_window"], (tc if tc is not None else ts + run.handover_latency) + o["loss_window"]
            win = [p for p in pk if w0 <= p.send <= w1]
            res = [p for p in win if resolved(p)]
            lost = sum(p.recv is None for p in res)
            m["ho_window_sent"], m["ho_window_lost"] = len(res), lost
            m["ho_window_unresolved"] = len(win) - len(res)
            m["ho_window_pdr"] = _r((len(res) - lost) / len(res) if res else None, 4)
            m["ho_excess_lost"] = _r(None if base_loss is None else lost - base_loss * len(res), 2)

            # throughput recovery
            if tc is None:
                m["recovery_s"] = ""
            elif gb is None or m["pkts_rcvd_before"] < o["min_packets"]:
                m["recovery_s"] = "n/a"
            else:
                w, target_bytes = o["recovery_window"], o["recovery_fraction"] * gb * 1e6 / 8 * o["recovery_window"]
                limit = min(next_ts, run.duration) - w
                cands = [tc] + arr.t[bisect.bisect_left(arr.t, tc):bisect.bisect_right(arr.t, limit)]
                hit = next((t for t in cands if t <= limit and arr.bytes(t, t + w) >= target_bytes), None)
                m["recovery_s"] = "not_recovered" if hit is None else _r(hit - tc)
            rec.update(m)
            records.append(rec)

        # per-UE continuity over the whole run
        res = [p for p in pk if resolved(p)]
        rcv = [p for p in res if p.recv is not None]
        d = [p.delay for p in rcv]
        in_win = [p for p in res if any(a <= p.send <= b for a, b in windows)]
        per_ue.append({"config": run.config, "repetition": run.repetition, "ue": ue, "slice": uobj.slice,
                       "sent": len(res), "received": len(rcv), "lost": len(res) - len(rcv),
                       "unresolved": len(pk) - len(res),
                       "pdr": _r(len(rcv) / len(res) if res else None, 4),
                       "delay_mean_ms": _r(statistics.fmean(d) * 1e3 if d else None, 3),
                       "delay_p95_ms": _r(percentile(d, 0.95) * 1e3 if d else None, 3),
                       "handovers": len(hos),
                       "ho_window_sent": len(in_win), "ho_window_lost": sum(p.recv is None for p in in_win),
                       "outside_sent": len(outside), "outside_lost": sum(p.recv is None for p in outside)})
    records.sort(key=lambda r: (r["t_start_s"], r["ue"]))
    return records, connection, per_ue


# --------------------------------------------------------------------------
# event-aligned goodput and coarse time series

def aligned_goodput(run, records, opts=None):
    """Goodput around the completion, in bins of aligned_bin from aligned_from to
    aligned_to, averaged over the handovers of each slice and category that had
    traffic before (at least min_packets). Each handover contributes only the bins
    between its neighbouring handovers. Rows: slice, category, bin start, events,
    mean goodput, mean goodput relative to the handover's own goodput before."""
    o = dict(DEFAULTS, **(opts or {}))
    packets = packet_tables(run)
    arrivals = {ue: Arrivals(p) for ue, p in packets.items()}
    by_ue = defaultdict(list)
    for r in records:
        by_ue[r["ue"]].append(r)
    acc = defaultdict(lambda: [0, 0.0, 0.0, 0])   # events, sum goodput, sum relative, events with relative
    n_bins = int(round((o["aligned_to"] - o["aligned_from"]) / o["aligned_bin"]))
    for ue, recs in by_ue.items():
        recs = sorted(recs, key=lambda r: r["t_start_s"])
        arr = arrivals.get(ue)
        for i, r in enumerate(recs):
            if r["t_complete_s"] == "" or not isinstance(r.get("pkts_rcvd_before"), int) \
                    or r["pkts_rcvd_before"] < o["min_packets"]:
                continue
            tc = r["t_complete_s"]
            lo = recs[i - 1]["t_complete_s"] if i > 0 and recs[i - 1]["t_complete_s"] != "" else 0.0
            hi = recs[i + 1]["t_start_s"] if i + 1 < len(recs) else run.duration
            gb = r["goodput_before_mbps"]
            for b in range(n_bins):
                a = tc + o["aligned_from"] + b * o["aligned_bin"]
                z = a + o["aligned_bin"]
                if a < lo or z > hi or a < 0 or z > run.duration:
                    continue
                g = arr.bytes(a, z) * 8 / o["aligned_bin"] / 1e6
                key = (r["slice"], r["category"], b)
                acc[key][0] += 1
                acc[key][1] += g
                if gb not in ("", None) and gb > 0:
                    acc[key][2] += g / gb
                    acc[key][3] += 1
    rows = []
    for (sl, cat, b), (n, sg, sr, nr) in sorted(acc.items()):
        rows.append({"config": run.config, "repetition": run.repetition, "slice": sl, "category": cat,
                     "bin_start_s": round(o["aligned_from"] + b * o["aligned_bin"], 6), "bin_s": o["aligned_bin"],
                     "events": n, "goodput_mean_mbps": round(sg / n, 6),
                     "goodput_relative_mean": round(sr / nr, 6) if nr else ""})
    return rows


def goodput_series(run, bin_s=1.0):
    """Received goodput of every UE in bins of bin_s (broad visualization), with the
    serving cell at the end of each bin."""
    packets = packet_tables(run)
    rows = []
    for ue in sorted(run.ues):
        arr = Arrivals(packets.get(ue, []))
        serving = run.serving.get(ue, [])
        st = [t for t, _ in serving]
        for b in range(int(math.ceil(run.duration / bin_s))):
            a, z = b * bin_s, min((b + 1) * bin_s, run.duration)
            k = bisect.bisect_right(st, z) - 1
            cell = int(serving[k][1]) if k >= 0 else NODEID_NONE
            rows.append({"config": run.config, "repetition": run.repetition, "ue": ue, "slice": run.ues[ue].slice,
                         "t_start_s": round(a, 6), "t_end_s": round(z, 6), "packets": arr.count(a, z),
                         "goodput_mbps": round(arr.bytes(a, z) * 8 / (z - a) / 1e6, 6),
                         "serving_cell": cell, "serving_type": run.kind(cell)})
    return rows


# --------------------------------------------------------------------------
# summary

def summarize(records, connection, per_ue, declined, opts=None):
    o = dict(DEFAULTS, **(opts or {}))
    lines = []
    cats = {c: [r for r in records if r["category"] == c] for c in CATEGORIES}
    lines.append("handover attempts by category: " + ", ".join(f"{c} {len(v)}" for c, v in cats.items()))
    for c, v in [("all", records)] + list(cats.items()):
        if not v:
            continue
        done = [r for r in v if r["outcome"] != "pending"]
        succ = sum(r["outcome"] == "success" for r in done)
        fail = len(done) - succ
        rate = f"{succ / len(done):.3f}" if done else "n/a"
        pp = sum(r["ping_pong"] for r in v)
        lines.append(f"  {c}: attempts {len(done)} (+{len(v) - len(done)} pending at end), success {succ}, "
                     f"failure {fail}, success rate {rate}, ping-pong {pp}")
    reasons = defaultdict(int)
    for r in records:
        if r["outcome"].startswith("failure"):
            reasons[r["outcome"]] += 1
    if reasons:
        lines.append("  failures: " + ", ".join(f"{k} {n}" for k, n in sorted(reasons.items())))
    lines.append(f"measurement reports declined by the network: {declined}; "
                 f"connection events: attach {sum(e['kind'] == 'attach' for e in connection)}, "
                 f"detach {sum(e['kind'] == 'detach' for e in connection)}")
    ex = sorted({r["execution_s"] for r in records if r["execution_s"] != ""})
    prep = sorted({r["preparation_s"] for r in records if r["preparation_s"] != ""})
    lines.append(f"execution time (configured, abstracted): {', '.join(f'{x * 1e3:.1f} ms' for x in ex) or 'n/a'}; "
                 f"report-to-start (preparation, abstracted): {', '.join(f'{x * 1e3:.1f} ms' for x in prep) or 'n/a'}")
    for sl in sorted({r["slice"] for r in records}):
        v = [r for r in records if r["slice"] == sl and r["t_complete_s"] != ""]
        dl = [r["dl_interruption_s"] for r in v if r.get("dl_interruption_resolved")]
        app = [r["app_gap_s"] for r in v if r.get("app_gap_s") not in ("", None)]
        rec = [r["recovery_s"] for r in v if isinstance(r["recovery_s"], float)]
        nrec = sum(r["recovery_s"] == "not_recovered" for r in v)
        na = sum(r["recovery_s"] == "n/a" for r in v)
        wpdr = [r["ho_window_pdr"] for r in v if r["ho_window_pdr"] != ""]
        exc = [r["ho_excess_lost"] for r in v if r["ho_excess_lost"] != ""]

        def q(x):
            return (f"median {statistics.median(x) * 1e3:.1f} ms, p95 {percentile(x, 0.95) * 1e3:.1f} ms, "
                    f"max {max(x) * 1e3:.1f} ms") if x else "none"
        lines.append(f"{sl}: {len(v)} completed handovers")
        lines.append(f"  DL radio interruption (resolved {len(dl)}/{len(v)}): {q(dl)}")
        lines.append(f"  application interruption (packets on both sides {len(app)}/{len(v)}): {q(app)}")
        # per-handover windows of successive handovers can overlap, so their packet counts
        # are not summed here; the per-UE lines below count each packet once
        lines.append(f"  HO-window delivery ratio ({o['loss_window']:.1f} s each side), per handover: "
                     + (f"median {statistics.median(wpdr):.3f}, min {min(wpdr):.3f}; lost packets in excess of "
                        f"the UE's loss ratio outside handovers: median {statistics.median(exc):.1f}"
                        if wpdr else "no packets sent in any window"))
        lines.append(f"  throughput recovery to {o['recovery_fraction']:.0%} in {o['recovery_window'] * 1e3:.0f} ms: "
                     f"{q(rec)}; not recovered {nrec}; n/a (sparse traffic before) {na}")
        gb = [r["goodput_before_mbps"] for r in v if r["goodput_before_mbps"] not in ("", None)]
        ga = [r["goodput_after_mbps"] for r in v if r["goodput_after_mbps"] not in ("", None)]
        if gb and ga:
            lines.append(f"  goodput {o['goodput_window']:.0f} s before / after: median {statistics.median(gb):.3f} / "
                         f"{statistics.median(ga):.3f} Mbit/s")
    for sl in sorted({u["slice"] for u in per_ue}):
        u = [x for x in per_ue if x["slice"] == sl]
        s, l = sum(x["sent"] for x in u), sum(x["lost"] for x in u)
        hs, hl = sum(x["ho_window_sent"] for x in u), sum(x["ho_window_lost"] for x in u)
        os_, ol = sum(x["outside_sent"] for x in u), sum(x["outside_lost"] for x in u)
        p95 = [x["delay_p95_ms"] for x in u if x["delay_p95_ms"] != ""]
        lines.append(f"{sl} application, whole run: PDR {1 - l / s:.4f} ({l} of {s} lost)" if s else f"{sl}: no packets")
        if s:
            lines.append(f"  in HO windows {1 - hl / hs if hs else float('nan'):.4f} ({hl}/{hs} lost), outside "
                         f"{1 - ol / os_ if os_ else float('nan'):.4f} ({ol}/{os_})"
                         + (f"; per-UE p95 delay median {statistics.median(p95):.1f} ms" if p95 else ""))
    return lines
