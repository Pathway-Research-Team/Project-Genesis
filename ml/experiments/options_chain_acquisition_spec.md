# Options-Chain Acquisition Spec — DECISION-READY (NEW ACQUISITION)

<!-- [options-economist 2026-06-16] Procurement spec for real options NBBO/IV to honestly re-run opt_breakeven_cycle01.py
     Reason: live test proves current Polygon key (Starter) has ZERO priced-options entitlement; Cycle-01 dollar verdict
             is dominated by an UNSOURCED proxy IV (sensitivity swings $-win 25-35 pts). Cannot ship a $ claim without real mids.
     Revisit: stale on any vendor price change; re-verify every cited URL before a buy. Re-run breakeven harness once data lands. -->

> **CHARTER GUARDRAIL.** This is a research/propose-only seat. **No purchase made, no procurement action taken.**
> This entire document is a **NEW ACQUISITION** requiring a **human buy decision** on cost + latency + point-in-time
> availability. Every price below carries a source URL + access date; anything unverified is in Open Questions, not invented.
> Routes to `inventor` for synthesis, then a human funds it. Mission window (holdout): **2026-01-01 .. 2026-06-10**.

---

## 1. CURRENT POLYGON KEY — ACTUAL OPTIONS ACCESS (LIVE-TESTED, not assumed)

Key source: `NEXT_PUBLIC_POLYGON_API_KEY` in `.vercel/.env.production.local` (env-only; never printed/hardcoded).
Declared plan label: `NEXT_PUBLIC_POLYGON_PLAN="starter"`. Code path that consumes it: `ml/server/config.py:12`
(`POLYGON_API_KEY = os.environ.get('POLYGON_API_KEY')`), used by `ml/server/data/polygon.py` (stock/index aggs only).
NOTE: Polygon rebranded to **massive.com** (Oct 2025); upgrade/pricing links now resolve to `massive.com/pricing`.

Tested live 2026-06-16 via `curl` against the real key. Honest results — endpoint, HTTP verdict, interpretation:

| # | Endpoint | Request (real SPY contract / ticker) | Result | Verdict |
|---|----------|--------------------------------------|--------|---------|
| 1 | Stock daily aggs (control) | `v2/aggs/ticker/SPY/range/1/day/...` | `status=OK, resultsCount=2` | WORKS (baseline good) |
| 2 | Options **reference contracts** | `v3/reference/options/contracts?underlying_ticker=SPY` | `status=OK`, returns `O:SPY260616C00500000` ... | WORKS — **metadata only (free tier)** |
| C | Stock **minute** aggs (control) | `v2/aggs/ticker/SPY/range/1/minute/2026-06-12` | `status=OK, resultsCount=5` | WORKS (isolates the options gate below) |
| A | Option **daily aggs** (active SPY call) | `v2/aggs/ticker/O:SPY260616C00550000/range/1/day/2026-05-01..06-13` | `status=OK, resultsCount=0` | **NO DATA** (empty, not priced) |
| A' | Option **daily aggs** (deep-ITM, wide window) | `.../range/1/day/2026-04-01..06-13` | `status=ERROR` | **NOT ENTITLED** (aggs hard-fail) |
| B | Option **minute** aggs | `v2/aggs/ticker/O:SPY260616C00550000/range/1/minute/2026-06-12` | `status=OK, resultsCount=0` | **NO DATA** |
| C | Option **NBBO quotes** | `v3/quotes/O:SPY260616C00550000` | `status=NOT_AUTHORIZED` "not entitled… upgrade your plan" | **BLOCKED** |
| D | Option **chain snapshot** (IV+greeks+NBBO) | `v3/snapshot/options/SPY` | `status=NOT_AUTHORIZED` | **BLOCKED** |
| 6 | Single-contract **snapshot** (IV/greeks) | `v3/snapshot/options/SPY/O:SPY...` | `status=NOT_AUTHORIZED` | **BLOCKED** |
| - | Option **trades** | `v3/trades/O:SPY260616C00550000` | `status=NOT_AUTHORIZED` | **BLOCKED** |
| - | Unified snapshot | `v3/snapshot?ticker.any_of=O:SPY...` | result is an error stub `{error,message,ticker}`, all priced fields `None` | **BLOCKED** |
| E | True **VIX** index (`I:VIX`) | `v2/aggs/ticker/I:VIX/range/1/day/...` | `status=NOT_AUTHORIZED` | **BLOCKED** (indices not entitled) |

