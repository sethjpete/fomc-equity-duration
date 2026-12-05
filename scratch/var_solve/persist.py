"""Is stock-level D noise driven by dER_M? Rank persistence across meetings under different X."""
import numpy as np, pandas as pd
from fomcdur.config import PROCESSED
from fomcdur.data import chen

def persist(df, col="D", by="date"):
    d = df.dropna(subset=[col]).sort_values(["permno", by]).copy()
    d["r"] = d.groupby(by)[col].rank(pct=True)
    ev = np.sort(d[by].unique()); nxt = dict(zip(ev[:-1], ev[1:]))
    d2 = d.assign(**{by: d[by].map(nxt)})[["permno", by, "r"]].rename(columns={"r": "rl"})
    m = d.merge(d2, on=["permno", by])
    return round(m[["r", "rl"]].corr(method="spearman").iloc[0, 1], 3), len(m)

# 1. Chen's own posted D (his VAR dER_M), consecutive announcements in his sample
c = chen.load("table2").rename(columns={"eventdate": "date", "duration": "D"})
print("Chen posted D, all 47 events:", persist(c))
c["date"] = pd.to_datetime(c["date"])
print("Chen posted D, 2003+ events:", persist(c[c.date >= "2003"]))

# 2. Ours on 162 meetings, vary X with the trim re-applied; untrimmed too
e = pd.read_parquet(PROCESSED / "chen_ext_D.parquet"); e["date"] = pd.to_datetime(e.date)
e = e[~e.micro.fillna(True).astype(bool) & (e.ret != 0)]
def D_with(X):
    den = e.beta * X + (1 - e.beta) * e.drf
    return 9.75 * e.ret / den
for lab, X in [("calibrated X (current)", e.der_m), ("X x 2", 2 * e.der_m), ("X x 0.5", .5 * e.der_m),
               ("X = 0 (dRf only)", 0 * e.der_m)]:
    D = D_with(X); keep = (D >= 1) & (D <= 300)
    print(f"{lab:26s} trimmed", persist(e.assign(D=D.where(keep))), " untrimmed", persist(e.assign(D=D)))
# no X at all: ret/beta signed by market move, and raw ret signed
mk = e.groupby("date").der_m.transform("first")
print("ret/beta x sign(mkt)        ", persist(e.assign(D=e.ret / e.beta * np.sign(mk))))
print("ret x sign(mkt)             ", persist(e.assign(D=e.ret * np.sign(mk))))
print("beta itself                 ", persist(e.assign(D=e.beta)))
# within-event: how much does X change the ranking? rank corr between D(X) and D(2X), D(0.5X)
for f in (2, .5):
    a, b = D_with(e.der_m), D_with(f * e.der_m)
    rc = pd.DataFrame({"a": a, "b": b, "date": e.date}).groupby("date").apply(lambda g: g.a.rank().corr(g.b.rank())).mean()
    print(f"within-meeting rank corr D(X) vs D({f}X): {rc:.3f}")
