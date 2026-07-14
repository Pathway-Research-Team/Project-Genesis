# [live-replication-analyst 2026-07-14] Adjudicate the FIRST live-vs-backtest read of the R13 ledger (88 resolved rows, 2026-06-15..07-13) against the pre-registered LRA_forward_plan gate.
# Reason: migration 004 applied to prod today resolved 64 pending rows -> ledger CURRENT; this is the first defensible reconciliation vs the honest de-leaked / MANIFEST Target-B baselines, with day-block CIs + DEFECT-B captured-hour audit.
# Revisit: re-run each accrual month; when prod runs POST-004 code (decision-bar-converged upsert) re-audit DEFECT-B (captured hour should collapse onto canonical 10:00/14:00) and recompute canonical-vs-noncanonical accuracy.
#
# READ-ONLY / GENERATIVE throwaway. Imported by nothing. All CSV numbers are LIVE; all baselines are BACKTEST. Never coalesce a null. Day-block bootstrap = resample trading DAYS.
import csv, sys
from collections import Counter, defaultdict
from datetime import datetime
import numpy as np

CSV = 'ml/experiments/.cache/live_ledger_20260714.csv'
DESIGN_EFFECT = 1.4          # PRA 2026-06-24: SPY/QQQ/IWM ~0.83 corr -> design effect ~1.4
REPS = 10000                 # >= 5000 day-block bootstrap reps
RNG = np.random.default_rng(20260714)
CANON = {'early': '10:00', 'late': '14:00'}   # MANIFEST canonical decision bars (ET)
# BACKTEST baselines (labelled backtest, NOT live):
HONEST_EARLY = 0.809         # de-leaked honest early direction (NOT leaky MANIFEST .86-.90 ceilings)
MANIFEST_LATE_TB = {'SPY': 0.844, 'QQQ': 0.812, 'IWM': 0.870}  # MANIFEST Target-B (close-vs-11am)

rows = list(csv.DictReader(open(CSV)))
for r in rows:
    r['ok'] = 1 if r['correct'] == 'true' else (0 if r['correct'] == 'false' else None)
    r['hour'] = r['created_et'].split(' ')[1]
    r['prob'] = float(r['probability'])
    r['dt'] = datetime.strptime(r['created_et'], '%Y-%m-%d %H:%M')
rows.sort(key=lambda r: (r['day'], r['dt'], r['ticker']))
ALL_DAYS = sorted(set(r['day'] for r in rows))
by_day = defaultdict(list)
for r in rows:
    by_day[r['day']].append(r)

def wr(sub):
    n = len(sub); c = sum(x['ok'] for x in sub)
    return c, n, (c / n if n else float('nan'))

def dayblock_ci(pred, days=ALL_DAYS, reps=REPS):
    # resample trading DAYS with replacement; pool matching rows; mean(ok). Preserves within-day corr.
    days = list(days); idx = np.arange(len(days))
    ests = []
    for _ in range(reps):
        pick = RNG.choice(idx, size=len(idx), replace=True)
        oks = [x['ok'] for j in pick for x in by_day[days[j]] if pred(x)]
        if oks: ests.append(np.mean(oks))
    ests = np.array(ests)
    return float(np.percentile(ests, 2.5)), float(np.percentile(ests, 97.5)), float(ests.std())

def scope_line(name, pred):
    sub = [r for r in rows if pred(r)]
    c, n, p = wr(sub)
    lo, hi, se = dayblock_ci(pred)
    effn = n / DESIGN_EFFECT
    return dict(name=name, c=c, n=n, p=p, lo=lo, hi=hi, se=se, effn=effn)

print('=' * 78)
print('R13 LIVE-LEDGER ADJUDICATION  (LIVE numbers; baselines are BACKTEST)')
print('rows=%d  days=%d  range=%s..%s  reps=%d  design_effect=%.1f' %
      (len(rows), len(ALL_DAYS), ALL_DAYS[0], ALL_DAYS[-1], REPS, DESIGN_EFFECT))
print('=' * 78)

# ---- (1)(2) day-block CI + effective-N per scope --------------------------------
print('\n[1+2] DAY-BLOCK BOOTSTRAP CI + EFFECTIVE-N  (LIVE)')
print('%-14s %7s %8s %8s %8s %8s %8s' % ('scope','c/n','pt','CIlo','CIhi','effN','SE'))
scopes = [('overall', lambda r: True)]
for t in ['SPY','QQQ','IWM']: scopes.append((t, (lambda t: (lambda r: r['ticker']==t))(t)))
for s in ['early','late']: scopes.append((s, (lambda s: (lambda r: r['session']==s))(s)))
S = {}
for name, pred in scopes:
    d = scope_line(name, pred); S[name] = d
    print('%-14s %7s %8.3f %8.3f %8.3f %8.1f %8.3f' %
          (name, '%d/%d'%(d['c'],d['n']), d['p'], d['lo'], d['hi'], d['effn'], d['se']))