**VERDICT (sourced from the table above, not assumed):** the current key returns **ZERO priced options data and no true VIX**.
- The ONLY options surface that works is the **reference/contracts metadata** endpoint (contract tickers/strikes/expiries) — useful for
  building the contract universe, **worthless for premium/IV**.
- Option **aggregates** return empty (`resultsCount=0`) or `ERROR`; option **quotes/trades/snapshot/greeks/IV** and **`I:VIX`** return
  `NOT_AUTHORIZED`. This **confirms the Starter tier** and matches the third-party note that "Options Data is unavailable in the Starter
  tier" (qveris guide, verified May 25 2026 — URL below).
- **Latency on the key even where it works = the Starter 15-minute-delayed feed** (Starter tier spec). No real-time anything.
- This is the data wall every Cycle-01 desk seat flagged. The proxy-IV verdict (no 0DTE bucket clears the 80% $-gate; only weekly debits
  approach it: SPY-late 84.8%, QQQ-early 82.4%) **cannot be made honest on this key** — `opt_breakeven_cycle01.py:28` `PROXY_IV` is a
  placeholder, and the script's own header (lines 5-9) says so.

---

## 2. VENDOR COMPARISON — historical options NBBO/IV for SPY/QQQ/IWM, point-in-time

Requirement to satisfy: **quote-at-signal-bar** NBBO (bid/ask) **+ implied volatility** for SPY/QQQ/IWM, 0DTE + short-dated weeklies,
covering **2026-01-01 .. 2026-06-10**, at intraday (≤1-minute) granularity. EOD settlement IV is **forward-peeking** and disqualified.

| Vendor / product | Price (USD) | History depth & start | PIT granularity | NBBO | IV+greeks | RT vs delayed | SPY/QQQ/IWM | Source URL + access date |
|---|---|---|---|---|---|---|---|---|
| **ThetaData — Standard** | **$80/mo** | 8 yrs (covers holdout) | **tick-level** (every OPRA NBBO) | Yes | Yes (IV+greeks per NBBO, "standard offering") | both (RT + historical) | Yes (5,000+ symbols; ETFs incl.) | thetadata.net/pricing (acc. 2026-06-16); IV/greeks-included per flashalpha.com/articles/flashalpha-vs-thetadata-options-greeks-iv-api (acc. 2026-06-16, art. 2026-03-29) |
| ThetaData — Value | $40/mo | 4 yrs | 1-minute | Yes | (not stated at Value tier) | both | Yes | thetadata.net/pricing (acc. 2026-06-16) |
| ThetaData — Pro | $160/mo | 12 yrs | tick-level | Yes | Yes | both | Yes | thetadata.net/pricing (acc. 2026-06-16) |
| **ORATS — 1-min intraday** | **$199/mo** sub OR **$1,500 one-time** historical (+ $1–2k S3 transfer) | Aug 2020 – present (covers holdout) | **1-minute snapshot** | Yes (callBid/AskPrice) | **Yes — bid/mid/ask IV + delta/gamma/theta/vega** (smoothed SMV) | both | Yes (5,000+ symbols) | orats.com/one-minute-data (acc. 2026-06-16) |
| **Cboe DataShop — Option Quote Intervals (1-min NBBO)** | **$1,500 per request-month** (ad-hoc); separate monthly sub also offered | Jan 2018 – present (covers holdout) | 1-minute interval (NBBO snapshot) | Yes (NBBO quote+size+OHLCV/interval) | **No — IV/greeks is the separate "…with Calcs" product** | historical only (DataShop is not a live feed) | Yes (all OPRA-listed US ETFs incl. SPY) | datashop.cboe.com/option-quote-intervals + per-request-month $1,500 figure via SEC filing ref sec.gov/files/rules/sro/c2/2025/34-104366-ex5.pdf (acc. 2026-06-16) |
| Cboe DataShop — Quote Intervals **with Calcs** (adds IV/greeks) | **> $1,500/request-month** (exact = OPEN QUESTION) | Jan 2018 – present | 1-minute | Yes | Yes | historical only | Yes | datashop.cboe.com/option-quotes-intervals-with-calcs-subscription (page JS-gated; price not exposed — Open Q) |
| **Polygon / Massive — Options Developer** | ~$99/mo (blended stock+options tier; options-specific scope = Open Q) | 15+ yrs claimed; **options chain history limited (~1yr noted)** | aggregates; quote depth = Open Q | partial | partial | options **delayed** at Developer | Yes | qveris.ai/guides/polygon-pricing-optimized (verified May 25 2026, acc. 2026-06-16) — "Options Data unavailable in Starter; available Developer/Advanced" |
| Polygon / Massive — Options Advanced | ~$199/mo | 15+ yrs | tick-level options history | Yes | **Yes — real-time greeks + IV** | **real-time** | Yes | qveris guide (acc. 2026-06-16); massive.com/pricing (JS-gated, exact options-tier price = Open Q) |

