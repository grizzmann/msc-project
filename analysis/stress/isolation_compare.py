"""Cross-slice effect per setup, and separated vs shared. Delivery in percentage points, paired by
repetition (same seed, same positions). Usage: isolation_compare.py <sep.json> <sep prefix> <other.json> <other prefix> [low train load %, default 40]"""
import json, sys
import numpy as np
from scipy import stats
A = json.load(open(sys.argv[1])); pa = sys.argv[2]; C = json.load(open(sys.argv[3])); pc = sys.argv[4]
LO = sys.argv[5] if len(sys.argv) > 5 else "40"   # the low train load, % of TN2 capacity
GROUPS = ["train", "TN1", "TN2", "SAT"]
def v(d, c, sl, g, k="pdr"):
    return np.array([(100 if k == "pdr" else 1e3) * d[c][r][f"{sl}|{g}"][k] for r in sorted(d[c], key=int)])
def ci(x):
    s = x.std(ddof=1)
    return x.mean(), (stats.t.ppf(.975, len(x) - 1) * s / len(x) ** .5 if s else 0.0)
print("MEAN DELIVERY %, other setup")
for s in ("LowLow", "mMtcHigh", "eMbbHigh", "BothHigh"):
    c = pc + s
    if c not in C: continue
    print(f" {s:9s}", " ".join(f"{sl} {g} {v(C,c,sl,g).mean():6.2f}" for sl in ("eMBB", "mMTC") for g in GROUPS))
    print(f" {'':9s}", " ".join(f"{sl} {g} d50 {np.mean(v(C,c,sl,g,'d50')):8.1f} p95 {np.mean(v(C,c,sl,g,'d95')):8.1f}" for sl in ("eMBB", "mMTC") for g in GROUPS))
print(f"\nCROSS-SLICE: delivery change when only the OTHER slice's train goes {LO}->140, separated vs other; last column: other minus separated")
for sl, a, b, lab in (("eMBB", "LowLow", "mMtcHigh", f"mMTC {LO}>140, eMBB {LO}"), ("eMBB", "eMbbHigh", "BothHigh", f"mMTC {LO}>140, eMBB 140"), ("mMTC", "LowLow", "eMbbHigh", f"eMBB {LO}>140, mMTC {LO}"), ("mMTC", "mMtcHigh", "BothHigh", f"eMBB {LO}>140, mMTC 140")):
    for g in GROUPS:
        if pc + a not in C or pc + b not in C: continue
        x = v(A, pa + b, sl, g) - v(A, pa + a, sl, g); y = v(C, pc + b, sl, g) - v(C, pc + a, sl, g)
        m1, h1 = ci(x); m2, h2 = ci(y); m3, h3 = ci(y - x)
        p = stats.ttest_1samp(y, 0).pvalue if y.std() else 1.0
        print(f"  {sl} {g:5s} {lab:22s} sep {m1:+6.2f}+-{h1:4.2f}  other {m2:+7.2f}+-{h2:4.2f} (p={p:.4f})  diff {m3:+7.2f}+-{h3:4.2f}")
print("\nCROSS-SLICE DELAY p95, ms")
for sl, a, b, lab in (("eMBB", "LowLow", "mMtcHigh", f"mMTC {LO}>140, eMBB {LO}"), ("mMTC", "LowLow", "eMbbHigh", f"eMBB {LO}>140, mMTC {LO}")):
    for g in GROUPS:
        if pc + a not in C or pc + b not in C: continue
        for k in ("d50", "d95"):
            x = v(A, pa + b, sl, g, k) - v(A, pa + a, sl, g, k); y = v(C, pc + b, sl, g, k) - v(C, pc + a, sl, g, k)
            m1, h1 = ci(x); m2, h2 = ci(y)
            print(f"  {sl} {g:5s} {k} {lab:22s} sep {np.mean(v(A,pa+a,sl,g,k)):9.2f}->{np.mean(v(A,pa+b,sl,g,k)):9.2f} ({m1:+8.2f}+-{h1:8.2f})  other {np.mean(v(C,pc+a,sl,g,k)):9.2f}->{np.mean(v(C,pc+b,sl,g,k)):9.2f} ({m2:+9.2f}+-{h2:8.2f})")