# ---- FUNDABLE gate: eff-N>=40 AND day-block CI-low>=0.70 (overall) --------------
ov = S['overall']
fund_effn = ov['effn'] >= 40
fund_cilo = ov['lo'] >= 0.70
print('\nFUNDABLE gate (eff-N>=40 AND day-block CI-low>=0.70), evaluated at OVERALL:')
print('  eff-N = %.1f  (>=40? %s)' % (ov['effn'], fund_effn))
print('  CI-low = %.3f (>=0.70? %s)' % (ov['lo'], fund_cilo))
verdict = 'MET' if (fund_effn and fund_cilo) else ('PARTIALLY MET' if (fund_effn or fund_cilo) else 'NOT MET')
print('  => FUNDABLE: %s' % verdict)
print('  (per-ticker/per-session eff-N: ' +
      ', '.join('%s=%.1f'%(k,S[k]['effn']) for k in ['SPY','QQQ','IWM','early','late']) +
      ' -- all <40, so fundable is an OVERALL-only judgment)')

# ---- (3) DAY-LEVEL ABSOLUTE gate: per-ticker acc>=0.80 AND CIlo>=0.70, >=2/3 ----
print('\n[3] DAY-LEVEL ABSOLUTE gate  (per-ticker acc>=0.80 AND day-block CI-low>=0.70; hold >=2/3 tickers)')
passT = 0
for t in ['SPY','QQQ','IWM']:
    d = S[t]
    a = d['p'] >= 0.80; b = d['lo'] >= 0.70; both = a and b
    passT += both
    # honest per-day accuracy distribution for this ticker
    perday = []
    for dd in ALL_DAYS:
        sub = [r for r in by_day[dd] if r['ticker']==t]
        if sub: perday.append(sum(x['ok'] for x in sub)/len(sub))
    print('  %-4s acc=%.3f (>=0.80 %s)  CIlo=%.3f (>=0.70 %s)  BOTH=%s  | per-day acc mean=%.3f over %d days'
          % (t, d['p'], a, d['lo'], b, both, np.mean(perday), len(perday)))
print('  => tickers passing BOTH: %d/3  (gate needs >=2/3: %s)' % (passT, 'MET' if passT>=2 else 'NOT MET'))

# ---- (4) tripwires ---------------------------------------------------------------
print('\n[4] TRIPWIRES  (chronological by created_et)')
W = int(round(20 * DESIGN_EFFECT))   # eff-N>=20 -> raw window >=28
seq_ok = [r['ok'] for r in rows]
win_wr = [np.mean(seq_ok[i:i+W]) for i in range(0, len(seq_ok)-W+1)]
alert = any(w < 0.75 for w in win_wr)
print('  ALERT tripwire (rolling raw-%d [eff-N>=20] window WR < 0.75):' % W)
print('    windows=%d  min=%.3f  max=%.3f  ->  %s' %
      (len(win_wr), min(win_wr), max(win_wr), 'ALERT FIRES' if alert else 'quiet'))
# KILL
kill = ov['effn']>=40 and (ov['hi']<0.70 or ov['p']<0.70)
print('  KILL tripwire (eff-N>=40 AND [CI-high<0.70 OR point<0.70]):')
print('    eff-N=%.1f  point=%.3f  CI-high=%.3f  ->  %s' %
      (ov['effn'], ov['p'], ov['hi'], 'KILL FIRES' if kill else 'quiet'))
# EDGE-DECAY: 2 consecutive NON-overlapping raw-28 windows both <0.70
nonov = [np.mean(seq_ok[i:i+W]) for i in range(0, len(seq_ok)-W+1, W)]
decay = any(nonov[i]<0.70 and nonov[i+1]<0.70 for i in range(len(nonov)-1))
print('  EDGE-DECAY tripwire (2 consecutive non-overlapping raw-%d windows both <0.70):' % W)
print('    non-overlap windows=%s  ->  %s' %
      (['%.3f'%x for x in nonov], 'DECAY FIRES' if decay else 'quiet'))
# session-day > 2 day-block SE below trailing mean
print('  SESSION-DAY deviation (>2 overall-SE below trailing mean; SE=%.3f):' % ov['se'])
sess_days = sorted(set((r['day'], r['session']) for r in rows), key=lambda x:(x[0], 0 if x[1]=='early' else 1))
seen = []
flagged = []
for (dd, ss) in sess_days:
    grp = [r for r in rows if r['day']==dd and r['session']==ss]
    a = sum(x['ok'] for x in grp)/len(grp)
    if seen:
        tm = np.mean([x['ok'] for x in seen])
        if a < tm - 2*ov['se']:
            flagged.append((dd, ss, a, tm, len(grp)))
    seen.extend(grp)
