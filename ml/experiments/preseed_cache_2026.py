"""Pre-seed minute cache for the full OGF-v2 backtest range (..2026-06-10) by appending only the
2026 slice to the already-fetched 2019-2025 cache. Avoids a full re-fetch of QQQ/IWM."""
import os, importlib.util
import pandas as pd

ROOT = '/Users/caylanwilcox/code/Project-Genesis/ml/experiments'
CACHE = f"{ROOT}/.cache"
spec = importlib.util.spec_from_file_location("ogf2", f"{ROOT}/backtest_ogf_v2.py")
ogf2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(ogf2)

SLICE_START, SLICE_END = '2026-01-01', '2026-06-10'


def combine(existing_path, ticker, out_path):
    base = pd.read_parquet(existing_path)
    # fetch_minute_polygon caches the slice under its own key too — fine.
    slice_df = ogf2.fetch_minute_polygon(ticker, SLICE_START, SLICE_END)
    parts = [df for df in (base, slice_df) if not df.empty]
    out = pd.concat(parts).sort_index()
    out = out[~out.index.duplicated(keep='first')]
    out.to_parquet(out_path)
    print(f"  {ticker}: base={len(base)} + slice={len(slice_df)} -> {len(out)}  range {out.index.min().date()}..{out.index.max().date()}")
    print(f"    wrote {os.path.basename(out_path)}")


print("Pre-seeding 2026 slice into full-range cache files ...")
# QQQ / IWM: full Polygon range key min_TICKER_2019-06-01_2026-06-10
for tk in ['QQQ', 'IWM']:
    combine(f"{CACHE}/min_{tk}_2019-06-01_2025-12-31.parquet", tk,
            f"{CACHE}/min_{tk}_2019-06-01_2026-06-10.parquet")
# SPY: full backtest needs the 2025-01-01..2026-06-10 Polygon tail (parquet covers 2020-2024)
combine(f"{CACHE}/min_SPY_2025-01-01_2025-12-31.parquet", 'SPY',
        f"{CACHE}/min_SPY_2025-01-01_2026-06-10.parquet")
print("Done.")
