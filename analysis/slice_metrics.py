"""Per-slice load metrics of one ItNtnSlicingNetwork run, in a measurement window.

For each slice (eMBB on CC0, mMTC on CC1):
  offered and delivered downlink application throughput, the delivery ratio
  (also per UE and split by whether the UE was served by a terrestrial or a
  satellite cell when the traffic was offered/received), and the
  application delay;
and for each cell and carrier the allocated DL resource blocks per slot
(servedBlocksDl_<MHz>MHz, recorded by the gNB scheduler as 100 ms averages).

Used by capacity.py (carrier capacity calibration) and load_results.py (the
Load_* experiments).
"""

import bisect
import os
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ntn_results import SERVING_CELL, parse_sca, parse_vec, strip_net, to_number  # noqa: E402

WINDOW = (5.0, 60.0)          # s: measurement window, after the traffic start at 1 s
TN_IDS = {22: "TN1", 1: "TN2", 23: "TN3"}
CARRIER_RBS = 51
SLICES = {
    # slice: (UE vector, carrier MHz, received-bytes vector, delay vector, sender module)
    "eMBB": ("ueEmbb", 3900, "cbrReceivedBytes:vector", "cbrFrameDelay:vector", "serverOne"),
    "mMTC": ("ueMmtc", 2595, "endToEndDelay:vector", "endToEndDelay:vector", "serverMmtc"),
}
MMTC_MESSAGE_BYTES = 500


def to_bytes(text):
    text = text.strip('"')
    return float(text[:-1]) if text.endswith("B") else float(text)


def parse_scalars(path):
    scalars = {}
    with open(path) as f:
        for line in f:
            if line.startswith("scalar "):
                # scalar <module> <name, possibly quoted with spaces> <value>
                head, value = line.rstrip("\n").rsplit(" ", 1)
                _, module, name = head.split(" ", 2)
                try:
                    value = float(value)
                except ValueError:
                    continue
                scalars[(strip_net(module), name.strip('"'))] = value
    return scalars


