# Contraction → Straddle (non-directional long volatility)

**Verdict: KILL** · Tested 2026-06-17 · Research-Lab iteration (post-convergence, new-frontier test)

> **MODELED-PROXY OPTIONS CAVEAT (read first):** there is ZERO sourced options/IV/chain data in-repo. Every straddle premium here is a MODELED PROXY (Black-Scholes ATM both legs, proxy IV {SPY 0.13 / QQQ 0.18 / IWM 0.22}, spread {0DTE 6% / weekly 5%}, slip 1%/leg — the wedge from `ml/experiments/opt_breakeven_cycle01.py`). Per the rule "if even the proxy fails, it is a clean KILL" — the proxy fails decisively AND the signal loses to random entry, so this never reaches WATCHLIST.

## Strategy
- **Plain-English thesis:** the lab proved intraday *direction* is a coin flip but *volatility expansion after a contraction* is real (inside-bar/NR7 expand 76–86% — `killed/2026-06-17_inside-bar-nr7-continuation.md`). So don't bet direction — bet the MOVE: open a long ATM **straddle** (call + put) on a contraction signal and profit if price moves far enough either way.
- **Markets:** SPY, QQQ, IWM
- **Timeframe:** 5m, 15m intraday; daily NR7/IB/NR4 → next session
- **Entry rules:** completed contraction bar t (inside-bar / NR4 / NR7) → open modeled ATM straddle at t+1 open
- **Exit rules:** hold-to-session-close (0DTE), fixed-hold {4,6,8,12 bars}, or next-session close (daily)
- **Stop rule:** none (honest hold-to-horizon straddle dollars)
- **Target rule:** none
- **Time-exit rule:** session close (intraday) / next close (daily)

## Results (14 cells: {IB,NR4,NR7} × {5m,15m,daily} × holds)
- **Number of trades:** 1,254–65,585 per cell (well powered)
- **"Win rate" (% straddles closing profitable net cost):** 10.0%–23.1%
- **Average win:** +24% to +96% of premium
- **Average loss:** −15% to −63% of premium
- **Profit factor:** 0.17–0.45 (all < 1)
- **Expectancy per trade:** **−8.94% to −35.70% of premium**; day-block bootstrap CI95 excludes 0 on the LOSING side in all 14 cells
- **Max drawdown:** monotone-down equity in every cell (e.g. NR7 5m unit-maxDD −19,561 over 65,585 trades)
- **Cost assumptions:** MODELED PROXY — BS ATM both legs, proxy IV 0.13/0.18/0.22, spread 6%/5%; pay ask+slip both legs in, hit bid−slip both legs out
- **Slippage assumptions:** 1% per leg, each side (MODELED PROXY)
- **Buy-and-hold / long-vol baseline:** the random-entry null IS the "hold a straddle every bar" baseline — signal loses to it
- **Random-entry comparison:** signal-minus-random edge NEGATIVE in every cell (NR7 15m: SPY −6.10% / QQQ −5.54% / IWM −4.37%), **p(null≥obs)=1.000**; best case daily-IB QQQ p=0.021 but still −7.21% absolute
- **Year-by-year:** only 2020 & 2022 (high realized vol) show small intraday positives (+4% to +15%); all other years and all daily/fixed-hold cells negative. Carried by realized vol exceeding proxy IV in two years; no persistence
- **Per-ticker:** all three negative everywhere. SPY (lowest IV) least-bad (−13% to −27%); IWM (highest IV) worst (−37% to −43%)
- **Parameter stability:** stable in the WRONG direction — negative across all contraction defs × timeframes × holds; no fragile-positive island
- **IV sensitivity (decisive):** expectancy flips −30.3% (IV×1.0) → +39.3% (IV×0.5); crossover ≈ IV×0.66. Any "positive" is purely a bet that proxy IV is ~35% too high — an unsourced-assumption artifact, not the signal

## Final verdict: KILL
- **Decisive statistic:** the contraction signal produces a *smaller* straddle move than a random bar — signal-minus-random edge −4.4% to −6.1% of premium, p=1.000 in every intraday cell.
- **Why it failed:** a contraction bar is *by construction* a low-volatility bar, and intraday vol is autocorrelated, so the forward window stays quieter than average — the signal is **anti-predictive of the very move it must buy**. The "76–86% expand" is range-of-next-bar expansion (a low bar), far below the ~0.68%+ move a straddle needs to break even.
- **Lesson learned:** contraction→expansion is real but **unmonetizable in both forms** on these liquid index ETFs — dead as a directional breakout AND as a non-directional straddle. To bet volatility you need a signal that selects *forward* vol (not realized-low vol), and real NBBO option pricing. Re-open ONLY with (a) a real option chain AND (b) a forward-vol-selecting signal.

## Artifacts
- Harness: `ml/experiments/contraction_straddle_20260617.py`
- Results JSON: `ml/experiments/contraction_straddle_20260617.json`
- Full log: `ml/experiments/contraction_straddle_out.txt`
- Cost model: `ml/experiments/opt_breakeven_cycle01.py`
- Ruling: `docs/OFFICIAL/ARCHITECT_LOG.md` (2026-06-17)
