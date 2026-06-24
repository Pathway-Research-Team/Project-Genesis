# Data Shopping Cart — to unblock an intraday edge
### Research Lab, 2026-06-17 · scoped to SPY / QQQ / IWM (+ index VIX, ES/NQ)

---

## 🧱 THE NEW STACK (at a glance)

| Layer | Tool | Role | New? | Cost | Plugs into |
|---|---|---|---|---|---|
| **Underlying price** | **Polygon** (`/v2/aggs`) | OHLCV bars — the price spine | **KEEP** (you have it) | current | `confluence/engine.py` |
| **Options + IV/Greeks** | **Theta Data** | real-dollar P&L, IV surface, **dealer-gamma** | ➕ ADD | $40–80/mo | new `theta_client.py` + `gex.py` |
| **Cost + order flow** | **Databento** | real bid/ask (true cost), order-flow imbalance, ES/NQ futures (historical) | ➕ ADD | ~$0 (credit) | new `databento_client.py` |
| **Vol regime** | **CBOE** | real VIX term structure (replaces VIXY proxy) | ➕ ADD | free | feature store |
| **Live breadth** | **DTN IQFeed** | $TICK/$TRIN + RT VIX + live futures | ⏳ LATER | $108+/mo | live/paper layer only |

**One-line:** keep Polygon as the price spine, bolt on **Theta Data (options)** as the keystone, use **Databento's free credit** for real cost + flow, swap the VIXY proxy for **free CBOE VIX**, and add **IQFeed only when you go live.** Research-phase cost: **~$40–80/mo.**

**How it changes the pipeline (the big one):** today the ledger/backtest resolves P&L as *EOD-close-vs-reference* — a **proxy** (flagged in `intraday-model-honest-baseline`). Theta Data lets a new **options-P&L resolver** replace that proxy with *actual option dollars* — the first time "win rate" and "expectancy" mean real money. And `gex.py` (dealer gamma from OI×Greeks) becomes the **regime feature** to re-test every killed setup against.

**Why this exists:** price-and-volume is exhausted (13 families tested, 0 intraday survivors — intraday direction is a coin flip net of cost). The two missing ingredients are (1) **options pricing** — without it you can't even *define* a high win rate or real dollars, and (2) **positioning/flow data** that actually predicts short-horizon direction. This cart buys exactly those, cheapest-path first.

> ⚠️ Prices are **approximate (as of early 2026) — verify on the vendor site before buying.** All quotes are for a *retail/quant* scope (3 ETFs), not institutional full-market feeds.

---

## 🛒 TIER 1 — Options pricing + IV  *(MUST-HAVE — unblocks the dollar/win-rate definition AND feeds Tier 2)*

| Add? | Item | Vendor | Product / scope | Format | Approx cost |
|---|---|---|---|---|---|
| ✅ **PRIMARY** | Historical option chains + IV/Greeks, SPY/QQQ/IWM, 0DTE incl. | **Theta Data** (thetadata.net) | **Options Standard $80/mo** (tick-level, every OPRA NBBO quote, chain snapshots, 8yr history) — or **Options Value $40/mo** (1-min intervals, 4yr) to start | REST/Java API, bulk | **$40 (Value) / $80 (Standard) / $160 (Pro)** — *verified 2026-06-17* |
| ✅ alt | EOD option chains + clean IV surface + Greeks, back to ~2007 | **ORATS** (orats.com) | "Data API" / historical one-time pull | API + flat files | ~$200–600/mo, or one-time history pull |
| ◻️ upgrade | Real-time / full intraday option trades & quotes (OPRA) | **Polygon.io** (polygon.io) — *already your equities vendor* | Options **Advanced** tier | REST + flat files | ~$199/mo |
| ◻️ deep history | Official intraday options tick (execution realism) | **Databento** (databento.com) OPRA, or **CBOE DataShop** (datashop.cboe.com) | scope to 3 symbols | flat files, pay-as-you-go | ~$100s one-time (scoped) |

