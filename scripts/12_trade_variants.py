"""M5 follow-up: variants of the post-FOMC trade, all reported (Seth, 2026-12-01).

Usage: python scripts/12_trade_variants.py   (or `make variants`)
Same inputs as `make headline`. Writes results/tables/m5_trade_variants.{md,csv}.

Grid (every cell reported, including failures):
- signal: B/M 10-1 (VW deciles, as M5) or an industry trade (equal-weighted top 10 minus
  bottom 10 FF49 industries by 40-minute duration estimated on earlier meetings only);
- entry: the day-0 close only. The 40-minute-mark entry (s + 10 min) was dropped in the
  design audit (2026-12-02): the SF Fed surprise is measured until s + 20 min, so it is not
  known at s + 10 (look-ahead);
- hold: to the close of day 5, 10 or 20;
- sizing: sign of the surprise, size-scaled (MPS / past mean |MPS|), or only the top third
  of surprises by |MPS| (threshold from earlier meetings).
Alpha: intercept on FF5 + Mom compounded over days 1..h (HC1). Gross returns.
"""

from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

import pandas as pd

from fomcdur.config import RESULTS
from fomcdur.data import fred, french, taq  # noqa: F401  (patched in tests)
from fomcdur.extension import horizon_returns as hr
from fomcdur.extension import portfolio_durations as pdur
from fomcdur.extension import trade

_spec = importlib.util.spec_from_file_location(
    "headline", Path(__file__).with_name("11_headline.py"))
headline = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(headline)

HOLDS = (5, 10, 20)
ENTRIES = {"day-0 close": hr.CLOSE0}
SIZINGS = ("sign", "scaled", "top third")


def main() -> None:
    s, _, monthly = pdur.build_inputs()
    s = s.sort_index()
    td = french.trading_days()
    win = hr.event_windows(s.index, td, max(HOLDS))
    anchor = hr.anchor_prices(taq.load_nbbo(), taq.load_link())
    anchor = anchor[anchor["date"].isin(s.index)]
    stock = hr.stock_cumulative(anchor, headline.load_daily(win), win, max(HOLDS))
    fac_all = hr.cumulative_factors(french.load_factors()[headline.FACTORS], win)

    bm = hr.portfolio_cumulative(stock, monthly, "bm_dec")
    ind = hr.portfolio_cumulative(stock, monthly, "ind49")
    legs = trade.realtime_rank_legs(ind.xs(0, level="h"), s)
    ind_hi, ind_lo = trade.legs_cumulative(ind, legs)
    signals = {"B/M 10-1": (bm[10], bm[1]), "Industry hi-lo": (ind_hi, ind_lo)}
    pos = {k: trade.position(s, k) for k in SIZINGS}

    rows = []
    for sig, (hi, lo) in signals.items():
        for ename, entry in ENTRIES.items():
            for h in HOLDS:
                sp = trade.window_return(hi, entry, h) - trade.window_return(lo, entry, h)
                fac = fac_all.xs(h, level="h")
                for sz in SIZINGS:
                    r = (pos[sz].reindex(sp.index) * sp).dropna()
                    st = trade.stats(r, fac)
                    early, late = r[r.index.year <= 2007], r[r.index.year >= 2008]
                    rows.append({"signal": sig, "entry": ename, "hold": h, "sizing": sz,
                                 **st,
                                 "t 2003-07": trade.stats(early)["t"] if len(early) > 2 else None,
                                 "t 2008-23": trade.stats(late)["t"] if len(late) > 2 else None})
    tab = pd.DataFrame(rows)
    n_sig = int((tab["alpha t"].abs() > 1.96).sum())
    first_ind = min(legs) if legs else None

    out = ["# M5 follow-up: trade variants (all reported)",
           (f"\nGenerated {date.today()}. Gross returns per trade (%), t-stats, annualized "  # noqa: DTZ011
            "Sharpe, hit rate, and alpha on FF5 + Mom compounded over days 1..h (HC1). "
            "Positions: +1 = long the high-duration leg after an easing surprise. "
            "Sign: -sign(MPS). Scaled: -MPS / mean |MPS| of earlier meetings. Top third: "
            "only meetings with |MPS| above the 67th percentile of earlier meetings. "
            "Industry legs: equal-weighted top 10 and bottom 10 FF49 industries by 40-minute "
            "duration estimated on earlier meetings only (first trade "
            f"{first_ind:%Y-%m} after 24 meetings). Entry at the day-0 close only (the "
            "40-minute entry used a surprise measured until 20 minutes after the statement, "
            "so it had look-ahead; dropped 2026-12-02). B/M was chosen after seeing its "
            "full-sample drift, so it is an ex-post comparison; the main trade is "
            "`m5_duration_trade.md`.\n"
            if first_ind is not None else "")]
    show = tab.drop(columns=["Sharpe (ann.)"]).set_index(["signal", "entry", "hold", "sizing"])
    out.append(show.to_markdown(floatfmt=".2f"))
    out.append(f"\n**Multiple testing.** {len(tab)} variants on the same {len(s)} meetings; "
               f"{n_sig} have |alpha t| > 1.96. With independent tests about "
               f"{0.05 * len(tab):.1f} would by chance; these variants overlap heavily, so "
               "a lone significant cell is weak evidence. A variant counts only if it is "
               "significant and has the same sign in both subperiods.")
    (RESULTS / "tables").mkdir(parents=True, exist_ok=True)
    tab.to_csv(RESULTS / "tables" / "m5_trade_variants.csv", index=False, float_format="%.4f")
    path = RESULTS / "tables" / "m5_trade_variants.md"
    path.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
