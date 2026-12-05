"""Exploratory: four cheap trades on the Chen duration, on FF49 industry portfolios.

NOT part of the locked results. Why: a single stock's Chen D is ~90% noise (rank
autocorrelation across meetings 0.09; Chen's own posted D 0.07), while industry averages
persist. So each test here sorts the FF49 industries (ex financials and utilities) on their
real-time Chen D: the mean of the industry's VW Chen D over all earlier meetings (at least
24, as in the main trade, `chen_extended.realtime_mean`). Legs = top 10 and bottom 10
industries, each leg the equal-weighted mean of the industries' VW returns.

1. Standing characteristic: monthly, every month, sort at the latest meeting.
2. Pre-FOMC drift (day-(-1) close to s-30 midpoint), hi - lo.
3. Underreaction: industry residual = VW actual (s-30 to day-0 close) minus real-time
   industry D x the industry's VW Chen denominator / 9.75; sort industries on the residual,
   drift = low-residual leg minus high-residual leg, days 1..h.
4. Payrolls days: day-0 slope of hi - lo on dDGS2 (FOMC analogue alongside), drift days 1..h
   signed by -sign(dDGS2).
Section 0 reports how persistent stock and industry D are from one meeting to the next.
Full record of everything tried: memo https://claude.ai/artifact/Wcaa5HiK8KvhSMWSUHe8pS

Run: python scripts/18_explore_portfolios.py  (or `make explore`)
Writes results/tables/explore_portfolios.md.
"""

from __future__ import annotations

import argparse
import itertools
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm

from fomcdur.config import PROCESSED, raw_dir
from fomcdur.data import chen, fred, french, taq
from fomcdur.extension.chen_extended import realtime_mean
from fomcdur.replication.chen_compare import is_fin_util
from fomcdur.replication.intraday import MAX_ABS_RET, match_permno

warnings.filterwarnings("ignore")
NLAG = 4
HS = (1, 5, 10, 20)
FAC = ["Mkt_RF", "SMB", "HML", "RMW", "CMA", "Mom"]

TABLES = PROCESSED.parent.parent / "results" / "tables"
SIGNALS = ("expanding", "roll8", "roll16", "ewm8")


