"""Exploratory: four cheap ways the Chen duration estimate might earn a return.

NOT part of the locked results (Seth, 2026-12-04/05: "just for my own interest, just want to
see if anything is working"). Nothing here feeds the paper, the report or another script.

Inputs: data/processed/chen_ext_D.parquet (extended Chen estimator, 162 meetings 2003-09 to
2023-12; built by scripts/14_duration_trade.py), CRSP daily, TAQ midpoints, French factors,
FRED DGS2. Universe = Chen's kept, non-micro stocks. "avgD" = mean of a stock's kept Chen D
over its last 4 meetings (at least 2).

1. Standing characteristic: deciles on avgD at the latest meeting, rebalanced every month,
   held every month (not only after meetings). VW 10-1, HAC(6) t, FF5+Mom alpha.
2. Pre-FOMC drift: return from the day-(-1) close to the TAQ midpoint 30 min before the
   statement, by decile of avgD from earlier meetings (known in advance).
3. Underreaction: predicted day-0 move = avgD (earlier meetings) x today's Chen denominator
   / 9.75; residual = actual (s-30 to day-0 close) minus predicted. Sort on the residual;
   gap-closing predicts decile 1 (lowest residual) beats decile 10 over days 1..20.
4. Payrolls days (first Friday of each month when it trades): VW 10-1 on avgD from the last
   meeting. Day 0: slope of the spread on the DGS2 change (FOMC analogue). Drift: days 1..20
   signed by -sign(dDGS2) (rates up -> long durations should fall further).

Run: python scripts/17_explore_trades.py  (or `make explore`)
Writes results/tables/explore_trades.md.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm

from fomcdur.config import PROCESSED, raw_dir
from fomcdur.data import fred, french, taq
from fomcdur.replication.intraday import MAX_ABS_RET, match_permno

warnings.filterwarnings("ignore")
OUT = PROCESSED.parent.parent / "results" / "tables" / "explore_trades.md"
FAC = ["Mkt_RF", "SMB", "HML", "RMW", "CMA", "Mom"]
NLAG = 4
HS = (1, 5, 10, 20)


def universe() -> pd.DataFrame:
    d = pd.read_parquet(PROCESSED / "chen_ext_D.parquet")
    d["date"] = pd.to_datetime(d["date"])
    k = d[d["kept"].fillna(False).astype(bool) & ~d["micro"].fillna(True).astype(bool)]
    k = k.sort_values(["permno", "date"]).copy()
    g = k.groupby("permno")["D"]
    k["avgD"] = g.transform(lambda s: s.rolling(NLAG, min_periods=2).mean())
    k["avgD_prev"] = g.transform(lambda s: s.shift(1).rolling(NLAG, min_periods=2).mean())
    return k


def crsp(permnos) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Wide daily (ret, |prc|, ME) for the universe, 2003-2024."""
    parts = []
    for y in range(2003, 2025):
        f = raw_dir("crsp") / f"dsf_{y}.parquet"
        if not f.exists():
            continue
        d = pd.read_parquet(f, columns=["permno", "date", "ret", "prc", "shrout"])
        d = d[d["permno"].isin(permnos)]
        d["date"] = pd.to_datetime(d["date"])
        parts.append(d)
    d = pd.concat(parts)
    for c in ("ret", "prc", "shrout"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["prc"] = d["prc"].abs()
    d["me"] = d["prc"] * d["shrout"]
    w = {c: d.pivot_table(index="date", columns="permno", values=c) for c in ("ret", "prc", "me")}
    return w["ret"], w["prc"], w["me"]


def deciles(s: pd.Series) -> pd.Series:
    return pd.qcut(s.rank(method="first"), 10, labels=False) + 1


def vw(x: pd.Series, w: pd.Series) -> float:
    ok = x.notna() & w.notna() & (w > 0)
    return float(np.average(x[ok], weights=w[ok])) if ok.any() else np.nan


def tstat(y: pd.Series, X: pd.DataFrame | None = None, hac: int | None = None):
    y = y.dropna()
    Z = np.ones((len(y), 1)) if X is None else sm.add_constant(X.loc[y.index])
    kw = {"cov_type": "HAC", "cov_kwds": {"maxlags": hac}} if hac else {}
    r = sm.OLS(y, Z).fit(**kw)
    return float(r.params.iloc[0]), float(r.tvalues.iloc[0]), len(y)


def cum_after(CL: pd.DataFrame, t: pd.Timestamp, h: int) -> pd.Series | None:
    """Buy-and-hold return from the close of trading day t to the close of t+h."""
    i = CL.index.get_indexer([t])[0]
    if i < 0 or i + h >= len(CL):
        return None
    return np.expm1(CL.iloc[i + h] - CL.iloc[i])


def fac_cum(F: pd.DataFrame, t: pd.Timestamp, h: int) -> pd.Series:
    i = F.index.get_indexer([t])[0]
    return (1 + F.iloc[i + 1:i + 1 + h]).prod() - 1


def drift_table(events: pd.DataFrame, CL, ME, F, sign=None, lab="") -> list[dict]:
    """events: [date, permno, p] with p in 1..10. Long 10 short 1 (times sign per event)."""
    rows = []
    for h in HS:
        sp, fx = {}, {}
        for t, g in events.groupby("date"):
            c = cum_after(CL, t, h)
            if c is None:
                continue
            w = ME.loc[t]
            r = {p: vw(c.reindex(gp.permno), w.reindex(gp.permno)) for p, gp in g.groupby("p")}
            s = 1.0 if sign is None else sign.loc[t]
            sp[t] = s * (r.get(10, np.nan) - r.get(1, np.nan)) * 100
            fx[t] = s * fac_cum(F, t, h) * 100
        sp, fx = pd.Series(sp), pd.DataFrame(fx).T
        m, tr, n = tstat(sp)
        a, ta, _ = tstat(sp, fx)
        rows.append({"test": lab, "h": h, "n": n, "mean": m, "t": tr, "alpha": a, "t_alpha": ta})
    return rows


def main() -> None:
    k = universe()
    R, P, ME = crsp(k["permno"].unique())
    CL = np.log1p(R.fillna(0)).cumsum()
    F = french.load_factors()
    F.index = pd.to_datetime(F.index)
    F = F[FAC].reindex(CL.index).fillna(0)
    md = []

    # ---- 1. standing characteristic --------------------------------------------------
    meets = np.sort(k["date"].unique())
    mends = R.groupby(R.index.to_period("M")).apply(lambda x: x.index.max())
    LR = np.log1p(R.fillna(0)).groupby(R.index.to_period("M")).sum()
    rows = {}
    for per in LR.index:
        start = per.start_time
        prior = meets[meets < start]
        if len(prior) < 2 or per > pd.Period("2024-12", "M"):
            continue
        sig = k[k["date"] == prior[-1]].dropna(subset=["avgD"]).set_index("permno")["avgD"]
        prev_me = mends.get(per - 1)
        if prev_me is None or len(sig) < 100:
            continue
        p = deciles(sig)
        mr = np.expm1(LR.loc[per])
        w = ME.loc[prev_me]
        rows[per] = {q: vw(mr.reindex(p[p == q].index), w.reindex(p[p == q].index))
                     for q in (1, 10)}
    m1 = pd.DataFrame(rows).T * 100
    m1 = m1[m1.index <= pd.Period("2023-12", "M")]
    fm = (1 + F).groupby(F.index.to_period("M")).prod() - 1
    s1 = m1[10] - m1[1]
    a, ta, n = tstat(s1, fm.reindex(s1.index) * 100, hac=6)
    mm, tm, _ = tstat(s1, hac=6)
    md += ["## 1. Duration as a standing characteristic (monthly, every month)", "",
           (f"Deciles on avgD at the latest meeting before the month; VW, held one month. "
           f"{n} months ({s1.index.min()} to {s1.index.max()})."), "",
           "| spread | mean %/mo | t (HAC6) | FF5+Mom alpha | t |", "|---|---|---|---|---|",
           f"| 10-1 | {mm:.2f} | {tm:.2f} | {a:.2f} | {ta:.2f} |", ""]
    for lab, msk in [("2003-2009", s1.index.year < 2010),
                     ("2010-2016", (s1.index.year >= 2010) & (s1.index.year < 2017)),
                     ("2017-2023", s1.index.year >= 2017)]:
        x, tx, nx = tstat(s1[msk], hac=6)
        md.append(f"- {lab}: {x:.2f}%/mo (t {tx:.2f}, n {nx})")
    md.append("")

    # ---- 2. pre-FOMC drift -----------------------------------------------------------
    anc = match_permno(taq.load_nbbo(), taq.load_link())
    anc = anc[anc["mid_pre"].astype(float) > 0][["permno", "date", "mid_pre", "mid_post"]]
    anc["mid_pre"] = anc["mid_pre"].astype(float)
    anc["mid_post"] = anc["mid_post"].astype(float)
    pre = []
    for t, g in anc.groupby("date"):
        i = P.index.get_indexer([t])[0]
        if i <= 0:
            continue
        pc = P.iloc[i - 1].reindex(g["permno"]).to_numpy()
        g = g.assign(pre=g["mid_pre"].to_numpy() / pc - 1,
                     me=ME.iloc[i - 1].reindex(g["permno"]).to_numpy(),
                     c0=P.iloc[i].reindex(g["permno"]).to_numpy() / g["mid_pre"].to_numpy() - 1)
        pre.append(g)
    pre = pd.concat(pre)
    pre = pre[pre["pre"].abs() <= MAX_ABS_RET]
    sig = k[["permno", "date", "avgD_prev", "denom"]].dropna(subset=["avgD_prev"])
    p2 = pre.merge(sig, on=["permno", "date"])
    p2["p"] = p2.groupby("date")["avgD_prev"].transform(deciles)
    by = p2.groupby(["date", "p"]).apply(lambda g: vw(g["pre"], g["me"])).unstack() * 1e4
    mkt = pre.groupby("date").apply(lambda g: vw(g["pre"], g["me"])) * 1e4
    s2 = by[10] - by[1]
    x2, t2, n2 = tstat(s2)
    xm, tmk, _ = tstat(mkt.loc[by.index])
    md += ["## 2. Pre-FOMC drift by duration", "",
           (f"Return from the day-(-1) close to 30 min before the statement, bp. Deciles on "
           f"avgD from earlier meetings. {n2} meetings."), "",
           "| | mean bp | t |", "|---|---|---|",
           f"| market (VW, all stocks with quotes) | {xm:.1f} | {tmk:.2f} |",
           (f"| decile 10 (long duration) | {by[10].mean():.1f} | "
           f"{tstat(by[10])[1]:.2f} |"),
           f"| decile 1 (short duration) | {by[1].mean():.1f} | {tstat(by[1])[1]:.2f} |",
           f"| 10-1 | {x2:.1f} | {t2:.2f} |", ""]

    # ---- 3. underreaction ------------------------------------------------------------
    u = p2.dropna(subset=["c0", "denom"]).copy()
    u = u[u["c0"].abs() <= MAX_ABS_RET]
    u["rhat"] = u["avgD_prev"] * u["denom"] / 9.75
    u["resid"] = u["c0"] - u["rhat"]
    u["p"] = u.groupby("date")["resid"].transform(deciles)
    ev = u[["date", "permno", "p"]]
    rows3 = drift_table(ev, CL, ME, F, sign=pd.Series(-1.0, index=u["date"].unique()),
                        lab="all meetings (1-10)")
    mps = taq.fomc_meetings().set_index("day0")["mps"]
    big = mps.abs()[mps.abs() >= mps.abs().reindex(u["date"].unique()).quantile(2 / 3)].index
    rows3 += drift_table(ev[ev["date"].isin(big)], CL, ME, F,
                         sign=pd.Series(-1.0, index=big), lab="top third |surprise| (1-10)")
    fit = u.groupby("date").apply(lambda g: np.corrcoef(g["c0"], g["rhat"])[0, 1])
    md += ["## 3. Underreaction: drift after the day-0 residual", "",
           ("Residual = actual (s-30 to day-0 close) minus avgD(earlier) x denominator / 9.75. "
           "Spread = decile 1 (fell short of / below prediction) minus decile 10, "
           "cumulative from the day-0 close, %. Mean per-meeting corr(actual, predicted) = "
           f"{fit.mean():.2f}."), "",
           "| sample | h | n | mean % | t | FF5+Mom alpha | t |", "|---|---|---|---|---|---|---|"]
    md += [f"| {r['test']} | {r['h']} | {r['n']} | {r['mean']:.2f} | {r['t']:.2f} | "
           f"{r['alpha']:.2f} | {r['t_alpha']:.2f} |" for r in rows3]
    md.append("")

    # ---- 4. payrolls days ------------------------------------------------------------
    y2 = fred.load(("DGS2",))["DGS2"].dropna()
    y2.index = pd.to_datetime(y2.index)
    dy = y2.diff() * 100  # bp
    days = CL.index
    fr = pd.date_range("2003-10-01", "2023-12-31", freq="WOM-1FRI")
    fr = [d for d in fr if d in days and d in dy.index and pd.notna(dy.get(d))]
    ev4, sp0 = [], {}
    for t in fr:
        prior = meets[meets < t]
        if len(prior) == 0:
            continue
        sig = k[k["date"] == prior[-1]].dropna(subset=["avgD"]).set_index("permno")["avgD"]
        if len(sig) < 100:
            continue
        p = deciles(sig)
        i = days.get_indexer([t])[0]
        r0, w = R.iloc[i], ME.iloc[i - 1]
        sp0[t] = (vw(r0.reindex(p[p == 10].index), w.reindex(p[p == 10].index))
                  - vw(r0.reindex(p[p == 1].index), w.reindex(p[p == 1].index))) * 100
        ev4.append(pd.DataFrame({"date": t, "permno": p.index, "p": p.to_numpy()}))
    ev4 = pd.concat(ev4)
    sp0 = pd.Series(sp0)
    d4 = dy.reindex(sp0.index)
    reg = sm.OLS(sp0, sm.add_constant(d4)).fit()
    # FOMC analogue: day-0 close-to-close 10-1 on the same sort vs dDGS2
    fo = {}
    for t in meets:
        if t not in dy.index or pd.isna(dy.get(t)):
            continue
        sig = k[k["date"] == t].dropna(subset=["avgD_prev"]).set_index("permno")["avgD_prev"]
        if len(sig) < 100:
            continue
        p = deciles(sig)
        i = days.get_indexer([t])[0]
        r0, w = R.iloc[i], ME.iloc[i - 1]
        fo[t] = (vw(r0.reindex(p[p == 10].index), w.reindex(p[p == 10].index))
                 - vw(r0.reindex(p[p == 1].index), w.reindex(p[p == 1].index))) * 100
    fo = pd.Series(fo)
    regf = sm.OLS(fo, sm.add_constant(dy.reindex(fo.index))).fit()
    sgn = -np.sign(d4).replace(0, np.nan)
    keep = sgn.dropna().index
    rows4 = drift_table(ev4[ev4["date"].isin(keep)], CL, ME, F, sign=sgn,
                        lab="signed by -sign(dDGS2)")
    md += ["## 4. Payrolls days (first Friday)", "",
           (f"{len(sp0)} first Fridays that traded. Deciles on avgD from the latest meeting; "
           "VW 10-1 close-to-close."), "",
           "| day 0 | slope of 10-1 (%) on dDGS2 (bp) | t | R2 | n |", "|---|---|---|---|---|",
           (f"| payrolls | {reg.params.iloc[1]:.3f} | {reg.tvalues.iloc[1]:.2f} | "
           f"{reg.rsquared:.2f} | {len(sp0)} |"),
           (f"| FOMC (same sort, daily) | {regf.params.iloc[1]:.3f} | "
           f"{regf.tvalues.iloc[1]:.2f} | {regf.rsquared:.2f} | {len(fo)} |"), "",
           "Drift after payrolls, days 1..h from the day-0 close, %:", "",
           "| sign | h | n | mean % | t | FF5+Mom alpha | t |", "|---|---|---|---|---|---|---|"]
    md += [f"| {r['test']} | {r['h']} | {r['n']} | {r['mean']:.2f} | {r['t']:.2f} | "
           f"{r['alpha']:.2f} | {r['t_alpha']:.2f} |" for r in rows4]
    md.append("")

    head = ["# Exploratory trades (not part of the locked results)", "",
            ("Generated by `scripts/17_explore_trades.py`. Four cheap checks of whether the Chen "
            "duration estimate earns any return; see the script docstring for the designs. "
            "Nothing here enters the paper or report."), ""]
    OUT.write_text("\n".join(head + md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
