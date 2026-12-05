"""Exploratory: market-adjusted FOMC duration per stock, EWMA over past meetings.

NOT part of the locked results (Seth, 2026-12-05). Idea: add the market as a co-regressor so
duration is the response to the surprise beyond beta, then smooth over meetings to beat the
single-meeting noise.

- Per meeting t, stock i: abnormal 40-minute return ab = r_i - beta_i * r_M, where beta_i is
  the Chen beta (100 beta portfolios, prior year of daily returns) and r_M the VW 40-minute
  market return of the estimation universe (= der_m / 0.514 in chen_ext_D).
- Duration = minus the exponentially weighted regression slope of ab on the MPS surprise
  over meetings up to t (half-life 8 meetings, at least 8 meetings observed):
      D_i,t = - sum_s w_s ab_i,s MPS_s / sum_s w_s MPS_s^2,  w_s = 0.5 ** ((t - s) / 8)
  This weights each meeting by its surprise, so near-zero surprises cannot blow it up.
- Persistence: cross-sectional rank correlation of D_i,t-1 (meetings before t) with the next
  meeting's realized response -ab_i,t * MPS_t, against the same for a single meeting.
- Returns: deciles on D_i,t after each meeting, VW next calendar month (as Chen's Table 2),
  and held every month (sort at the latest meeting); 10-1 raw, CAPM and FF5+Mom alphas,
  HAC(6).

Part 2 (Seth, 2026-12-05: "use Chen's and market beta, fit Chen, add it as a feature"):
- Chen D fitted per stock as an EWMA regression of Chen's own equation over past meetings,
      r_i,s = (D_i / 9.75) * den_i,s,  den = beta * dER_M + (1 - beta) * dRf,
      D_i,t = 9.75 * sum_s w_s r_i,s den_i,s / sum_s w_s den_i,s^2   (half-life 8, >= 8 obs),
  plus the plain EWMA of Chen's trimmed per-meeting D as a check.
- Fama-MacBeth: each month, cross-sectional OLS of the stock's excess return (%) on market
  beta (Chen's beta) and Chen D (cross-sectional rank scaled to [0, 1], so the slope is a
  top-minus-bottom return), with and without log size; features from the latest meeting
  before the month. HAC(6) t-stats on the monthly slopes.

Universe: non-micro stocks in data/processed/chen_ext_D.parquet (no Chen [1, 300] trim, which
is specific to his ratio). Run: python scripts/19_ewma_duration.py
Writes results/tables/explore_ewma_duration.md.
"""

from __future__ import annotations

import importlib.util
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

from fomcdur.config import PROCESSED
from fomcdur.data import french, taq

warnings.filterwarnings("ignore")
_spec = importlib.util.spec_from_file_location(
    "s18", Path(__file__).with_name("18_explore_portfolios.py"))
s18 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s18)

HALF_LIFE = 8
MIN_OBS = 8
OUT = s18.TABLES / "explore_ewma_duration.md"


def ewma_duration(ab: pd.DataFrame, mps: pd.Series, half_life: float = HALF_LIFE,
                  min_obs: int = MIN_OBS) -> pd.DataFrame:
    """meetings x stocks: D using meetings up to and including each row."""
    lam = 0.5 ** (1 / half_life)
    num = np.zeros(ab.shape[1])
    den = np.zeros(ab.shape[1])
    cnt = np.zeros(ab.shape[1])
    out = np.full(ab.shape, np.nan)
    a = ab.to_numpy(float)
    for i, m in enumerate(mps.reindex(ab.index).to_numpy(float)):
        obs = np.isfinite(a[i]) & np.isfinite(m)
        num = lam * num + np.where(obs, a[i] * m, 0.0)
        den = lam * den + np.where(obs, m * m, 0.0)
        cnt = cnt + obs
        ok = (cnt >= min_obs) & (den > 0)
        out[i, ok] = -num[ok] / den[ok]
    return pd.DataFrame(out, index=ab.index, columns=ab.columns)


def rank_corr(a: pd.DataFrame, b: pd.DataFrame) -> pd.Series:
    out = {}
    for t in a.index.intersection(b.index):
        x, y = a.loc[t], b.loc[t]
        ok = x.notna() & y.notna()
        if ok.sum() > 50:
            out[t] = x[ok].rank().corr(y[ok].rank())
    return pd.Series(out)


def spread_stats(s: pd.Series, fm: pd.DataFrame, lab: str) -> dict:
    s = s.dropna()
    X = fm.reindex(s.index) * 100
    m, t, n = s18.tstat(s, hac=6)
    c, tc, _ = s18.tstat(s, X[["Mkt_RF"]], hac=6)
    a, ta, _ = s18.tstat(s, X[s18.FAC], hac=6)
    return {"design": lab, "n": n, "raw": m, "t": t, "capm": c, "t_capm": tc,
            "ff5mom": a, "t_ff5mom": ta}


