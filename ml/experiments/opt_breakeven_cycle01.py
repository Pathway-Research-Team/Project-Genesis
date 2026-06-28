# [options-economist 2026-06-15] Throwaway option-breakeven / decay-vs-move race + after-cost expectancy
# Reason: race calibration move-dist against modeled ATM option premium+spread; NO real chain exists (proxy IV, labeled)
# Revisit: re-run when real options chain/IV is acquired; replace proxy_iv with NBBO mid
#
# HONESTY: there are ZERO options-chain / IV / Greeks on the Polygon key (confirmed by inventor + calib seats).
#   Every premium number here is a MODELED PROXY (Black-Scholes ATM approx, IV assumed, NOT sourced).
#   This script answers ONE question: given the calib-measured UNDERLYING move distribution,
#   does a long ATM option clear breakeven AFTER modeled premium decay + spread + slippage?
#   It is a sensitivity / methodology harness, not a sourced dollar backtest.
import json, numpy as np
from math import log, sqrt, erf, exp

def norm_cdf(x): return 0.5*(1+erf(x/sqrt(2)))

def bs_call(S,K,T,sig,r=0.0):
    if T<=0 or sig<=0: return max(S-K,0.0)
    d1=(log(S/K)+(r+0.5*sig*sig)*T)/(sig*sqrt(T)); d2=d1-sig*sqrt(T)
    return S*norm_cdf(d1)-K*exp(-r*T)*norm_cdf(d2)
def bs_put(S,K,T,sig,r=0.0):
    if T<=0 or sig<=0: return max(K-S,0.0)
    d1=(log(S/K)+(r+0.5*sig*sig)*T)/(sig*sqrt(T)); d2=d1-sig*sqrt(T)
    return K*exp(-r*T)*norm_cdf(-d2)-S*norm_cdf(-d1)

# ---- ASSUMPTIONS (ALL EXPLICIT, NONE SOURCED FROM A CHAIN) ----
YEAR_MIN = 252*390.0          # trading minutes/yr (390 min RTH/day)
# Proxy ATM IV per ticker (annualized). SPY ~ index-ETF baseline; QQQ higher; IWM highest.
# These are ROUND-NUMBER PLACEHOLDERS in a typical low-vol regime; flagged NEW ACQUISITION.
PROXY_IV = {'SPY':0.13,'QQQ':0.18,'IWM':0.22}
SPOT = {'SPY':692.0,'QQQ':621.0,'IWM':264.0}   # ~median holdout close (calib script)
# Bid-ask as % of mid premium (ATM short-dated). Wider than ETF. PLACEHOLDER ranges.
SPREAD_PCT = {'0DTE':0.06,'weekly':0.05}        # 6% / 5% of mid, round-trip cost = half-spread each side
SLIPPAGE_PCT = 0.01                              # 1% of mid extra adverse fill (PLACEHOLDER)

# Decision-time to close holding (minutes). Early=10am->4pm=360min; late(B)=11am->4pm=300min.
HOLD_MIN = {'early':360,'late':300}
# 0DTE remaining life at decision (minutes to 4pm close). Same as hold for 0DTE.
# Weekly: assume entry with ~3 trading days to expiry (proxy), hold to same-day close.
WEEKLY_DTE_DAYS = 3

def round_trip_cost_pct(struct):
    # entry: pay half-spread+slip; exit: pay half-spread+slip  => full spread + 2*slip
    return SPREAD_PCT[struct] + 2*SLIPPAGE_PCT

