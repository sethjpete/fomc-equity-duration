"""Equity yield-curve loadings at FOMC meetings (appendix extension, Seth 2026-12-04).

Question: is there a "curve" dimension in how industries react to FOMC news, separate from
the level (duration) dimension the main study measures? If so, a portfolio with no net
exposure to the rate level and positive exposure to the 2s10s slope is an equity steepener.

Per portfolio p and meeting t (all estimated with HC1 errors):

    r_pt = a_p + bL_p x (MPS_t x 0.01) + S_p x (dSlope_t x 0.01) + e_pt

- MPS_t: SF Fed monetary policy surprise (pp), as in the main study; D_L = -bL is the
  level duration (years) holding the slope change fixed.
- dSlope_t: day-0 change in DGS10 - DGS2 (pp), previous close to day-0 close (FRED
  constant-maturity yields, read about 3:30 pm ET). S_p is the slope loading: return per
  1 pp of steepening, x 0.01, in the same "years" units as duration. Daily yields mean the
  slope signal is a full-day change, not an intraday window around the statement.

Reliability of the slope loadings across portfolios uses the main study's three checks
(signal share, odd/even split-half with Spearman-Brown, permutation test). The permutation
test permutes the part of dSlope orthogonal to MPS across meetings, keeping MPS and the
cross-portfolio correlation of returns fixed.

Curve portfolio (real time): at each meeting t, using meetings before t only, estimate
(D_L, S) per industry and set the weights w to the cross-sectional residual of S on
[1, D_L], scaled to $1 long and $1 short. By construction sum(w) = 0 (dollar neutral),
w'D_L = 0 (level neutral in the past data) and w'S > 0 (long steepening).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fomcdur.stats.ols import ols

MIN_PAST = 24  # meetings before the first real-time portfolio (as the main trade)


# ---------------------------------------------------------------- signal

def slope_change(yields: pd.DataFrame, day0: pd.DatetimeIndex) -> pd.DataFrame:
    """Day-0 changes (pp) in DGS2, DGS10 and the slope DGS10 - DGS2, previous available
    close to the day-0 close. yields: daily DGS2 / DGS10 in percent."""
    y = yields[["DGS2", "DGS10"]].dropna().sort_index()
    y = y.assign(slope=y["DGS10"] - y["DGS2"])
    d = y.diff()
    out = d.reindex(pd.DatetimeIndex(day0))
    out.index.name = "event"
    return out.rename(columns={"DGS2": "d2y", "DGS10": "d10y", "slope": "dslope"})


def slope_after(yields: pd.DataFrame, day0: pd.DatetimeIndex, trading_days: pd.DatetimeIndex,
                h: int) -> pd.Series:
    """Slope change from the day-0 close to the close of trading day h (pp)."""
    y = yields[["DGS2", "DGS10"]].dropna().sort_index()
    sl = (y["DGS10"] - y["DGS2"]).reindex(trading_days).ffill()
    td = pd.DatetimeIndex(trading_days)
    pos = td.get_indexer(pd.DatetimeIndex(day0))
    vals = [sl.iloc[p + h] - sl.iloc[p] if 0 <= p and p + h < len(td) else np.nan
            for p in pos]
    return pd.Series(vals, index=pd.DatetimeIndex(day0), name=f"dslope 0c->{h}")


# ---------------------------------------------------------------- loadings

def loadings(r: pd.DataFrame, s: pd.Series, dslope: pd.Series, scale: float = 0.01
             ) -> pd.DataFrame:
    """Per portfolio: D_L (= -coef on MPS x scale), S (coef on dSlope x scale), HC1 se, n."""
    X = pd.DataFrame({"mps": s * scale, "slope": dslope * scale})
    rows = {}
    for p in r.columns:
        y = r[p].reindex(X.index)
        ok = y.notna() & X.notna().all(axis=1)
        if ok.sum() < 10:
            continue
        res = ols(y[ok], X[ok])
        rows[p] = {"D_L": -res.params["mps"], "se_L": res.bse["mps"],
                   "S": res.params["slope"], "se_S": res.bse["slope"],
                   "n": res.nobs, "r2": res.r2}
    out = pd.DataFrame(rows).T
    out["n"] = out["n"].astype(int)
    return out


def signal_share(b: pd.Series, se: pd.Series) -> float:
    """1 - mean(se^2) / var(b): share of cross-portfolio dispersion that is not noise."""
    return float(1 - (se**2).mean() / b.var(ddof=1))


def split_half(r: pd.DataFrame, s: pd.Series, dslope: pd.Series, col: str = "S",
               scale: float = 0.01) -> dict:
    """Correlation across portfolios of `col` on odd vs even meetings (chronological), and
    the Spearman-Brown full-sample reliability 2c / (1 + c)."""
    idx = s.sort_index().index
    halves = [idx[0::2], idx[1::2]]
    est = [loadings(r.reindex(h), s.reindex(h), dslope.reindex(h), scale)[col]
           for h in halves]
    a, b = est[0].align(est[1], join="inner")
    c = float(a.corr(b))
    return {"corr_odd_even": c, "spearman_brown": 2 * c / (1 + c),
            "rank_corr": float(a.rank().corr(b.rank())), "n_portfolios": len(a)}


def _t_last(R: np.ndarray, X: np.ndarray) -> np.ndarray:
    """HC1 t-stats of the last column of X (with a constant in X) for each column of R."""
    T, k = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    B = XtX_inv @ X.T @ R
    E = R - X @ B
    a = XtX_inv[-1] @ X.T  # row giving the last coefficient: b_last = a @ y
    var = (a[:, None] ** 2 * E**2).sum(axis=0) * T / (T - k)
    return B[-1] / np.sqrt(var)


def equal_slope_test(r: pd.DataFrame, r_mkt: pd.Series, s: pd.Series, dslope: pd.Series,
                     n_perm: int = 5000, seed: int = 0) -> dict:
    """Permutation test of H0: every portfolio has the market's slope loading.

    Uses r_p - r_mkt on meetings where all portfolios have returns, regressed on
    [1, MPS, z], z = dSlope residualized on [1, MPS]. Statistic: sum over portfolios of
    the squared HC1 t-stat on z. Null: permute z across meetings.
    """
    X = r.sub(r_mkt, axis=0)
    df = X.join(pd.DataFrame({"_s": s, "_d": dslope}), how="inner").dropna()
    R = df[X.columns].to_numpy(float)
    sv, dv = df["_s"].to_numpy(float), df["_d"].to_numpy(float)
    A = np.column_stack([np.ones_like(sv), sv])
    z = dv - A @ np.linalg.lstsq(A, dv, rcond=None)[0]
    stat = float((_t_last(R, np.column_stack([A, z])) ** 2).sum())
    rng = np.random.default_rng(seed)
    null = np.array([(_t_last(R, np.column_stack([A, rng.permutation(z)])) ** 2).sum()
                     for _ in range(n_perm)])
    return {"stat": stat, "df": R.shape[1], "null_mean": float(null.mean()),
            "p_perm": float((1 + (null >= stat).sum()) / (1 + n_perm)), "n_meetings": len(z)}


# ---------------------------------------------------------------- real-time portfolio

def curve_weights(L: pd.DataFrame) -> pd.Series:
    """Weights from loadings [D_L, S]: residual of S on [1, D_L] across portfolios, scaled to
    sum |w| = 2 ($1 long, $1 short). Zero net level loading and positive slope loading in
    the data the loadings came from."""
    L = L[["D_L", "S"]].dropna()
    A = np.column_stack([np.ones(len(L)), L["D_L"].to_numpy(float)])
    y = L["S"].to_numpy(float)
    w = y - A @ np.linalg.lstsq(A, y, rcond=None)[0]
    return pd.Series(2 * w / np.abs(w).sum(), index=L.index)


def realtime_weights(r: pd.DataFrame, s: pd.Series, dslope: pd.Series,
                     min_past: int = MIN_PAST, scale: float = 0.01) -> dict:
    """{meeting t: weights} from loadings on meetings strictly before t; portfolios need at
    least `min_past` past meetings with returns."""
    idx = s.dropna().index.intersection(dslope.dropna().index).sort_values()
    out = {}
    for i, t in enumerate(idx):
        if i < min_past:
            continue
        past = idx[:i]
        rp = r.reindex(past)
        rp = rp.loc[:, rp.notna().sum() >= min_past]
        L = loadings(rp, s.reindex(past), dslope.reindex(past), scale)
        out[t] = curve_weights(L)
    return out


def weighted_cumulative(cum: pd.DataFrame, weights: dict) -> pd.Series:
    """Portfolio cumulative return sum_p w_p cum_p, index (event, h). Missing portfolio
    returns get weight zero (the remaining weights are not rescaled)."""
    parts = []
    for t, w in weights.items():
        if t not in cum.index.get_level_values("event"):
            continue
        g = cum.xs(t, level="event", drop_level=False)
        w = w.reindex(g.columns).fillna(0.0)
        parts.append(g.fillna(0.0) @ w)
    return pd.concat(parts).sort_index().rename("curve")


def weighted_window(cum: pd.DataFrame, weights: dict, entry, h: int) -> pd.Series:
    """Per meeting: sum_p w_p R_p(entry -> h), with R from cumulative returns."""
    out = {}
    for t, w in weights.items():
        if t not in cum.index.get_level_values("event"):
            continue
        g = cum.xs(t, level="event")
        if entry not in g.index or h not in g.index:
            continue
        R = (1 + g.loc[h]) / (1 + g.loc[entry]) - 1
        out[t] = float((R.fillna(0.0) * w.reindex(R.index).fillna(0.0)).sum())
    return pd.Series(out).sort_index()


def position(dslope: pd.Series) -> pd.Series:
    """+1 (long the curve portfolio) if the curve steepened on day 0, -1 if it flattened,
    no trade if unchanged."""
    p = np.sign(dslope)
    return p.where(p != 0)
