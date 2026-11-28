"""SINR in the stress runs. Every feedback-SINR sample (measuredSinrDl) is classified by whether
the UE's serving cell covered it at that time; received-data SINR (rcvdSinrDl) is kept by link type.
Groups: slice x link type (TN/NTN of the serving cell) x role (train/background).
Also the coverage gaps: periods (10 ms steps) in which a UE was attached to a cell that did
not cover it. Writes sinr_all.json. Usage: sinr_all.py <results dir> <out.json>"""
import bisect
import glob
import json
import multiprocessing
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ntn_results import NODEID_NONE, Run, parse_vec  # noqa: E402

def is_train(u):
    """The train's UEs: the eMBB UEs from index 9 and the mMTC UEs from index 42 (the background
    UEs come first), whatever the train's size."""
    i = int(u.split("[")[1].split("]")[0])
    return i >= (9 if u.startswith("ueEmbb") else 42)
BINS = np.arange(-60.0, 80.01, 0.1)    # 0.1 dB histogram for valid samples


def analyse(base):
    run = Run(base + ".sca", base + ".vec")
    v = parse_vec(run.vec, {"measuredSinrDl:vector", "rcvdSinrDl:vector"})
    starts = {u: [a for a, _, _ in run.intervals(u)] for u in run.ues}
    cells = {u: [c for _, _, c in run.intervals(u)] for u in run.ues}

    def serving(u, t):
        i = bisect.bisect_right(starts[u], t) - 1
        return cells[u][i] if i >= 0 else NODEID_NONE

    def covers(u, c, t):
        ue = run.ues[u]
        return ue.coverage.covers(run.cells[c].mobility.at(t), ue.mobility.at(t))

    out = {"fb": {}, "rx": {}, "gaps": [], "duration": run.duration,
           "n_ues": len(run.ues), "n_train": sum(1 for u in run.ues if is_train(u))}
    for (mod, name), samples in v.items():
        u = mod.split(".")[0]
        if u not in run.ues or not mod.endswith("nrChannelModel[0]"):
            continue
        sl = "eMBB" if u.startswith("ueEmbb") else "mMTC"
        role = "train" if is_train(u) else "bg"
        kind = "fb" if name.startswith("measured") else "rx"
        for t, y in samples:
            c = serving(u, t)
            link = run.kind(c)
            if kind == "fb":
                status = "detached" if c == NODEID_NONE else ("in" if covers(u, c, t) else "out")
            else:
                status = "rx"
            key = f"{sl}|{link}|{role}|{status}"
            g = out[kind].setdefault(key, {"n": 0, "below500": 0, "min": 1e9, "max": -1e9, "hist": None, "low": []})
            g["n"] += 1
            g["min"] = min(g["min"], y)
            g["max"] = max(g["max"], y)
            if y < -500:
                g["below500"] += 1
                if len(g["low"]) < 2000:
                    g["low"].append(round(y, 1))
            else:
                g.setdefault("vals", []).append(y)
    for kind in ("fb", "rx"):
        for g in out[kind].values():
            vals = np.array(g.pop("vals", []))
            g["hist"] = np.histogram(np.clip(vals, BINS[0], BINS[-1]), BINS)[0].tolist() if len(vals) else None
    # coverage gaps: attached to a cell that does not cover the UE, 10 ms resolution
    for u in run.ues:
        gap_start = None
        for i in range(int(run.duration / 0.01) + 1):
            t = i * 0.01
            c = serving(u, t)
            bad = c != NODEID_NONE and not covers(u, c, t)
            if bad and gap_start is None:
                gap_start, gap_cell = t, c
            elif not bad and gap_start is not None:
                out["gaps"].append([u, run.cells[gap_cell].name, run.kind(gap_cell), gap_start, t - gap_start])
                gap_start = None
        if gap_start is not None:
            out["gaps"].append([u, run.cells[gap_cell].name, run.kind(gap_cell), gap_start, run.duration - gap_start])
    return run.config, run.repetition, out


if __name__ == "__main__":
    bases = sorted(p[:-4] for p in glob.glob(os.path.join(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else "Stress_*", "*.sca")))
    with multiprocessing.Pool(int(os.environ.get("ANALYSIS_WORKERS", "8"))) as pool:
        res = pool.map(analyse, bases)
    data = {}
    for config, rep, out in res:
        data.setdefault(config, {})[rep] = out
    json.dump(data, open(sys.argv[2], "w"))
    print("written", len(res))