def ewma_slope(y: pd.DataFrame, x: pd.DataFrame, half_life: float = HALF_LIFE,
               min_obs: int = MIN_OBS) -> pd.DataFrame:
    """meetings x stocks: EWMA no-intercept slope of y on x, meetings up to each row."""
    lam = 0.5 ** (1 / half_life)
    Y, X = y.to_numpy(float), x.reindex_like(y).to_numpy(float)
    num, den, cnt = (np.zeros(Y.shape[1]) for _ in range(3))
    out = np.full(Y.shape, np.nan)
    for i in range(len(Y)):
        obs = np.isfinite(Y[i]) & np.isfinite(X[i])
        num = lam * num + np.where(obs, Y[i] * X[i], 0.0)
        den = lam * den + np.where(obs, X[i] ** 2, 0.0)
        cnt = cnt + obs
        ok = (cnt >= min_obs) & (den > 0)
        out[i, ok] = num[ok] / den[ok]
    return pd.DataFrame(out, index=y.index, columns=y.columns)


def fama_macbeth(e: pd.DataFrame, mps: pd.Series, R, ME, F) -> list[str]:
    r40 = e.pivot_table(index="date", columns="permno", values="ret").sort_index()
    den = e.pivot_table(index="date", columns="permno", values="denom").reindex(r40.index)
    beta = e.pivot_table(index="date", columns="permno", values="beta").reindex(r40.index)
    kept = e[e["kept"].fillna(False).astype(bool)]
    dk = kept.pivot_table(index="date", columns="permno", values="D").reindex(r40.index)
    feats = {"Chen D (EWMA fit)": 9.75 * ewma_slope(r40, den),
             "Chen D (EWMA of trimmed D)": dk.ewm(halflife=HALF_LIFE, min_periods=4).mean()}
    LR = np.log1p(R.fillna(0)).groupby(R.index.to_period("M")).sum()
    mr = np.expm1(LR) * 100
    rf = F["RF"].groupby(F.index.to_period("M")).apply(lambda x: (1 + x).prod() - 1) * 100
    mends = R.groupby(R.index.to_period("M")).apply(lambda x: x.index.max())
    meets = r40.index
    out = ["", "## Fama-MacBeth: monthly excess return on market beta and Chen D", "",
           ("Each month, OLS across stocks (equal-weighted); Chen D enters as its "
           "cross-sectional rank in [0, 1], so its slope is roughly a top-minus-bottom return "
           "in %/month. Mean monthly slopes, HAC(6) t in parentheses."), "",
           "| model | months | avg stocks | intercept | beta | Chen D | log size |",
           "|---|---|---|---|---|---|---|"]
    for name, Dm in feats.items():
        for with_size in (False, True):
            coefs, nstk = [], []
            for per in mr.index:
                if per > pd.Period("2023-12", "M"):
                    continue
                prior = meets[meets < per.start_time]
                prev = mends.get(per - 1)
                if len(prior) == 0 or prev is None:
                    continue
                t = prior[-1]
                X = pd.DataFrame({"beta": beta.loc[t], "D": Dm.loc[t]})
                if with_size:
                    X["size"] = np.log(ME.loc[prev].reindex(X.index))
                X["y"] = mr.loc[per].reindex(X.index) - rf.get(per, 0.0)
                X = X.replace([np.inf, -np.inf], np.nan).dropna()
                if len(X) < 200:
                    continue
                X["D"] = X["D"].rank(pct=True)
                b = sm.OLS(X["y"], sm.add_constant(X.drop(columns="y"))).fit().params
                coefs.append(b.rename(per))
                nstk.append(len(X))
            C = pd.DataFrame(coefs)
            cell = {}
            for c in ("const", "beta", "D", "size"):
                if c in C:
                    m, tt, _ = s18.tstat(C[c], hac=6)
                    cell[c] = f"{m:.2f} ({tt:.2f})"
                else:
                    cell[c] = ""
            lab = name + (" + size" if with_size else "")
            out.append(f"| {lab} | {len(C)} | {np.mean(nstk):.0f} | {cell['const']} | "
                       f"{cell['beta']} | {cell['D']} | {cell['size']} |")
    out.append("")
    return out


