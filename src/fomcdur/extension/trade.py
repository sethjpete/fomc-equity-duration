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
