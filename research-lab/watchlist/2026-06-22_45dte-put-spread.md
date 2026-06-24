# WATCHLIST — 45-DTE SPY 20-delta put spread (the program's best lead; survives crashes, not yet significant)

**Date:** 2026-06-22 · **Grade: B− (WATCHLIST, unresolved)** · Scripts: `longer_dte.py`, `longer_dte_crash.py`
Found by following the 0DTE post-mortem: 0DTE died because premium (~$0.30) < bid/ask cost. At 45 DTE the
premium is dollars ($1.50), so the cost problem is SOLVED. Sell the ~20-delta put, buy $10 lower, hold to expiry.

## Results (CORRECT settle, conservative fills, day-block CI clustered by expiration)
- 2022-2026 (n=136): net/$width +0.029, **CI [-0.019, +0.071]** (includes 0), 90% win, ~+30%/yr in-sample.
- **Full 2018-2026 incl. crashes (n=255): +0.0141/$width, CI [-0.014, +0.039] (includes 0), 90% win, ~+13%/yr.**
- Per-year net/contract: 2018 -$125, 2019 +$139, **2020 (COVID) -$6 ≈flat**, 2021 +$244, 2022 +$4, 2023 +$147, 2024 +$246, 2025 +$150, 2026 +$161. **Positive 6/9 yrs.**

## Why it's the best lead AND why it's not confirmed
✅ **Survives real crashes** — held THROUGH COVID & volmageddon; crash years were flat-to-small-loss, NOT wipeouts (defined risk held; good years compensate). Not "pennies before a steamroller" in the ruinous sense.
✅ Cost problem solved (premium >> spread). ✅ Positive point estimate (+13%/yr). ✅ 90% win, 6/9 yrs +.
❌ **NOT statistically significant** — even 8 yrs + both crashes, the day-block CI INCLUDES ZERO. The +13%/yr is within the noise; the crash-year variance is the issue. By the bar that killed everything else, this is unresolved, not confirmed.

## Honest disposition & next steps
WATCHLIST "maybe" — the only candidate the whole project produced that survives crashes with a positive estimate, but it does not clear significance. Resolve via: (1) **forward paper-track** (variance is what time resolves); (2) more power — SPX (richer premium + 1256 tax), other deltas/widths/tenors, condor (add call side); (3) control the spread width (worst -$3000 trade was a sparse-strike wide spread — cap width or skip); (4) proper overlapping-hold drawdown/Sharpe (holds overlap ~6 at once). NOT a deploy until the CI excludes zero out-of-sample.

## SPX confirmation (2026-06-22) — richer instrument, SAME answer (`spx_45dte.py`)
SPX(SPXW) 45-DTE 20-delta put spread, $75 wide, 357 trades 2018-2026: net/$width **+0.0142, CI [-0.009, +0.035]** (still includes 0), 89% win, ~+13%/yr. Per-yr: 2018 -$407, 2019 +$1289, 2020 -$314, 2022 -$641, 2023 +$1350, 2024 +$2078, 2025 +$681, 2026 +$2121 (6/9 +, crashes survived).
- **KEY: net edge/unit-risk is IDENTICAL to SPY (+0.0142 vs +0.0141)** — efficient markets; SPX's richer gross premium is offset by richer realized risk → same thin NET edge. The "SPX is richer" hope was real for gross premium, NOT net edge.
- **In-sample tests EXHAUSTED**: best instrument (SPX) + longest history (2018) + both crashes, and the CI still includes zero. More backtesting = overfitting. The +13%/yr is real-looking, crash-surviving, but NOT statistically confirmable. Resolution is FORWARD TIME only (variance-limited, not data-limited). Disposition: WATCHLIST "unresolved, leaning positive" — forward paper-track to settle real-vs-zero; do NOT deploy on an unconfirmed CI-includes-zero edge.
