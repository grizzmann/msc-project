"""Light baseline: delivery and delay when only the other slice's load goes from light to heavy, separated vs
shared carrier; per-gNodeB load and delivery on the satellites the train uses.
Usage: light_compare.py <results analysis dir>"""
import json, os, sys
import numpy as np
from scipy import stats
K = sys.argv[1]
A = json.load(open(os.path.join(K, "light_group_stats.json"))); C = json.load(open(os.path.join(K, "sharedlight_group_stats.json")))
GA = json.load(open(os.path.join(K, "light_gnb.json"))); GC = json.load(open(os.path.join(K, "sharedlight_gnb.json")))
PA, PC = "Light_", "SharedLight_"
def v(d, c, sl, g, k="pdr"):
    return np.array([(100 if k == "pdr" else 1e3) * d[c][r][f"{sl}|{g}"][k] for r in sorted(d[c], key=int)])
def ci(x):
    s = x.std(ddof=1)
    return x.mean(), (stats.t.ppf(.975, len(x) - 1) * s / len(x) ** .5 if s else 0.0)
def verdict(x, margin=1.0):
    m = x.mean(); s = x.std(ddof=1); se = s / len(x) ** .5
    if se == 0:
        return "no change"
    t = max(stats.t.sf((m + margin) / se, len(x) - 1), stats.t.sf((margin - m) / se, len(x) - 1))
    p = stats.ttest_1samp(x, 0).pvalue
    return "equivalent (+-1)" if t < .05 else ("different" if p < .05 else "inconclusive")
print("BASELINE delivery % (10/10)")
for sl in ("eMBB", "mMTC"):
    print(" ", sl, " ".join(f"{g} sep {v(A,PA+'LowLow',sl,g).mean():6.2f} shared {v(C,PC+'LowLow',sl,g).mean():6.2f} |" for g in ("train", "TN1", "TN2", "SAT")))
print("\nCROSS-SLICE: delivery change when only the other slice's load goes light->heavy (points, 95%)")
for sl, b, lab in (("eMBB", "mMtcHigh", "mMTC light>heavy"), ("mMTC", "eMbbHigh", "eMBB light>heavy")):
    for g in ("train", "TN1", "TN2", "SAT"):
        x = v(A, PA + b, sl, g) - v(A, PA + "LowLow", sl, g); y = v(C, PC + b, sl, g) - v(C, PC + "LowLow", sl, g)
        m1, h1 = ci(x); m2, h2 = ci(y); m3, h3 = ci(y - x)
        print(f"  {sl} {g:5s} {lab} sep {m1:+6.2f}+-{h1:4.2f} {verdict(x):17s} shared {m2:+7.2f}+-{h2:4.2f} {verdict(y):17s} shared-sep {m3:+7.2f}+-{h3:4.2f}")
print("\nCROSS-SLICE DELAY, ms")
for sl, b, lab in (("eMBB", "mMtcHigh", "mMTC light>heavy"), ("mMTC", "eMbbHigh", "eMBB light>heavy")):
    for g in ("train", "TN1", "TN2", "SAT"):
        for k in ("d50", "d95", "d99"):
            a0, a1, c0, c1 = v(A,PA+"LowLow",sl,g,k), v(A,PA+b,sl,g,k), v(C,PC+"LowLow",sl,g,k), v(C,PC+b,sl,g,k)
            m1, h1 = ci(a1 - a0); m2, h2 = ci(c1 - c0)
            print(f"  {sl} {g:5s} {k} {lab} sep {a0.mean():9.2f}->{a1.mean():9.2f} ({m1:+9.2f}+-{h1:8.2f}) shared {c0.mean():9.2f}->{c1.mean():9.2f} ({m2:+9.2f}+-{h2:8.2f})")
print("\nSATELLITES WITH THE TRAIN (every satellite while it carried the train): RBs used (pooled), delivery %")
sats = [f"satellite{i}" for i in range(1, 10)] + [f"satelliteExtra[{i}]" for i in range(22)]   # all 31
def pool(rp, c, sl, gr):
    S = R = 0
    for r in rp[c].values():
        for cell in sats:
            a = r["acc"].get(f"{cell}|{sl}|{gr}")
            if a:
                S += a["sent"]; R += a["rcvd"]
    return 100 * R / S if S else float("nan")
def rbs(rp, c, mhz):
    s = m = 0
    for r in rp[c].values():
        for cell in sats:
            x = r["rb"].get(f"{cell}|{mhz}|train")
            if x:
                s += x[0] * x[1]; m += x[1]
    return s / m if m else float("nan")
for name, rp, P in (("separated", GA, PA), ("shared", GC, PC)):
    for sc in ("LowLow", "mMtcHigh", "eMbbHigh"):
        c = P + sc
        print(f"  {name:9s} {sc:9s} RB 3900 {rbs(rp,c,'3900'):5.1f} 2595 {rbs(rp,c,'2595'):5.1f} | " + " ".join(f"{sl} {gr} {pool(rp,c,sl,gr):5.1f}" for sl in ("eMBB", "mMTC") for gr in ("train", "bg+train")))
