"""M4 headline, M5 trade and M6 robustness table (simplified plan, Seth 2026-12-01).

Usage: python scripts/11_headline.py   (or `make headline`)
Same inputs as `make horizons` (TAQ, CRSP daily through 2024, FRED DGS2/DGS10, French).
Writes results/tables/m4_headline.md, m5_trade.md, m6_robustness.md, m456_headline.csv and
results/figures/m4_headline.png.

- M4: market and B/M 10-1 (deciles ex financials and utilities), D(h) at h = 0 (40 min),
  0c (day-0 close), 1, 5, 20, with and without yield controls; same-day share D(0)/D(20)
  with a meeting bootstrap.
- M5: trade the B/M 10-1 spread from the day-0 close to day 20, signed by the surprise
  (`fomcdur.extension.trade`); alpha on FF5 + Mom over the same days.
- M6: the headline numbers across the robustness set, plus the note on Chen's trim.
"""

from __future__ import annotations

from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fomcdur.config import RESULTS, settings
from fomcdur.data import fred, french, taq, wrds_pull
from fomcdur.extension import horizon_returns as hr
from fomcdur.extension import portfolio_durations as pdur
from fomcdur.extension import trade
from fomcdur.extension.horizon import bootstrap_drift, bootstrap_same_day_share, horizon_durations
from fomcdur.stats.ols import ols

S = settings()
SCALE = S["duration"]["surprise_scale"]
H = S["sample"]["max_horizon"]
SHOW_H = [0, hr.CLOSE0, 1, 5, 20]
FACTORS = ["Mkt_RF", "SMB", "HML", "RMW", "CMA", "Mom"]
HOLD = 20
COST = 0.004  # per trade: ~10bp per side on each of the two legs, in and out

CHEN_NOTE = """## Note on Chen's [1, 300] trim (from M2)

Chen (2022) keeps a stock-meeting only if its duration ratio -r / MPS lies in [1, 300] years
and drops the rest. That rule selects on noise. About 40% of stock-level ratios are negative
in every size decile, and small stocks' day-0 returns are about three times as volatile
(sd 6.4% vs 2.0%). So the trim drops more small stocks, and the small stocks it keeps
are the ones with extreme positive ratios. Applied
to our own daily ratios at his 47 meetings, it turns a flat untrimmed size profile (7.6 to
11.9 years) into a falling one (80 to 47). Applied to our intraday ratios it gives 49 to 24
(his file: 48 to 36). His coverage of our universe rises from 19% of decile-1 stocks to 62%
of decile-10 stocks. The high durations of small stocks, and much of the level, therefore
come from the trim, not from cash-flow timing. Without the trim, on 40-minute intraday
returns and value-weighted portfolios, small stocks react *less* than large ones (size
10-1 = +1.8, se 0.5). A second, mechanical issue: the dER_M his estimates imply is about
0.514 x the 40-minute market return, so a beta-one stock's duration is close to
9.75 / 0.514 = 19 years by construction, so Chen's measure ranks stocks by how much more
they move than beta x the market's move. Since the 2026-12-02 design audit the main trade
sorts on Chen's estimator (`m5_duration_trade.md`) with the untrimmed regression as the
comparison; the two rank industries in nearly opposite orders. We do not propose a new
measure.
"""


def hlabel(h) -> str:
    return "0c" if h == hr.CLOSE0 else str(h)


def order(idx) -> list:
    return sorted(idx, key=lambda x: 0.5 if x == hr.CLOSE0 else x)


def curve(cum: pd.Series, s: pd.Series, dy=None) -> pd.DataFrame:
    c = horizon_durations(cum.dropna(), s, dy, None, SCALE)
    return c.loc[order(c.index)]


def cell(c: pd.DataFrame, h) -> str:
    return f"{c.loc[h, 'D']:.1f} ({c.loc[h, 'se']:.1f})"


def load_daily(windows: pd.DataFrame) -> pd.DataFrame:
    dates = set(windows["date"])
    parts = []
    for y in sorted({d.year for d in dates}):
        d = wrds_pull.load_crsp([y], columns=["permno", "date", "ret", "prc"])
        d["date"] = pd.to_datetime(d["date"])
        d = d[d["date"].isin(dates)]
        d["permno"] = d["permno"].astype("int64")
        d[["ret", "prc"]] = d[["ret", "prc"]].astype(float)
        parts.append(d)
    return pd.concat(parts, ignore_index=True)


def ci(draws: np.ndarray) -> str:
    return f"[{np.nanpercentile(draws, 2.5):.2f}, {np.nanpercentile(draws, 97.5):.2f}]"


