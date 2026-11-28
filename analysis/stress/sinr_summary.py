"""SINR per group from the sinr_all.py output. Usage: sinr_summary.py <sinr_all.json> [config prefix, default Stress_]"""
import json, sys
import numpy as np
d = json.load(open(sys.argv[1]))
BINS = np.arange(-60.0, 80.01, 0.1); mid = (BINS[:-1] + BINS[1:]) / 2
def q(h, p):
    c = np.cumsum(h); return mid[np.searchsorted(c, p * c[-1])]
P = sys.argv[2] if len(sys.argv) > 2 else "Stress_"
ORDER = [P + n for n in ("LowLow", "mMtcHigh", "eMbbHigh", "BothHigh") if P + n in d]
for cfg in ORDER:
    reps = d[cfg]
    print(f"\n===== {cfg}")
    # feedback classification
    cnt = {}
    for r in reps.values():
        for key, g in r["fb"].items():
            st = key.split("|")[3]
            c = cnt.setdefault(st, [0, 0, 1e9, -1e9, []])
            c[0] += g["n"]; c[1] += g["below500"]; c[2] = min(c[2], g["min"]); c[3] = max(c[3], g["max"]); c[4] += g["low"]
    tot = sum(c[0] for c in cnt.values())
    for st, c in cnt.items():
        low = sorted(c[4])
        print(f"  feedback {st:8s}: {c[0]:8d} samples ({100*c[0]/tot:4.1f}%), below -500 dB {c[1]:6d}, min {c[2]:7.1f} max {c[3]:6.1f}"
              + (f", low values {low[0]:.0f}..{low[-1]:.0f}" if low else ""))
    allbelow = sum(c[1] for c in cnt.values())
    print(f"  all samples below -500: {allbelow}, of which in coverage: {cnt.get('in',[0,0])[1]}")
    for kind, st in (("fb", "in"), ("rx", "rx")):
        for sl in ("eMBB", "mMTC"):
            for link in ("TN", "NTN"):
                for role in ("bg", "train"):
                    h = None; n = 0; mn = 1e9; mx = -1e9; b = 0
                    for r in reps.values():
                        g = r[kind].get(f"{sl}|{link}|{role}|{st}")
                        if not g: continue
                        n += g["n"]; b += g["below500"]; mn = min(mn, g["min"]); mx = max(mx, g["max"])
                        if g["hist"]: h = np.array(g["hist"]) if h is None else h + np.array(g["hist"])
                    if h is None: continue
                    above40 = h[mid > 40].sum() / h.sum()
                    print(f"  {kind} {sl} {link:3s} {role:5s}: n {n:8d}  p5 {q(h,.05):6.1f}  median {q(h,.5):6.1f}  p95 {q(h,.95):6.1f}  min {mn:6.1f} max {mx:6.1f}  >40dB {100*above40:4.1f}%  <-500 {b}")
    # gaps
    gaps = [g for r in reps.values() for g in r["gaps"]]
    dur = next(iter(reps.values())).get("duration", 60.0)   # s, run length (older files: 60 s)
    n_ues = next(iter(reps.values())).get("n_ues", 71)      # older files: the 71 UEs of the 10 + 10 train
    for link in ("TN", "NTN"):
        gl = sorted(g[4] for g in gaps if g[2] == link)
        if gl:
            print(f"  gaps on {link}: {len(gl)/len(reps):.1f} per run, total {sum(gl)/len(reps):.1f} UE-s per run "
                  f"({100*sum(gl)/len(reps)/(n_ues*dur):.2f}% of UE time), median {np.median(gl):.2f} s, p95 {np.percentile(gl,95):.2f} s, max {max(gl):.2f} s")
    tg = [g for g in gaps if int(g[0].split("[")[1][:-1]) >= (9 if g[0].startswith("ueEmbb") else 42)]   # the train's UEs
    from collections import Counter
    print("  train gaps by cell:", Counter(g[1] for g in tg).most_common(8), "median", np.median([g[4] for g in tg]) if tg else "-")
