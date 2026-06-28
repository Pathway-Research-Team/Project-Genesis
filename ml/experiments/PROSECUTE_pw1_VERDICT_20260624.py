# [edge-prosecutor 2026-06-24] PW1 V6-gated 0DTE put-spread seller — FALSIFICATION VERDICT (signed record).
# Reason: corrected-settlement (owed=min(max(Ks-eod,0)-max(Kl-eod,0),W)), honest de-leaked 10:00 WF prob,
#         09:45 chain anchor (chain snapshot time), day-block CI n=2000, $5 width, $0.04 round-trip fee.
# Revisit: re-run after live-paper R13 ledger accrues; re-deflate if any new gate/width is searched.
#
# RULING (eval window 2022-01-03..2026-06-10 chains; WF probs 2021-01..2026-06; BACKTEST, not LIVE):
#   QQQ  SURVIVE  — gate0.65 +0.246/sh CI[+0.127,+0.363]; positive EVERY year incl 2022 (+0.224);
#                   random-drop null p<0.0001; beats dumb 09:45 filter (+0.246 vs +0.134); FWER-deflated
#                   p=0.0010 (best-of-6-gates corrected); tail-sim 8x-maxloss cluster RECOVERABLE (+63.4).
#   SPY  SURVIVE-WEAK — gate0.65 +0.126/sh CI? per-year all positive incl 2022 (+0.212); random-drop
#                   p=0.0125; BUT FWER-deflated p=0.0645 (FAILS p<0.05 after gate search); tail-sim barely
#                   recoverable (+5.1, ~one cluster wipes the edge). Gradeable but thin — paper, do not size.
#   IWM  KILL    — gate0.65 +0.113 CI[+0.004,+0.208] raw, BUT (a) FWER-deflated p=0.0915 FAILS; (b) tail-sim
#                   8x-maxloss cluster UNRECOVERABLE (-13.5, entire sample profit gone); (c) thinnest sample
#                   (737 chain-days, 235 gated). Pre-registered KILL trigger (c) FIRES. Drop from cohort.
#
# CENTRAL CORRECTION: the pathway's +0.225 0.50-gate REPRODUCES at the 09:45-chain anchor (QQQ +0.192);
#   the architect's +0.027 reconstruction does NOT reproduce in this harness at any anchor (open/0945/1000)
#   — the disagreement is the STRIKE-ANCHOR + WIDTH choice, NOT fabrication. Honest publishable number is
#   the 0.65 tail-gate (the 0.50 number, while reproducing, is the pre-deflation figure and double-counts
#   the gate search). Re-anchor published claim to QQQ gate0.65 +0.246/sh, FWER-deflated p=0.0010.
#
# LEAK LEDGER (all checked on real cached data):
#   [PASS] prob point-in-time: WF parquets are the DE-LEAKED honest 10:00-bar set (2026 EARLY high-conf
#          acc QQQ .868/SPY .714/IWM .786 = honest 80s range, not leaky 88-93; killed-doc 2026-06-20:23).
#   [BOUNDED] 09:45 chain vs 10:00 decision: 15-min soft gap; spot-move reprice @10:00 INCREASES edge
#          (QQQ +0.279->+0.369) so the gap is favorable, not a hidden tailwind being removed. Still must
#          price at the true 10:00 bar before live (a 10:00 chain pull) — soft leak, not edge-erasing.
#   [PASS] settlement: corrected min(max..) formula; the per-leg np.clip bug NOT present here.
#   [PASS] fills: short@bid / long@ask (conservative), $0.04 round-trip; no future-peek fill.
#   [WATCH] anchor=spot1000 makes even NAIVE VRP positive => never anchor strike to post-09:45 spot
#          (that IS a future-peek on a 09:45-priced chain). Honest anchor = 09:45 (chain snapshot time).
#   [PASS-with-caveat] dominance: a leak-free 09:45 'early-strong' dumb filter captures part of QQQ/SPY
#          edge (+0.134/+0.056) but the V6 gate beats it on all 3 and is the ONLY positive filter on IWM
#          -> gate is not merely repackaged early-direction; M2 dumb-cutoff dominance test PASSED.
#   [FAIL on IWM] error-correlation / tail: defined-risk left tail co-fires across SPY/QQQ/IWM on the same
#          crash days (one stacked bet); 8-day max-loss cluster sinks IWM, nearly sinks SPY. Size as ONE
#          breach-tail bet, not three independent sleeves (portfolio-risk-architect's lane).
#
# POWER: 110 holdout days CANNOT distinguish 80% from 70% (need ~280 day-trades/bucket for that contrast);
#   this pathway's strength is the 4.5-YEAR chain history (420 gated QQQ days), NOT the 110-day 2026 window.
#   The proof is FORWARD (live R13 ledger), not more backtesting on the same cached chains.
print("See ARCHITECT_LOG edge-prosecutor 2026-06-24 PW1 entry. QQQ SURVIVE / SPY weak / IWM KILL.")
