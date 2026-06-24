# Cross-Asset Intraday-vs-Overnight Split — Optional Tickers (DIA/XLK/XLF/XLE/TLT/GLD)

**Date:** 2026-06-17 · **Verdict:** KILL (no tradeable intraday edge on any optional ticker) — but a real cross-asset *insight* documented
Script: `ml/experiments/crossasset_overnight_20260617.py`. Daily official-auction OHLC, 2010 → 2026 (~4,137 days/ticker; XLE/TLT/GLD fetched from Polygon).

## Why this test exists
The mission lists optional tickers "if data quality is strong," and they were never tested. They matter for
one real reason: **TLT (bonds) and GLD (gold) are different asset classes**, so the lab's central finding —
"intraday direction is a coin flip; the drift lives overnight" — might not generalize. If a non-equity ETF
carried a genuine *positive intraday* drift, that would be a real new intraday lead. Tested directly.

## Results — overnight (close→open) vs intraday (open→close) leg, gross + net of cost
| ticker | class | ON/day | ON win | ON ann | ID/day | ID win | ID ann | ID net@5bp | ID net@2bp |
|--------|-------|--------|--------|--------|--------|--------|--------|-----------|-----------|
| SPY | eq idx | +0.0281% | 54.9% | +7.3% | +0.0233% | 54.7% | +6.0% | −0.0267% | +0.0033% |
| QQQ | eq idx | +0.0463% | 56.0% | +12.4% | +0.0294% | 54.3% | +7.7% | −0.0206% | +0.0094% |
| IWM | eq idx | +0.0472% | 54.8% | +12.6% | −0.0007% | 51.5% | −0.2% | −0.0507% | −0.0207% |
| DIA | eq idx | +0.0229% | 54.1% | +5.9% | +0.0199% | 53.8% | +5.1% | −0.0301% | −0.0001% |
| XLK | eq sect | +0.0428% | 54.8% | +11.4% | +0.0325% | 53.8% | +8.5% | −0.0175% | +0.0125% |
| XLF | eq sect | +0.0289% | 52.6% | +7.6% | +0.0143% | 52.4% | +3.7% | −0.0357% | −0.0057% |
| XLE | eq sect | +0.0321% | 53.1% | +8.4% | −0.0025% | 50.9% | −0.6% | −0.0525% | −0.0225% |
| **TLT** | **bonds** | **−0.0150%** | **49.1%** | **−3.7%** | **+0.0184%** | **51.9%** | **+4.7%** | −0.0316% | −0.0016% |
| GLD | gold | +0.0367% | 53.5% | +9.7% | −0.0004% | 49.8% | −0.1% | −0.0504% | −0.0204% |

## The cross-asset INSIGHT (the valuable part)
- **The "drift lives overnight" rule is EQUITY-SPECIFIC, not universal.** All 7 equity ETFs (indices + sectors) are overnight-dominated.
- **TLT (bonds) is the clean counterexample — and it REVERSES the pattern:** its overnight leg is *negative* (−3.7%/yr, 49% win) while its intraday leg is *positive* (+4.7%/yr). Mechanistically sensible: bond risk-premium/curve moves concentrate in the US cash session, and overnight bond moves are often risk-off gap reversions.
- **GLD (gold) behaves like equities** (overnight +9.7%/yr, intraday flat) — its drift is also overnight.

## Why it is still a KILL (the honesty check)
**No optional ticker has a positive intraday leg net of realistic cost.**
- TLT's +4.7%/yr intraday drift is a **51.9% coin flip** (not 75–85%) and goes **negative net of even 2bp** (−0.0016%/day) — clearly negative at the lab's 5bp standard. Buying open / selling close every day = ~252 round-trips/yr; gross drift < spread.
- The "POS-DRIFT?" auto-flags (SPY/QQQ/XLK) are an artifact of the optimistic 2bp threshold; all are **net-5bp negative** and ~54% win.
- Same disease as everything else: a small real gross drift that the spread eats. Fails gate 1 on every ticker.

## Lesson learned
The central no-trade finding now holds across **9 tickers and 3 asset classes** — intraday direction never
produces a *tradeable* net-of-cost drift, in equities, bonds, or gold. The genuinely new fact is that the
**overnight effect is an equity phenomenon, and bonds (TLT) carry their drift intraday instead** — but even
that bond intraday drift is sub-cost and a coin flip, so it is not the mission's strategy. **Constructive
residue:** if cost could be driven to ~1bp (TLT is liquid), the TLT *intraday* leg is the only place a
positive-drift, lower-frequency hold even exists — worth a footnote for a low-cost execution context, not a
retail intraday strategy. **Final verdict: KILL** (insight retained; strengthens NO-TRADE robustness).
