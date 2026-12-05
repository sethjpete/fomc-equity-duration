"""Research: can Chen's (2022) VAR dER_M be reproduced? (isolated; no main result uses it)

Usage:
    python scripts/16_var_denominator.py --pull   # one-off: minute ETF midpoints from WRDS TAQ
    python scripts/16_var_denominator.py          # analysis -> results/tables/var_denominator*.md/csv

Needs data/processed/chen_exact_D.parquet (`python scripts/07_chen_exact.py`), CRSP dsi and the
dsf years of his 25 TAQ-era announcements, Compustat, FRED (DGS10, DTB3, DBAA, DAAA, DGS2),
French factors, his posted estimates, and for the intraday tests
data/raw/minute/minute_paths.parquet (from --pull). The Chabi-Yo & Loudis (2020) option-implied
bounds (public; Loudis's site, 2023 update) are stored for the event days in
config/cl_bounds_60d_events.csv.

Logic. Chen's stock-level estimate is D_i = 9.75 * r_i / [beta_i X + (1 - beta_i) c] with r_i the
40-min return. Given our r_i and beta_i (which match his: see section 1), each of his posted D_i
implies a denominator; within an announcement it is proportional to beta, so X (his dER_M) is
pinned down per announcement. Sections 2-6 test what X could be built from.
"""

from __future__ import annotations

import argparse
import itertools
from datetime import date

import numpy as np
import pandas as pd
import statsmodels.api as sm

from fomcdur.clean.characteristics import compustat_characteristics, link_to_permno
from fomcdur.config import PROCESSED, RESULTS, ROOT, raw_dir
from fomcdur.data import chen, fred, french, taq
from fomcdur.replication import chen_compare as cc
from fomcdur.replication.intraday import match_permno

ETFS = ["SPY", "IVV", "IWM", "IWD", "IWF", "TLT", "IEF", "SHY", "LQD", "HYG", "DIA", "QQQ"]
MINUTE_SQL = """
select sym_root, (extract(hour from time_m) * 60 + extract(minute from time_m))::int as minute,
       (array_agg((best_bid + best_ask) / 2 order by time_m desc))[1] as mid
from taqm_{y}.complete_nbbo_{ymd}
where sym_root in ({syms}) and (sym_suffix is null or sym_suffix = '')
  and time_m between '09:30:00' and '16:00:59'
  and best_bid > 0 and best_ask >= best_bid
  and (best_ask - best_bid) <= 0.02 * (best_bid + best_ask) / 2
group by 1, 2
"""
OPEN, CLOSE = 570, 960  # minutes after midnight


def events() -> pd.DataFrame:
    ev = pd.read_csv(ROOT / "config" / "chen_table_a1.csv", comment="#", parse_dates=["date"])
    ev["s_min"] = ev["time"].str[:2].astype(int) * 60 + ev["time"].str[3:5].astype(int)
    return ev.set_index("date")


def pull_minutes(dates) -> None:
    from fomcdur.data.wrds_pull import connect

    out = raw_dir("minute")
    db, frames = connect(), []
    for d in dates:
        f = out / f"minute_{d:%Y%m%d}.parquet"
        if not f.exists():
            df = db.raw_sql(MINUTE_SQL.format(y=d.year, ymd=d.strftime("%Y%m%d"),
                                              syms=",".join(f"'{s}'" for s in ETFS)))
            df["date"] = d
            df.to_parquet(f, index=False)
            print(f"[minute] {d:%Y-%m-%d}: {len(df)} rows", flush=True)
        frames.append(pd.read_parquet(f))
    pd.concat(frames).to_parquet(out / "minute_paths.parquet", index=False)


# ---------------------------------------------------------------- 1. his implied dER_M

def implied(base: pd.DataFrame, ch: pd.DataFrame) -> pd.DataFrame:
    """Per announcement: X = median over his stocks of (9.75 r / D - (1 - beta) dRf) / beta,
    i.e. his D = 9.75 r / [beta X + (1 - beta) dRf] (Table A.1 dRf), and checks."""
    m = base.merge(ch, on=["permno", "date"])
    m["den"] = 9.75 * m["ret"] / m["duration"]
    rows = {}
    for d, g in m.groupby("date"):
        x = (g["den"] - (1 - g["beta"]) * g["drf"]) / g["beta"]
        X = np.column_stack([g["beta"], 1 - g["beta"]])
        b, *_ = np.linalg.lstsq(X, g["den"].to_numpy(), rcond=None)
        big = g["me"] > g["me"].quantile(0.75)
        b1 = g["beta"].between(0.85, 1.15)
        rows[d] = {"X": x.median(), "X_large": x[big].median(), "X_beta1": x[b1].median(),
                   "X_iqr": x.quantile(0.75) - x.quantile(0.25),
                   "fit_X": b[0], "fit_c": b[1], "dRf_tableA1": g["drf"].iloc[0],
                   "corr_log_r_vs_logDbeta": np.corrcoef(
                       np.log(g["ret"].abs().clip(lower=1e-6)),
                       np.log(g["duration"] * g["beta"].clip(lower=0.05)))[0, 1],
                   "n_his": len(g)}
    return pd.DataFrame(rows).T


