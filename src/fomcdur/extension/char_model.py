"""M3 step 2: pooled characteristic model of FOMC day-0 duration on industry portfolios.

Design (Seth, 2026-12-01): characteristics only (size, B/M, profitability, leverage), no
industry-history predictor.

    r_{p,t} = a_p + (b0 + b' zbar_{p,t-1}) (-MPS_t x 0.01) + e_{p,t}

- p = FF49 industry, t = scheduled meeting (2003-09 to 2023-12, 40-minute TAQ return).
- z_{i,m}: cross-sectional rank z-score of each characteristic at month end m (rank -> mean
  0, sd 1 within the month; robust to outliers). Size = log ME, all stocks; B/M (BE > 0),
  profitability and leverage ex financials and utilities. Missing z counts as 0 (average).
- zbar_{p,m}: VW average of z_{i,m} over the industry's stocks (weights ME at m), held for
  meetings in month m + 1, as the portfolios in step 1.
- a_p: industry fixed effects (absorbed by demeaning within industry). Standard errors are
  clustered by meeting, since every industry sees the same surprise.
- Fitted duration of any stock or portfolio: D_hat = b0 + b' z.

Out-of-sample check (ROADMAP M3): at each month end m, fit on meetings up to m only, give
every stock D_hat_{i,m} = b0 + b' z_{i,m}, sort into VW quintiles (NYSE breakpoints), hold
for the meetings in month m + 1, and estimate the day-0 duration of Q5 - Q1.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

CHARS = {"z_size": "log_me", "z_bm": "bm", "z_prof": "op_prof", "z_lev": "leverage"}


# ---------------------------------------------------------------- characteristics

def rank_z(x: pd.Series, month: pd.Series) -> pd.Series:
    """Within-month rank z-score: ranks scaled to mean 0, sd 1. NaN stays NaN."""
    r = x.groupby(month).rank(pct=True)
    g = r.groupby(month)
    return (r - g.transform("mean")) / g.transform("std")


def add_z(monthly: pd.DataFrame, finutil: pd.Series) -> pd.DataFrame:
    """Add the four z columns. Accounting characteristics are not compared for financials
    and utilities (z = NaN there); B/M only for BE > 0."""
    df = monthly.copy()
    df["log_me"] = np.log(df["me"].where(df["me"] > 0))
    df.loc[~(df["bm"] > 0), "bm"] = np.nan
    for z, raw in CHARS.items():
        x = df[raw].where(~finutil) if raw != "log_me" else df[raw]
        df[z] = rank_z(x, df["month"])
    return df


def industry_chars(monthly: pd.DataFrame, port: str = "ind49") -> pd.DataFrame:
    """VW average z per (month, industry), missing z as 0. Index (month, port)."""
    d = monthly.dropna(subset=[port, "me"])
    d = d[d["me"] > 0]
    zc = list(CHARS)
    w = d[zc].fillna(0).mul(d["me"], axis=0)
    out = w.groupby([d["month"], d[port]]).sum().div(d.groupby(["month", port])["me"].sum(),
                                                      axis=0)
    out.index.names = ["month", "port"]
    return out


def event_panel(r: pd.DataFrame, zbar: pd.DataFrame, s: pd.Series) -> pd.DataFrame:
    """Long panel [event, port, ret, s, z...]: returns at meeting t with characteristics at
    the end of the month before t."""
    long = r.stack().rename("ret").reset_index()
    long.columns = ["event", "port", "ret"]
    long["month"] = long["event"] + pd.offsets.MonthEnd(0) - pd.offsets.MonthEnd(1)
    long = long.merge(zbar.reset_index(), on=["month", "port"], how="inner")
    long["s"] = long["event"].map(s)
    return long.dropna(subset=["ret", "s"]).drop(columns="month")


# ---------------------------------------------------------------- estimation

def fit(panel: pd.DataFrame, zcols: list[str] | None = None, scale: float = 0.01) -> dict:
    """Pooled fit with industry fixed effects, meeting-clustered se.

    Returns {"b": Series [b0, b_z...] (years per unit z), "se": Series, "n": rows,
    "meetings": count}."""
    zcols = list(CHARS) if zcols is None else zcols
    p = panel
    neg_s = -p["s"].to_numpy(float) * scale
    X = np.column_stack([neg_s] + [neg_s * p[c].to_numpy(float) for c in zcols])
    y = p["ret"].to_numpy(float)
    # within-industry demeaning absorbs a_p
    grp = p["port"].to_numpy()
    Xd = X - pd.DataFrame(X).groupby(grp).transform("mean").to_numpy()
    yd = y - pd.Series(y).groupby(grp).transform("mean").to_numpy()
    XtX_inv = np.linalg.pinv(Xd.T @ Xd)
    b = XtX_inv @ Xd.T @ yd
    e = yd - Xd @ b
    cl = p["event"].to_numpy()
    scores = pd.DataFrame(Xd * e[:, None]).groupby(cl).sum().to_numpy()
    G, n, k = len(scores), len(y), X.shape[1] + p["port"].nunique()
    adj = G / (G - 1) * (n - 1) / (n - k) if G > 1 and n > k else 1.0
    cov = XtX_inv @ (scores.T @ scores) @ XtX_inv * adj
    names = ["b0", *zcols]
    return {"b": pd.Series(b, index=names), "se": pd.Series(np.sqrt(np.diag(cov)), index=names),
            "n": n, "meetings": G}


def fitted(z: pd.DataFrame, b: pd.Series) -> np.ndarray:
    zc = list(b.index[1:])
    return b["b0"] + z[zc].fillna(0).to_numpy(float) @ b[zc].to_numpy(float)


def expanding_fitted(panel: pd.DataFrame, monthly: pd.DataFrame, min_events: int = 24,
                     scale: float = 0.01) -> tuple[pd.Series, pd.DataFrame]:
    """Real-time fitted durations D_hat_{i,m} for every stock-month (index of `monthly`),
    using only meetings on or before month end m. Refits only when a new meeting arrives.
    Returns (D_hat, coefficients by month)."""
    events = np.sort(panel["event"].unique())
    out = pd.Series(np.nan, index=monthly.index)
    coefs, cache = {}, {}
    for m, g in monthly.groupby("month"):
        k = int((events <= m).sum())
        if k < min_events:
            continue
        if k not in cache:
            cache[k] = fit(panel[panel["event"] <= m], scale=scale)["b"]
        b = cache[k]
        coefs[m] = b
        out.loc[g.index] = fitted(g, b)
    return out, pd.DataFrame(coefs).T
