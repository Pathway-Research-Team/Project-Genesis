# Daily Playbook — 0DTE SPY+QQQ Iron Condor (step-by-step)

**Strategy:** sell a 0DTE iron condor on SPY and QQQ each morning, hold to the 4pm close. Defined risk. Sized at ~4% of account/day. It is a **fresh trade every day** — nothing is held overnight.

> ⚠️ **Do this on PAPER for 2–3 months first** (use `paper_tracker.py`). Go live only after you've watched it survive a losing streak with fake money. Start live at 2%, not 4%.
> ⚠️ Consider **SPX/NDX index options instead of SPY/QQQ** once live — they're cash-settled & European (no assignment/pin risk). Same strategy, cleaner mechanics. This playbook uses SPY/QQQ; SPX is identical minus the assignment step.

---

## PHASE 0 — One-time setup (do once)
1. **Broker options approval: Level 3** (defined-risk spreads/condors). Required for iron condors.
2. **Capital:** decide your account size `E`. Risk budget per day = **4% of E** (live: start 2%).
3. **Tail hedge (standing position):** buy a small amount of far-OTM protection (e.g. ~30–45 DTE SPY puts ~10% OTM, or VIX calls), budget ~1.5%/yr of E. Re-buy as they decay. This is your crash insurance — the breaker can't catch a gap; this can.
4. **Tools ready:** `risk_engine.py` (generates the order ticket), `paper_tracker.py` (logs results & equity). Have the VIX term-structure + OPEX/FOMC dates handy (`fetch_free_controls.py`).
5. **Track two numbers daily:** current **equity** `E` and your **peak equity** `P` (highest E ever). These drive the circuit-breaker.

---

## PHASE A — Pre-market (before 9:30 AM ET)
1. **Compute drawdown:** `DD = (E − P) / P`.
   - If `DD ≤ −25%` → **STAND DOWN. Do not trade today.** (Circuit-breaker STOP.) Resume only when E recovers above the −15% line.
   - If `DD ≤ −15%` → **HALF SIZE today** (use 2% risk, not 4%).
   - Else → full size (4%).
2. **Check the calendar:** is today **FOMC, CPI, or NFP**? If yes → **HALF SIZE** (multiply your risk % by 0.5). (Stacks with the drawdown rule — take the smaller.)
3. **Check prior-day VIX close** (the IV filter). Write it down.

## PHASE B — The open (9:30–9:45 AM ET)
4. **Do NOT trade the first 15 minutes.** Let the open settle. The strategy is built and validated on a **9:45 entry**.

