"""Per run, per group of UEs (train; background at TN1, TN2, satellites; per slice): delivery, delay
quantiles of received packets, goodput, Jain fairness over the group's UEs. Packets sent from 5 s to
1 s before the run end (5-89 s in the 90 s runs), as aggregate_runs.py. Usage: group_stats.py <results dir> <out.json> [config glob, default Stress_*]"""
import glob, json, multiprocessing, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ntn_results import Run, parse_vec
T0, GRACE = 5.0, 1.0
def group(u):
    i = int(u.split("[")[1][:-1])
    if u.startswith("ueEmbb"):
        return ("eMBB", "train") if i >= 9 else ("eMBB", ("TN1", "TN2", "SAT")[i // 3])
    return ("mMTC", "train") if i >= 42 else ("mMTC", ("TN1", "TN2", "SAT")[i // 14])
def analyse(base):
    run = Run(base + ".sca", base + ".vec")
    T1 = run.duration - GRACE
    v = parse_vec(run.vec, {"cbrGeneratedBytes:vector", "packetSent:vector(packetBytes)", "cbrRcvdPkt:vector", "rcvdPkSeqNo:vector"})
    sent, rcvd = {}, {}
    for (mod, name), s in v.items():
        if name == "cbrGeneratedBytes:vector":
            sent["ueEmbb[" + mod.split("[")[1].split("]")[0] + "]"] = [t for t, _ in s]
        elif name == "packetSent:vector(packetBytes)":
            sent["ueMmtc[" + mod.split("[")[1].split("]")[0] + "]"] = [t for t, _ in s]
        elif name in ("cbrRcvdPkt:vector", "rcvdPkSeqNo:vector"):
            d = {}
            for t, k in s:
                d.setdefault(int(k), t)
            rcvd[mod.split(".")[0]] = d
    acc = {}
    for u in run.ues:
        sl, g = group(u)
        a = acc.setdefault(f"{sl}|{g}", {"sent": 0, "rcvd": 0, "d": [], "per_ue": []})
        got = rcvd.get(u, {})
        n = r = 0
        for k, t in enumerate(sent.get(u, [])):
            if T0 <= t < T1:
                n += 1
                if k in got:
                    r += 1
                    a["d"].append(got[k] - t)
        a["sent"] += n; a["rcvd"] += r
        a["per_ue"].append([n, r])
    out = {}
    for key, a in acc.items():
        size = 1400 if key.startswith("eMBB") else 500
        rates = np.array([x[1] * size * 8 / (T1 - T0) / 1e6 for x in a["per_ue"]])
        ratio = np.array([x[1] / x[0] for x in a["per_ue"] if x[0]])
        d = np.array(a["d"]) if a["d"] else np.array([np.nan])
        out[key] = {"sent": a["sent"], "rcvd": a["rcvd"], "pdr": a["rcvd"] / a["sent"] if a["sent"] else None,
                    "mbps": float(rates.sum()), "jain": float(rates.sum() ** 2 / (len(rates) * (rates ** 2).sum())) if (rates ** 2).sum() else 0.0,
                    "worst_ue_pdr": float(ratio.min()) if len(ratio) else None,
                    **{f"d{q}": float(np.percentile(d, q)) for q in (5, 25, 50, 75, 95, 99)}}
    return run.config, run.repetition, out
if __name__ == "__main__":
    bases = sorted(p[:-4] for p in glob.glob(os.path.join(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else "Stress_*", "*.sca")))
    with multiprocessing.Pool(int(os.environ.get("ANALYSIS_WORKERS", "8"))) as pool:
        res = pool.map(analyse, bases)
    data = {}
    for c, r, o in res:
        data.setdefault(c, {})[r] = o
    json.dump(data, open(sys.argv[2], "w"), indent=1)
    print("written", len(res))