def analyze(ticker, sess, moves_corr_abs, acc, n):
    S=SPOT[ticker]; iv=PROXY_IV[ticker]
    out={}
    for struct in ['0DTE','weekly']:
        if struct=='0DTE':
            T_entry = HOLD_MIN[sess]/YEAR_MIN     # time to expiry at entry (yrs)
        else:
            T_entry = (WEEKLY_DTE_DAYS*390.0 + HOLD_MIN[sess])/YEAR_MIN
        K=S  # ATM
        # entry premium (mid), ATM call (symmetric to put at ATM)
        prem0 = bs_call(S,K,T_entry,iv)
        cost = round_trip_cost_pct(struct)
        # BREAKEVEN underlying move (%): need exit option value >= entry premium*(1+cost)
        # exit at close: 0DTE -> intrinsic only (T=0); weekly -> residual time value at T_entry-hold
        target_val = prem0*(1+cost)
        def exit_val(move_pct):
            S2=S*(1+move_pct)   # favorable direction (call)
            if struct=='0DTE':
                return max(S2-K,0.0)
            else:
                T_exit=T_entry - HOLD_MIN[sess]/YEAR_MIN
                return bs_call(S2,K,max(T_exit,1e-9),iv)
        # solve breakeven move via bisection on [0, 5%]
        lo,hi=0.0,0.05
        for _ in range(60):
            mid=(lo+hi)/2
            if exit_val(mid)>=target_val: hi=mid
            else: lo=mid
        be=hi
        # fraction of CORRECT calls clearing breakeven (in underlying move terms)
        ma=np.array(moves_corr_abs)
        clear = float((ma>=be).mean()) if len(ma) else None
        # modeled PnL per CORRECT call at median favorable move; LOSS = full premium*(1+cost) approx on wrong (0DTE expires worthless if adverse)
        # avgWin on CORRECT clearing: exit_val(median_clearing_move) vs cost basis
        prem_in = prem0*(1+cost/2 + SLIPPAGE_PCT)   # paid (ask+slip)
        prem_in = prem0*(1 + SPREAD_PCT[struct]/2 + SLIPPAGE_PCT)
        # win leg: use median of correct moves that CLEAR breakeven
        winmoves=ma[ma>=be]
        if len(winmoves):
            ev_win=np.median([exit_val(m)*(1-SPREAD_PCT[struct]/2 - SLIPPAGE_PCT) for m in winmoves])
            avgWin=(ev_win-prem_in)/prem_in
        else:
            avgWin=None
        out[struct]={'prem_pct_of_spot':prem0/S,'breakeven_move_pct':be,
                     'frac_correct_clear':clear,'avgWin_pct_of_prem':avgWin,
                     'roundtrip_cost_pct':cost}
    return out

# ---- LOAD calib move distribution (CORRECT-call abs moves per bucket) ----
d=json.load(open('/Users/caylanwilcox/code/Project-Genesis/ml/experiments/artifacts/calib_movesize_cycle01.json'))
print("="*100)
print("OPTION BREAKEVEN RACE  (MODELED proxy premium — NO sourced chain/IV; all assumptions in-script)")
print(f"  PROXY_IV={PROXY_IV}  SPREAD={SPREAD_PCT}  SLIP={SLIPPAGE_PCT}  SPOT={SPOT}")
print("="*100)
rows=[]
for t in ['SPY','QQQ','IWM']:
    for s in ['early','late']:
        r=d[t][s]
        probs=np.array([x['prob'] for x in r]); labels=np.array([x['label'] for x in r])
        em=(probs>=0.75)|(probs<=0.25)
        if em.sum()==0: continue
        ex=[x for x,k in zip(r,em) if k]
        pr=(probs[em]>=0.5).astype(int); la=labels[em]
        acc=(pr==la).mean(); n=int(em.sum())
        corr_abs=[x['abs_move'] for x,p,l in zip(ex,pr,la) if p==l]
        res=analyze(t,s,corr_abs,acc,n)
        for struct in ['0DTE','weekly']:
            R=res[struct]
            # DOLLAR win-rate = P(correct) * P(clear breakeven | correct).
            # Wrong call (1-acc) -> option expires near worthless (loss). Correct-but-below-BE -> partial loss/scratch.
            dollar_win = acc * R['frac_correct_clear'] if R['frac_correct_clear'] is not None else None
            rows.append((f"{t}-{s}",struct,acc,n,R['prem_pct_of_spot'],R['breakeven_move_pct'],
                         R['frac_correct_clear'],dollar_win,R['avgWin_pct_of_prem'],R['roundtrip_cost_pct']))

