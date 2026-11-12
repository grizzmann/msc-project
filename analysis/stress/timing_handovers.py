"""Tower-to-satellite handover outcomes per train start delay, Timing_LowLow. Reads the <run>.handovers.csv files.
Usage: timing_handovers.py <results dir>"""
import csv, sys, os, collections, statistics as st, math
from scipy import stats
R=sys.argv[1].rstrip("/")+"/"
def load(cfg):
    rows={}
    n=0
    while os.path.exists(f"{R}{cfg}/{n}.handovers.csv"): n+=1   # 20 repetitions
    for r in range(n):
        rows[r]=list(csv.DictReader(open(f"{R}{cfg}/{r}.handovers.csv")))
    return rows
d=load("Timing_LowLow")
print([k for k in d[0][0]][:14])
cat=[k for k in d[0][0] if "categ" in k][0]
isTrain=lambda u:(u.startswith("ueEmbb") and int(u.split("[")[1][:-1])>=9) or (u.startswith("ueMmtc") and int(u.split("[")[1][:-1])>=42)
ue=[k for k in d[0][0] if k in("ue","module","ue_module")][0]
tot=collections.Counter(); perrep={}
for r,rows in d.items():
    c=collections.Counter()
    for x in rows:
        c[(x[cat],x["outcome"])]+=1; tot[(x[cat],x["outcome"])]+=1
    a=sum(v for (k,o),v in c.items() if k=="TN->NTN" or k=="TN→NTN"); f=sum(v for (k,o),v in c.items() if (k in("TN->NTN","TN→NTN")) and o.startswith("failure"))
    # train first TN->NTN
    tr=[x for x in rows if x[cat] in("TN->NTN","TN→NTN") and isTrain(x[ue])]
    ttgt=collections.Counter((x["target"] if "target" in x else "?",x["outcome"]) for x in tr)
    perrep[r]=(a,f,len(tr),sum(x["outcome"].startswith("failure") for x in tr),ttgt.most_common(3))
    print("rep",r,"delay",round(1.8+.16*r,2),"TN>NTN attempts",a,"failed",f,"train attempts",len(tr),"train failed",sum(x["outcome"].startswith("failure") for x in tr),ttgt.most_common(3))
print(sorted(tot.items()))
rates=[v[1]/v[0] for v in perrep.values()]
m=st.mean(rates);h=stats.t.ppf(.975,len(rates)-1)*st.stdev(rates)/math.sqrt(len(rates))
print("TN>NTN failure rate per rep mean",round(100*m,1),"+-",round(100*h,1),"min",round(100*min(rates),1),"max",round(100*max(rates),1))