def main() -> None:
    e = pd.read_parquet(PROCESSED / "chen_ext_D.parquet")
    e["date"] = pd.to_datetime(e["date"])
    e = e[~e["micro"].fillna(True).astype(bool)].copy()
    rm = (e.groupby("date")["der_m"].first() / 0.514).rename("rm")
    e = e.join(rm, on="date")
    e["ab"] = e["ret"] - e["beta"] * e["rm"]
    mps = taq.fomc_meetings().set_index("day0")["mps"]
    AB = e.pivot_table(index="date", columns="permno", values="ab").sort_index()
    BETA = e.pivot_table(index="date", columns="permno", values="beta").reindex(AB.index)
    MEm = e.pivot_table(index="date", columns="permno", values="me").reindex(AB.index)
    D = ewma_duration(AB, mps)
    realized = -AB.mul(mps.reindex(AB.index), axis=0)

    # persistence
    pred_ewma = rank_corr(D.shift(1), realized)
    pred_one = rank_corr(realized.shift(1), realized)
    auto = rank_corr(D.shift(1), D)
    big = mps.reindex(AB.index).abs()
    big = big[big >= big.quantile(2 / 3)].index
    md = ["# Market-adjusted EWMA FOMC duration (exploratory, not part of the locked results)",
          "", ("Generated by `scripts/19_ewma_duration.py`; see its docstring. D = minus the "
          f"EWMA (half-life {HALF_LIFE} meetings) regression slope of the beta-adjusted "
          "40-minute return on MPS."), "",
          "## Persistence", "",
          ("Mean cross-sectional rank correlation with the next meeting's realized response "
          "(-abnormal return x MPS):"), "",
          "| predictor | all meetings | top third abs(MPS) |", "|---|---|---|",
          (f"| single previous meeting | {pred_one.mean():.3f} | "
          f"{pred_one.reindex(big).mean():.3f} |"),
          (f"| EWMA D (meetings before) | {pred_ewma.mean():.3f} "
          f"(t {pred_ewma.mean() / pred_ewma.std() * np.sqrt(len(pred_ewma)):.1f}) | "
          f"{pred_ewma.reindex(big).mean():.3f} |"), "",
          (f"EWMA D rank correlation from one meeting to the next: {auto.mean():.2f} "
          "(mechanically high: consecutive EWMAs share most of their meetings)."), ""]

    # returns: next-month and every-month
    R, _P, ME = s18.crsp(AB.columns)
    LR = np.log1p(R.fillna(0)).groupby(R.index.to_period("M")).sum()
    mr = np.expm1(LR)
    F = french.load_factors()
    F.index = pd.to_datetime(F.index)
    fm = (1 + F[s18.FAC]).groupby(F.index.to_period("M")).prod() - 1
    mends = R.groupby(R.index.to_period("M")).apply(lambda x: x.index.max())

    def dec(t):
        d = D.loc[t].dropna()
        return pd.qcut(d.rank(method="first"), 10, labels=False) + 1 if len(d) > 200 else None

    nxt, bet, dmean = {}, {}, {}
    for t in D.index:
        p = dec(t)
        per = t.to_period("M") + 1
        if p is None or per not in mr.index or per > pd.Period("2023-12", "M"):
            continue
        w = MEm.loc[t]
        r = {q: s18.vw(mr.loc[per].reindex(p.index[p == q]), w.reindex(p.index[p == q]))
             for q in range(1, 11)}
        nxt[per] = pd.Series(r) * 100
        bet[t] = BETA.loc[t].groupby(p).mean()
        dmean[t] = D.loc[t].groupby(p).median()
    NX = pd.DataFrame(nxt).T
    every = {}
    for per in mr.index:
        if per > pd.Period("2023-12", "M"):
            continue
        prior = [t for t in D.index if t < per.start_time]
        prev = mends.get(per - 1)
        if not prior or prev is None:
            continue
        p = dec(prior[-1])
        if p is None:
            continue
        w = ME.loc[prev]
        every[per] = (s18.vw(mr.loc[per].reindex(p.index[p == 10]), w.reindex(p.index[p == 10]))
                      - s18.vw(mr.loc[per].reindex(p.index[p == 1]),
                               w.reindex(p.index[p == 1]))) * 100
    EV = pd.Series(every)
    rows = [spread_stats(NX[10] - NX[1], fm, "next calendar month after each meeting"),
            spread_stats(EV, fm, "every month, sort at latest meeting")]
    for lab, lo, hi in [("2003-2009", 2003, 2009), ("2010-2016", 2010, 2016),
                        ("2017-2023", 2017, 2023)]:
        s = EV[(EV.index.year >= lo) & (EV.index.year <= hi)]
        rows.append(spread_stats(s, fm, f"every month, {lab}"))
    md += ["## Decile 10 minus decile 1, VW, %/month", "",
           "| design | months | raw | t | CAPM alpha | t | FF5+Mom alpha | t |",
           "|---|---|---|---|---|---|---|---|"]
    md += [f"| {r['design']} | {r['n']} | {r['raw']:.2f} | {r['t']:.2f} | {r['capm']:.2f} | "
           f"{r['t_capm']:.2f} | {r['ff5mom']:.2f} | {r['t_ff5mom']:.2f} |" for r in rows]
    b, dm = pd.DataFrame(bet).T.mean(), pd.DataFrame(dmean).T.mean()
    md += ["", ("By decile (averages over meetings): median D and mean beta, to check the sort is "
           "not a beta sort."), "",
           "| decile | " + " | ".join(str(q) for q in range(1, 11)) + " |",
           "|---" * 11 + "|",
           "| median D | " + " | ".join(f"{dm[q]:.2f}" for q in range(1, 11)) + " |",
           "| mean beta | " + " | ".join(f"{b[q]:.2f}" for q in range(1, 11)) + " |",
           "| next-month VW % | " + " | ".join(f"{NX[q].mean():.2f}" for q in range(1, 11))
           + " |", ""]
    md += fama_macbeth(e, mps, R, ME, F)
    OUT.write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