def figure(curves: dict, path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    for ax, (title, (c, c2)) in zip(axes, curves.items()):
        x = [0.5 if h == hr.CLOSE0 else h for h in c.index]
        ax.fill_between(x, c["D"] - 1.96 * c["se"], c["D"] + 1.96 * c["se"],
                        color="#2a5d9f", alpha=0.15, lw=0)
        ax.plot(x, c["D"], color="#2a5d9f", marker="o", ms=2.5, lw=1.4, label="no controls")
        ax.plot([0.5 if h == hr.CLOSE0 else h for h in c2.index], c2["D"], color="#c0392b",
                lw=1.2, ls="--", label="yield controls")
        ax.axhline(0, color="0.6", lw=0.8)
        ax.axvline(0.5, color="0.8", lw=0.8, ls=":")
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("h (trading days; 0 = 40 min, 0.5 = day-0 close)", fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("D(h), years, 95% CI")
    axes[0].legend(fontsize=8, frameon=False)
    fig.suptitle("Post-FOMC horizon durations, 162 meetings 2003-2023", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main() -> None:
    s, _, monthly = pdur.build_inputs()
    td = french.trading_days()
    win = hr.event_windows(s.index, td, H)
    anchor = hr.anchor_prices(taq.load_nbbo(), taq.load_link())
    anchor = anchor[anchor["date"].isin(s.index)]
    stock = hr.stock_cumulative(anchor, load_daily(win), win, H)

    dy = hr.level_changes_from(fred.load(("DGS2", "DGS10")), win, base_offset=0)
    dy = pd.concat([dy, (dy.xs(0, level="h").assign(h=hr.CLOSE0)
                         .set_index("h", append=True) * 0)]).sort_index()
    fac = hr.cumulative_factors(french.load_factors()[FACTORS], win).xs(HOLD, level="h")

    mkt = hr.portfolio_cumulative(stock, monthly, None)["MKT"]
    bm = hr.portfolio_cumulative(stock, monthly, "bm_dec")
    hml = (bm[10] - bm[1]).rename("B/M 10-1")
    series = {"Market": mkt, "B/M 10-1": hml}
    samples = pdur.robustness_samples(s)
    gen = f"\nGenerated {date.today()}. "  # noqa: DTZ011
    csv = []

    # ---------------------------------------------------------------- M4 headline
    out4 = ["# M4 headline: post-FOMC horizon durations, market and B/M 10-1",
            gen + "D(h) in years (HC1 se): minus the slope of the cumulative VW return from "
            "the TAQ midpoint 30 minutes before the statement to horizon h, on MPS x 0.01. "
            "h = 0: 40-minute window; 0c: day-0 close; 1, 5, 20: close of trading day h. "
            "Yield controls: 2y and 10y Treasury changes from the day-0 close to day h. B/M "
            "deciles: NYSE breakpoints, ex financials and utilities. "
            f"{len(s)} scheduled meetings, {s.index.min():%Y-%m} to {s.index.max():%Y-%m}.\n"]
    curves, cols, shares = {}, {}, []
    for name, cum in series.items():
        c0, c1 = curve(cum, s), curve(cum, s, dy)
        curves[name] = (c0, c1)
        cols[f"{name}"] = [cell(c0, h) for h in SHOW_H]
        cols[f"{name}, yield controls"] = [cell(c1, h) for h in SHOW_H]
        for spec, c in (("no controls", c0), ("yield controls", c1)):
            csv.append(c.reset_index().assign(part="M4", portfolio=name, spec=spec))
        draws = bootstrap_same_day_share(cum.drop(index=hr.CLOSE0, level="h").dropna(), s,
                                         None, None, h_end=20, n_boot=999)
        dr0 = bootstrap_drift(cum.dropna(), s, 0, 20, 999, scale=SCALE)
        drc = bootstrap_drift(cum.dropna(), s, hr.CLOSE0, 20, 999, scale=SCALE)
        shares.append({"portfolio": name,
                       "drift D(20)-D(0)": dr0["drift"], "lo": dr0["lo"], "hi": dr0["hi"],
                       "drift D(20)-D(0c)": drc["drift"], "lo ": drc["lo"], "hi ": drc["hi"],
                       "D(0)/D(20)": c0.loc[0, "D"] / c0.loc[20, "D"],
                       "share 95% CI": ci(draws)})
    t = pd.DataFrame(cols, index=[hlabel(h) for h in SHOW_H])
    t.index.name = "h"
    out4.append(t.to_markdown())
    out4.append("\n### Drift D(20) - D(0), headline (no controls, 999 meeting-bootstrap "
                "draws, 95% interval lo-hi); the same-day share is kept for reference\n")
    out4.append(pd.DataFrame(shares).set_index("portfolio").to_markdown(floatfmt=".2f"))
    out4.append("\nThe drift is the headline since the 2026-12-02 design audit: the ratio "
                "is unstable when D(20) is close to zero in a draw. B/M was chosen after "
                "seeing its full-sample drift, so it is an ex-post comparison; the main "
                "traded spread is the duration sort in `m5_duration_trade.md`.")

    # ---------------------------------------------------------------- M5 trade
    out5 = ["# M5: trading the post-FOMC drift in the B/M 10-1 spread",
            gen + "Enter at the day-0 close, hold the B/M 10-1 spread (VW deciles, NYSE "
            "breakpoints, ex financials and utilities) to the close of day h. Long after an "
            "easing surprise (MPS < 0), short after a tightening one. One trade per "
            "scheduled meeting with a nonzero surprise; returns per trade (not annualized), "
            "Sharpe annualized with the sample's meetings per year. Alpha: intercept of the "
            f"trade return on FF5 + Mom compounded over days 1..{HOLD} (HC1). Net: "
            f"{COST * 1e4:.0f}bp per trade.\n"]
    rows = []
    for h in (5, HOLD):
        r = trade.trade_returns(bm[10], bm[1], s, h, hr.CLOSE0)
        f = hr.cumulative_factors(french.load_factors()[FACTORS], win).xs(h, level="h")
        for label, cost in (("gross", 0.0), ("net", COST)):
            rows.append({"hold": f"0c -> {h}", "": label, **trade.stats(r, f, cost)})
    out5.append(pd.DataFrame(rows).set_index(["hold", ""]).to_markdown(floatfmt=".2f"))
    r20 = trade.trade_returns(bm[10], bm[1], s, HOLD, hr.CLOSE0)
    rows = [{"sample": k, **trade.stats(r20.reindex(ss.index).dropna(), fac)}
            for k, ss in samples.items()]
    rob5 = pd.DataFrame(rows).set_index("sample")
    out5.append(f"\n### Robustness, hold to day {HOLD}, gross\n")
    out5.append(rob5.to_markdown(floatfmt=".2f"))
    out5.append("\nThe trade is close to a signed HML position, so the alpha above is against "
                "unsigned factors (it asks whether the drift is a factor premium earned "
                "anyway). Factor betas are in the CSV.")
    f_res = ols(r20, fac.reindex(r20.index))
    csv.append(pd.DataFrame({"part": "M5", "portfolio": "trade h20 betas",
                             "spec": f_res.params.index, "D": f_res.params.values,
                             "se": f_res.bse.values}))
    csv.append(rob5.reset_index().assign(part="M5", portfolio="trade h20"))

    # ---------------------------------------------------------------- M6 robustness
    rows = []
    for k, ss in samples.items():
        row = {"sample": k, "meetings": len(ss)}
        for name, cum in series.items():
            c = curve(cum, ss)
            row[f"{name} D(0)"] = cell(c, 0)
            row[f"{name} D(20)"] = cell(c, 20)
            row[f"{name} D(0)/D(20)"] = f"{c.loc[0, 'D'] / c.loc[20, 'D']:.2f}"
        st = rob5.loc[k]
        row["trade mean % (t)"] = f"{st['mean %']:.2f} ({st['t']:.1f})"
        row["trade alpha % (t)"] = f"{st['alpha %']:.2f} ({st['alpha t']:.1f})"
        rows.append(row)
    rob = pd.DataFrame(rows).set_index("sample")
    out6 = ["# M6: robustness of the headline results",
            gen + "Each row re-estimates the M4 headline and the M5 trade (hold to day 20, "
            "gross) on a subset of meetings. D in years (se); trade mean and alpha in % per "
            "trade (t).\n", rob.T.to_markdown(), "\n" + CHEN_NOTE]

    # ---------------------------------------------------------------- outputs
    (RESULTS / "tables").mkdir(parents=True, exist_ok=True)
    (RESULTS / "figures").mkdir(parents=True, exist_ok=True)
    figure(curves, RESULTS / "figures" / "m4_headline.png")
    pd.concat(csv, ignore_index=True).to_csv(RESULTS / "tables" / "m456_headline.csv",
                                             index=False, float_format="%.4f")
    for fname, lines in (("m4_headline.md", out4), ("m5_trade.md", out5),
                         ("m6_robustness.md", out6)):
        (RESULTS / "tables" / fname).write_text("\n".join(lines) + "\n")
        print("\n".join(lines) + "\n")
    print("Wrote results/tables/m4_headline.md, m5_trade.md, m6_robustness.md")


if __name__ == "__main__":
    main()
