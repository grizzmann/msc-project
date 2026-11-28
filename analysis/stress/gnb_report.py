"""Per scenario and repetition: the train's timeline (which gNodeB carried it when), and for
each gNodeB the train visited: RBs used per carrier while it carried the train vs not, the
train's delivery, and the background UEs' delivery and delay on that gNodeB with and without
the train. Packets sent from 1 s to 2 s before the run end (1-88 s in the 90 s runs)."""
import bisect
import glob
import json
import multiprocessing
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ntn_results import NODEID_NONE, Run, parse_vec  # noqa: E402

T0, END_MARGIN = 1.0, 2.0
def is_train(u):
    """The train's UEs: the eMBB UEs from index 9 and the mMTC UEs from index 42 (the background
    UEs come first), whatever the train's size."""
    i = int(u.split("[")[1].split("]")[0])
    return i >= (9 if u.startswith("ueEmbb") else 42)
SIZE = {"ueEmbb": 1400, "ueMmtc": 500}


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


def analyse(base):
    run = Run(base + ".sca", base + ".vec")
    TRAIN = sorted(u for u in run.ues if is_train(u))
    T1 = run.duration - END_MARGIN
    label = {c.id: ("TN1" if c.name == "groundBSWest" else "TN2" if c.name == "groundBSOne" else c.name)
             for c in run.cells.values()}
    v = parse_vec(run.vec, {"cbrGeneratedBytes:vector", "packetSent:vector(packetBytes)", "cbrRcvdPkt:vector",
                            "rcvdPkSeqNo:vector", "servedBlocksDl_3900MHz:vector", "servedBlocksDl_2595MHz:vector"})
    sent, rcvd, rbs = {}, {}, defaultdict(dict)
    for (mod, name), samples in v.items():
        if name == "cbrGeneratedBytes:vector":
            sent["ueEmbb[" + mod.split("[")[1].split("]")[0] + "]"] = [t for t, _ in samples]
        elif name == "packetSent:vector(packetBytes)":
            sent["ueMmtc[" + mod.split("[")[1].split("]")[0] + "]"] = [t for t, _ in samples]
        elif name in ("cbrRcvdPkt:vector", "rcvdPkSeqNo:vector"):
            d = {}
            for t, k in samples:
                d.setdefault(int(k), t)
            rcvd[mod.split(".")[0]] = d
        elif name.startswith("servedBlocksDl_"):
            rbs[mod.split(".")[0]][name[15:19]] = samples
    starts = {u: [a for a, _, _ in run.intervals(u)] for u in run.ues}
    cells = {u: [c for _, _, c in run.intervals(u)] for u in run.ues}

    def serving(u, t):
        i = bisect.bisect_right(starts[u], t) - 1
        return cells[u][i] if i >= 0 else NODEID_NONE

    def majority(t):
        tc = [serving(u, t) for u in TRAIN]
        return max(set(tc), key=tc.count)

    # the train's cell changes only when a train UE's serving cell does, so it is
    # computed once per change instead of once per packet
    steps = sorted({a for u in TRAIN for a in starts[u]})
    values = [majority(t) for t in steps]
    before = majority(steps[0] - 1.0) if steps else NODEID_NONE

    def train_cell(t):
        i = bisect.bisect_right(steps, t) - 1
        return values[i] if i >= 0 else before

    # timeline: the cell carrying (most of) the train, 10 ms resolution
    timeline, t, prev = [], 0.0, None
    while t < run.duration:
        c = train_cell(t)
        if c != prev:
            timeline.append([round(t, 2), None, label[c]])
            if len(timeline) > 1:
                timeline[-2][1] = round(t, 2)
            prev = c
        t += 0.01
    timeline[-1][1] = run.duration
    # spread of each change over the train UEs
    changes = defaultdict(list)
    for u in TRAIN:
        for th, src, dst, _ in run.handovers(u):
            changes[(label[src], label[dst])].append(th)
    spread = {f"{a}->{b}": (min(ts), max(ts), len(ts)) for (a, b), ts in changes.items()}
    # per cell: packets with / without the train
    acc = defaultdict(lambda: {"sent": 0, "rcvd": 0, "d": [], "ues": set(), "ue_s": 0.0})
    for u, times in sent.items():
        sl = "eMBB" if u.startswith("ueEmbb") else "mMTC"
        got = rcvd.get(u, {})
        for k, ts in enumerate(times):
            if not T0 <= ts < T1:
                continue
            c = serving(u, ts)
            if c == NODEID_NONE:
                continue
            grp = "train" if u in TRAIN else ("bg+train" if train_cell(ts) == c else "bg alone")
            a = acc[(label[c], sl, grp)]
            a["sent"] += 1
            a["ues"].add(u)
            if k in got:
                a["rcvd"] += 1
                a["d"].append(got[k] - ts)
    t = T0
    while t < T1:
        tc = train_cell(t)
        for u in run.ues:
            c = serving(u, t)
            if c == NODEID_NONE:
                continue
            sl = "eMBB" if u.startswith("ueEmbb") else "mMTC"
            grp = "train" if u in TRAIN else ("bg+train" if tc == c else "bg alone")
            acc[(label[c], sl, grp)]["ue_s"] += 0.01
        t += 0.01
    # RBs per cell with / without the train
    rb = defaultdict(list)
    for c in run.cells.values():
        for mhz, samples in rbs.get(c.name, {}).items():
            for t, y in samples:
                if T0 <= t < T1:
                    rb[(label[c.id], mhz, "train" if train_cell(t - 0.05) == c.id else "alone")].append(y)
    out = {"timeline": timeline, "spread": spread, "n_train": len(TRAIN),
           "acc": {"|".join(k): {"sent": a["sent"], "rcvd": a["rcvd"], "ue_s": round(a["ue_s"], 2), "nues": len(a["ues"]),
                                 "med": pct(a["d"], 0.5), "p95": pct(a["d"], 0.95), "max": max(a["d"]) if a["d"] else None}
                   for k, a in acc.items()},
           "rb": {"|".join(k): (sum(y) / len(y), len(y)) for k, y in rb.items()}}
    return run.config, run.repetition, out


if __name__ == "__main__":
    bases = sorted(p[:-4] for p in glob.glob(os.path.join(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else "Stress_*", "*.sca")))
    with multiprocessing.Pool(int(os.environ.get("ANALYSIS_WORKERS", "8"))) as pool:
        res = pool.map(analyse, bases)
    data = defaultdict(dict)
    for config, rep, out in res:
        data[config][rep] = out
    json.dump(data, open(sys.argv[2], "w"), indent=1)
    print("written")
