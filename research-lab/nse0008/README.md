# NSE-0008 — Index Variance-Risk-Premium Program (code)

Research code for NSE-0008. Findings, classifications, and gates live in
[`../edge-search-ledger.md`](../edge-search-ledger.md) (register + Ledger entries) — this folder is the
reproducible **evidence** behind them. Data-quality controls: [`../data-quality-incidents.md`](../data-quality-incidents.md).

**Status (parked candidate, not promoted):** *Positive long-run VIX²-minus-realized-variance spread with
catastrophic tail; modern 90% downside-corridor premium positive under the available sample but
boundary-sensitive and single-crash-dependent; exact historical adjudication data-ceilinged (ThetaData strip ~2020+).*

All scripts read API keys from `.env`/env — none hardcode secrets. Node scripts run with `node`;
Python with `py -3` (needs `thetadata pandas pyarrow` for the ThetaData scripts).

## Files → phases
| File | Phase | What it does |
|---|---|---|
| `nse0008_engine.mjs` | 0 | Contract & **settlement engine** + frozen 14-case test suite (incl. the retracted-0DTE max-loss bug as a permanent regression test). SPY/SPX/SPXW kept as separate products. |
| `nse0008_coverage.py` | 0 | ThetaData/OPRA coverage + quote-quality probe (SPY/SPX/SPXW depth ~2020+, field availability, flag rates). |
| `vrp_slice.py` | 1 (first look) | First raw IV−RV slice (ATM 30d, ThetaData) — the exploratory pull that motivated the formal study. |
| `nse0008_phase1a.py` | 1A | **Model-free implied-variance engine + validation suite** (flat-surface recovery, zero-bid trim, etc.) → SPXW near-30d matched-maturity, non-overlapping raw premium. |
| `nse0008_repair.py` | 1A repair + bridge | Real SPX (Yahoo ^GSPC) realized; Wilson unit test; independent COVID reconciliation; VIX↔strip bridge (corr 0.999); **long-history VIX-based premium 1990–2026** (mean CI excludes 0). |
| `nse0008_p1a5.py` | 1A.5 | Current-era gate: per-era inference (2014-26 / 2020-26 mean CIs **span 0**), structural break, calendar-anchor robustness, HF-RV sensitivity, premium-budget heuristic. |
| `nse0008_p1a6.py` | 1A.6 | **Costed downside-corridor engine + validation** (90/85/80% of forward); corridor IV−RV; tail-cost decomposition; Feb-2020 reconciliation. Primary 90% corridor mean CI **>0** but boundary-sensitive. |
| `ws1_benchmarks.mjs` | 1A.7-F WS1 | Public Cboe strategy-benchmark falsification (PUT/PUTY/CNDR/BFLY/PPUT/CLL vs SPX-TR) across six crises. Premise survived; modern era weakened (CNDR CAGR +7.4→+0.8). |

## Data sources (all free / already-licensed)
- **ThetaData** (`thetadata` lib, `THETADATA_API_KEY`): SPY/SPX/SPXW EOD option strips, ~2020+ (the executable ceiling).
- **Polygon** (`POLYGON_API_KEY`): equity/index daily bars.
- **Yahoo `^GSPC` / `^SP500TR`**: SPX price & total-return 1990+ (free).
- **FRED `VIXCLS`**: VIX 1990+ (free). **Cboe CDN**: PUT/BXM/CNDR/… strategy-index histories (free, public levels).

## Open next steps (not begun; require approval)
Phase 1B is **held** (1A.6 gate #2: positive only at the 90% boundary). Exact adjudication needs deeper SPX
strip history (2005–2019) — pursued **zero-cost** via WS4 (Cboe free-sample request) and WS5 (academic WRDS/
OptionMetrics partnership), both **drafted, not sent**. No delta/tenor/structure selection, no Phase 1B, no live capital.
