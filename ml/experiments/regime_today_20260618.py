"""[calibration-regime-scientist 2026-06-18] TODAY's regime + expected-move read for SPY/QQQ/IWM.
# Reason: characterize 2026-06-18 (quarterly OPEX, rolled from 6/19 Juneteenth) regime, NOT propose a trade.
# Revisit: stable (one-shot daily read; re-run each session by changing TODAY).
Read-only. Pulls fresh daily bars + VIXY + today's intraday-so-far via Polygon. Computes:
 (1) VIXY level & change vs prior close; (2) realized-vol regime (recent 5d vs trailing 21d ann vol);
 (3) trend-vs-chop (close vs SMA20/SMA50, ADX-lite via |drift|/range); (4) ATR-implied & RV-implied
 expected DAILY move (% and $) for the options-economist breakeven race.
ALL trailing windows are STRICTLY-PRIOR bars (no today's still-forming bar in any vol/ATR feature)."""
import os, sys, httpx as requests
import numpy as np, pandas as pd

# Polygon key: research env lacks it; vercel env carries it as NEXT_PUBLIC_POLYGON_API_KEY
API = os.environ.get('POLYGON_API_KEY') or os.environ.get('NEXT_PUBLIC_POLYGON_API_KEY')
assert API, "no polygon key in env"
TODAY = '2026-06-18'

def fetch_daily(tk, start, end):
    url = f"https://api.polygon.io/v2/aggs/ticker/{tk}/range/1/day/{start}/{end}"
    r = requests.get(url, params={'adjusted':'true','sort':'asc','limit':50000,'apiKey':API}, timeout=30)
    r.raise_for_status(); data = r.json()
    if 'results' not in data: 
        return pd.DataFrame()
    df = pd.DataFrame(data['results'])
    df['date'] = pd.to_datetime(df['t'], unit='ms').dt.tz_localize('UTC').dt.tz_convert('America/New_York').dt.date
    df = df.rename(columns={'o':'Open','h':'High','l':'Low','c':'Close','v':'Volume'})
    return df.set_index('date')[['Open','High','Low','Close','Volume']].sort_index()

def fetch_today_intraday(tk):
    # 5-min bars for today only, RTH; tells us bars-so-far range
    url = f"https://api.polygon.io/v2/aggs/ticker/{tk}/range/5/minute/{TODAY}/{TODAY}"
    r = requests.get(url, params={'adjusted':'true','sort':'asc','limit':50000,'apiKey':API}, timeout=30)
    if r.status_code!=200: return pd.DataFrame()
    data = r.json()
    if 'results' not in data: return pd.DataFrame()
    df = pd.DataFrame(data['results'])
    df['ts'] = pd.to_datetime(df['t'], unit='ms').dt.tz_localize('UTC').dt.tz_convert('America/New_York')
    df = df.rename(columns={'o':'Open','h':'High','l':'Low','c':'Close','v':'Volume'})
    df = df.set_index('ts')
    rth = df[(df.index.time>=pd.Timestamp('09:30').time())&(df.index.time<=pd.Timestamp('16:00').time())]
    return rth

def atr_pct_before(d):
    """ATR14 over the 14 daily bars STRICTLY BEFORE the last row, as % of last prior close. PIT-clean."""
    if len(d) < 16: return None
    trs=[]
    for k in range(len(d)-15, len(d)-1):  # bars strictly before the final (today) row
        h=d.iloc[k]['High']; l=d.iloc[k]['Low']; pc=d.iloc[k-1]['Close']
        trs.append(max(h-l, abs(h-pc), abs(l-pc)))
    atr=float(np.mean(trs)); prevc=float(d.iloc[-2]['Close'])
    return atr, atr/prevc

def ann_rv(closes):
    r = np.diff(np.log(closes))
    return float(np.std(r, ddof=1)*np.sqrt(252))

print(f"=== TODAY {TODAY} REGIME READ (data pulled live) ===\n")
end = TODAY
start = '2026-02-01'
for tk in ['SPY','QQQ','IWM','VIXY']:
    d = fetch_daily(tk, start, end)
    if d.empty:
        print(f"{tk}: NO DATA"); continue
    has_today = (str(d.index[-1])==TODAY)
    last = d.iloc[-1]; prev = d.iloc[-2]
    # PIT-clean trailing vol uses bars STRICTLY before today
    prior = d.iloc[:-1] if has_today else d
    c = prior['Close'].values
    rv5  = ann_rv(c[-6:])   # 5 daily returns
    rv21 = ann_rv(c[-22:])  # 21 daily returns
    print(f"--- {tk} --- (today's bar present in feed: {has_today})")
    print(f"  prior close {prev['Close']:.2f}  |  latest({d.index[-1]}) O={last['Open']:.2f} H={last['High']:.2f} L={last['Low']:.2f} C={last['Close']:.2f}")
    chg = (last['Close']-prev['Close'])/prev['Close']*100
    print(f"  change vs prior close: {chg:+.2f}%")
    if tk!='VIXY':
        atr = atr_pct_before(d)
        sma20 = float(np.mean(c[-20:])); sma50 = float(np.mean(c[-50:])) if len(c)>=50 else float('nan')
        px = float(prev['Close'])
        trend = 'UP' if (px>sma20 and (np.isnan(sma50) or px>sma50)) else ('DOWN' if px<sma20 else 'MIXED')
        print(f"  realized vol(ann): 5d={rv5*100:.1f}%  21d={rv21*100:.1f}%  ratio5/21={rv5/rv21:.2f}")
        print(f"  ATR14(prior)={atr[0]:.2f} ({atr[1]*100:.2f}% of prior close)")
        print(f"  SMA20={sma20:.2f} SMA50={sma50:.2f} prevC={px:.2f} -> trend={trend}")
        # RV-implied 1-day move (1 sigma): rv_ann / sqrt(252)
        rv_day = rv21/np.sqrt(252)
        print(f"  EXPECTED 1-DAY MOVE (1sigma):  RV21-implied={rv_day*100:.2f}%=${rv_day*px:.2f} | ATR-implied={atr[1]*100:.2f}%=${atr[1]*px:.2f}")
        print(f"  EXPECTED 1-DAY MOVE (~0.8sigma typical |move|): RV={rv_day*0.8*100:.2f}%=${rv_day*0.8*px:.2f}")
    # today intraday so far
    it = fetch_today_intraday(tk)
    if not it.empty:
        o=it.iloc[0]['Open']; hi=it['High'].max(); lo=it['Low'].min(); cur=it.iloc[-1]['Close']
        lastts=it.index[-1].strftime('%H:%M')
        print(f"  TODAY so-far (thru {lastts} ET): open={o:.2f} hi={hi:.2f} lo={lo:.2f} last={cur:.2f}  range-so-far={(hi-lo)/o*100:.2f}%  from-open={(cur-o)/o*100:+.2f}%")
    print()