Notes on honesty:
- ThetaData base-tier **IV/greeks inclusion** is per a third-party comparison (flashalpha, 2026-03-29); the ThetaData pricing page itself
  did not explicitly list IV per tier (Open Question — confirm with vendor that **Standard** $80 includes historical IV, not just NBBO).
- Cboe DataShop is **historical-only** (no live feed) and **plain Quote Intervals excludes IV** — you must buy the "with Calcs" variant
  for IV, whose exact price is **not exposed** on the JS-gated page (Open Question).
- All Polygon/Massive options-tier exact prices are JS-gated behind `massive.com/pricing`; figures shown are third-party-reported and must
  be confirmed on the vendor invoice before purchase (Open Question).

---

## 3. EXACT DATASET SPEC — to honestly re-run `opt_breakeven_cycle01.py` with real mids

Replaces the placeholders in `ml/experiments/opt_breakeven_cycle01.py`: `PROXY_IV` (line 28), `SPREAD_PCT` (line 31),
`SLIPPAGE_PCT` (line 32). Join key from the calib artifact `ml/experiments/artifacts/calib_movesize_cycle01.json`
is currently **day-keyed only** (`day, prob, label, move_pct, abs_move`) — see Open Question OQ-1 (needs a signal-bar timestamp).

### Required fields (per option observation, at the signal bar)
| Field | Type | Use in harness | PIT / leakage rule |
|---|---|---|---|
| `underlying` | SPY/QQQ/IWM | route to ticker | — |
| `quote_ts` | UTC timestamp (≤1-min) | **the signal-bar quote** | **MUST equal the V6 decision bar** (early≈hour≤11, late≈hour≥12 per `config.py:49-53`). NOT EOD. |
| `expiration` | date | 0DTE = same trading day; weekly = next Fri | — |
| `strike` | float | ATM = strike nearest underlying at `quote_ts` | strike chosen from contracts that **existed at `quote_ts`** (no survivorship) |
| `contract_type` | call/put | call for prob≥0.75, put for prob≤0.25 | direction from the model, not the outcome |
| `bid`, `ask` | float | **mid = (bid+ask)/2 = real entry premium**; replaces BS proxy | **at `quote_ts`**, never EOD settle |
| `bid_size`, `ask_size` | int | fill-probability / liquidity gate (COST WEDGE) | at `quote_ts` |
| `iv` (bid_iv, mid_iv, ask_iv) | float | replaces `PROXY_IV`; the IV-crush input | **quote-time IV**; EOD settlement IV = forward-peek → BANNED |
| `delta, gamma, theta, vega` | float | decay-vs-move race; theta is the 0DTE killer | at `quote_ts` |
| `underlying_px @ quote_ts` | float | spot for moneyness + breakeven | at `quote_ts` (already have via Polygon stock minute aggs — TEST C passed) |
| **exit-bar quote** (same fields @ exit) | — | **path-aware exit premium** (TP/SL or 4pm close) | exit bar must be **forward-in-time from entry**; intraday stop decided from the *intraday path*, never the EOD bar |

