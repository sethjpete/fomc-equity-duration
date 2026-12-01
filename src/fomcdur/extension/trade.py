"""M5: one post-FOMC trade in the B/M 10-1 spread (simplified plan, Seth 2026-12-01).

After each scheduled meeting, enter at the day-0 close (the surprise is known by then) and
hold the high-minus-low B/M spread to the close of day h, long after an easing surprise
(MPS < 0) and short after a tightening one (MPS > 0). The spread's duration is positive and
builds after the announcement (M4), so this bets on the post-announcement drift only; the
40-minute and same-afternoon reaction is not captured.

    r_t = -sign(MPS_t) x [ (1 + R_hi(0c -> h)) - (1 + R_lo(0c -> h)) ]

where R(0c -> h) = (1 + R(anchor -> h)) / (1 + R(anchor -> 0c)) - 1 from the M4 cumulative
returns. Judged against FF5 + momentum compounded over the same days 1..h.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fomcdur.stats.ols import ols


def post_close_return(cum: pd.Series, h: int, close0: int) -> pd.Series:
    """Return from the day-0 close to the close of day h, by event. cum: index (event, h)."""
    a = cum.xs(close0, level="h")
    b = cum.xs(h, level="h")
    return ((1 + b) / (1 + a) - 1).dropna()


def trade_returns(hi: pd.Series, lo: pd.Series, s: pd.Series, h: int, close0: int,
                  min_abs_s: float = 0.0) -> pd.Series:
    """Per-meeting trade returns; meetings with |MPS| <= min_abs_s are skipped."""
    sp = post_close_return(hi, h, close0) - post_close_return(lo, h, close0)
    sig = -np.sign(s.reindex(sp.index))
    r = (sig * sp)[s.reindex(sp.index).abs() > min_abs_s]
    return r.dropna().rename("trade")


def stats(r: pd.Series, fac: pd.DataFrame | None = None, cost: float = 0.0) -> dict:
    """Mean, t, annualized Sharpe (meetings per year from the sample), hit rate, and the
    alpha on factor returns over the same window (HC1). cost is per trade."""
    r = r - cost
    n = len(r)
    years = max((r.index.max() - r.index.min()).days / 365.25, 1e-9)
    per_year = n / years if n > 1 else np.nan
    sd = r.std(ddof=1)
    out = {"n": n, "mean %": 100 * r.mean(), "t": r.mean() / (sd / np.sqrt(n)),
           "Sharpe (ann.)": r.mean() / sd * np.sqrt(per_year), "hit %": 100 * (r > 0).mean()}
    if fac is not None:
        res = ols(r, fac.reindex(r.index))
        out["alpha %"] = 100 * res.params["const"]
        out["alpha t"] = res.params["const"] / res.bse["const"]
    return out


# ---------------------------------------------------------------- variants (M5 follow-up)

def window_return(cum: pd.Series, entry, h: int) -> pd.Series:
    """Return from horizon `entry` (e.g. 0 = 40-minute mark, CLOSE0 = day-0 close) to the
    close of day h, by event. cum: index (event, h) cumulative from the anchor."""
    a = cum.xs(entry, level="h")
    b = cum.xs(h, level="h")
    return ((1 + b) / (1 + a) - 1).dropna()


def position(s: pd.Series, sizing: str, min_past: int = 16) -> pd.Series:
    """Position per meeting (+1 = long the high-duration leg), using only the surprise of
    the meeting itself and of earlier meetings.

    sign:     -sign(MPS)
    scaled:   -MPS / mean |MPS| of earlier meetings (unit average size, real time)
    top third: -sign(MPS) if |MPS| is above the 67th percentile of earlier meetings' |MPS|,
              else no trade (NaN)
    Meetings with fewer than `min_past` earlier meetings get no position under the last two.
    """
    s = s.sort_index()
    a = s.abs()
    if sizing == "sign":
        p = -np.sign(s)
        return p.where(p != 0)
    past_mean = a.expanding().mean().shift(1)
    past_q = a.expanding().quantile(2 / 3).shift(1)
    n_past = pd.Series(np.arange(len(s)), index=s.index)
    ok = n_past >= min_past
    if sizing == "scaled":
        return (-s / past_mean).where(ok)
    if sizing == "top third":
        return (-np.sign(s)).where(ok & (a > past_q))
    raise ValueError(sizing)


def realtime_rank_legs(r0: pd.DataFrame, s: pd.Series, n_leg: int = 10, min_past: int = 24,
                       scale: float = 0.01) -> dict:
    """For each meeting t, the industries with the highest and lowest 40-minute duration
    estimated on meetings before t only. r0: meetings x industries (40-minute returns).
    Returns {event: (high list, low list)}."""
    from fomcdur.replication.duration import event_duration

    s = s.sort_index()
    out = {}
    for i, t in enumerate(s.index):
        if i < min_past:
            continue
        past = s.index[:i]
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


def legs_cumulative(cum: pd.DataFrame, legs: dict) -> tuple[pd.Series, pd.Series]:
    """Equal-weighted cumulative returns of the high and low legs, index (event, h)."""
    hi, lo = [], []
    for t, (h_ind, l_ind) in legs.items():
        g = cum.xs(t, level="event", drop_level=False)
        hi.append(g[h_ind].mean(axis=1))
        lo.append(g[l_ind].mean(axis=1))
    return pd.concat(hi).sort_index(), pd.concat(lo).sort_index()
