import json, numpy as np
from scipy import stats
"""Usage: cross_slice_extras.py <group_stats.json> <gnb_report.json> <sinr_all.json> [config prefix, default Stress_] [low train load %, default 40]"""
import sys
g = json.load(open(sys.argv[1])); rp = json.load(open(sys.argv[2])); sa = json.load(open(sys.argv[3]))
P = sys.argv[4] if len(sys.argv) > 4 else "Stress_"
LO = sys.argv[5] if len(sys.argv) > 5 else "40"   # the low train load, % of TN2 capacity
L,M,E,B = P+"LowLow",P+"mMtcHigh",P+"eMbbHigh",P+"BothHigh"
print("CROSS-SLICE DELAY, paired over 10 runs (ms): base -> new, diff 95% CI, t p, Wilcoxon p")
def vals(c,sl,gr,k): return np.array([g[c][r][f"{sl}|{gr}"][k]*1e3 for r in sorted(g[c],key=int)])
n=0
for sl,a,b,lab in (("eMBB",L,M,f"mMTC {LO}>140 eMBB {LO}"),("eMBB",E,B,f"mMTC {LO}>140 eMBB 140"),("mMTC",L,E,f"eMBB {LO}>140 mMTC {LO}"),("mMTC",M,B,f"eMBB {LO}>140 mMTC 140")):
    for gr in ("train","TN1","TN2","SAT"):
        for k in ("d50","d95","d99"):
            x,y=vals(a,sl,gr,k),vals(b,sl,gr,k); d=y-x; h=stats.t.ppf(.975,9)*d.std(ddof=1)/10**.5; p=stats.ttest_rel(y,x).pvalue
            try: w=stats.wilcoxon(d).pvalue
            except ValueError: w=1.0
            n+=1
            flag=" <-- p<.05" if p<.05 or w<.05 else ""
            if flag or gr=="SAT": print(f"  {sl} {gr:5s} {k} {lab:22s} {x.mean():9.2f} -> {y.mean():9.2f}  diff {d.mean():+9.2f} +-{h:8.2f}  t {p:.4f} W {w:.4f}{flag}")
print("tests run:",n,"Bonferroni 5% threshold",round(.05/n,5))
print("\nPER gNodeB, with the train (pooled over reps; sats = every satellite while it carried the train): delivery %, median/p95 delay; RBs of 51 eMBB/mMTC")
def pool(c,cells,sl,gr):
    S=R=0; med=[];p95=[]
    for r in rp[c].values():
        for cell in cells:
            a=r["acc"].get(f"{cell}|{sl}|{gr}")
            if a and a["sent"]:
                S+=a["sent"];R+=a["rcvd"]
                if a["med"] is not None: med.append(a["med"]);p95.append(a["p95"])
    return (100*R/S if S else float("nan"), 1e3*np.median(med) if med else float("nan"), 1e3*np.median(p95) if p95 else float("nan"))
SATS = ["satellite%d" % i for i in range(1, 10)] + ["satelliteExtra[%d]" % i for i in range(22)]   # all 31
for name,cells in (("TN1",["TN1"]),("TN2",["TN2"]),("sats",SATS)):
    for c in (L,M,E,B):
        rb=[]
        for mhz in ("3900","2595"):
            s=m=0
            for r in rp[c].values():
                for cell in cells:
                    v=r["rb"].get(f"{cell}|{mhz}|train")
                    if v: s+=v[0]*v[1]; m+=v[1]
            rb.append(s/m if m else float("nan"))
        line=f"  {name:8s} {c[len(P):]:9s} RB {rb[0]:4.1f}/{rb[1]:4.1f}"
        for sl in ("eMBB","mMTC"):
            for gr in ("train","bg+train"):
                d,me,p=pool(c,cells,sl,gr); line+=f" | {sl} {gr} {d:5.1f}% {me:8.1f}/{p:8.1f}"
        print(line)
    for sl in ("eMBB","mMTC"):
        d,me,p=pool(L,cells,sl,"bg alone"); print(f"           bg alone in LowLow {sl}: {d:5.1f}% {me:.1f}/{p:.1f} ms")
print("\nOUT-OF-COVERAGE TIME per group (UE time attached to a cell not covering it), LowLow")
for c in (L,B):
    tot={}
    for r in sa[c].values():
        for u,cell,kind,start,dur in r["gaps"]:
            i=int(u.split("[")[1][:-1]); e=u.startswith("ueEmbb")
            gr="train" if (e and i>=9) or (not e and i>=42) else ("TN1","TN2","SAT")[i//(3 if e else 14)]
            tot[gr]=tot.get(gr,0)+dur
    den={"train":20,"TN1":17,"TN2":17,"SAT":17}
    dur=next(iter(sa[c].values())).get("duration",60.0); n=len(sa[c])
    print(" ",c[len(P):],{k:f"{100*v/n/(den[k]*dur):.2f}%" for k,v in sorted(tot.items())})