## PHASE C — Decision gates (at 9:45 AM ET) — go / no-go
5. **IV FILTER:** is prior-day **VIX ≥ 17**?
   - **No (VIX < 17)** → **STAND DOWN. No trade today.** Premium is too thin to pay for the risk. (This is normal — you'll sit out ~30–40% of days. Sitting out is part of the edge.)
   - **Yes** → proceed.
6. Re-confirm the drawdown gate from Phase A (STOP / half / full). If STOP → done for the day.

## PHASE D — Build the trade (9:45 AM ET) — do this for SPY, then repeat for QQQ
7. **Read the spot** (current price) of SPY at 9:45. Call it `S`.
8. **Pick the four strikes** (each spread $5 wide):
   - **Short put** = nearest listed strike **≤ S × 0.997** (~0.30% below spot)
   - **Long put** = short put **− $5**
   - **Short call** = nearest listed strike **≥ S × 1.003** (~0.30% above spot)
   - **Long call** = short call **+ $5**
9. **Read the credits** (use the natural/mid prices):
   - Put-spread credit = `short_put_bid − long_put_ask`
   - Call-spread credit = `short_call_bid − long_call_ask`
   - **Total credit `C`** = put credit + call credit (per share)
10. **Compute max loss per contract:** `MaxLoss = (5 − C) × 100`. *(Only one side can breach at expiry, so risk is one $5 width minus the total credit — that's why the condor risks less than a lone put spread.)*
11. **Size it:** `Contracts = floor( (E × risk%) / MaxLoss )`.
    - Example: E = $100,000, risk% = 4% → budget $4,000. If MaxLoss = $350 → **11 contracts.**
    - If Contracts < 1 → account too small for this risk today; skip or reduce.
12. **Split the budget across SPY and QQQ** (50/50): put half the risk budget on each. (Run steps 7–11 for QQQ with its own spot.)

> 💡 Easiest path: feed equity, peak, prior-VIX, spot, and the chains to `risk_engine.py` — it outputs the exact ticket (strikes + contract count + risk $) with every gate already applied.

## PHASE E — Place the order (right after 9:45)
13. Enter each condor as a **single 4-leg "iron condor" order** (one ticket per underlying). Sell the two short legs, buy the two long legs.
14. **Use a LIMIT order at the mid (or 1–2 cents worse).** Never market-order a 4-leg spread. If it doesn't fill in ~1–2 min, nudge the limit toward the natural by a penny or two.
15. **Confirm:** you collected ~`C × 100 × contracts` in credit, and your **max loss is capped** at `MaxLoss × contracts`. Write down the credit and the four strikes (you'll need them at the close).

## PHASE F — During the day (9:45 AM → 3:55 PM)
16. **Do nothing.** This is the hardest and most important step. **Hold to the close.**
    - We tested taking profits early and cutting losers early — **both make it WORSE** (0DTE whips around and recovers by the close). The edge requires holding.
17. **Do NOT** adjust, roll, add, panic-close on a dip, or watch it tick-by-tick. Set it and walk away. A spread that's red at noon is usually fine by 4pm.

## PHASE G — The close (3:55–4:00 PM ET)
18. **If the price is comfortably between your short put and short call** (both sides OTM) → **let it expire worthless. Do nothing.** You keep the full credit. No closing fees.
19. **If price is NEAR or THROUGH one of your short strikes** (within ~$0.50) → **close that threatened spread before 4:00** to avoid overnight assignment (SPY/QQQ are American-style, physically settled). Buy it back; the loss is already capped by your long leg. *(With SPX you skip this entirely — cash-settled, no assignment.)*
20. The other (safe) side: let it expire.

## PHASE H — Post-close (after 4:00 PM)
21. **Record the result:** for each underlying — credit collected, where it closed, P&L. Run `paper_tracker.py log <YYYYMMDD>` (paper phase) or log it yourself.
22. **Update your numbers:** new equity `E`, and new peak `P` if today was a high.
23. **That's it.** You're flat. Zero overnight position. Tomorrow is a brand-new trade.

---

## The safeguard decision tree (memorize this)
```
Pre-market:
  drawdown ≤ −25%?  → STOP, no trade
  drawdown ≤ −15%?  → half size (2%)
  FOMC/CPI/NFP?     → half size
9:45:
  VIX < 17?         → STAND DOWN, no trade
  else              → trade at the size above
During day:         → DO NOTHING, hold to close
Close:
  both sides OTM?   → let expire (keep credit)
  short strike threatened? → close that side before 4pm
```

## Worked example (illustrative)
- Account E = $100,000, peak P = $100,000 → DD 0%, full size 4% = $4,000 budget. Not an event day. Prior VIX = 19 (≥17 ✓).
- SPY at 9:45 = $745.00. Strikes: **short put 742 / long put 737**, **short call 748 / long call 753**.
- Credits: put 0.30, call 0.28 → total **C = 0.58/sh**. MaxLoss = (5 − 0.58)×100 = **$442/contract**.
- Budget half to SPY = $2,000 → `floor(2000/442)` = **4 contracts**. Collect ~$232. Max loss ~$1,768.
- Repeat for QQQ with its 9:45 spot. Hold both to 4pm. If SPY closes between 742 and 748 → keep the $232.

## Hard rules (the ones that keep you alive)
1. **Size: 4% live max** (start 2%). **Never** past 10%. 15–20% is mathematically self-destructive (proven).
2. **Always defined risk** (the condor / long legs). **Never** sell naked.
3. **Always hold to close.** No take-profits, no stops.
4. **Respect the IV filter and the circuit-breaker** — they are not optional.
5. **No daily target.** Take what the day gives; the average over hundreds of days is the edge.
6. **Paper-trade first.** Then live small. Then, only after months of proof, normal size.