### Coverage
- Tickers: **SPY, QQQ, IWM**. Expiries: **0DTE (same-day)** and **short-dated weeklies (1–~10 trading days; covers swing horizons)**.
- Depth: **every trading day 2026-01-01 .. 2026-06-10** (~110 obs/ticker/session per calib artifact: SPY-late n=110, SPY-early n=110).
- For each signal: the **full local strike neighborhood** at `quote_ts` (≥ ±5 strikes around ATM) so strike selection is honest, not a
  single cherry-picked contract.
- Plus **intraday underlying minute bars** for entry→exit path (already entitled on current key — keep using Polygon for the underlying).

### Point-in-time guarantee (the non-negotiable)
- The option mid + IV used as the **entry** must be the quote **at the V6 signal bar timestamp**, identical to what `ml/server/v6/features.py`
  sees live (train/serve parity). Using **EOD settlement IV/mid is forward-peeking** and voids the result.
- The **exit** premium must come from a bar **strictly after** entry; an intraday TP/SL must be decided from the **intraday quote path**,
  never from the EOD/close bar (this is the execution-leakage rule that feeds `edge-prosecutor`'s red-team and `ml-engineer`'s veto).
- Chain selection must use only contracts **listed/active at `quote_ts`** (no survivorship via today's `expired=true` listing).

---

## 4. RECOMMENDATION (single, with tradeoffs)

**Buy ThetaData Standard ($80/mo) for the historical backtest** — pending vendor confirmation that Standard includes historical IV (OQ-2).

Rationale (cost ÷ coverage ÷ latency):
- **Cheapest path that clears the bar.** $80/mo gives **tick-level OPRA NBBO + IV/greeks, 8-yr history** (covers the whole holdout) for
  SPY/QQQ/IWM. Tick-level lets us snap the quote **exactly at the signal bar** — the strongest possible PIT guarantee, strictly better than
  1-minute snapshots for the 0DTE decay-vs-move race.
- **vs ORATS ($199/mo or $1,500 one-time):** ORATS is excellent and unambiguously ships IV+greeks (bid/mid/ask IV), but it is **1-minute
  snapshot** (not tick) and costs more; the one-time $1,500 + $1–2k transfer is a fine *alternative* if a recurring sub is unwanted. Pick
  ORATS over ThetaData if vendor confirms ThetaData Standard does **not** include historical IV (then ORATS $1,500 one-time is the value play).
- **vs Cboe DataShop ($1,500/request-month, +more for "with Calcs"):** authoritative OPRA source but **most expensive per coverage-month**,
  historical-only, and IV is a separate paid product. Reserve as the **audit/ground-truth** source, not the primary feed.
- **vs Polygon/Massive Options Advanced (~$199/mo):** only attractive because it **reuses the existing integration** (`ml/server/data/polygon.py`)
  and is the **same vendor**, but exact options-tier price is JS-gated (OQ-3) and Developer-tier options are delayed.

### Real-time feed: separate decision, needed only for LIVE execution (NOT the backtest)
- The recommendation above is **historical-only** and fully sufficient to re-run `opt_breakeven_cycle01.py` honestly and settle the
  Cycle-01 DATA-INSUFFICIENT verdict in dollars.
- For **live signal-bar execution** the system needs a **real-time, non-15-min-delayed** option NBBO+IV feed (a 0DTE option mid is stale in
  seconds). The current Starter key is **15-min delayed even on stocks** and entitled to **no options** — so a real-time feed is a **second,
  separate acquisition** gated on the backtest first clearing the 80% dollar gate. **Do not buy the live feed until the historical backtest
  proves a monetizable edge.** ThetaData and Polygon-Advanced both offer real-time; ORATS/Cboe-DataShop historical do not.

**Sequencing:** (1) buy historical (ThetaData Standard) → (2) re-run breakeven harness with real mids → (3) only if a bucket clears the
80% after-cost dollar gate, escalate the **real-time** feed as acquisition #2. Honesty law: no dollar claim ships until step 2 runs on real NBBO.

---

## 5. NEW-ACQUISITION dependencies + OPEN QUESTIONS (human decision required)

NEW ACQUISITIONS (cost / latency / licensing — human buy decision):
1. **Historical options NBBO + IV** (SPY/QQQ/IWM, holdout). Rec: ThetaData Standard $80/mo. Latency: historical (n/a). Licensing: OPRA
   redistribution terms apply — confirm internal/backtest-only use is permitted.
2. **Real-time options NBBO + IV feed** — ONLY if step-2 backtest clears the gate. ~$160–199/mo class. Latency: real-time. Licensing: OPRA
   real-time entitlement + exchange display/non-display fees may apply (confirm).
3. **True VIX (`I:VIX`)** — currently NOT_AUTHORIZED on the key (TEST E). Needed if calibration/regime work wants real VIX vs VIXY proxy;
   small add-on on most options/index tiers. (VIXY-derived IV proxy is explicitly **second-best** — flagged.)

OPEN QUESTIONS (price/claim NOT verifiable from a public source today — do not invent; resolve before buy):
- **OQ-1:** Calib artifact is **day-keyed only** (no signal-bar timestamp). To snap PIT quotes, the artifact must add `quote_ts` (the V6
  decision-bar time) OR adopt a deterministic session→timestamp convention parity-checked against `ml/server/v6/features.py`. Owner: `inventor` route to `calibration-regime-scientist`.
- **OQ-2:** Confirm **ThetaData Standard ($80) includes historical IV** (their pricing page lists NBBO per tier but not IV; IV-included is
  third-party-sourced from flashalpha 2026-03-29). If not, fall back to ORATS $1,500 one-time.
- **OQ-3:** Exact **Polygon/Massive options-tier price** and options-chain history depth — `massive.com/pricing` is JS-gated; third-party
  figures (~$99 Developer / ~$199 Advanced) need invoice confirmation.
- **OQ-4:** Cboe "Option Quote Intervals **with Calcs**" exact price (IV/greeks variant) — JS-gated, not exposed.
- **OQ-5:** Vendor OPRA **redistribution / display licensing** terms for each candidate (backtest-only vs production).

---

## 6. HIGHEST-LEVERAGE BET + KILL-FAST EXPERIMENT
- **Bet:** $80/mo ThetaData Standard unblocks the single input (real NBBO mid + quote-time IV) that dominates the entire Cycle-01 dollar
  verdict (IV sensitivity swings $-win **25–35 pts** per `opt_breakeven_cycle01.py:192-208`). One month of data converts a
  DATA-INSUFFICIENT verdict into a sourced GREENLIGHT/KILL.
- **Kill-fast experiment (≤1 week after data lands):** re-run `opt_breakeven_cycle01.py` swapping `PROXY_IV`/`SPREAD_PCT`/`SLIPPAGE_PCT`
  for **real bid/ask mids + quote-time IV** on the two buckets that approached the gate under proxy IV (**SPY-late, QQQ-early weekly debits**).
  If neither clears the **80% after-cost dollar gate** on real mids → **KILL the dollar layer for this signal**, log per the sequencing law,
  do NOT escalate the real-time feed acquisition. If one clears → escalate acquisition #2 (real-time) and route the weekly-debit structure to
  `portfolio-risk-architect` for sizing.

Ranked by mission impact ÷ effort: **#1 ThetaData Standard historical** (high impact / $80 / low effort) ≫ ORATS one-time ≫ Cboe audit ≫ real-time feed (gated).

<!-- [options-economist 2026-06-16] Recommend ThetaData Standard $80/mo historical to settle Cycle-01 $-verdict; real-time feed is a gated second buy.
     Reason: live test confirms Starter key = ZERO priced options; IV is the dominant unsourced input; $80 tick-NBBO+IV covers the holdout.
     Revisit: confirm OQ-2 (ThetaData Standard includes historical IV) before purchase; re-run breakeven harness on real mids before any $ claim. -->