**Minimum viable:** Theta Data (or ORATS one-time history). This single purchase is the keystone — it defines real dollars/breakeven/theta **and** lets you compute Tier 2 yourself.

---

## 🛒 TIER 2 — Dealer gamma / 0DTE positioning  *(BEST new directional signal)*

| Add? | Item | Vendor | Product / scope | Format | Approx cost |
|---|---|---|---|---|---|
| ✅ **PRIMARY** | Compute GEX yourself | *(derive from Tier 1 OI + Greeks)* | open-interest × gamma per strike | your code | **$0** (rides on Tier 1) |
| ◻️ shortcut | Pre-computed dealer gamma levels / regime | **SpotGamma** (spotgamma.com) | retail GEX subscription | web + API | ~$60–180/mo |
| ◻️ historical | DIX + GEX history (for backtesting the regime) | **SqueezeMetrics** (squeezemetrics.com) | DIX/GEX dataset | CSV | ~$50–100/mo |

**Why it's #2:** dealer gamma mechanically sets the intraday regime — **positive gamma → mean-reversion/pinning, negative gamma → trend.** Conditioning the setups I already killed on gamma regime is the single most promising untested hypothesis. I couldn't test it (no options data).

---

## 🛒 TIER 3 — Real order flow + NBBO quotes  *(fixes the thing that killed everything: cost)*

> 💡 **Databento pricing — verified 2026-06-17 (databento.com/pricing).** Model is **pay-as-you-go, metered by *uncompressed binary* size ($/GB)** for **historical** data, with **$125 free credit** for every new account (historical-only, one per team, auto-deducted — you only pay above $125). $/GB **varies by dataset** (not a single public number — shown in the batch-download cost widget; you can also call the `metadata.get_cost` API to price any query *before* running it). **For 3 symbols of historical equities trades+quotes, this is likely mostly or fully covered by the $125 credit.** Caveats: (1) **live** data is no longer pay-as-you-go — usage-based live was discontinued (equities Jan 2025, OPRA June 2025), so real-time needs a **subscription (Standard $199/mo)** — but **research/backtesting only needs historical, so you avoid that**; (2) **pricing changes land June 22, 2026** (higher exchange license fees) — scope before then.

| Add? | Item | Vendor | Product / scope | Format | Approx cost |
|---|---|---|---|---|---|
| ◻️ **PRIMARY** | Historical trades + NBBO quotes (real spread/depth) + order-flow imbalance | **Databento** (databento.com) | US equities TAQ, 3 symbols, scoped date range | flat files, PAYG $/GB | **~$0 to start** (under the $125 credit); pay $/GB above it — preview with `get_cost` |
| ◻️ alt | NBBO quotes via existing vendor | **Polygon.io** Advanced | quotes + trades | REST/flat files | ~$199/mo |
| ◻️ alt | Historical TAQ (equities + options) | **AlgoSeek** (algoseek.com) | trade & quote | flat files | institutional $$ |

**Why:** every strategy died *on cost* using a flat 5bp guess; some died *near* breakeven. Real bid/ask turns the cost assumption from a guess into a measurement, and **order-flow imbalance** is a genuine short-horizon predictor that OHLCV bars discard. **With the $125 credit, the scoped equities-TAQ pull is cheap/free — so this is no longer the "heaviest lift," it's a near-zero-cost first experiment.**

**Tip to stay inside the credit:** for OPRA options or futures via Databento, pull a **minute-level schema** (e.g. `cbbo-1m` minute NBBO, `trades`, or `ohlcv-1m`) instead of full MBO/quote depth — it's orders of magnitude smaller in GB, so 3 symbols of history can stay under $125. Always run `metadata.get_cost` first.

---

## 🛒 TIER 4 — Cheap conditioning data  *(buy regardless — low cost, high context)*

