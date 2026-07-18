# KILLED — NSE-0007: Failed-Auction / Trapped-Participant Edge (daily)

**Hypothesis (surviving half):** a failed breakdown below the prior-day low + close reclaim produces INCREMENTAL upside beyond a comparable ordinary reclaim (trapped shorts cover). *(Bull-trap short side rejected earlier — worse than random at every horizon.)*

**Status: REJECTED 2026-07-17. Classification: "Ordinary-reclaim effect only" (v0.1 magnitude = survivorship artifact). Both sides of the failed-auction family now dead. Do not re-attempt via penetration/close-location/level/volume tweaks — that is p-hacking a null.**

**Decisive survivorship-free adjudication (edge-prosecutor):**
- **PIT universe:** 11,846 common-stock tickers (6,339 delisted-with-date), 10,340 loaded via grouped-daily, ~2,705 eligible/day, 2012-01-03→2026-07-17, delisting returns flow into forward returns (FBL delist-exits 8,428).
- **Estimand = FBL − matched ordinary-reclaim** (CEM match on distance-from-PDL, vol, gap, market state; 100% match rate). **Matched incremental ≈ 0 at every horizon**, date-block-bootstrap 95% CIs span 0: 1d −0.048 [−0.102,+0.007], 3d −0.030, **5d +0.002 [−0.143,+0.144]**, 10d +0.033 [−0.158,+0.249].
- **Survivorship alone was decisive:** raw FBL @5d **+0.583% (24 current mega-caps) → +0.124% (full CS universe)**; @10d +1.109%→+0.325%. Half+ of the apparent return was survivor-selection. The v0.1 +0.325pp @5d incremental lies OUTSIDE the survivorship-free CI → a KILL, not underpower.
- **Trap adds no ranking value:** two-way (security×date) clustered FBL dummy t = −1.81 / −0.70 / +0.23.
- **Era sign-flips** (2020-22 = −0.116pp); not outlier/concentration-driven — it is ~0 everywhere.

**RED-TEAM catch (my v0.1 bug):** the frozen ordinary-reclaim control (def #13: `close[i−1] ≤ PDL[i]`, PDL=low[i−1]) was **degenerate** — since close ≥ low always, it required yesterday to close *exactly on its low*, hence the tiny control n=250–305 vs treated n=10,482. The "+0.2–0.3pp incremental" was measured against a near-empty, non-comparable population. Both the literal control AND an honest matched control kill it. **Standing lint check: does `close[i−1] ≤ low[i−1]` ever fire? If ~never, the control is degenerate.**

**Prior-week contradiction resolved:** a genuine trapped-participant effect would be level-agnostic; the prior-day "+edge" / prior-week "−edge" split is itself an artifact signature. Both are survivorship+covariate noise sampled differently. Level-specific ⇒ not a mechanism.

**Reusable weapon:** CEM-matched, date-block-bootstrap, delisting-inclusive PIT harness is now the standard survivorship-free adjudicator for any single-name event edge. Caveat: span 2012–2026 (GFC excluded on API budget; 2020+2022 bears included, do not rescue). → `edge-search-ledger.md`.
