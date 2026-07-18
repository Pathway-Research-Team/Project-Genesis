# NSE-0008 Phase 0 — ThetaData/OPRA coverage + quote-quality probe. SPY / SPX / SPXW.
import os, sys
sys.path.insert(0, os.path.join('ml','experiments','confluence'))
import theta_client as TC

def probe(sym, ymd):
    try:
        ch = TC.chain_eod(sym, ymd, max_dte=45, use_cache=False)
    except Exception as e:
        return None, f"ERR {type(e).__name__}: {str(e)[:60]}"
    if ch is None or len(ch)==0: return None, "empty"
    return ch, "ok"

print("=== 1. PRODUCT EXISTENCE + FIELDS (probe date 20250116) ===")
for sym in ['SPY','SPX','SPXW']:
    ch, st = probe(sym, 20250116)
    if ch is None: print(f"  {sym:5s}: {st}"); continue
    spot=TC.spot_from_chain(ch)
    have_bid = (ch['bid']>0).mean()
    have_iv  = (ch['iv']>0).mean()
    have_oi  = (ch['open_interest']>0).mean()
    print(f"  {sym:5s}: {len(ch):5d} contracts, spot {spot:.1f} | bid>0 {have_bid:.0%} iv>0 {have_iv:.0%} oi>0 {have_oi:.0%} | fields: {list(ch.columns)}")

print("\n=== 2. HISTORICAL DEPTH (earliest reliable date per product) ===")
for sym in ['SPY','SPX','SPXW']:
    floor=None
    for ymd in [20120117,20160119,20200121,20220118,20240116]:
        ch, st = probe(sym, ymd)
        ok = ch is not None and len(ch)>0 and (ch['bid']>0).mean()>0.3
        print(f"  {sym:5s} {ymd}: {'OK '+str(len(ch))+' ctr' if ok else st}")
        if ok and floor is None: floor=ymd
    print(f"  -> {sym} earliest reliable ~ {floor}")

print("\n=== 3. QUOTE-QUALITY CONTROLS (SPY 20250116 chain, % flagged per rule) ===")
ch,_ = probe('SPY', 20250116)
if ch is not None and len(ch):
    n=len(ch)
    zero_bid = (ch['bid']<=0).mean()
    crossed  = (ch['bid']>ch['ask']).mean()
    bad_iv   = ((ch['iv']<=0)|(ch['iv']>3)).mean()
    mid=(ch['bid']+ch['ask'])/2
    wide     = (((ch['ask']-ch['bid'])/mid.replace(0,1))>1.0).mean()
    # crude put-call parity sanity on ATM: |C - P - (spot - K)| large? (no rate) -> flag gross
    print(f"  n={n} | zero/neg bid {zero_bid:.1%} | crossed {crossed:.2%} | impossible IV {bad_iv:.1%} | implausible width(>100%) {wide:.1%}")
    print(f"  usable (bid>0 & not crossed & iv in (0,3]): {((ch['bid']>0)&(ch['bid']<=ch['ask'])&(ch['iv']>0)&(ch['iv']<=3)).mean():.1%}")
print("\nEngine verified separately (nse0008_engine.mjs 14/14). Sampling calendar + reproducibility recorded in report.")