print(f"\n{'bucket':12} {'struct':7} {'dir_acc':7} {'n':4} {'prem%spot':9} {'BE_move%':8} {'P(clear|ok)':11} {'$win~':7} {'avgWin%prem':11} {'rtcost':6}")
for x in rows:
    bk,st,acc,n,prem,be,clr,dw,aw,rt=x
    print(f"{bk:12} {st:7} {acc:6.3f} {n:4d} {prem*100:8.3f}% {be*100:7.3f}% {clr*100 if clr is not None else -1:10.1f}% {dw*100 if dw is not None else -1:6.1f}% {aw*100 if aw is not None else -1:10.1f}% {rt*100:5.1f}%")

print("\nNOTE: $win~ = dir_acc * P(clear BE | correct). avgWin%prem = modeled gross-of-decay return on premium for clearing wins.")
print("Loss leg on (1-dir_acc) wrong calls + correct-but-below-BE = near-total premium loss (0DTE). See report expectancy table.")

# ================= EXPECTANCY (path-unaware, hold-to-close) + IV SENSITIVITY =================
print("\n"+"="*100)
print("AFTER-COST EXPECTANCY  (per-trade, as multiple of premium paid)  + IV SENSITIVITY")
print("  Model: WIN = correct & clears BE -> avgWin%prem ; LOSS = (wrong) or (correct & below BE) -> -100% prem (0DTE worst-case)")
print("="*100)

def full_expectancy(t,s,corr_abs,acc,n,iv_mult=1.0):
    S=SPOT[t]; iv=PROXY_IV[t]*iv_mult
    res={}
    for struct in ['0DTE','weekly']:
        if struct=='0DTE': T_entry=HOLD_MIN[s]/YEAR_MIN
        else: T_entry=(WEEKLY_DTE_DAYS*390.0+HOLD_MIN[s])/YEAR_MIN
        K=S; prem0=bs_call(S,K,T_entry,iv); cost=round_trip_cost_pct(struct)
        prem_in=prem0*(1+SPREAD_PCT[struct]/2+SLIPPAGE_PCT)
        def exit_val(m):
            S2=S*(1+m)
            if struct=='0DTE': return max(S2-K,0.0)
            T_exit=T_entry-HOLD_MIN[s]/YEAR_MIN
            return bs_call(S2,K,max(T_exit,1e-9),iv)
        lo,hi=0.0,0.06
        for _ in range(60):
            mid=(lo+hi)/2
            if exit_val(mid)>=prem0*(1+cost): hi=mid
            else: lo=mid
        be=hi
        ma=np.array(corr_abs)
        pclear_given_correct=float((ma>=be).mean()) if len(ma) else 0.0
        # P(win) = acc*pclear ; rest is loss.
        pwin=acc*pclear_given_correct
        winmoves=ma[ma>=be]
        if len(winmoves):
            avgWin=np.median([(exit_val(m)*(1-SPREAD_PCT[struct]/2-SLIPPAGE_PCT)-prem_in)/prem_in for m in winmoves])
        else: avgWin=-1.0
        # LOSS leg avg: wrong-call 0DTE -> ~ -1.0 (worthless). correct-below-BE -> partial recovery.
        # 0DTE: adverse move -> 0 intrinsic -> -100%. correct-below-BE: some intrinsic but < cost basis.
        belowmoves=ma[ma<be]
        loss_correct=[ (exit_val(m)*(1-SPREAD_PCT[struct]/2-SLIPPAGE_PCT)-prem_in)/prem_in for m in belowmoves] if len(belowmoves) else []
        # fraction of losses that are wrong-call vs correct-below-BE
        ploss=1-pwin
        p_wrong=1-acc
        p_corr_below=acc*(1-pclear_given_correct)
        avg_loss_wrong=-1.0  # 0DTE adverse expires worthless; weekly residual time value small -> approx, conservative
        avg_loss_corr_below=np.mean(loss_correct) if loss_correct else -1.0
        if ploss>0:
            avgLoss=(p_wrong*avg_loss_wrong + p_corr_below*avg_loss_corr_below)/ploss
        else: avgLoss=0.0
        exp_=pwin*avgWin + ploss*avgLoss
        res[struct]=dict(be=be,pwin=pwin,avgWin=avgWin,avgLoss=avgLoss,exp=exp_)
    return res