| Add? | Item | Vendor | Scope | Approx cost |
|---|---|---|---|---|
| ✅ | Intraday breadth: **$TICK, $TRIN, $ADD, $VOLD** | **DTN IQFeed** (iqfeed.net) | index internals, intraday | **base $108.15/mo + $50 one-time startup** + small non-pro exchange fees (CME L1 ~$5.25/mo) — *verified 2026-06-17*. **Live feed — defer to the live/paper-trading phase.** |
| ✅ | **Real VIX term structure** (VIX, VIX9D, VIX3M, VVIX) — *replaces the VIXY proxy you currently use* | **CBOE** (free daily) / IQFeed or Polygon indices (intraday) | index level | free–included |
| ✅ | **ES / NQ futures** (lead the ETFs, trade ~24h — where the overnight premium lives) | **IQFeed** or **Databento** (CME) | continuous intraday | included in IQFeed / scoped PAYG |
| ◻️ | Event calendar (FOMC/CPI/NFP/OPEX/0DTE) with timestamps | various (some free) | event-time conditioning | free–low |

---

## ✅ Recommended checkout — all prices verified 2026-06-17

### Option A — RESEARCH / BACKTEST phase (what you need *now*) — **≈ $40–80/mo**
| Line | Vendor | ~Monthly | One-time |
|---|---|---|---|
| Options chains + IV/Greeks (SPY/QQQ/IWM) — defines real dollars **and** feeds gamma | **Theta Data** (Value $40 or Standard $80) | **$40–80** | — |
| Dealer gamma (GEX) | *computed from Theta Data* | $0 | — |
| Order flow / NBBO + ES/NQ futures (historical, 3 symbols) | **Databento** (scoped) | $0 | **~$0** (under $125 credit) |
| Real VIX term structure (daily) | **CBOE** | free | — |
| **RESEARCH TOTAL** | | **≈ $40–80/mo** | **~$0** |

> The whole next experiment (re-price killed setups in option dollars + gamma-regime re-test) runs on **just Theta Data + Databento's free credit.** IQFeed isn't needed until you go live.

### Option B — LIVE / PAPER-TRADING phase (add later, only if a strategy survives)
| Line | Vendor | ~Monthly | One-time |
|---|---|---|---|
| Everything in Option A | | $40–80 | — |
| Live breadth ($TICK/$TRIN) + real-time VIX + live ES/NQ | **DTN IQFeed** | **$108.15** + ~$5–15 exchange fees | **$50 startup** |
| **LIVE TOTAL** | | **≈ $155–205/mo** | **~$50** |

> Databento can also serve **historical CME futures (ES/NQ)** and **raw OPRA options** under the same $125 credit — but for a *clean IV surface + Greeks*, Theta Data/ORATS are better (Databento gives raw OPRA; you'd compute IV/Greeks yourself). Use Databento for cheap historical TAQ + futures; keep Theta Data as the Tier-1 options-pricing source. **Timing:** Databento pricing changes **June 22, 2026** — scope your pulls before then.

**This ≈$230/mo bundle unblocks BOTH blockers:** Theta Data gives you real option dollars *and* lets you compute the gamma regime; IQFeed gives breadth + real VIX + futures for conditioning. That's everything needed to run the highest-value next experiment.

## What I'd run the moment Tier 1 lands
1. **Re-price every "killed" setup in actual option dollars** — does any reach a real edge once you trade the option, not the underlying? (Answers the mission's win-rate question honestly for the first time.)
2. **Gamma-regime re-test** — take the dead breakout/mean-reversion setups and split by dealer-gamma regime (pos vs neg). Pre-registered hypothesis: breakouts work in negative gamma, fade works in positive gamma.
3. **Order-flow-imbalance filter** on the faint long tilts, once Tier 3 is in.

> Honest caveat: gamma, order-flow, and breadth are well-known signals, so any edge is likely small/partly decayed. But these are the only inputs that could plausibly turn the intraday coin flip into a real signal — and **Tier 1 is non-negotiable**, because without option pricing you cannot validate a high-win-rate strategy as real dollars at all.
