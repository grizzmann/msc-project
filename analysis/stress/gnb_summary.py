"""Summarise the gnb_report.py output (10 repetitions per scenario): train timeline, then per gNodeB the RBs
used and, per slice, train / background-with-train / background-alone delivery and delays.
Delivery: pooled over repetitions, plus mean and 95% interval of the per-repetition values."""
import json
import statistics as st
import sys
from collections import Counter

d = json.load(open(sys.argv[1]))
P = sys.argv[2] if len(sys.argv) > 2 else "Stress_"
ORDER = [P + n for n in ("LowLow", "mMtcHigh", "eMbbHigh", "BothHigh") if P + n in d]
CELLS = ["TN1", "TN2"] + [f"satellite{i}" for i in range(1, 10)] + [f"satelliteExtra[{i}]" for i in range(0, 22)]
T95 = {2: 12.71, 3: 4.30, 4: 3.18, 5: 2.78, 6: 2.57, 7: 2.45, 8: 2.36, 9: 2.31, 10: 2.26}


def ci(xs):
    if len(xs) < 2:
        return xs[0] if xs else None, 0.0
    return st.mean(xs), T95.get(len(xs), 2.0) * st.stdev(xs) / len(xs) ** 0.5


def fmt_s(x):
    if x is None:
        return "-"
    return f"{x * 1e3:.1f} ms" if x < 1 else f"{x:.2f} s"


for cfg in ORDER:
    reps = d[cfg]
    print(f"\n================ {cfg}  ({len(reps)} repetitions)")
    tls = Counter(json.dumps([[round(a, 1), round(b, 1), c] for a, b, c in r["timeline"]]) for r in reps.values())
    common, n = tls.most_common(1)[0]
    print(f"train timeline (identical in {n}/{len(reps)} repetitions, rounded to 0.1 s):")
    for a, b, c in json.loads(common):
        print(f"   {a:5.1f} - {b:5.1f} s  {c}")
    for rep, r in sorted(reps.items(), key=lambda x: int(x[0])):
        tl = json.dumps([[round(a, 1), round(b, 1), c] for a, b, c in r["timeline"]])
        if tl != common:
            print(f"   rep {rep} differs: " + "; ".join(f"{a}-{b} {c}" for a, b, c in json.loads(tl)))
    # handovers of single train UEs that deviate from the common path
    odd = Counter()
    n_train = next(iter(reps.values())).get("n_train", 20)   # older files: the 10 + 10 train
    for r in reps.values():
        for k, (lo, hi, cnt) in r["spread"].items():
            if cnt != n_train:
                odd[k] += cnt
    if odd:
        print(f"   individual train-UE handovers not made by all {n_train} (count over all reps): "
              + ", ".join(f"{k} x{v}" for k, v in odd.most_common(8)))
    for cell in CELLS:
        rbk = [f"{cell}|3900|train", f"{cell}|2595|train", f"{cell}|3900|alone", f"{cell}|2595|alone"]
        if not any(rbk[0] in r["rb"] for r in reps.values()):
            continue
        rb = []
        for k in rbk:
            s = sum(r["rb"][k][0] * r["rb"][k][1] for r in reps.values() if k in r["rb"])
            m = sum(r["rb"][k][1] for r in reps.values() if k in r["rb"])
            rb.append(s / m if m else float("nan"))
        secs = sum(r["rb"].get(rbk[0], [0, 0])[1] for r in reps.values()) * 0.1 / len(reps)
        print(f"\n  {cell}: carried the train {secs:.1f} s per run; RBs of 51 eMBB/mMTC with train "
              f"{rb[0]:.1f}/{rb[1]:.1f}, without {rb[2]:.1f}/{rb[3]:.1f}")
        for sl in ("eMBB", "mMTC"):
            for grp in ("train", "bg+train", "bg alone"):
                k = f"{cell}|{sl}|{grp}"
                rows = [r["acc"][k] for r in reps.values() if k in r["acc"] and r["acc"][k]["sent"]]
                if not rows:
                    continue
                sent = sum(x["sent"] for x in rows)
                rcvd = sum(x["rcvd"] for x in rows)
                m, h = ci([x["rcvd"] / x["sent"] for x in rows if x["sent"] >= 20])
                meds = [x["med"] for x in rows if x["med"] is not None]
                p95s = [x["p95"] for x in rows if x["p95"] is not None]
                mx = max((x["max"] for x in rows if x["max"] is not None), default=None)
                ues = st.mean(x["nues"] for x in rows)
                ue_s = sum(x["ue_s"] for x in rows) / len(reps)
                ci_txt = f"{100 * m:5.1f}+-{100 * h:4.1f}" if m is not None else "   -      "
                print(f"     {sl} {grp:9s} {len(rows):2d} reps, {ues:4.1f} UEs, {ue_s:6.1f} UE-s/run, sent {sent:7d}: "
                      f"deliv {100 * rcvd / sent:5.1f}% (per rep {ci_txt}, min {100 * min(x['rcvd'] / x['sent'] for x in rows):5.1f}); "
                      f"median {fmt_s(st.median(meds)) if meds else '-'}, p95 {fmt_s(st.median(p95s)) if p95s else '-'} "
                      f"(range {fmt_s(min(p95s)) if p95s else '-'}-{fmt_s(max(p95s)) if p95s else '-'}), max {fmt_s(mx)}")
