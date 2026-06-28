# [live-replication-analyst 2026-06-24] PW5 supplement: reliability at the extremes + day uniqueness check.
import pandas as pd, numpy as np, glob, re
LO,HI=0.25,0.75
def load(head):
    fs=sorted(glob.glob(f'ml/experiments/.cache/wf_preds_{head}_*_honest.parquet'))
    d=pd.concat([pd.read_parquet(f).assign(year=int(re.search(r'_(\d{4})_',f).group(1))) for f in fs])
    return d
for head in ['early','late']:
    d=load(head)
    # day uniqueness: rows per (ticker,day)
    dup=d.groupby(['ticker','day']).size()
    print(f'[{head}] rows={len(d)} max rows per (ticker,day)={dup.max()} (1 => days already distinct, block==row)')
    # reliability in the high extreme: of calls with raw prob>=0.75, observed up-rate (should ~match prob)
    for ticker in ['SPY','QQQ','IWM']:
        t=d[d.ticker==ticker]
        hi=t[t.prob>=HI]; lo=t[t.prob<=LO]
        hi_obs = hi['label'].mean() if len(hi) else float('nan')
        lo_obs = lo['label'].mean() if len(lo) else float('nan')  # for SHORT calls, want label low
        print(f'  {ticker}: HI n={len(hi)} mean_prob={hi.prob.mean():.3f} obs_up={hi_obs:.3f} | '
              f'LO n={len(lo)} mean_prob={lo.prob.mean():.3f} obs_up={lo_obs:.3f} (SHORT correct={1-lo_obs:.3f})')