d=json.load(open('/Users/caylanwilcox/code/Project-Genesis/ml/experiments/artifacts/calib_movesize_cycle01.json'))
print(f"\n{'bucket':12} {'struct':7} {'P(win)$':8} {'avgWin':8} {'avgLoss':8} {'EXPECT':8}  (units = x premium paid)")
EXP={}
for t in ['SPY','QQQ','IWM']:
    for s in ['early','late']:
        r=d[t][s]; probs=np.array([x['prob'] for x in r]); labels=np.array([x['label'] for x in r])
        em=(probs>=0.75)|(probs<=0.25)
        if em.sum()==0: continue
        ex=[x for x,k in zip(r,em) if k]; pr=(probs[em]>=0.5).astype(int); la=labels[em]
        acc=(pr==la).mean(); n=int(em.sum()); corr_abs=[x['abs_move'] for x,p,l in zip(ex,pr,la) if p==l]
        res=full_expectancy(t,s,corr_abs,acc,n)
        EXP[f"{t}-{s}"]=res
        for st in ['0DTE','weekly']:
            R=res[st]
            print(f"{t}-{s:6} {st:7} {R['pwin']*100:6.1f}% {R['avgWin']*100:+7.1f}% {R['avgLoss']*100:+7.1f}% {R['exp']*100:+7.1f}%")

print("\n"+"="*100)
print("IV SENSITIVITY (0DTE only) — premium scales ~linearly with IV; this is the LARGEST unsourced risk")
print("  Showing P($win) & expectancy at IV x0.7 / x1.0 / x1.5 of proxy")
print("="*100)
print(f"\n{'bucket':12} {'IVx0.7 P$win/exp':18} {'IVx1.0 P$win/exp':18} {'IVx1.5 P$win/exp':18}")
for t in ['SPY','QQQ','IWM']:
    for s in ['early','late']:
        r=d[t][s]; probs=np.array([x['prob'] for x in r]); labels=np.array([x['label'] for x in r])
        em=(probs>=0.75)|(probs<=0.25)
        if em.sum()==0: continue
        ex=[x for x,k in zip(r,em) if k]; pr=(probs[em]>=0.5).astype(int); la=labels[em]
        acc=(pr==la).mean(); corr_abs=[x['abs_move'] for x,p,l in zip(ex,pr,la) if p==l]; n=int(em.sum())
        cells=[]
        for m in [0.7,1.0,1.5]:
            R=full_expectancy(t,s,corr_abs,acc,n,iv_mult=m)['0DTE']
            cells.append(f"{R['pwin']*100:4.1f}%/{R['exp']*100:+5.1f}%")
        print(f"{t}-{s:6} {cells[0]:18} {cells[1]:18} {cells[2]:18}")

# [options-economist 2026-06-15] decay-vs-move race + IV sensitivity for V6 extreme buckets
# Reason: NO sourced chain/IV exists; this proves dollar-win is IV-dominated and 0DTE fails the 80% $-gate at proxy IV
# Revisit: replace PROXY_IV/SPREAD_PCT with real NBBO once options chain is acquired; then re-run before any $ claim