# ---------------------------------------------------------------- daily states

def states() -> pd.DataFrame:
    d = pd.read_parquet(raw_dir("crsp") / "dsi.parquet")
    d["date"] = pd.to_datetime(d["date"])
    d = d.set_index("date")[["vwretd", "vwretx"]].astype(float)
    y = fred.load(("DGS10", "DTB3", "DBAA", "DAAA")).sort_index().ffill().reindex(d.index).ffill()
    ff = french.load_factors()
    ff.index = pd.to_datetime(ff.index)
    lvl = (1 + d["vwretx"]).cumprod()
    dd = d["vwretd"] - d["vwretx"]
    div = dd * lvl.shift(1)
    S = pd.DataFrame(index=d.index)
    S["rm"], S["rmx"] = d["vwretd"], d["vwretx"]
    S["lrm"] = np.log1p(S["rm"])
    S["exr"] = S["rm"] - ff["RF"].reindex(d.index)
    S["dy"] = div.rolling(252, min_periods=200).sum() / lvl
    S["ldy"] = np.log(S["dy"])
    S["dy_daily"] = dd
    S["dy_sum"] = dd.rolling(252, min_periods=240).sum()
    S["dy_month"] = div.rolling(21).sum() / lvl * 12
    S["term"] = (y["DGS10"] - y["DTB3"]) / 100
    S["def"] = (y["DBAA"] - y["DAAA"]) / 100
    S["hml"] = ff["HML"].reindex(d.index)
    return S


def var_der(S: pd.DataFrame, cols, dates, est="tm1", lag=0) -> pd.Series:
    """e1' G (z_{t+lag} - z_{t+lag-1}), G from an OLS VAR(1) on data through t-1 (or all)."""
    z = S[cols].dropna()
    out = {}
    for t in dates:
        h = z.loc[:t - pd.Timedelta("1D")] if est == "tm1" else z
        Y = h.iloc[1:].to_numpy()
        X = np.column_stack([np.ones(len(h) - 1), h.iloc[:-1].to_numpy()])
        B, *_ = np.linalg.lstsq(X, Y, rcond=None)
        p = z.index.get_loc(t) + lag
        out[t] = B[1:, 0] @ (z.iloc[p].to_numpy() - z.iloc[p - 1].to_numpy())
    return pd.Series(out)


def r2_noint(y, X) -> float:
    return sm.OLS(y, X).fit().rsquared


# ---------------------------------------------------------------- intraday pieces

