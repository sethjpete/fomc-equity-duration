# Scratch: VAR denominator and premium checks (2026-12-04/05)

Throwaway exploration behind PR 20. Not maintained, not part of the locked results, and not
run by any make target. Kept only so the numbers quoted in the thread can be traced.
The tidy versions are `scripts/16_var_denominator.py` and `scripts/17_explore_trades.py`.

- `t2.py`: rebuild of Chen Table 2 and the same-months comparison with our D.
- `premium.py`, `premium_h.py`: 162-meeting decile test and the day 1..21 holding curve.
- `build_ext.py`: rebuilds data/processed/chen_ext_D.parquet.
- The rest: VAR grid, intraday window and Chabi-Yo-Loudis checks summarised in
  results/tables/var_denominator.md.