def percentile(values, q):
    values = sorted(values)
    if not values:
        return float("nan")
    k = (len(values) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


class Serving:
    """Serving cell of a UE over time, from the RRC servingCell trace."""

    def __init__(self, samples):
        self.times = [t for t, _ in samples]
        self.cells = [int(c) for _, c in samples]

    def at(self, t):
        i = bisect.bisect_right(self.times, t) - 1
        return self.cells[i] if i >= 0 else 0

    def tn_time(self, start, end):
        """Seconds of [start, end] served by a terrestrial cell."""
        points = [start] + [t for t in self.times if start < t < end] + [end]
        return sum(b - a for a, b in zip(points, points[1:]) if self.at(a) in TN_IDS)


def run_metrics(sca, vec, window=WINDOW):
    params, config, attrs = parse_sca(sca)
    scalars = parse_scalars(sca)
    t0, t1 = window
    span = t1 - t0
    names = {SERVING_CELL, "servedBlocksDl_3900MHz:vector", "servedBlocksDl_2595MHz:vector"}
    for prefix, mhz, rx, delay, sender in SLICES.values():
        names |= {rx, delay}
    vectors = parse_vec(vec, names)
    serving = {m.split(".")[0]: Serving(s) for (m, n), s in vectors.items() if n == SERVING_CELL}

    result = {"config": attrs.get("configname", ""), "repetition": attrs.get("repetition", ""),
              "iterationvars": attrs.get("iterationvars", ""), "window": window, "slices": {}, "cells": {}}

    for slice_name, (prefix, mhz, rx_name, delay_name, sender) in SLICES.items():
        ues = sorted({m.split(".")[0] for (m, n) in params if m.startswith(prefix + "[") and m.count(".") == 0},
                     key=lambda u: int(u[u.index("[") + 1:-1]))
        num_apps = int(to_number(params.get((sender, "numApps"), "0")))
        per_ue, delays = [], []
        tn = {"offered": 0.0, "delivered": 0.0}
        ntn = {"offered": 0.0, "delivered": 0.0}
        for i, ue in enumerate(ues):
            app = f"{sender}.app[{i}]"
            if i >= num_apps:
                rate = 0.0
            elif slice_name == "eMBB":
                size = to_bytes(params[(app, "packetSize")])
                rate = size * 8 / to_number(params[(app, "samplingTime")])       # bit/s
            else:
                start = to_number(params.get((app, "startTime"), "1s"))
                sent = scalars.get((app, "packetSent:count"), 0.0)
                end = to_number(attrs.get("sim-time-limit", "60s")) if "sim-time-limit" in attrs else 60.0
                rate = sent * MMTC_MESSAGE_BYTES * 8 / (end - start)
            rx = [(t, v) for t, v in vectors.get((ue + ".app[0]", rx_name), []) if t0 <= t < t1]
            if slice_name == "eMBB":
                bits = [(t, v * 8) for t, v in rx]
            else:
                bits = [(t, MMTC_MESSAGE_BYTES * 8) for t, _ in rx]
            delivered = sum(b for _, b in bits)
            offered = rate * span
            srv = serving.get(ue)
            tn_s = srv.tn_time(t0, t1) if srv else 0.0
            tn_delivered = sum(b for t, b in bits if srv and srv.at(t) in TN_IDS)
            tn["offered"] += rate * tn_s
            tn["delivered"] += tn_delivered
            ntn["offered"] += rate * (span - tn_s)
            ntn["delivered"] += delivered - tn_delivered
            delays += [d for t, d in vectors.get((ue + ".app[0]", delay_name), []) if t0 <= t < t1]
            per_ue.append({"ue": ue, "offered_bps": rate, "delivered_bps": delivered / span,
                           "ratio": delivered / offered if offered > 0 else float("nan"),
                           "tn_fraction": tn_s / span})
        offered = sum(u["offered_bps"] for u in per_ue)
        delivered = sum(u["delivered_bps"] for u in per_ue)
        ratios = [u["ratio"] for u in per_ue if u["offered_bps"] > 0]
        result["slices"][slice_name] = {
            "ues": len(ues), "carrier_mhz": mhz,
            "offered_mbps": offered / 1e6, "delivered_mbps": delivered / 1e6,
            "ratio": delivered / offered if offered > 0 else float("nan"),
            "ue_ratio_min": min(ratios) if ratios else float("nan"),
            "ue_ratio_p10": percentile(ratios, 0.10),
            "ue_ratio_median": percentile(ratios, 0.5),
            "tn_ratio": tn["delivered"] / tn["offered"] if tn["offered"] > 0 else float("nan"),
            "ntn_ratio": ntn["delivered"] / ntn["offered"] if ntn["offered"] > 0 else float("nan"),
            "tn_offered_share": tn["offered"] / (tn["offered"] + ntn["offered"]) if offered > 0 else float("nan"),
            "delay_median_ms": percentile(delays, 0.5) * 1e3,
            "delay_p95_ms": percentile(delays, 0.95) * 1e3,
            "per_ue": per_ue,
        }

    # the 100 ms samples of all cells: per carrier, the busiest satellite in each interval
    busiest = defaultdict(lambda: defaultdict(float))
    for (module, name), samples in vectors.items():
        if not name.startswith("servedBlocksDl_"):
            continue
        cell = module.split(".")[0]
        mhz = int(name[len("servedBlocksDl_"):name.index("MHz")])
        values = [(t, v) for t, v in samples if t0 < t <= t1]
        result["cells"].setdefault(cell, {})[mhz] = statistics.fmean(v for _, v in values) if values else 0.0
        if cell.startswith("satellite"):
            for t, v in values:
                interval = round(t, 1)
                busiest[mhz][interval] = max(busiest[mhz][interval], v)
    result["ntn_busiest"] = {mhz: statistics.fmean(d.values()) if d else 0.0 for mhz, d in busiest.items()}
    return result


def rb_summary(result, mhz):
    """Mean allocated RBs per slot on carrier mhz: per terrestrial cell, summed over the
    satellites, and on the busiest satellite of each 100 ms interval."""
    tn = {TN_IDS[node_id]: rbs.get(mhz, 0.0) for cell, rbs in result["cells"].items()
          for node_id in [_cell_id(cell)] if node_id in TN_IDS}
    ntn_total = sum(rbs.get(mhz, 0.0) for cell, rbs in result["cells"].items() if cell.startswith("satellite"))
    return tn, ntn_total, result.get("ntn_busiest", {}).get(mhz, 0.0)


def _cell_id(cell):
    return {"groundBSWest": 22, "groundBSOne": 1, "groundBSEast": 23}.get(cell)