def day_parts(dates, ev) -> pd.DataFrame:
    """VW market and factor returns over close(t-1)->s-30, s-30->s+10 (Chen's), s+10->close."""
    link = taq.load_link()
    nb = taq.load_chen_nbbo()
    nb["n_quotes"] = nb["n_pre"] + nb["n_post"]
    m = match_permno(nb, link)
    base = pd.read_parquet(PROCESSED / "chen_exact_D.parquet")
    base["date"] = pd.to_datetime(base["date"])
    funda = pd.read_parquet(raw_dir("compustat") / "funda.parquet")
    lk = pd.read_parquet(raw_dir("compustat") / "ccm_link.parquet")
    ch = link_to_permno(compustat_characteristics(funda), lk)[["permno", "available", "be"]]
    ch = ch.dropna().astype({"permno": "int64"})
    ch["available"] = pd.to_datetime(ch["available"])
    rows = {}
    for t in dates:
        d = pd.read_parquet(raw_dir("crsp") / f"dsf_{t.year}.parquet",
                            columns=["permno", "date", "prc"])
        d["date"] = pd.to_datetime(d["date"])
        days = np.sort(d["date"].unique())
        prev = days[np.searchsorted(days, np.datetime64(t)) - 1]
        pc = d[d["date"] == prev].set_index("permno")["prc"].abs().astype(float)
        cl = d[d["date"] == t].set_index("permno")["prc"].abs().astype(float)
        x = (m[m["date"] == t].set_index("permno")[["avg_pre", "avg_post"]].astype(float)
             .join(base[base["date"] == t].set_index("permno")[["me", "ret"]], how="inner"))
        x["pc"], x["cl"] = pc, cl
        x = x.dropna()
        x = x[(x["pc"] > 0) & (x["cl"] > 0)]
        x["pre"] = x["avg_pre"] / x["pc"] - 1
        x["post"] = x["cl"] / x["avg_post"] - 1
        x["s30_close"] = x["cl"] / x["avg_pre"] - 1
        x = x[(x["pre"].abs() < 0.2) & (x["post"].abs() < 0.2)].reset_index()
        x["date"] = t
        x = pd.merge_asof(x.sort_values("date"), ch.sort_values("available"), left_on="date",
                          right_on="available", by="permno")
        x["bm"] = x["be"] / x["me"]
        y = x[(x["bm"] > 0) & ((x["date"] - x["available"]).dt.days < 550)]
        big = y["me"] >= y["me"].median()
        lo, hi = y["bm"].quantile([0.3, 0.7])

        def vw(s, c):
            return np.average(s[c], weights=s["me"])
        row = {}
        for c in ["pre", "ret", "post", "s30_close"]:
            row[f"mkt_{c}"] = vw(x, c)
            row[f"hml_{c}"] = ((vw(y[big & (y.bm >= hi)], c) + vw(y[~big & (y.bm >= hi)], c)) / 2
                               - (vw(y[big & (y.bm <= lo)], c) + vw(y[~big & (y.bm <= lo)], c)) / 2)
        rows[t] = row
    return pd.DataFrame(rows).T


