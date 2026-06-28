# [edge-prosecutor 2026-06-23] Throwaway: cache missing IWM call-side 09:45 0DTE snapshots for the cross-ticker NR7 condor prosecution.
# Reason: IWM has 740 cached PUT snapshots (opt0dte_IWM_) but ZERO call snapshots; the condor needs both legs.
# Revisit: stable one-shot cache fill; uses the same 09:45-09:46 single-snapshot pull as premium_sell_0dte.chain_0945, right='C'.
# Trains/promotes/imports nothing into serving. CACHED feed (Theta), no new data source.
import os, sys, glob, datetime as dt
import pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); C=os.path.join(HERE,'.cache')
sys.path.insert(0,HERE); sys.path.insert(0,os.path.join(HERE,'confluence'))
import theta_client as TC
put_days=sorted(int(os.path.basename(f).replace('opt0dte_IWM_','').replace('.parquet',''))
                for f in glob.glob(f'{C}/opt0dte_IWM_*.parquet'))
todo=[d for d in put_days if not os.path.exists(f'{C}/opt0dteC_IWM_{d}.parquet')]
print(f"IWM call snapshots to pull: {len(todo)} of {len(put_days)} put-days", flush=True)
done=0; empty=0
for i,day in enumerate(todo):
    s=str(day); d=dt.date(int(s[:4]),int(s[4:6]),int(s[6:8]))
    fp=f'{C}/opt0dteC_IWM_{day}.parquet'
    try:
        q=TC.client().option_history_quote(symbol='IWM',expiration=d,date=d,right='C',strike='*',
                                           start_time='09:45:00',end_time='09:46:00',interval='1m')
    except Exception as e:
        print(f"  {day} ERR {type(e).__name__}",flush=True); continue
    if q is None or len(q)==0:
        pd.DataFrame(columns=['strike','bid','ask']).to_parquet(fp); empty+=1; continue
    q=q.sort_values('timestamp').drop_duplicates('strike',keep='first')
    out=q[['strike','bid','ask']].copy(); out['strike']=out['strike'].astype(float)
    out.to_parquet(fp); done+=1
    if (i+1)%50==0: print(f"  {i+1}/{len(todo)} pulled={done} empty={empty}",flush=True)
print(f"DONE pulled={done} empty={empty} total_call_files={len(glob.glob(f'{C}/opt0dteC_IWM_*.parquet'))}",flush=True)