if flagged:
    for f in flagged: print('    FLAG %s %-5s acc=%.3f (n=%d) vs trailing mean %.3f' % (f[0],f[1],f[2],f[4],f[3]))
else:
    print('    none')

# ---- (5) reconciliation vs baselines --------------------------------------------
print('\n[5] RECONCILIATION  (LIVE vs BACKTEST baseline)')
e = S['early']
print('  EARLY: live %.3f (%d/%d)  vs BACKTEST honest de-leaked %.3f  Delta=%+.3f  | day-block CI=[%.3f,%.3f]  baseline-in-CI? %s'
      % (e['p'], e['c'], e['n'], HONEST_EARLY, e['p']-HONEST_EARLY, e['lo'], e['hi'],
         e['lo'] <= HONEST_EARLY <= e['hi']))
print('  LATE per-ticker vs BACKTEST MANIFEST Target-B (close-vs-11am):')
for t in ['SPY','QQQ','IWM']:
    pred = (lambda t: (lambda r: r['ticker']==t and r['session']=='late'))(t)
    sub = [r for r in rows if pred(r)]; c,n,p = wr(sub)
    lo,hi,se = dayblock_ci(pred)
    base = MANIFEST_LATE_TB[t]
    print('    %-4s live %.3f (%d/%d)  vs backtest %.3f  Delta=%+.3f  CI=[%.3f,%.3f]  baseline-in-CI? %s'
          % (t, p, c, n, base, p-base, lo, hi, lo <= base <= hi))

# ---- (6) DEFECT-B captured-hour audit -------------------------------------------
print('\n[6] DEFECT-B CAPTURED-HOUR AUDIT  (prod pre-004: froze FIRST extreme poll, not decision-bar)')
for s in ['early','late']:
    sub = [r for r in rows if r['session']==s]
    hrs = Counter(r['hour'] for r in sub)
    canon = [r for r in sub if r['hour']==CANON[s]]
    noncanon = [r for r in sub if r['hour']!=CANON[s]]
    cc,cn,cp = wr(canon); nc,nn,npp = wr(noncanon)
    print('  %-5s canonical=%s  hours=%s' % (s, CANON[s], dict(sorted(hrs.items()))))
    print('        non-canonical frac = %d/%d = %.1f%%' % (len(noncanon), len(sub), 100*len(noncanon)/len(sub)))
    print('        acc canonical  = %.3f (%d/%d)' % (cp, cc, cn))
    print('        acc non-canon  = %.3f (%d/%d)   intra-session bias Delta=%+.3f' % (npp, nc, nn, cp-npp))
allnon = [r for r in rows if r['hour']!=CANON[r['session']]]
allcan = [r for r in rows if r['hour']==CANON[r['session']]]
print('  OVERALL non-canonical frac = %d/%d = %.1f%%' % (len(allnon), len(rows), 100*len(allnon)/len(rows)))
c1,n1,p1 = wr(allcan); c2,n2,p2 = wr(allnon)
print('  OVERALL acc canonical=%.3f (%d/%d)  vs non-canonical=%.3f (%d/%d)  Delta=%+.3f (pooled; Simpson-confounded by session mix)'
      % (p1,c1,n1,p2,c2,n2,p1-p2))

# ---- (7) extreme-bucket purity --------------------------------------------------
print('\n[7] EXTREME-BUCKET PURITY')
probs = np.array([r['prob'] for r in rows])
outside = [r for r in rows if not (r['prob']>=0.75 or r['prob']<=0.25)]
in_gap = [p for p in probs if 0.25 < p < 0.75]
print('  prob min/max = %.3f / %.3f' % (probs.min(), probs.max()))
print('  rows in neutral band (0.25<p<0.75) = %d  (NO_TRADE zone; must be 0)' % len(in_gap))
print('  rows OUTSIDE extreme band = %d  -> purity = %.1f%%' % (len(outside), 100*(1-len(outside)/len(rows))))
print('  bucket labels present: %s' % dict(Counter(r['bucket'] for r in rows)))

# ---- (8) provenance sanity ------------------------------------------------------
print('\n[8] PROVENANCE SANITY')
nullc = [r for r in rows if r['ok'] is None]
keys = Counter((r['ticker'],r['session'],r['day']) for r in rows)
dups = [k for k,v in keys.items() if v>1]
missing = [r for r in rows if not r['reference_price'] or not r['resolved_price']]
below_min = [(name, S[name]['n']) for name,_ in scopes if S[name]['n'] < 10]
print('  correct=NULL rows: %d  (must be 0; never coalesced)' % len(nullc))
print('  duplicate (ticker,session,day) keys: %d %s' % (len(dups), dups[:5]))
print('  missing reference/resolved price: %d' % len(missing))
print('  scopes below LIVE_MIN_N=10 (would show "building track record"): %s' % (below_min or 'none'))
print('  distinct model_sha256: %d' % len(set(r['model_sha256'] for r in rows)))
print('\n' + '='*78)
