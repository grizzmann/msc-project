"""Paired comparisons over repetitions (same seeds/positions in every scenario). Cross-slice: only the
OTHER slice's load (its train and standing groups) goes from light to heavy. Same-slice: only this slice's load does. Reports mean difference
in delivery (percentage points) with 95% CI, paired t and Wilcoxon p, and equivalence (TOST, margin +-1 point).
Usage: cross_slice_paired.py <group_stats.json> [config prefix, default Stress_] [unused]"""
import json, sys
import numpy as np
from scipy import stats
d = json.load(open(sys.argv[1]))
GROUPS = ["train", "TN1", "TN2", "SAT"]
MARGIN = 1.0
def pdr(cfg, sl, g):
    reps = sorted(d[cfg], key=int)
    return np.array([100 * d[cfg][r][f"{sl}|{g}"]["pdr"] for r in reps])
def row(a, b):
    x = pdr(*b) - pdr(*a); n = len(x); m = x.mean(); s = x.std(ddof=1); se = s / n ** .5 if s else 0.0
    if se == 0:
        return m, 0.0, 1.0, 1.0, 0.0 if abs(m) < MARGIN else 1.0
    h = stats.t.ppf(.975, n - 1) * se
    p = stats.ttest_rel(pdr(*b), pdr(*a)).pvalue
    try: w = stats.wilcoxon(x).pvalue
    except ValueError: w = 1.0
    tost = max(stats.t.sf((m + MARGIN) / se, n - 1), stats.t.sf((MARGIN - m) / se, n - 1))
    return m, h, p, w, tost
P = sys.argv[2] if len(sys.argv) > 2 else "Stress_"
L = P + "LowLow"; M = P + "mMtcHigh"; E = P + "eMbbHigh"; B = P + "BothHigh"
def table(title, pairs):
    print(f"\n{title}\n  {'observed':14s} {'comparison':30s} {'base %':>7s} {'new %':>7s} {'diff':>7s} {'95% CI':>8s} {'t p':>8s} {'Wilc p':>8s} {'TOST p':>8s}  verdict")
    for sl, a, b, lab in pairs:
        for g in GROUPS:
            m, h, p, w, t = row((a, sl, g), (b, sl, g))
            v = "no loss in any run" if pdr(a,sl,g).min() == 100 and pdr(b,sl,g).min() == 100 else "equivalent (+-1 pt)" if t < .05 else ("different" if p < .05 else "inconclusive")
            print(f"  {sl+' '+g:14s} {lab:30s} {pdr(a,sl,g).mean():7.2f} {pdr(b,sl,g).mean():7.2f} {m:+7.2f} {h:8.2f} {p:8.4f} {w:8.4f} {t:8.4f}  {v}")
table("CROSS-SLICE (the other slice goes from light to heavy)", [
    ("eMBB", L, M, "mMTC light->heavy, eMBB light"), ("eMBB", E, B, "mMTC light->heavy, eMBB heavy"),
    ("mMTC", L, E, "eMBB light->heavy, mMTC light"), ("mMTC", M, B, "eMBB light->heavy, mMTC heavy")])
table("SAME-SLICE (this slice goes from light to heavy)", [
    ("eMBB", L, E, "eMBB light->heavy"), ("mMTC", L, M, "mMTC light->heavy")])
print(f"\nDELIVERY, DELAY AND FAIRNESS PER GROUP (mean over {len(d[L])} runs, +-95% CI of delivery; delay quantiles of received packets, mean over runs)")
for cfg in (L, M, E, B):
    print(f"\n {cfg}")
    print(f"   {'group':11s} {'deliv %':>14s} {'Mbit/s':>8s} {'p5':>9s} {'p50':>9s} {'p95':>9s} {'p99':>9s}  {'Jain':>5s} {'worst UE %':>10s}")
    for sl in ("eMBB", "mMTC"):
        for g in GROUPS:
            reps = [d[cfg][r][f"{sl}|{g}"] for r in sorted(d[cfg], key=int)]
            x = np.array([100 * r["pdr"] for r in reps]); h = stats.t.ppf(.975, len(x) - 1) * x.std(ddof=1) / len(x) ** .5
            f = lambda k: np.mean([r[k] for r in reps]) * 1e3
            ms = lambda v: f"{v:7.1f}ms" if v < 1000 else f"{v / 1e3:7.2f}s "
            print(f"   {sl+' '+g:11s} {x.mean():7.2f}+-{h:4.2f} {np.mean([r['mbps'] for r in reps]):8.2f} {ms(f('d5')):>9s} {ms(f('d50')):>9s} {ms(f('d95')):>9s} {ms(f('d99')):>9s}  {np.mean([r['jain'] for r in reps]):5.3f} {100 * np.mean([r['worst_ue_pdr'] for r in reps]):10.1f}")
