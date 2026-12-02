"""Main trade: industries sorted on duration, with Chen's estimator as the sort (audit fixes,
Seth 2026-12-02).

Usage: python scripts/14_duration_trade.py   (or `make durtrade`)
Inputs as `make headline` plus CRSP daily from 2002 (betas) and the SF Fed file (ED1).
Writes data/processed/chen_ext_D.parquet (cached; delete to rebuild),
results/tables/m5_duration_trade.md / .csv and results/figures/m5_duration_trade.png.

1. Chen's stock-level estimator on all 162 meetings (`extension.chen_extended`), VW into the
   FF49 industries (ex financials and utilities) per meeting.
2. Real-time sorts: at each meeting, an industry's duration = its mean Chen D over earlier
   meetings (primary) or its regression duration on earlier meetings (comparison). First
   sort after 24 meetings.
3. Trade: equal-weighted top 10 minus bottom 10 industries, entered at the day-0 close
   (the surprise is public by then; no 40-minute entry), held to day 5 or 20, long after an
   easing surprise and short after a tightening one. Alpha on FF5 + Mom over days 1..h.
4. Does the sort work out of sample? Realized Chen D and realized 40-minute response of the
   spread at the meeting itself.
5. Horizon durations D(h) of each traded spread and the market, and the drift
   D(20) - D(0) with a meeting-bootstrap CI (replaces the same-day share as headline).
6. Characteristics test on Chen durations (fix 4): per-meeting industry Chen D on industry
   size, B/M, profitability and leverage.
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

from fomcdur.config import PROCESSED, RESULTS, raw_dir, settings
from fomcdur.data import french, taq
from fomcdur.extension import char_model as cm
from fomcdur.extension import chen_extended as ce
from fomcdur.extension import horizon_returns as hr
from fomcdur.extension import portfolio_durations as pdur
from fomcdur.extension import trade
from fomcdur.extension.horizon import bootstrap_drift, horizon_durations
from fomcdur.replication import chen_compare as cc
from fomcdur.replication import chen_exact as cx
from fomcdur.replication import chen_portfolios as cp
from fomcdur.replication.duration import event_duration
from fomcdur.stats.power import mde


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chen07 = _load("chen07", "07_chen_exact.py")
headline = _load("headline", "11_headline.py")

S = settings()
SCALE = S["duration"]["surprise_scale"]
FACTORS = headline.FACTORS
HOLDS = (5, 20)
SHOW_H = [0, hr.CLOSE0, 1, 5, 20]
N_BOOT = 999
CACHE = PROCESSED / "chen_ext_D.parquet"


# ---------------------------------------------------------------- 1. stock-level Chen D

def build_base(ev: pd.DataFrame, days: pd.DatetimeIndex) -> pd.DataFrame:
    """[permno, date, ret, beta, me, micro] per meeting (as scripts/07, all meetings)."""
    dsi = pd.read_parquet(raw_dir("crsp") / "dsi.parquet")
    dsi["date"] = pd.to_datetime(dsi["date"])
    # CRSP VW index as in the replication; our dsi pull ends in 2016, so later days use the
    # French market return (Mkt-RF + RF, daily corr 0.998 with vwretd over 1990-2016)
    f = french.load_factors()
    mkt = dsi.set_index("date")["vwretd"].astype("float64").combine_first(f["Mkt_RF"] + f["RF"])
    bp = french.load_me_breakpoints()
    crsp = chen07.CrspCache()
    pieces = []
    for t in days:
        d = crsp.get([t.year - 1, t.year])
        d["date"] = pd.to_datetime(d["date"])
        past = np.sort(d.loc[d["date"] < t, "date"].unique())[-cx.BETA_WINDOW:]
        win = d[d["date"].isin(past)]
        R = win.pivot_table(index="date", columns="permno", values="ret")
        last = win[win["date"] == past[-1]].copy()
        last["me"] = last["prc"].abs() * last["shrout"] / 1000.0
        b = cx.portfolio_betas(R, mkt, last.set_index("permno")["me"])
        u = last[["permno", "me", "siccd"]].copy()
        if "shrcd" in last:
            u = u[last["shrcd"].isin([10, 11]).to_numpy()]
        u = u[~cc.is_fin_util(u["siccd"])]
        prior = t + pd.offsets.MonthEnd(0) - pd.offsets.MonthEnd(1)
        me_m = d[d["date"] <= prior].sort_values("date").groupby("permno").tail(1)
        me_m = (me_m["prc"].abs() * me_m["shrout"] / 1000.0).set_axis(me_m["permno"])
        u["micro"] = u["permno"].map(me_m) < bp["p20"].get(prior, np.nan)
        x = (ev[ev["date"] == t].merge(b[["permno", "beta"]], on="permno")
             .merge(u[["permno", "me", "micro"]], on="permno"))
        pieces.append(x)
        print(f"[durtrade] {t:%Y-%m-%d}: {len(x):,} stocks", flush=True)
    return pd.concat(pieces, ignore_index=True)


def chen_stock_D(ev: pd.DataFrame, s: pd.Series) -> pd.DataFrame:
    if CACHE.exists():
        return pd.read_parquet(CACHE)
    base = build_base(ev, s.index)
    drf = ce.meeting_drf(s.index, raw_dir("sffed") / "monetary_policy_surprises.xlsx")
    dd = ce.stock_durations(base, drf)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    dd.to_parquet(CACHE, index=False)
    return dd


# ---------------------------------------------------------------- helpers

def fmt(D, se) -> str:
    return f"{D:.1f} ({se:.1f})"


def figure(curves: dict, path) -> None:
    fig, axes = plt.subplots(1, len(curves), figsize=(4.2 * len(curves), 3.6), sharey=False)
    for ax, (title, c) in zip(axes, curves.items()):
        x = [0.5 if h == hr.CLOSE0 else h for h in c.index]
        ax.fill_between(x, c["D"] - 1.96 * c["se"], c["D"] + 1.96 * c["se"],
                        color="#2a5d9f", alpha=0.15, lw=0)
        ax.plot(x, c["D"], color="#2a5d9f", marker="o", ms=2.5, lw=1.4)
        ax.axhline(0, color="0.6", lw=0.8)
        ax.axvline(0.5, color="0.8", lw=0.8, ls=":")
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("h (trading days; 0 = 40 min, 0.5 = day-0 close)", fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("D(h), years, 95% CI")
    fig.suptitle("Post-FOMC horizon durations of the traded spreads", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- main

def main() -> None:
    s, ev, monthly = pdur.build_inputs()
    s = s.sort_index()
    gen = f"\nGenerated {date.today()}. "  # noqa: DTZ011
    out, csv = ["# Main trade: industries sorted on FOMC duration (Chen's estimator)"], []

    # 1. Chen D per stock and industry-meeting
    dd = chen_stock_D(ev, s)
    kept = dd[dd["kept"].fillna(False).astype(bool) & ~dd["micro"].fillna(True).astype(bool)]
    ind = monthly.copy()
    ind.loc[cc.is_fin_util(ind["siccd"]), "ind49"] = np.nan
    pe = cp.per_event(kept, ind, "ind49")["vw"].unstack("port").sort_index()
    pe.columns = pe.columns.astype(int)
    r0, _ = pdur.event_portfolio_returns(ev, ind, "ind49", min_stocks=5)
    r0 = r0.reindex(s.index)
    names = (french.load_siccodes49().drop_duplicates("ind49")
             .set_index("ind49")["ind_name"].to_dict())

    n_ev = dd.groupby("date").size()
    share_kept = dd.groupby("date")["kept"].mean()
    out.append(gen + f"{len(s)} scheduled meetings {s.index.min():%Y-%m} to "
               f"{s.index.max():%Y-%m}. Chen's estimator on every meeting: median "
               f"{n_ev.median():,.0f} stocks per meeting, {100 * share_kept.mean():.0f}% kept "
               f"in [1, 300]; {pe.shape[1]} industries ex financials and utilities.\n")

    # Check against the replication on the 25 overlapping announcements
    rep_path = PROCESSED / "chen_exact_D.parquet"
    if rep_path.exists():
        rep = pd.read_parquet(rep_path)
        rep = rep[rep["kept"].fillna(False).astype(bool) & ~rep["micro"].astype(bool)]
        pr = cp.per_event(rep, ind, "ind49")["vw"].unstack("port")
        both = pr.index.intersection(pe.index)
        a = cp.summarize(cp.per_event(kept[kept["date"].isin(both)], ind, "ind49"))["vw"]
        b = cp.summarize(cp.per_event(rep[rep["date"].isin(both)], ind, "ind49"))["vw"]
        ag = cp.agreement(a, b)
        out.append(f"Check: on the {len(both)} meetings shared with the replication, industry "
                   f"durations with dRf = ED1 vs Chen's own dRf correlate {ag['pearson']:.2f} "
                   f"(rank {ag['spearman']:.2f}), mean gap {ag['gap a-b']:.1f} years.\n")

    # 2. Real-time sorts
    sorts = {"Chen sort": ce.realtime_mean(pe), "Regression sort": ce.realtime_ols(r0, s)}
    lg = {k: ce.legs(v) for k, v in sorts.items()}
    agree = ce.rank_agreement(sorts["Chen sort"], sorts["Regression sort"])
    first = min(lg["Chen sort"])
    out.append(f"Real-time sorts start {first:%Y-%m} (after {ce.MIN_PAST} meetings). Rank "
               f"correlation of the two sorts across industries, averaged over meetings: "
               f"{agree.mean():.2f} (last meeting {agree.iloc[-1]:.2f}).\n")
    last = sorts["Chen sort"][max(sorts["Chen sort"])].sort_values()
    lab = (lambda ix: ", ".join(names.get(int(i), str(i)) for i in ix))
    lr = sorts["Regression sort"][max(sorts["Regression sort"])].sort_values()
    out.append(f"At the last meeting: Chen sort long {lab(last.index[-10:][::-1])}; short "
               f"{lab(last.index[:10])}. Regression sort long {lab(lr.index[-10:][::-1])}; "
               f"short {lab(lr.index[:10])}.\n")

    # 3/4. Trade and out-of-sample check
    win = hr.event_windows(s.index, french.trading_days(), max(HOLDS))
    anchor = hr.anchor_prices(taq.load_nbbo(), taq.load_link())
    anchor = anchor[anchor["date"].isin(s.index)]
    stock = hr.stock_cumulative(anchor, headline.load_daily(win), win, max(HOLDS))
    icum = hr.portfolio_cumulative(stock, ind, "ind49")
    icum.columns = icum.columns.astype(int)
    mkt = hr.portfolio_cumulative(stock, monthly, None)["MKT"]
    fac_all = hr.cumulative_factors(french.load_factors()[FACTORS], win)
    pos = trade.position(s, "sign")

    spreads, rows, rob, oos = {}, [], [], []
    for name, L in lg.items():
        hi, lo = trade.legs_cumulative(icum, L)
        spreads[name] = (hi - lo).rename(name)
        for h in HOLDS:
            sp = trade.window_return(hi, hr.CLOSE0, h) - trade.window_return(lo, hr.CLOSE0, h)
            r = (pos.reindex(sp.index) * sp).dropna()
            st = trade.stats(r, fac_all.xs(h, level="h"))
            e, l_ = r[r.index.year <= 2007], r[r.index.year >= 2008]
            rows.append({"sort": name, "hold": f"0c -> {h}", **st,
                         "t 2003-07": trade.stats(e)["t"], "t 2008-23": trade.stats(l_)["t"]})
            if h == 20:
                for k, ss in pdur.robustness_samples(s).items():
                    rr = r.reindex(ss.index).dropna()
                    rob.append({"sort": name, "sample": k,
                                **trade.stats(rr, fac_all.xs(h, level="h"))})
        d_real = ce.realized_spread(pe, L)
        r_real = ce.realized_spread(r0, L)
        ed = event_duration(r_real.dropna(), s.reindex(r_real.dropna().index), SCALE)
        oos.append({"sort": name, "meetings": len(r_real.dropna()),
                    "realized Chen D, hi - lo": fmt(d_real.mean(),
                                                    d_real.std() / np.sqrt(d_real.count())),
                    "realized regression D(0), hi - lo": fmt(ed["D"], ed["se"])})
    tab = pd.DataFrame(rows).set_index(["sort", "hold"])
    out.append("## Trade\n\nEqual-weighted top 10 minus bottom 10 FF49 industries by real-time "
               "duration; enter at the day-0 close, long after easing (MPS < 0), short after "
               "tightening; gross % per trade; alpha on FF5 + Mom compounded over days 1..h "
               "(HC1).\n")
    out.append(tab.drop(columns=["Sharpe (ann.)"]).to_markdown(floatfmt=".2f"))
    out.append("\n### Robustness, hold to day 20\n")
    rb = pd.DataFrame(rob).set_index(["sort", "sample"])
    out.append(rb[["n", "mean %", "t", "alpha %", "alpha t"]].to_markdown(floatfmt=".2f"))
    out.append("\n## Does the sort predict duration out of sample?\n\nAt each meeting, the "
               "spread between the real-time top-10 and bottom-10 industries in (a) Chen's D "
               "measured at that meeting (mean across meetings, se) and (b) the 40-minute "
               "return regressed on MPS (years, HC1).\n")
    out.append(pd.DataFrame(oos).set_index("sort").to_markdown())

    # 5. Horizon durations and drift
    series = {"Market": mkt, **spreads}
    curves, hrows = {}, []
    for name, cum in series.items():
        c = horizon_durations(cum.dropna(), s, None, None, SCALE)
        c = c.loc[headline.order(c.index)]
        curves[name] = c
        sub = s.reindex(cum.dropna().index.get_level_values("event").unique()).dropna()
        d0 = bootstrap_drift(cum, sub, 0, 20, N_BOOT, scale=SCALE)
        dc = bootstrap_drift(cum, sub, hr.CLOSE0, 20, N_BOOT, scale=SCALE)
        hrows.append({"portfolio": name, **{f"D({headline.hlabel(h)})":
                                            fmt(c.loc[h, "D"], c.loc[h, "se"]) for h in SHOW_H},
                      "drift D(20)-D(0) [95% CI]": f"{d0['drift']:.1f} [{d0['lo']:.1f}, {d0['hi']:.1f}]",
                      "drift D(20)-D(0c) [95% CI]": f"{dc['drift']:.1f} [{dc['lo']:.1f}, {dc['hi']:.1f}]"})
        csv.append(c.reset_index().assign(part="D(h)", portfolio=name))
    out.append("\n## Horizon durations and drift\n\nD(h): regression of the cumulative "
               "return from 30 minutes before the statement to horizon h on MPS x 0.01 "
               "(years, HC1). Drift: D(20) minus D(0) (or the day-0 close), with a 999-draw "
               "meeting-bootstrap CI; it is the headline in place of the D(0)/D(20) ratio, "
               "which is unstable when D(20) is near zero. Spreads: from the first real-time "
               "sort.\n")
    out.append(pd.DataFrame(hrows).set_index("portfolio").T.to_markdown())

    # 6. Characteristics test on Chen durations
    finutil = cc.is_fin_util(monthly["siccd"])
    zbar = cm.industry_chars(cm.add_z(ind, finutil))
    long = pe.stack().rename("D").reset_index()
    long.columns = ["event", "port", "D"]
    long["month"] = long["event"] + pd.offsets.MonthEnd(0) - pd.offsets.MonthEnd(1)
    long = long.merge(zbar.reset_index(), on=["month", "port"], how="inner")
    zc = list(cm.CHARS)
    cf = ce.char_fit(long, zc)
    ctab = pd.DataFrame({"b (years per sd)": cf["b"], "se": cf["se"],
                         "t": cf["b"] / cf["se"]})
    out.append("\n## Characteristics test on Chen durations (redo of M3 step 2)\n\n"
               "Per-meeting industry Chen D on the industry's VW rank-z characteristics at "
               "the prior month end, meeting fixed effects, se clustered by meeting. "
               f"{cf['n']:,} industry-meetings, {cf['meetings']} meetings, "
               f"{cf['industries']} industries.\n")
    out.append(ctab.to_markdown(floatfmt=".2f"))
    out.append(f"\nShare of the cross-industry variance of mean Chen D explained by the "
               f"characteristics: {100 * cf['R2 of industry means']:.0f}%.")

    # 7. Power and the zero lower bound (Seth, 2026-12-02)
    bm = hr.portfolio_cumulative(stock, monthly, "bm_dec")
    legs_cum = {name: trade.legs_cumulative(icum, L) for name, L in lg.items()}
    legs_cum["B/M 10-1 (ex-post)"] = (bm[10], bm[1])
    trades = {}
    for name, (hi, lo) in legs_cum.items():
        for h in HOLDS:
            sp = trade.window_return(hi, hr.CLOSE0, h) - trade.window_return(lo, hr.CLOSE0, h)
            trades[(name, h)] = (pos.reindex(sp.index) * sp).dropna()
    prow = []
    for (name, h), r in trades.items():
        st = trade.stats(r, fac_all.xs(h, level="h"))
        se_m = r.std(ddof=1) / np.sqrt(len(r))
        se_a = st["alpha %"] / st["alpha t"] / 100
        per_year = len(r) / ((r.index.max() - r.index.min()).days / 365.25)
        prow.append({"trade": name, "hold": h, "n": len(r), "mean %": 100 * r.mean(),
                     "MDE mean %": 100 * mde(se_m), "alpha %": st["alpha %"],
                     "MDE alpha %": 100 * mde(se_a),
                     "MDE alpha % per year": 100 * mde(se_a) * per_year,
                     "MDE Sharpe (ann.)": mde(se_m) / r.std(ddof=1) * np.sqrt(per_year)})
    ptab = pd.DataFrame(prow).set_index(["trade", "hold"])
    out7 = ["# Power and the zero lower bound",
            gen + "**Power.** Minimum detectable effect (MDE): the smallest true mean or "
            "FF5 + Mom alpha per trade that a two-sided 5% test detects with 80% power, "
            "2.80 x its standard error (`stats.power`). Per year: x trades per year in the "
            "sample. Entry at the day-0 close, signed by the surprise.\n",
            ptab.to_markdown(floatfmt=".2f")]
    zrows = []
    for k, ss in pdur.zlb_samples(s).items():
        row = {"sample": k, "meetings": len(ss), "mean |MPS| bp": f"{100 * ss.abs().mean():.1f}"}
        c = horizon_durations(mkt.dropna(), ss, None, None, SCALE)
        row["market D(0)"] = fmt(c.loc[0, "D"], c.loc[0, "se"])
        row["market D(20)"] = fmt(c.loc[20, "D"], c.loc[20, "se"])
        row["market drift D(20)-D(0)"] = f"{c.loc[20, 'D'] - c.loc[0, 'D']:.1f}"
        row["Chen estimator: share kept"] = f"{100 * share_kept.reindex(ss.index).mean():.0f}%"
        for name, L in lg.items():
            dr = ce.realized_spread(pe, L).reindex(ss.index).dropna()
            row[f"{name}: realized Chen D spread"] = fmt(dr.mean(),
                                                         dr.std() / np.sqrt(max(len(dr), 1)))
        for (name, h), r in trades.items():
            if h != 20:
                continue
            rr = r.reindex(ss.index).dropna()
            if len(rr) > 5:
                st = trade.stats(rr, fac_all.xs(h, level="h"))
                row[f"{name} 0c->20: mean % (t) / alpha t"] = (
                    f"{st['mean %']:.2f} ({st['t']:.1f}) / {st['alpha t']:.1f} [n {len(rr)}]")
        zrows.append(row)
    out7 += [("\n**Zero lower bound.** Meetings with the target range at 0-0.25% going in "
              "(2008-12-17 to 2015-12-16 and 2020-03-16 to 2022-03-16) vs the rest. Market D "
              "in years (HC1 se); trades start 2006-10 except B/M.\n"),
             pd.DataFrame(zrows).set_index("sample").T.to_markdown(floatfmt=".1f")]
    (RESULTS / "tables").mkdir(parents=True, exist_ok=True)
    (RESULTS / "tables" / "m6_power_zlb.md").write_text("\n".join(out7) + "\n")
    csv.append(ptab.reset_index().assign(part="power"))
    print("\n".join(out7))

    # outputs
    (RESULTS / "tables").mkdir(parents=True, exist_ok=True)
    (RESULTS / "figures").mkdir(parents=True, exist_ok=True)
    figure(curves, RESULTS / "figures" / "m5_duration_trade.png")
    csv += [tab.reset_index().assign(part="trade"), rb.reset_index().assign(part="robustness"),
            ctab.reset_index().assign(part="chars")]
    pd.concat(csv, ignore_index=True).to_csv(RESULTS / "tables" / "m5_duration_trade.csv",
                                             index=False, float_format="%.4f")
    pe.to_csv(PROCESSED / "chen_ext_industry_D.csv", float_format="%.3f")
    path = RESULTS / "tables" / "m5_duration_trade.md"
    path.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
