"""Appendix extension: an equity yield-curve (steepener / flattener) trade around FOMC meetings.

Usage: python scripts/ext_curve.py   (or `make extcurve`)
Inputs as `make durtrade` (TAQ, CRSP daily, Compustat, French, SF Fed, FRED DGS2/DGS10).
Writes results/ext_curve/ext_curve.md, ext_curve.csv and ext_curve.png only. Reads (does not
rebuild if present) data/processed/chen_ext_D.parquet for the duration-trade comparison.

Separate from the main study: nothing here changes an existing table, figure or number.
Plan (Seth, 2026-12-04; all three steps run whatever step 1 finds):

1. Do slope loadings exist? Per FF49 industry, the FOMC-day return on MPS and the day-0
   change in the 2s10s slope (`ext_curve.curve.loadings`). Reliability: signal share,
   odd/even split-half (Spearman-Brown), permutation test. Primary window: 30 minutes
   before the statement to the day-0 close ("0c", the window closest to the daily yield
   change and the trade's entry point); the 40-minute window as a check.
2. Real-time curve portfolio: past meetings only, weights level-neutral (zero net MPS
   loading) with positive slope loading. Its realized level loading, slope loading and
   market beta at each new meeting, next to the main duration trade's spreads.
3. One pre-specified trade: at the day-0 close, long the curve portfolio if the curve
   steepened on day 0, short if it flattened; hold to day 5 and day 20; alpha on FF5 + Mom;
   minimum detectable effect as in `m6_power_zlb.md`.
"""

from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fomcdur.config import PROCESSED, RESULTS, settings
from fomcdur.data import fred, french, taq
from fomcdur.ext_curve import curve as cv
from fomcdur.extension import chen_extended as ce
from fomcdur.extension import horizon_returns as hr
from fomcdur.extension import portfolio_durations as pdur
from fomcdur.extension import trade
from fomcdur.replication import chen_compare as cc
from fomcdur.replication import chen_portfolios as cp
from fomcdur.stats.ols import ols
from fomcdur.stats.power import mde

S = settings()
SCALE = S["duration"]["surprise_scale"]
HOLDS = (5, 20)
FACTORS = ["Mkt_RF", "SMB", "HML", "RMW", "CMA", "Mom"]
OUT = RESULTS / "ext_curve"
N_PERM = 5000


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fmt(b, se) -> str:
    return f"{b:.1f} ({se:.1f})"


def reliability(r: pd.DataFrame, mkt: pd.Series, s: pd.Series, d: pd.Series) -> dict:
    L = cv.loadings(r, s, d, SCALE)
    sh = cv.split_half(r, s, d, "S", SCALE)
    sh_l = cv.split_half(r, s, d, "D_L", SCALE)
    perm = cv.equal_slope_test(r, mkt, s, d, N_PERM)
    return {"industries": len(L),
            "sd of S across industries": L["S"].std(),
            "mean se of S": np.sqrt((L["se_S"] ** 2).mean()),
            "signal share, S": cv.signal_share(L["S"], L["se_S"]),
            "split-half corr, S": sh["corr_odd_even"],
            "Spearman-Brown, S": sh["spearman_brown"],
            "permutation p, equal S": perm["p_perm"],
            "industries with |t(S)| > 1.96": int((L["S"].abs() / L["se_S"] > 1.96).sum()),
            "signal share, D_L (for reference)": cv.signal_share(L["D_L"], L["se_L"]),
            "Spearman-Brown, D_L (for reference)": sh_l["spearman_brown"]}, L


def realized(port0c: pd.Series, s: pd.Series, d: pd.Series, mkt0c: pd.Series) -> dict:
    """Out-of-sample: level and slope loadings and market beta of a real-time portfolio's
    0c return at the meetings it is traded."""
    y = port0c.dropna()
    res = ols(y, pd.DataFrame({"mps": s.reindex(y.index) * SCALE,
                               "slope": d.reindex(y.index) * SCALE}))
    rb = ols(y, mkt0c.reindex(y.index).rename("mkt").to_frame())
    return {"meetings": len(y),
            "realized level D_L": fmt(-res.params["mps"], res.bse["mps"]),
            "realized slope S": fmt(res.params["slope"], res.bse["slope"]),
            "beta": rb.params["mkt"], "beta se": rb.bse["mkt"]}


