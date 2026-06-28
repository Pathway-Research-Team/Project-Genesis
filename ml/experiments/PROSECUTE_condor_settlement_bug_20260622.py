# [edge-prosecutor 2026-06-22] KILL: 0DTE SPY/QQQ iron-condor settlement formula fabricates 72% of P&L.
# Reason: clip(short-eod,0,W) - clip(long-eod,0,W) caps EACH leg at W independently; a deep breach
#         (eod beyond long_K+W) clips both legs to W => recorded loss 0 (or +profit) instead of true max -W.
# Revisit: re-run with min(max(short-eod,0)-max(long-eod,0), W) on BOTH legs BEFORE any re-promotion;
#          re-derive year/CI/crash claims; QQQ corrected edge is CI-touches-0, SPY fails CI>0.
"""Disposable falsification harness for the iron-condor audit (read-only; trains/promotes nothing).

THE BUG (premium_sell_0dte.py:119, iron_condor.py:77-78, em_condor.py:43-45, ema_skew_condor.py:31-33):
    owed = np.clip(K_short - eod, 0, W) - np.clip(K_long - eod, 0, W)
caps each leg at W, so once |eod-strikes| > W the spread payoff returns to 0. Correct:
    owed = min(max(K_short - eod, 0) - max(K_long - eod, 0), W)

CORRECTED RESULTS (cached chains, 2022-2026, 1032 days, conservative fills):
  SPY condor exp +0.242 -> +0.068 (-72%), block-CI [-0.000,+0.147] FAILS CI>0
  QQQ condor exp +0.315 -> +0.088 (-72%), block-CI [+0.014,+0.174]  touches boundary
  SPY put-only (the SURVIVOR) +0.146 -> +0.034 (-77%); 2022 & 2026 negative
  Bug fired on 71/1032 days (the |move|~2.1% tail), injected +179 of the +249 SPY total.
  Corrected worst-day -4.44 (true near-max-loss), maxDD 27.0, longest losing streak 6 (doc: 3).
See /tmp scripts in the audit; this file is the signed record.
"""
print("See ARCHITECT_LOG entry edge-prosecutor 2026-06-22 for the full verdict.")
