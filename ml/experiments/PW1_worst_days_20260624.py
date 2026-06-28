import os, glob; import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); CACHE=os.path.join(HERE,'.cache')
df=pd.read_parquet(f"{CACHE}/pw1_audit_QQQ.parquet")
print("credit/width mean:", round((df.credit/5.0).mean(),3), "avg credit $", round(df.credit.mean(),3))
print("\n8 worst days:")
print(df.nsmallest(8,'net')[['day','move_pct','dist_otm_pct','credit','owed','net','prob']].to_string(index=False))
print("\nare worst days gated OUT? (prob<0.65 means skipped by 0.65 gate):")
w=df.nsmallest(20,'net'); print(" worst-20: kept by 0.65 gate:", int((w.prob>=0.65).sum()), "/ 20  | kept by 0.50:", int((w.prob>=0.50).sum()),"/20")
