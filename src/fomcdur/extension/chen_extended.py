"""Chen's estimator carried into the extension (design audit, Seth 2026-12-02).

The replication (M2, PR #15) showed that Chen's stock-level estimator, value-weighted into
portfolios, tracks his posted portfolio durations. M3-M5 had instead used a different
measure (the regression of portfolio returns on MPS). This module extends Chen's estimator
to all main-sample meetings so that it can drive the sort, the trade and the
characteristics test.

    D_it = 9.75 * (dP/P)_it / [beta_it * dER_M,t + (1 - beta_it) * dRf_t]

exactly as in the replication (`replication.chen_exact.durations(..., sign=-1)`), with:
- dP/P: the 40-minute TAQ midpoint return (same files as M3);
- beta: Chen's 100-beta-portfolio post-ranking beta over the year before the meeting;
- dER_M: the calibrated 0.514 x 40-minute VW market return (accepted 2026-11-20);
- dRf: Chen's Table A.1 covers only 25 of our meetings, so dRf is the SF Fed ED1 surprise
  (front eurodollar future, 30-minute window; FF1 is missing before 2010). On his 47
  announcements ED1 correlates 0.79 with his dRf (slope 0.90);
- kept if 1 <= D <= 300, ex financials/utilities and ex NYSE-20th-percentile microcaps.

Reading the measure: with dER_M proportional to the market's own 40-minute move, a stock's D
is close to 19 x its return relative to beta x the market's return. It ranks portfolios by
how much more they move than their beta predicts on FOMC news; its level in years is
largely mechanical, so only rankings are used.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fomcdur.replication import chen_exact as cx

DER_M_SLOPE = 0.514  # calibrated in M2 (fitted to Chen's output)
MIN_PAST = 24  # meetings before the first real-time sort (as in the M5 industry variants)


def meeting_drf(dates: pd.DatetimeIndex, sffed_path) -> pd.Series:
    """dRf per meeting in decimals: SF Fed ED1 (pp) / 100."""
    x = pd.read_excel(sffed_path, sheet_name="FOMC (update 2023)")
    x["date"] = pd.to_datetime(x["Date"]).dt.normalize()
    x = x.drop_duplicates("date").set_index("date")
    return (pd.to_numeric(x["ED1"], errors="coerce") / 100).reindex(dates).rename("drf")


def market_window_return(base: pd.DataFrame) -> pd.Series:
    """VW 40-minute return of the estimation universe, per meeting."""
    w = base.assign(w=base["ret"] * base["me"])
    return w.groupby("date")["w"].sum() / w.groupby("date")["me"].sum()


def stock_durations(base: pd.DataFrame, drf: pd.Series) -> pd.DataFrame:
    """base: [permno, date, ret, beta, me, micro]. Adds der_m, drf, denom, D, kept."""
    b = base.copy()
    b["der_m"] = DER_M_SLOPE * b["date"].map(market_window_return(b))
    b["drf"] = b["date"].map(drf)
    return cx.durations(b, 1.0, -1)


# ---------------------------------------------------------------- real-time sorts

def realtime_mean(pe: pd.DataFrame, min_past: int = MIN_PAST) -> dict:
    """pe: meetings x portfolios (per-meeting portfolio D). For each meeting t, the mean over
    meetings strictly before t (portfolios with at least `min_past` of them)."""
    pe = pe.sort_index()
    out = {}
    for i, t in enumerate(pe.index):
        if i < min_past:
            continue
        past = pe.iloc[:i]
        ok = past.notna().sum() >= min_past
        out[t] = past.loc[:, ok].mean()
    return out


def realtime_ols(r0: pd.DataFrame, s: pd.Series, min_past: int = MIN_PAST,
                 scale: float = 0.01) -> dict:
    """For each meeting t, the regression duration of each portfolio on meetings before t."""
    s = s.sort_index()
    out = {}
    for i, t in enumerate(s.index):
        if i < min_past:
            continue
        past = s.index[:i]
        R = r0.reindex(past)
        x = -s[past].to_numpy() * scale
        D = {}
        for p in R.columns:
            y = R[p].to_numpy(float)
            ok = ~np.isnan(y)
            if ok.sum() >= min_past:
                xc = x[ok] - x[ok].mean()
                D[p] = float(xc @ (y[ok] - y[ok].mean()) / (xc @ xc))
        out[t] = pd.Series(D)
    return out


def legs(sorts: dict, n_leg: int = 10) -> dict:
    """{event: (top n_leg, bottom n_leg)} from {event: Series of durations}."""
    out = {}
    for t, D in sorts.items():
        D = D.dropna().sort_values()
        if len(D) >= 2 * n_leg:
            out[t] = (list(D.index[-n_leg:]), list(D.index[:n_leg]))
    return out


def realized_spread(pe: pd.DataFrame, lg: dict) -> pd.Series:
    """Per meeting: mean of the high leg minus mean of the low leg of a meetings x portfolios
    table (e.g. realized Chen D or 40-min returns) at that same meeting."""
    out = {}
    for t, (hi, lo) in lg.items():
        if t in pe.index:
            row = pe.loc[t]
            out[t] = row.reindex(hi).mean() - row.reindex(lo).mean()
    return pd.Series(out).sort_index()


def rank_agreement(a: dict, b: dict) -> pd.Series:
    """Per meeting: Spearman correlation of two real-time sorts."""
    out = {}
    for t in sorted(set(a) & set(b)):
        ab = pd.concat([a[t], b[t]], axis=1, join="inner").dropna()
        if len(ab) > 5:
            out[t] = ab.iloc[:, 0].rank().corr(ab.iloc[:, 1].rank())
    return pd.Series(out)


# ---------------------------------------------------------------- characteristics

def char_fit(panel: pd.DataFrame, zcols: list[str]) -> dict:
    """Per-meeting industry Chen D on industry characteristics (VW rank z at the prior month
    end) with meeting fixed effects; se clustered by meeting. panel: [event, port, D, z...].
    Also: share of the cross-industry variance of mean D explained by mean fitted D."""
    p = panel.dropna(subset=["D"]).copy()
    X = p[zcols].fillna(0).to_numpy(float)
    y = p["D"].to_numpy(float)
    ev = p["event"].to_numpy()
    Xd = X - pd.DataFrame(X).groupby(ev).transform("mean").to_numpy()
    yd = y - pd.Series(y).groupby(ev).transform("mean").to_numpy()
    XtX_inv = np.linalg.pinv(Xd.T @ Xd)
    b = XtX_inv @ Xd.T @ yd
    e = yd - Xd @ b
    sc = pd.DataFrame(Xd * e[:, None]).groupby(ev).sum().to_numpy()
    G, n, k = len(sc), len(y), X.shape[1] + len(np.unique(ev))
    adj = G / (G - 1) * (n - 1) / (n - k) if G > 1 and n > k else 1.0
    cov = XtX_inv @ (sc.T @ sc) @ XtX_inv * adj
    p["fit"] = X @ b
    m = p.groupby("port")[["D", "fit"]].mean()
    r2 = m["D"].corr(m["fit"]) ** 2
    return {"b": pd.Series(b, index=zcols), "se": pd.Series(np.sqrt(np.diag(cov)), index=zcols),
            "n": n, "meetings": G, "industries": len(m), "R2 of industry means": r2}
