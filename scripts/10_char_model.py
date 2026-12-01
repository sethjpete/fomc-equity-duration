"""M3 step 2: pooled characteristic model of day-0 duration, and its out-of-sample check.

Usage: python scripts/10_char_model.py   (or `make charmodel`)
Same inputs as `make portfolios` (TAQ midpoints, CRSP, Compustat + CCM, French, SF Fed).
Writes results/tables/m3_char_model.md, m3_char_model.csv (fit by sample),
m3_char_model_coefs.csv (expanding-window coefficients by month).
Method in `fomcdur.extension.char_model`.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from fomcdur.config import RESULTS, settings
from fomcdur.extension import char_model as cm
from fomcdur.extension import portfolio_durations as pdur
from fomcdur.portfolios import assign_quantiles
from fomcdur.replication.chen_compare import is_fin_util

S = settings()
SCALE = S["duration"]["surprise_scale"]
MIN_STOCKS = 5
MIN_EVENTS = 24  # meetings before the first out-of-sample fit (~3 years)
LABELS = {"b0": "constant (avg stock)", "z_size": "size (log ME)", "z_bm": "B/M",
          "z_prof": "profitability", "z_lev": "leverage"}


def md(df: pd.DataFrame, **kw) -> str:
    return df.to_markdown(**kw)


def main() -> None:
    s, ev, monthly = pdur.build_inputs()
    monthly = cm.add_z(monthly.reset_index(drop=True), is_fin_util(monthly["siccd"]))
    r_i, _ = pdur.event_portfolio_returns(ev, monthly, "ind49", MIN_STOCKS)
    zbar = cm.industry_chars(monthly)
    panel = cm.event_panel(r_i, zbar, s)
    samples = pdur.robustness_samples(s)

    out = ["# M3 step 2: characteristic model of FOMC day-0 duration",
           (f"\nGenerated {date.today()}. Pooled over FF49 industries and meetings: "  # noqa: DTZ011
            "r_pt = a_p + (b0 + b' zbar_p) (-MPS_t x 0.01) + e. zbar = VW average of "
            "within-month rank z-scores at the prior month end (size for all stocks; B/M, "
            "profitability, leverage ex financials and utilities, missing = 0). Industry "
            "fixed effects; se clustered by meeting. b in years of duration per 1 sd of the "
            "characteristic. Day-0 return: TAQ midpoints [-30, +10] min.")]

    # ---------------------------------------------------------------- 1. coefficients
    rows, fits = [], {}
    for name, ss in samples.items():
        f = cm.fit(panel[panel["event"].isin(ss.index)], scale=SCALE)
        fits[name] = f
        for k in f["b"].index:
            rows.append({"sample": name, "term": k, "b": f["b"][k], "se": f["se"][k],
                         "t": f["b"][k] / f["se"][k], "meetings": f["meetings"],
                         "obs": f["n"]})
    coef = pd.DataFrame(rows)
    w = coef.assign(cell=[f"{b:.2f} ({se:.2f})" for b, se in zip(coef["b"], coef["se"])]
                    ).pivot(index="term", columns="sample", values="cell")
    w = w.loc[list(LABELS), [c for c in pdur.SAMPLE_ORDER if c in w.columns]]
    w.index = [LABELS[i] for i in w.index]
    out.append(f"\n## 1. Pooled fit ({len(panel):,} industry-meetings, "
               f"{panel['event'].nunique()} meetings)\n")
    out.append(md(w))

    # ---------------------------------------------------------------- 2. cross-section
    d_ind = pdur.duration_table(r_i, s, SCALE)
    d_ind = d_ind[d_ind["sample"] == "all"].set_index("portfolio")
    zmean = panel.groupby("port")[list(cm.CHARS)].mean()
    dhat = pd.Series(cm.fitted(zmean, fits["all"]["b"]), index=zmean.index)
    D, se = d_ind["D"].reindex(dhat.index), d_ind["se"].reindex(dhat.index)
    r2 = 1 - ((D - D.mean()) - (dhat - dhat.mean())).var() / D.var()
    ceiling = pdur.signal_share(D, se)
    zs = zmean.std()
    out.append("\n## 2. How much of the industry duration spread do characteristics explain?\n")
    out.append(f"Across the 49 industries (full sample): corr(D, D_hat) = {D.corr(dhat):.2f}, "
               f"rank corr = {D.rank().corr(dhat.rank()):.2f}; sd of D = {D.std():.1f}, sd of "
               f"D_hat = {dhat.std():.1f}. Share of the cross-industry variance of D "
               f"explained = {r2:.2f}, against a ceiling (signal share, the part that is not "
               f"sampling noise) of {ceiling:.2f}. Industry characteristics vary much less "
               "than stocks' (sd of the industry means of zbar: "
               + ", ".join(f"{LABELS[k]} {v:.2f}" for k, v in zs.items()) + ").")
    worst = (D - dhat).sort_values()
    out.append("\nLargest misses (D - D_hat, years): under-predicted "
               + ", ".join(f"ind {int(i)} {v:+.1f}" for i, v in worst.tail(5)[::-1].items())
               + "; over-predicted "
               + ", ".join(f"ind {int(i)} {v:+.1f}" for i, v in worst.head(5).items()) + ".")

    # ---------------------------------------------------------------- 3. out of sample
    dh, coefs = cm.expanding_fitted(panel, monthly, MIN_EVENTS, SCALE)
    monthly["dhat"] = dh
    monthly["dhat_q"] = assign_quantiles(monthly.assign(nyse=monthly["exchcd"] == 1)
                                         .dropna(subset=["ind49"]), "dhat", 5, by="month",
                                         breakpoint_mask="nyse").reindex(monthly.index)
    rq, nq = pdur.event_portfolio_returns(ev, monthly, "dhat_q")
    rq = rq.dropna(how="all")
    rq["5-1"] = rq[5] - rq[1]
    s_oos = s.reindex(rq.index).dropna()
    tq = pdur.duration_table(rq, s_oos, SCALE)
    wq = pdur.wide(tq)
    pred = (monthly.dropna(subset=["dhat_q"])
            .assign(wd=lambda d: d["dhat"] * d["me"])
            .groupby("dhat_q")[["wd", "me"]].sum())
    wq.insert(0, "avg D_hat", (pred["wd"] / pred["me"]).reindex(wq.index).map(
        lambda v: f"{v:.1f}" if pd.notna(v) else ""))
    wq.loc["5-1", "avg D_hat"] = f"{(pred['wd'] / pred['me']).loc[5] - (pred['wd'] / pred['me']).loc[1]:.1f}"
    wq["median stocks"] = [f"{v:.0f}" if pd.notna(v) else "" for v in nq.median().reindex(wq.index)]
    wq.index = [f"Q{i}" if i != "5-1" else "Q5-Q1" for i in wq.index]
    out.append("\n## 3. Out of sample: quintiles of real-time D_hat\n")
    out.append(f"Coefficients re-estimated at each month end on meetings up to then (first "
               f"fit after {MIN_EVENTS} meetings, {coefs.index.min():%Y-%m}); every stock gets "
               "D_hat = b0 + b'z, sorted into quintiles (NYSE breakpoints, all common stocks), "
               f"VW, held over the next month's meeting. {len(s_oos)} out-of-sample meetings, "
               f"{s_oos.index.min():%Y-%m} to {s_oos.index.max():%Y-%m}. Realized D (se) by "
               "sample; 'avg D_hat' is the VW predicted duration averaged over months.\n")
    out.append(md(wq))
    last = coefs.iloc[-1]
    out.append("\nExpanding-window coefficients, first and last fit: "
               + "; ".join(f"{LABELS[k]} {coefs[k].iloc[0]:.2f} -> {last[k]:.2f}"
                           for k in coefs.columns) + ".")

    # ---------------------------------------------------------------- outputs
    (RESULTS / "tables").mkdir(parents=True, exist_ok=True)
    pd.concat([coef.assign(part="pooled fit"),
               tq.rename(columns={"portfolio": "term", "D": "b"}).assign(part="oos quintiles")],
              ignore_index=True).to_csv(RESULTS / "tables" / "m3_char_model.csv",
                                        index=False, float_format="%.4f")
    coefs.to_csv(RESULTS / "tables" / "m3_char_model_coefs.csv", float_format="%.4f")
    path = RESULTS / "tables" / "m3_char_model.md"
    path.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
