"""Trade the duration spread after any large rate jump, not only FOMC days (Seth, 2026-12-02).

Idea: FOMC meetings identify which portfolios have long effective duration (they are clean
rate shocks). Use those loadings, estimated on past meetings only, to trade the
high-minus-low duration spread after every large daily move in Treasury yields, FOMC or not.

Pieces:
- Jump days: the daily change in DGS2 (or DGS10), pp. A day is a jump if |change| is above
  the 90th percentile of |change| over the previous 250 trading days (real time).
- Spreads: B/M 10-1 (VW deciles, NYSE breakpoints, ex financials and utilities, as in M4/M5)
  and an industry spread: equal-weighted top 10 minus bottom 10 FF49 industries by 40-minute
  FOMC duration estimated on meetings up to the latest one before the jump.
- Daily VW portfolio returns from CRSP, portfolios formed at the previous month end, weighted
  by the previous day's market equity.
- Calendar-time trade ("semi-continuous"): a jump on day j opens a position -sign(change_j)
  in the spread (long high duration after a fall in yields), entered at the day-j close and
  held over days j+1..j+H. On each day the position is the average sign of the open jumps
  (0 when none is open), so overlapping jumps do not double count. Daily returns are judged
  against FF5 + Mom with Newey-West errors.
- Transfer check: does the spread respond to yields on non-FOMC jump days the way FOMC
  meetings say it should? Slope of the jump-day spread return on -change x 0.01 (years).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fomcdur.stats.ols import ols

JUMP_Q = 0.90
JUMP_WINDOW = 250
JUMP_MIN_PERIODS = 120


def jump_days(dy: pd.Series, q: float = JUMP_Q, window: int = JUMP_WINDOW,
              min_periods: int = JUMP_MIN_PERIODS) -> pd.Series:
    """Daily yield changes on jump days: |dy| above the q-quantile of |dy| over the previous
    `window` days (the day itself excluded). Index = jump dates, values = dy (pp)."""
    dy = dy.dropna()
    thr = dy.abs().rolling(window, min_periods=min_periods).quantile(q).shift(1)
    return dy[dy.abs() > thr]


def daily_vw_returns(dsf: pd.DataFrame, monthly: pd.DataFrame, port: str) -> pd.DataFrame:
    """VW daily returns (dates x portfolios). Membership from the month end before the
    holding month; weight = the stock's market equity at the previous day's close (the
    month-end ME on the first day of a stock's month if the previous day is missing)."""
    d = dsf[["permno", "date", "ret", "prc", "shrout"]].copy()
    d = d.sort_values(["permno", "date"])
    me = d["prc"].abs() * d["shrout"]
    d["w"] = me.groupby(d["permno"]).shift(1)
    d["hold_month"] = d["date"] + pd.offsets.MonthEnd(0)
    m = monthly[["permno", "month", "me", port]].dropna()
    m = m.assign(hold_month=m["month"] + pd.offsets.MonthEnd(1))
    d = d.merge(m[["permno", "hold_month", "me", port]], on=["permno", "hold_month"])
    d["w"] = d["w"].fillna(d["me"])
    d = d.dropna(subset=["ret", "w"])
    d = d[d["w"] > 0]
    d["wr"] = d["w"] * d["ret"]
    g = d.groupby(["date", port])
    out = (g["wr"].sum() / g["w"].sum()).unstack(port).sort_index()
    out.columns = out.columns.astype(int)
    return out


def legs_after_meetings(r0: pd.DataFrame, s: pd.Series, n_leg: int = 10, min_past: int = 24,
                        scale: float = 0.01) -> dict:
    """{meeting t: (high list, low list)} using the 40-minute returns of meetings up to and
    including t (all known by the day-t close). Applies to jumps from t until the next
    meeting."""
    from fomcdur.replication.duration import event_duration

    s = s.sort_index()
    out = {}
    for i, t in enumerate(s.index):
        if i + 1 < min_past:
            continue
        past = s.index[: i + 1]
        D = {}
        for p in r0.columns:
            y = r0[p].reindex(past)
            ok = y.notna()
            if ok.sum() >= min_past:
                D[p] = event_duration(y[ok], s[past][ok], scale)["D"]
        D = pd.Series(D).sort_values()
        if len(D) >= 2 * n_leg:
            out[t] = (list(D.index[-n_leg:]), list(D.index[:n_leg]))
    return out


def industry_spread(daily: pd.DataFrame, legs: dict) -> pd.Series:
    """Daily EW(high legs) - EW(low legs), with legs from the latest meeting strictly
    before the day (a position opened at the day-0 close uses that day's legs)."""
    meets = pd.DatetimeIndex(sorted(legs))
    pos = meets.searchsorted(daily.index, side="left") - 1  # last meeting < day
    out = pd.Series(np.nan, index=daily.index)
    for k, t in enumerate(meets):
        days = daily.index[pos == k]
        if len(days):
            hi, lo = legs[t]
            out[days] = daily.loc[days, hi].mean(axis=1) - daily.loc[days, lo].mean(axis=1)
    return out.dropna()


def positions(jumps: pd.Series, days: pd.DatetimeIndex, hold: int) -> pd.Series:
    """Calendar-time position on each trading day: average of -sign(dy_j) over jumps j
    with the day in j+1..j+hold (trading days); 0 when no jump is open."""
    days = pd.DatetimeIndex(days).sort_values()
    sig = pd.Series(0.0, index=days)
    cnt = pd.Series(0.0, index=days)
    loc = days.get_indexer(jumps.index)
    for p, v in zip(loc, -np.sign(jumps.to_numpy())):
        if p < 0 or v == 0:
            continue
        sl = slice(p + 1, min(p + 1 + hold, len(days)))
        sig.iloc[sl] += v
        cnt.iloc[sl] += 1
    return (sig / cnt.where(cnt > 0)).fillna(0.0)


def calendar_stats(r: pd.Series, active: pd.Series, fac: pd.DataFrame, lags: int) -> dict:
    """Daily strategy returns over the whole sample (0 on inactive days). Mean and alpha
    are annualized (252 days), with Newey-West t-stats."""
    r = r.dropna()
    one = pd.Series(1.0, index=r.index, name="one")
    m = ols(r, one.to_frame(), add_const=False, hac_lags=lags)
    a = ols(r, fac.reindex(r.index), hac_lags=lags)
    sd = r.std(ddof=1)
    return {"days open %": 100 * active.reindex(r.index).mean(),
            "mean % ann.": 100 * 252 * r.mean(), "t": m.tvalues["one"],
            "Sharpe": r.mean() / sd * np.sqrt(252) if sd > 0 else np.nan,
            "alpha % ann.": 100 * 252 * a.params["const"], "alpha t": a.tvalues["const"]}


def transfer_duration(spread: pd.Series, dy: pd.Series, scale: float = 0.01,
                      mkt: pd.Series | None = None) -> dict:
    """Implied duration of the spread on the given days: minus the slope of its return on
    the yield change x scale (HC1). With `mkt`, also the slope holding the market return
    fixed ("D | mkt"), which strips out the spread's market beta."""
    df = pd.concat([spread.rename("r"), (-dy * scale).rename("x")], axis=1).dropna()
    res = ols(df["r"], df[["x"]])
    out = {"n": res.nobs, "D": res.params["x"], "se": res.bse["x"], "r2": res.r2}
    if mkt is not None:
        df = df.join(mkt.rename("m")).dropna()
        rc = ols(df["r"], df[["x", "m"]])
        out.update({"D | mkt": rc.params["x"], "se | mkt": rc.bse["x"]})
    return out