def minute_ret(mp, sym, t, s, a, b) -> float:
    p = (mp[(mp["sym_root"] == sym) & (mp["date"] == t)].set_index("minute")["mid"]
         .astype(float).reindex(range(OPEN, CLOSE + 1)).ffill().bfill())
    ia = OPEN if a == "open" else max(OPEN, s + a)
    ib = CLOSE if b == "close" else min(CLOSE, s + b)
    return p[ib] / p[ia] - 1


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pull", action="store_true")
    args = ap.parse_args()
    ev = events()
    base = pd.read_parquet(PROCESSED / "chen_exact_D.parquet")
    base["date"] = pd.to_datetime(base["date"])
    dates = pd.DatetimeIndex(sorted(base["date"].unique()))
    if args.pull:
        pull_minutes(dates)
        return

    out = ["# Can Chen's (2022) VAR dER_M be reproduced?",
           (f"\nGenerated {date.today()} by scripts/16_var_denominator.py. Research module, not "
           "used by any main result. Units: decimals unless stated; X (bp in tables) = his dER_M per "
           "announcement, in the sign his code used (positive when the market rises).\n")]

    ch = chen.load("all")
    ch["date"] = cc._sas_date(ch["eventdate"])
    ch = ch[ch["date"].isin(dates)][["permno", "date", "duration"]].astype({"permno": "int64"})
    imp = implied(base, ch)
    X = imp["X"].astype(float)
    out.append("## 1. His implied dER_M per announcement\n\nX = median over his stocks of "
               "(9.75 r / D - (1 - beta) dRf) / beta. Robust across subsets (large stocks, "
               "beta near 1). Fitting den = 9.75 r / D = beta X + (1 - beta) c by event gives fit_X close to "
               "X and, on the one large surprise, c equal to Table A.1's dRf (2007-09-18: -22.5 vs "
               "-22.4 bp; c is noisy when dRf is tiny). So his estimates satisfy "
               "D = 9.75 r / [beta X + (1 - beta) dRf], without the minus sign of eq. (14), with X "
               "rising when stocks rise: this is the 'sign flip' the repo already applies. "
               "Our 40-min returns match his (log |r| vs log(D beta) corr 0.6-0.85 within event).\n")
    show = imp.copy()
    for c in ["X", "X_large", "X_beta1", "X_iqr", "fit_X", "fit_c", "dRf_tableA1"]:
        show[c] = show[c].astype(float) * 1e4
    out.append(show.to_markdown(floatfmt=".2f"))
    imp.to_csv(RESULTS / "tables" / "var_denominator_events.csv")

    # 2. What it buys: plug-in match vs alternatives
    F = day_parts(dates, ev)
    mp = pd.read_parquet(raw_dir("minute") / "minute_paths.parquet")
    mp["date"] = pd.to_datetime(mp["date"])
    spy60 = pd.Series({t: minute_ret(mp, "SPY", t, ev.loc[t, "s_min"], -30, 60) for t in dates})

    def k_fit(x):
        return (x * X).sum() / (x * x).sum()
    cands = {"repo: 0.514 x 40-min market (current)": base.groupby("date")["der_m_cal"].first(),
             "k x SPY [s-30, s+60] (best window)": spy60 * k_fit(spy60),
             "oracle: his implied X": X}
    rows = []
    for name, x in cands.items():
        d = base.copy()
        d["X"] = d["date"].map(x)
        d["D"] = 9.75 * d["ret"] / (d["beta"] * d["X"] + (1 - d["beta"]) * d["drf"])
        k = d[d["D"].between(1, 300)]
        mm = k.merge(ch, on=["permno", "date"])
        rows.append({"dER_M": name, "event corr with X": np.corrcoef(x.reindex(dates), X)[0, 1],
                     "ours kept": len(k), "his": len(ch), "matched": len(mm),
                     "share of his matched": len(mm) / len(ch),
                     "share of ours in his": len(mm) / len(k),
                     "corr(log D)": np.corrcoef(np.log(mm["D"]), np.log(mm["duration"]))[0, 1],
                     "median D ours/his": (mm["D"] / mm["duration"]).median()})
    out.append("\n## 2. Stock-level match if X were known\n\nWith his X plugged in, everything "
               "else in our pipeline (returns, betas, dRf, sign, [1,300] trim) reproduces his "
               "estimates. The gap is entirely the event-level dER_M.\n")
    out.append(pd.DataFrame(rows).to_markdown(index=False, floatfmt=".3f"))

    # 3. Daily VAR family
    S = states()
    rows = []
    for rr, dy, est, lag in itertools.product(
            ["rm", "rmx", "lrm", "exr"],
            ["dy", "ldy", "dy_daily", "dy_sum", "dy_month", None],
            ["tm1", "full"], [-1, 0, 1]):
        cols = [rr] + ([dy] if dy else []) + ["term", "def", "hml"]
        e = var_der(S, cols, dates, est, lag)
        rows.append({"return": rr, "dividend yield": dy or "-", "estimation": est, "day": lag,
                     "corr with X": np.corrcoef(e, X)[0, 1]})
    g = pd.DataFrame(rows).sort_values("corr with X", ascending=False)
    dz = S.diff().reindex(dates)
    ub = {k: r2_noint(X, dz[c]) for k, c in {
        "dz of rm, dy, term, def, hml": ["rm", "dy", "term", "def", "hml"],
        "dz of rm, ldy, dy_daily, term, def, hml": ["rm", "ldy", "dy_daily", "term", "def", "hml"]
    }.items()}
    out.append("\n## 3. Daily VAR(1), extending window from 1990\n\ndER_M = e1' G dz on the "
               "event day (day 0) or the day before/after, 144 specifications. Top 10 and "
               "bottom 3 by correlation with X. Any daily VAR's dER_M is linear in the day's "
               "dz, so an unrestricted regression of X on dz bounds every such specification: "
               + ", ".join(f"R2 {v:.2f} ({k})" for k, v in ub.items()) + ".\n")
    out.append(pd.concat([g.head(10), g.tail(3)]).to_markdown(index=False, floatfmt=".3f"))

    # 4. Intraday windows (SPY minute midpoints) and other intraday state changes
    offs_a, offs_b = ["open", -60, -30, -10, -1], [1, 10, 30, 60, 120, "close"]
    tab = pd.DataFrame(index=[str(a) for a in offs_a], columns=[str(b) for b in offs_b], dtype=float)
    for a in offs_a:
        for b in offs_b:
            r = pd.Series({t: minute_ret(mp, "SPY", t, ev.loc[t, "s_min"], a, b) for t in dates})
            tab.loc[str(a), str(b)] = np.corrcoef(r, X)[0, 1]
    out.append("\n## 4. Intraday: does X follow the market over some window?\n\nCorrelation of X "
               "with the SPY midpoint return from s+a (rows) to s+b (columns), minutes. No window "
               "gets above about 0.83, and the ratio X / return ranges from below 0.1 to above 2 "
               "across announcements (e.g. 2015-07-29: market flat, X = 21 bp; 2016-03-16: "
               "market +0.9%, X = 5 bp), which no slowly moving VAR coefficient can produce.\n")
    out.append(tab.to_markdown(floatfmt=".2f"))
    win = {}
    for a, b in [(-30, 10), (-30, 60), (-30, "close")]:
        D = pd.DataFrame({s: [minute_ret(mp, s, t, ev.loc[t, "s_min"], a, b) for t in dates]
                          for s in ["SPY", "IWM", "IWD", "IWF", "SHY", "IEF", "TLT", "LQD"]},
                         index=dates)
        D["value"], D["size"] = D.IWD - D.IWF, D.IWM - D.SPY
        D["term"], D["credit"] = D.SHY - D.TLT, D.LQD - D.IEF
        best = max(((r2_noint(X, D[list(xs)]), xs) for xs in itertools.combinations(
            ["SPY", "value", "size", "term", "credit", "SHY", "IEF", "TLT"], 3)
            if "SPY" in xs), key=lambda z: z[0])
        win[f"[s{a:+d}, {b if b == 'close' else f's+{b}'}]"] = {
            "R2 SPY alone": r2_noint(X, D[["SPY"]]),
            "best 3 regressors incl. SPY": f"{best[0]:.2f} ({', '.join(best[1])})"}
    out.append("\nAdding intraday value, size, Treasury-curve and credit ETF moves (searched, so "
               "optimistic) barely helps:\n")
    out.append(pd.DataFrame(win).T.to_markdown(floatfmt=".2f"))
    parts = sm.OLS(X, F[["mkt_pre", "mkt_ret", "mkt_post"]].astype(float)).fit()
    out.append(f"\nX on the VW market return before the window (close t-1 to s-30), in the "
               f"window and after it (s+10 to close): coefficients "
               f"{parts.params.round(3).to_dict()}, t {parts.tvalues.round(1).to_dict()}, "
               f"R2 {parts.rsquared:.2f}. The pre-announcement move gets no weight, so X is not "
               f"a close-to-close daily quantity.")

    # 5. Daily VAR coefficients applied to the intraday shock
    rows = []
    for cols in [["rm"], ["rm", "dy", "term", "def", "hml"]]:
        z = S[cols].dropna()
        pred, grm = {}, {}
        for t in dates:
            h = z.loc[:t - pd.Timedelta("1D")]
            Y = h.iloc[1:].to_numpy()
            Xm = np.column_stack([np.ones(len(h) - 1), h.iloc[:-1].to_numpy()])
            B, *_ = np.linalg.lstsq(Xm, Y, rcond=None)
            gg = dict(zip(cols, B[1:, 0]))
            r = F.loc[t, "mkt_ret"]
            shock = {"rm": r, "dy": -S.loc[t, "dy"] * r, "term": 0.0, "def": 0.0,
                     "hml": F.loc[t, "hml_ret"]}
            pred[t] = 9.75 * sum(gg[c] * shock[c] for c in cols)
            grm[t] = gg["rm"]
        pred, grm = pd.Series(pred), pd.Series(grm)
        rows.append({"VAR states": ", ".join(cols), "corr with X": np.corrcoef(pred, X)[0, 1],
                     "own-return coefficient range": f"{grm.min():.3f} to {grm.max():.3f}"})
    out.append("\n## 5. Daily VAR applied to the 40-min shock (x 9.75)\n\nOur extending-window "
               "own-return coefficient changes sign over 2004-2016, while X's relation to the "
               "market move is positive throughout, so this route fails too.\n")
    out.append(pd.DataFrame(rows).to_markdown(index=False, floatfmt=".3f"))

    # 6. Section V.B alternative: Chabi-Yo & Loudis (2020)
    cl = pd.read_csv(ROOT / "config" / "cl_bounds_60d_events.csv", comment="#", parse_dates=["date"])
    cl = cl.set_index("date").sort_index()
    cl["er"] = (cl["LB_60"] + cl["UB_60"]) / 2 * 365 / 60
    dcl = pd.Series({t: cl["er"].iloc[cl.index.get_loc(t)] - cl["er"].iloc[cl.index.get_loc(t) - 1]
                     for t in dates})
    both = sm.OLS(X, pd.DataFrame({"dCL": dcl, "mkt [s-30, close]": F["mkt_s30_close"]})
                  .astype(float)).fit()
    out.append("\n## 6. Section V.B alternative: option-implied dER_M (Chabi-Yo & Loudis)\n\n"
               "Daily change in the annualized midpoint of their 60-day bounds (2023 update). "
               f"corr with X {np.corrcoef(dcl, X)[0, 1]:.2f} (with the opposite sign, as "
               f"expected: his X is in the flipped convention); jointly with the market move, "
               f"t(dCL) = {both.tvalues['dCL']:.1f}, R2 {both.rsquared:.2f} vs "
               f"{r2_noint(X, F[['mkt_s30_close']].astype(float)):.2f} for the market alone. "
               "It is not what his main estimates use.")

    path = RESULTS / "tables" / "var_denominator.md"
    path.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