def duration_legs(s, ev, monthly, r0) -> dict:
    """The main trade's real-time legs (top 10 / bottom 10 industries ex financials and
    utilities): Chen sort if its cache exists, and the regression sort."""
    ind = monthly.copy()
    ind.loc[cc.is_fin_util(ind["siccd"]), "ind49"] = np.nan
    out = {}
    cache = PROCESSED / "chen_ext_D.parquet"
    if cache.exists():
        dd = pd.read_parquet(cache)
        kept = dd[dd["kept"].fillna(False).astype(bool) & ~dd["micro"].fillna(True).astype(bool)]
        pe = cp.per_event(kept, ind, "ind49")["vw"].unstack("port").sort_index()
        pe.columns = pe.columns.astype(int)
        out["Duration trade, Chen sort"] = ce.legs(ce.realtime_mean(pe))
    r0x, _ = pdur.event_portfolio_returns(ev, ind, "ind49", min_stocks=5)
    out["Duration trade, regression sort"] = ce.legs(ce.realtime_ols(r0x.reindex(s.index), s))
    return out


def figure(L: pd.DataFrame, names: dict, cum: pd.Series, path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw={"width_ratios": [1.6, 1]})
    ax = axes[0]
    L = L.sort_values("S")
    x = np.arange(len(L))
    ax.errorbar(x, L["S"], yerr=1.96 * L["se_S"], fmt="o", ms=3, color="#2a5d9f",
                ecolor="#2a5d9f", elinewidth=0.8, alpha=0.9)
    ax.axhline(0, color="0.6", lw=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels([names.get(int(i), str(i)) for i in L.index], rotation=90, fontsize=6)
    ax.set_ylabel("slope loading S (return per 1pp steepening x 0.01), 95% CI", fontsize=8)
    ax.set_title("Step 1: FF49 slope loadings, 30 min before to day-0 close", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax = axes[1]
    ax.plot(cum.index, 100 * cum.to_numpy(), color="#2a5d9f", lw=1.4)
    ax.axhline(0, color="0.6", lw=0.8)
    ax.set_ylabel("cumulative trade return, % (sum per trade)", fontsize=8)
    ax.set_title("Step 3: curve trade, day-0 close to day 20", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main() -> None:
    s, ev, monthly = pdur.build_inputs()
    s = s.sort_index()
    names = (french.load_siccodes49().drop_duplicates("ind49")
             .set_index("ind49")["ind_name"].to_dict())
    gen = f"\nGenerated {date.today()}. "
    out = ["# Appendix extension: equity yield-curve loadings and a steepener trade",
           (gen + "Separate module (`fomcdur.ext_curve`, `make extcurve`); the main results "
            "are unchanged. Plan fixed before running (Seth, 2026-12-04).\n"),
           ("**Caveat.** The slope signal is the day-0 change in DGS10 - DGS2 from FRED "
           "constant-maturity yields (previous close to the day-0 close, read about 3:30 pm "
           "ET). It is a full-day change, not an intraday window around the statement, so it "
           "also contains the morning's moves before the announcement.\n")]

    # Returns: industry cumulative returns from 30 min before the statement
    headline = _load("headline", "11_headline.py")
    win = hr.event_windows(s.index, french.trading_days(), max(HOLDS))
    anchor = hr.anchor_prices(taq.load_nbbo(), taq.load_link())
    anchor = anchor[anchor["date"].isin(s.index)]
    stock = hr.stock_cumulative(anchor, headline.load_daily(win), win, max(HOLDS))
    icum = hr.portfolio_cumulative(stock, monthly, "ind49")
    icum.columns = icum.columns.astype(int)
    mcum = hr.portfolio_cumulative(stock, monthly, None)["MKT"]
    r0c, r40 = icum.xs(hr.CLOSE0, level="h"), icum.xs(0, level="h")
    m0c, m40 = mcum.xs(hr.CLOSE0, level="h"), mcum.xs(0, level="h")
    fac = hr.cumulative_factors(french.load_factors()[FACTORS], win)

    # Signal
    yc = cv.slope_change(fred.load(), s.index)
    d = yc["dslope"].dropna()
    s = s.reindex(d.index).dropna()
    d = d.reindex(s.index)
    rs = ols(d, s.rename("mps").to_frame())
    out.append("## The signal\n")
    out.append(f"{len(s)} scheduled meetings {s.index.min():%Y-%m} to {s.index.max():%Y-%m}. "
               f"Day-0 2s10s change: mean {100 * d.mean():.1f} bp, sd {100 * d.std():.1f} bp; "
               f"steepened at {(d > 0).sum()}, flattened at {(d < 0).sum()}, unchanged at "
               f"{(d == 0).sum()}. Correlation with MPS {d.corr(s):.2f} (slope on MPS "
               f"{rs.params['mps']:.2f}, t {rs.tvalues['mps']:.1f}): a tightening surprise "
               f"flattens the curve. 2y change sd {100 * yc['d2y'].reindex(s.index).std():.1f} "
               f"bp, 10y {100 * yc['d10y'].reindex(s.index).std():.1f} bp.\n")
    da = cv.slope_after(fred.load(), s.index, french.trading_days(), 20)
    out.append(f"Does the curve keep moving? Correlation of the day-0 slope change with the "
               f"change from the day-0 close to day 20: {d.corr(da):.2f} "
               f"(n {int(da.notna().sum())}).\n")
    mk = cv.loadings(pd.DataFrame({"MKT": m0c, "MKT 40-min": m40}), s, d, SCALE)
    out.append(f"Market: 0c D_L {fmt(mk.loc['MKT', 'D_L'], mk.loc['MKT', 'se_L'])}, "
               f"S {fmt(mk.loc['MKT', 'S'], mk.loc['MKT', 'se_S'])}; 40-min D_L "
               f"{fmt(mk.loc['MKT 40-min', 'D_L'], mk.loc['MKT 40-min', 'se_L'])}, S "
               f"{fmt(mk.loc['MKT 40-min', 'S'], mk.loc['MKT 40-min', 'se_S'])} (years, HC1).\n")

    # 1. Do slope loadings exist?
    rel0, L0 = reliability(r0c.reindex(s.index), m0c, s, d)
    rel4, L4 = reliability(r40.reindex(s.index), m40, s, d)
    out.append("## Step 1: do industries differ in slope loading?\n\n"
               "r_pt = a + bL (MPS x 0.01) + S (dSlope x 0.01), per FF49 industry (all 49, "
               "VW, formed at the prior month end), HC1. S is the return per 1 pp of "
               "steepening x 0.01, in years like duration. Reliability as in M3; the "
               f"permutation test ({N_PERM:,} draws) permutes the part of dSlope orthogonal "
               "to MPS, on returns in excess of the market.\n")
    rt = pd.DataFrame({"0c (primary)": rel0, "40-min (check)": rel4})
    out.append(rt.to_markdown(floatfmt=".2f"))
    top = L0.assign(t=L0["S"] / L0["se_S"]).sort_values("S")
    lab = (lambda ix: ", ".join(f"{names.get(int(i), i)} {top.loc[i, 'S']:.1f} "
                                f"({top.loc[i, 'se_S']:.1f})" for i in ix))
    out.append(f"\nHighest S (0c): {lab(top.index[::-1][:6])}.  \nLowest S: "
               f"{lab(top.index[:6])}.\n")

    # 2. Real-time curve portfolio
    W = cv.realtime_weights(r0c.reindex(s.index), s, d)
    ccum = cv.weighted_cumulative(icum, W)
    exante = pd.DataFrame({t: {"w'D_L": 0.0, "w'S": 0.0, "n": len(w)} for t, w in W.items()}).T
    for t, w in W.items():
        past = s.index[s.index < t]
        Lp = cv.loadings(r0c.reindex(past)[w.index], s[past], d[past], SCALE)
        exante.loc[t, "w'D_L"] = float(w @ Lp["D_L"].reindex(w.index))
        exante.loc[t, "w'S"] = float(w @ Lp["S"].reindex(w.index))
    lg = duration_legs(s, ev, monthly, r0c)
    rows = {"Curve portfolio": realized(ccum.xs(hr.CLOSE0, level="h"), s, d, m0c)}
    spreads = {}
    for name, L in lg.items():
        hi, lo = trade.legs_cumulative(icum, L)
        spreads[name] = (hi, lo)
        rows[name] = realized((hi - lo).xs(hr.CLOSE0, level="h"), s, d, m0c)
    rt2 = pd.DataFrame(rows).T
    rt2["market beta (0c)"] = [f"{b:.2f} ({se:.2f})" for b, se in
                               zip(rt2["beta"], rt2["beta se"])]
    first = min(W)
    max_wl, mean_ws = exante["w'D_L"].abs().max(), exante["w'S"].mean()
    last_w = W[max(W)].sort_values()
    wl = (lambda ix: ", ".join(f"{names.get(int(i), i)} {100 * last_w[i]:+.0f}" for i in ix))
    out.append("\n## Step 2: real-time level-neutral curve portfolio\n\n"
               "At each meeting from the 25th on, loadings on earlier meetings only; weights = "
               "cross-sectional residual of S on [1, D_L], scaled to $1 long / $1 short "
               f"(first portfolio {first:%Y-%m}, {len(W)} meetings). Ex ante (past data) "
               f"w'D_L = {max_wl:.1e} by construction and w'S averages {mean_ws:.1f}. Below: realized loadings at the meeting itself "
               "(out of sample, 0c window, HC1) and the beta on the market's 0c return. "
               "Duration trades: equal-weighted top 10 minus bottom 10 industries, as in "
               "`m5_duration_trade.md`.\n")
    out.append(rt2.drop(columns=["beta", "beta se"]).to_markdown())
    out.append(f"\nLast portfolio ({max(W):%Y-%m-%d}), weights in % of $1: largest long "
               f"{wl(last_w.index[::-1][:6])}; largest short {wl(last_w.index[:6])}.\n")

    # 3. The trade
    pos = cv.position(d)
    trows, prow, rob, series = [], [], [], {}
    for h in HOLDS:
        legs = {"Curve trade (signed by day-0 dSlope)":
                pos.reindex(list(W)) * cv.weighted_window(icum, W, hr.CLOSE0, h)}
        for name, (hi, lo) in spreads.items():
            sp = trade.window_return(hi, hr.CLOSE0, h) - trade.window_return(lo, hr.CLOSE0, h)
            legs[f"{name} (signed by MPS, for reference)"] = trade.position(s, "sign") * sp
        for name, r in legs.items():
            r = r.dropna()
            f = fac.xs(h, level="h")
            st = trade.stats(r, f)
            res = ols(r, f.reindex(r.index))
            se_m = r.std(ddof=1) / np.sqrt(len(r))
            se_a = res.bse["const"]
            per_year = len(r) / ((r.index.max() - r.index.min()).days / 365.25)
            e, lt = r[r.index.year <= 2007], r[r.index.year >= 2008]
            trows.append({"trade": name, "hold": f"0c -> {h}", **st,
                          "Mkt beta": res.params["Mkt_RF"],
                          "t 2003-07": trade.stats(e)["t"], "t 2008-23": trade.stats(lt)["t"]})
            prow.append({"trade": name, "hold": h, "MDE mean %": 100 * mde(se_m),
                         "MDE alpha %": 100 * mde(se_a),
                         "MDE alpha % per year": 100 * mde(se_a) * per_year})
            if name.startswith("Curve") and h == 20:
                series["curve20"] = r
                for k, ss in pdur.robustness_samples(s).items():
                    rr = r.reindex(ss.index).dropna()
                    rob.append({"sample": k, **trade.stats(rr, f)})
    tt = pd.DataFrame(trows).set_index(["trade", "hold"])
    out.append("## Step 3: one pre-specified trade\n\nAt the day-0 close, long the curve "
               "portfolio if the 2s10s slope rose on day 0, short if it fell; hold to the "
               "close of day 5 or day 20. Gross % per trade; alpha on FF5 + Mom compounded "
               "over days 1..h (HC1). The duration trades (signed by MPS) are shown for "
               "reference on the same meetings' windows.\n")
    out.append(tt.drop(columns=["Sharpe (ann.)"]).to_markdown(floatfmt=".2f"))
    out.append("\n### Curve trade, hold to day 20: robustness set\n")
    out.append(pd.DataFrame(rob).set_index("sample")[["n", "mean %", "t", "alpha %",
                                                      "alpha t"]].to_markdown(floatfmt=".2f"))
    out.append("\n### Power\n\nMinimum detectable effect: 2.80 x se (5% two-sided, 80% "
               "power), as in `m6_power_zlb.md`.\n")
    pt = pd.DataFrame(prow).set_index(["trade", "hold"])
    out.append(pt.to_markdown(floatfmt=".2f"))

    OUT.mkdir(parents=True, exist_ok=True)
    figure(L0, names, series["curve20"].sort_index().cumsum(), OUT / "ext_curve.png")
    csv = [L0.reset_index(names="port").assign(part="step1 loadings 0c"),
           L4.reset_index(names="port").assign(part="step1 loadings 40min"),
           rt.reset_index(names="stat").assign(part="step1 reliability"),
           rt2.reset_index(names="portfolio").assign(part="step2 realized"),
           tt.reset_index().assign(part="step3 trade"),
           pt.reset_index().assign(part="step3 power")]
    pd.concat(csv, ignore_index=True).to_csv(OUT / "ext_curve.csv", index=False,
                                             float_format="%.4f")
    path = OUT / "ext_curve.md"
    path.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