def realtime_signal(pe: pd.DataFrame, kind: str, min_past: int = 24) -> dict:
    """{t: industry D from meetings strictly before t}. Every variant starts at the same
    meeting (after `min_past`) so samples match. expanding = all past meetings (the main
    trade's rule); rollN = last N meetings (at least N/2 present); ewm8 = exponentially
    weighted, half-life 8 meetings."""
    if kind == "expanding":
        return realtime_mean(pe, min_past)
    pe = pe.sort_index()
    out = {}
    for i, t in enumerate(pe.index):
        if i < min_past:
            continue
        past = pe.iloc[:i]
        if kind.startswith("roll"):
            n = int(kind[4:])
            w = past.tail(n)
            out[t] = w.mean()[w.notna().sum() >= n // 2]
        else:
            ok = past.notna().sum() >= 8
            out[t] = past.ewm(halflife=int(kind[3:])).mean().iloc[-1][ok]
    return out
NLEG = 10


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


def persistence(df: pd.DataFrame, col: str = "D", by: str = "date") -> float:
    """Spearman correlation of a stock's within-meeting rank with its rank at the next meeting."""
    d = df.dropna(subset=[col]).copy()
    d["r"] = d.groupby(by)[col].rank(pct=True)
    ev = np.sort(d[by].unique())
    nxt = dict(itertools.pairwise(ev))
    d2 = d.assign(**{by: d[by].map(nxt)})[["permno", by, "r"]].rename(columns={"r": "rl"})
    m = d.merge(d2, on=["permno", by])
    return float(m[["r", "rl"]].corr(method="spearman").iloc[0, 1])


def sic_wide(permnos) -> pd.DataFrame:
    parts = []
    for y in range(2003, 2025):
        f = raw_dir("crsp") / f"dsf_{y}.parquet"
        if f.exists():
            d = pd.read_parquet(f, columns=["permno", "date", "siccd"])
            d = d[d["permno"].isin(permnos)]
            d["date"] = pd.to_datetime(d["date"])
            parts.append(d)
    d = pd.concat(parts)
    d["siccd"] = pd.to_numeric(d["siccd"], errors="coerce")
    return d.pivot_table(index="date", columns="permno", values="siccd")


def industries(sic: pd.Series) -> pd.Series:
    sic = sic.dropna()
    ind = french.assign_ff49(sic).astype(float)
    ind[is_fin_util(sic)] = np.nan
    return ind.dropna()


def leg_return(x: pd.Series, w: pd.Series, ind: pd.Series, inds) -> float:
    """EW mean over `inds` of each industry's VW return of x."""
    vals = []
    for i in inds:
        pm = ind.index[ind == i]
        v = vw(x.reindex(pm), w.reindex(pm))
        if np.isfinite(v):
            vals.append(v)
    return float(np.mean(vals)) if vals else np.nan


def spread(x, w, ind, hi, lo) -> float:
    return leg_return(x, w, ind, hi) - leg_return(x, w, ind, lo)


def drift(events: dict, CL, ME, F, sign: pd.Series, lab: str) -> list[dict]:
    """events: {t: (ind Series, hi industries, lo industries)}; hi - lo times sign[t]."""
    rows = []
    for h in HS:
        sp, fx = {}, {}
        for t, (ind, hi, lo) in events.items():
            c = cum_after(CL, t, h)
            if c is None or pd.isna(sign.get(t)):
                continue
            sp[t] = sign[t] * spread(c, ME.loc[t], ind, hi, lo) * 100
            fx[t] = sign[t] * fac_cum(F, t, h) * 100
        sp, fx = pd.Series(sp), pd.DataFrame(fx).T
        m, tr, n = tstat(sp)
        a, ta, _ = tstat(sp, fx)
        rows.append({"test": lab, "h": h, "n": n, "mean": m, "t": tr, "alpha": a, "t_alpha": ta})
    return rows


def rows_md(rows):
    return [f"| {r['test']} | {r['h']} | {r['n']} | {r['mean']:.2f} | {r['t']:.2f} | "
            f"{r['alpha']:.2f} | {r['t_alpha']:.2f} |" for r in rows]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--signal", choices=SIGNALS, default="expanding")
    kind = ap.parse_args().signal
    out_path = TABLES / ("explore_portfolios.md" if kind == "expanding"
                         else f"explore_portfolios_{kind}.md")
    k = universe()
    permnos = k["permno"].unique()
    R, P, ME = crsp(permnos)
    SIC = sic_wide(permnos).reindex(R.index).ffill()
    CL = np.log1p(R.fillna(0)).cumsum()
    F = french.load_factors()
    F.index = pd.to_datetime(F.index)
    F = F[FAC].reindex(CL.index).fillna(0)
    days = CL.index
    np.sort(k["date"].unique())

    def ind_at(t) -> pd.Series:
        return industries(SIC.loc[t])

    # industry Chen D per meeting (VW over kept stocks) and its VW denominator
    pe, pden = {}, {}
    for t, g in k.groupby("date"):
        ind = ind_at(t)
        g = g[g["permno"].isin(ind.index)].assign(ind=g["permno"].map(ind))
        pe[t] = g.groupby("ind").apply(lambda x: vw(x["D"], x["me"]))
        pden[t] = g.groupby("ind").apply(lambda x: vw(x["denom"], x["me"]))
    pe, pden = pd.DataFrame(pe).T.sort_index(), pd.DataFrame(pden).T.sort_index()
    rt = realtime_signal(pe, kind)  # {t: Series} from meetings strictly before t

    def legs(sig: pd.Series):
        sig = sig.dropna().sort_values()
        return list(sig.index[-NLEG:]), list(sig.index[:NLEG])

    # persistence of industry D
    rk = pe.rank(axis=1, pct=True)
    pers = pd.Series({t: rk.loc[t].corr(rk.shift(1).loc[t], method="spearman")
                      for t in rk.index[1:]}).mean()
    nxt = pd.Series({t: pe.loc[t].corr(rt[t]) for t in rt}).mean()
    cp = chen.load("table2").rename(columns={"eventdate": "date", "duration": "D"})
    p_ours, p_chen = persistence(k), persistence(cp)
    md = ["## 0. Is duration persistent?", "",
          (f"Stock rank correlation from one meeting to the next: ours {p_ours:.2f}, Chen's "
           f"posted D (his own VAR) {p_chen:.2f}, so a single meeting's stock D is ~90% noise "
           "and the dER_M term is not the cause."), "",
          (f"Rank correlation of industry Chen D from one meeting to the next: {pers:.2f}. "
          f"Correlation of the real-time industry D (mean of all earlier "
          f"meetings) with the next meeting's D: {nxt:.2f}."), ""]

    # ---- 1. monthly characteristic ---------------------------------------------------
    rtd = pd.Series(rt)
    mends = R.groupby(R.index.to_period("M")).apply(lambda x: x.index.max())
    LR = np.log1p(R.fillna(0)).groupby(R.index.to_period("M")).sum()
    m1 = {}
    for per in LR.index:
        if per > pd.Period("2023-12", "M"):
            continue
        prior = [t for t in rtd.index if t < per.start_time]
        prev = mends.get(per - 1)
        if not prior or prev is None:
            continue
        hi, lo = legs(rtd[prior[-1]])
        m1[per] = spread(np.expm1(LR.loc[per]), ME.loc[prev], ind_at(prev), hi, lo) * 100
    s1 = pd.Series(m1)
    fm = (1 + F).groupby(F.index.to_period("M")).prod() - 1
    mm, tm, n = tstat(s1, hac=6)
    a, ta, _ = tstat(s1, fm.reindex(s1.index) * 100, hac=6)
    md += ["## 1. Duration as a standing characteristic (monthly, every month)", "",
           (f"Top 10 minus bottom 10 industries on real-time D. {n} months "
           f"({s1.index.min()} to {s1.index.max()})."), "",
           "| spread | mean %/mo | t (HAC6) | FF5+Mom alpha | t |", "|---|---|---|---|---|",
           f"| hi-lo | {mm:.2f} | {tm:.2f} | {a:.2f} | {ta:.2f} |", ""]

    # ---- 2. pre-FOMC drift and 3. underreaction (need TAQ anchors) -------------------
    anc = match_permno(taq.load_nbbo(), taq.load_link())
    anc = anc[anc["mid_pre"].astype(float) > 0]
    pre_sp, mkt, ev3 = {}, {}, {}
    for t, g in anc.groupby("date"):
        i = days.get_indexer([t])[0]
        if i <= 0:
            continue
        pm = g["permno"].to_numpy()
        mid = pd.Series(g["mid_pre"].astype(float).to_numpy(), index=pm)
        pre = mid / P.iloc[i - 1].reindex(pm) - 1
        c0 = P.iloc[i].reindex(pm) / mid - 1
        pre = pre[pre.abs() <= MAX_ABS_RET]
        c0 = c0[c0.abs() <= MAX_ABS_RET]
        w = ME.iloc[i - 1]
        ind = ind_at(t)
        mkt[t] = vw(pre, w.reindex(pre.index)) * 1e4
        if t not in rt:
            continue
        hi, lo = legs(rt[t])
        pre_sp[t] = spread(pre, w, ind, hi, lo) * 1e4
        act = pd.Series({j: vw(c0.reindex(ind.index[ind == j]),
                                   w.reindex(ind.index[ind == j])) for j in rt[t].index})
        res = (act - rt[t] * pden.loc[t].reindex(rt[t].index) / 9.75).dropna()
        hi3, lo3 = legs(res)
        ev3[t] = (ind, lo3, hi3)  # long low residual, short high residual
    s2, mkt = pd.Series(pre_sp), pd.Series(mkt)
    x2, t2, n2 = tstat(s2)
    xm, tmk, _nm = tstat(mkt.reindex(s2.index))
    md += ["## 2. Pre-FOMC drift by industry duration", "",
           f"Day-(-1) close to 30 min before the statement, bp. {n2} meetings.", "",
           "| | mean bp | t |", "|---|---|---|",
           f"| market (VW, same meetings) | {xm:.1f} | {tmk:.2f} |",
           f"| hi-lo industries | {x2:.1f} | {t2:.2f} |", ""]

    ones = pd.Series(1.0, index=list(ev3))
    rows3 = drift(ev3, CL, ME, F, ones, "all meetings")
    mps = taq.fomc_meetings().set_index("day0")["mps"].reindex(list(ev3))
    big = mps.abs() >= mps.abs().quantile(2 / 3)
    rows3 += drift({t: v for t, v in ev3.items() if big.get(t, False)}, CL, ME, F, ones,
                   "top third |surprise|")
    md += ["## 3. Underreaction: drift after the industry day-0 residual", "",
           ("Low-residual 10 industries minus high-residual 10, cumulative from the day-0 "
           "close, %."), "",
           "| sample | h | n | mean % | t | FF5+Mom alpha | t |", "|---|---|---|---|---|---|---|"]
    md += rows_md(rows3) + [""]

    # ---- 5. main post-FOMC drift trade, for comparison --------------------------------
    ev5 = {t: (ev3[t][0], *legs(rt[t])) for t in ev3}
    sg5 = -np.sign(mps).replace(0, np.nan)
    rows5 = drift(ev5, CL, ME, F, sg5, "hi-lo x -sign(MPS)")
    md += ["## 5. Post-FOMC drift (the main trade's design)", "",
           ("Hi-lo industries, long after easing, short after tightening; cumulative from the "
           "day-0 close, %."), "",
           "| sign | h | n | mean % | t | FF5+Mom alpha | t |", "|---|---|---|---|---|---|---|"]
    md += rows_md(rows5) + [""]

    # ---- 4. payrolls -----------------------------------------------------------------
    y2 = fred.load(("DGS2",))["DGS2"].dropna()
    y2.index = pd.to_datetime(y2.index)
    dy = y2.diff() * 100
    fr = [d for d in pd.date_range("2003-10-01", "2023-12-31", freq="WOM-1FRI")
          if d in days and pd.notna(dy.get(d))]

    def day0(dates):
        sp, ev = {}, {}
        for t in dates:
            prior = [m for m in rtd.index if m <= t]
            if not prior:
                continue
            sig = rt[t] if t in rt else rtd[prior[-1]]
            hi, lo = legs(sig)
            i = days.get_indexer([t])[0]
            ind = ind_at(t)
            sp[t] = spread(R.iloc[i], ME.iloc[i - 1], ind, hi, lo) * 100
            ev[t] = (ind, hi, lo)
        return pd.Series(sp), ev

    sp4, ev4 = day0(fr)
    spf, _ = day0([t for t in rt if pd.notna(dy.get(t))])
    reg = sm.OLS(sp4, sm.add_constant(dy.reindex(sp4.index))).fit()
    regf = sm.OLS(spf, sm.add_constant(dy.reindex(spf.index))).fit()
    sgn = -np.sign(dy.reindex(sp4.index)).replace(0, np.nan)
    rows4 = drift(ev4, CL, ME, F, sgn, "signed by -sign(dDGS2)")
    md += ["## 4. Payrolls days (first Friday)", "",
           "Hi-lo industries on real-time D, close-to-close.", "",
           "| day 0 | slope (%) on dDGS2 (bp) | t | R2 | n |", "|---|---|---|---|---|",
           (f"| payrolls | {reg.params.iloc[1]:.4f} | {reg.tvalues.iloc[1]:.2f} | "
           f"{reg.rsquared:.2f} | {len(sp4)} |"),
           (f"| FOMC (same sort) | {regf.params.iloc[1]:.4f} | {regf.tvalues.iloc[1]:.2f} | "
           f"{regf.rsquared:.2f} | {len(spf)} |"), "",
           "Drift after payrolls, days 1..h from the day-0 close, %:", "",
           "| sign | h | n | mean % | t | FF5+Mom alpha | t |", "|---|---|---|---|---|---|---|"]
    md += rows_md(rows4) + [""]

    head = ["# Exploratory trades on industry portfolios (not part of the locked results)",
            "", (f"Generated by `scripts/18_explore_portfolios.py --signal {kind}`; see its "
            "docstring."), ""]
    out_path.write_text("\n".join(head + md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
