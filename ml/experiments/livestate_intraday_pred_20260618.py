# [live-replication-analyst 2026-06-18] Throwaway: reconstruct today's V6 intraday Target-A prediction
# Reason: no predict server running locally; reproduce get_v6_prediction() exactly off live Polygon bars.
# Revisit: delete after the 2026-06-18 live-state read; imported by nothing.
#
# Faithfully mirrors ml/predict_server.py:get_v6_prediction (lines 3175-3340) — same feature dict,
# same scaler_early.transform, same weighted-ensemble sum. EARLY session (hour<11) => Target A only.
import os, sys, json, pickle
import numpy as np
import pandas as pd
import urllib.request

KEY = os.environ["POLYGON_API_KEY"]
TICKERS = ["SPY","QQQ","IWM"]
TODAY = "2026-06-18"
PREV_START = "2026-06-08"  # enough daily history for 5d/3d features

def get(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read())

def fetch_hourly(t):
    u=f"https://api.polygon.io/v2/aggs/ticker/{t}/range/1/hour/{TODAY}/{TODAY}?adjusted=true&sort=asc&limit=50000&apiKey={KEY}"
    return get(u).get("results",[])

def fetch_daily(t):
    u=f"https://api.polygon.io/v2/aggs/ticker/{t}/range/1/day/{PREV_START}/{TODAY}?adjusted=true&sort=asc&limit=20&apiKey={KEY}"
    return get(u).get("results",[])

# current_hour from latest hourly bar ET (as serving does via now_et; here use latest bar hour)
def et_hour(ms):
    return pd.Timestamp(ms, unit='ms', tz='America/New_York').hour

def build_and_predict(ticker, hourly_bars, daily_bars, current_hour):
    d = pickle.load(open(f"ml/v6_models/{ticker.lower()}_intraday_v6.pkl","rb"))
    feature_cols = d['feature_cols']
    if len(hourly_bars) < 1 or len(daily_bars) < 2:
        return None
    today_str = pd.Timestamp(hourly_bars[-1]['t'], unit='ms', tz='America/New_York').strftime('%Y-%m-%d')
    today_open=None
    last_daily_date = pd.Timestamp(daily_bars[-1]['t'], unit='ms', tz='America/New_York').strftime('%Y-%m-%d')
    if last_daily_date == today_str:
        today_open = daily_bars[-1]['o']
        prev_day = daily_bars[-2] if len(daily_bars)>=2 else daily_bars[-1]
        prev_prev_day = daily_bars[-3] if len(daily_bars)>=3 else prev_day
        used_today_daily=True
    else:
        for bar in hourly_bars:
            if pd.Timestamp(bar['t'],unit='ms',tz='America/New_York').hour==9:
                today_open=bar['o']; break
        if today_open is None: today_open=hourly_bars[0]['o']
        prev_day=daily_bars[-1]; prev_prev_day=daily_bars[-2] if len(daily_bars)>=2 else prev_day
        used_today_daily=False

    current_close=hourly_bars[-1]['c']
    current_high=max(b['h'] for b in hourly_bars)
    current_low=min(b['l'] for b in hourly_bars)
    price_11am=None
    for bar in hourly_bars:
        if pd.Timestamp(bar['t'],unit='ms',tz='America/New_York').hour==11:
            price_11am=bar['c']; break
    gap=(today_open-prev_day['c'])/prev_day['c']
    range_so_far=max(current_high-current_low,0.0001)
    last_bar_time=pd.Timestamp(hourly_bars[-1]['t'],unit='ms',tz='America/New_York')
    hours_since_open=(last_bar_time.hour-9)+(last_bar_time.minute/60)
    time_pct=min(max(hours_since_open/6.5,0),1)
    f={
        'gap':gap,'gap_size':abs(gap),'gap_direction':1 if gap>0 else(-1 if gap<0 else 0),
        'prev_return':(prev_day['c']-prev_prev_day['c'])/prev_prev_day['c'],
        'prev_range':(prev_day['h']-prev_day['l'])/prev_day['c'],
        'prev_body':(prev_day['c']-prev_day['o'])/prev_day['o'],
        'prev_bullish':1 if prev_day['c']>prev_day['o'] else 0,
        'current_vs_open':(current_close-today_open)/today_open,
        'current_vs_open_direction':1 if current_close>today_open else(-1 if current_close<today_open else 0),
        'above_open':1 if current_close>today_open else 0,
        'position_in_range':(current_close-current_low)/range_so_far,
        'range_so_far_pct':range_so_far/today_open,
        'near_high':1 if (current_high-current_close)<(current_close-current_low) else 0,
        'gap_filled':1 if (gap>0 and current_low<=prev_day['c']) or (gap<=0 and current_high>=prev_day['c']) else 0,
        'morning_reversal':1 if (gap>0 and current_close<today_open) or (gap<0 and current_close>today_open) else 0,
        'time_pct':time_pct,
        'first_hour_return':(hourly_bars[0]['c']-today_open)/today_open if len(hourly_bars)>=1 else 0,
        'last_hour_return':(hourly_bars[-1]['c']-hourly_bars[-2]['c'])/hourly_bars[-2]['c'] if len(hourly_bars)>=2 else 0,
        'bullish_bar_ratio':sum(1 for b in hourly_bars if b['c']>b['o'])/len(hourly_bars) if hourly_bars else 0.5,
        'is_monday':1 if last_bar_time.dayofweek==0 else 0,
        'is_friday':1 if last_bar_time.dayofweek==4 else 0,
        'mean_reversion_signal':-1 if gap>0.01 else(1 if gap<-0.01 else 0),
    }
    if price_11am is not None and current_hour>=11:
        f['current_vs_11am']=(current_close-price_11am)/price_11am; f['above_11am']=1 if current_close>price_11am else 0
    else:
        f['current_vs_11am']=0; f['above_11am']=0
    if len(daily_bars)>=6:
        f['return_3d']=(daily_bars[-2]['c']-daily_bars[-5]['c'])/daily_bars[-5]['c']
        f['return_5d']=(daily_bars[-2]['c']-daily_bars[-7]['c'])/daily_bars[-7]['c'] if len(daily_bars)>=7 else 0
        rr=[(daily_bars[i]['c']-daily_bars[i-1]['c'])/daily_bars[i-1]['c'] for i in range(-5,0)]
        f['volatility_5d']=np.std(rr) if rr else 0.01
    else:
        f['return_3d']=0;f['return_5d']=0;f['volatility_5d']=0.01
    f['consecutive_up']=0;f['consecutive_down']=0
    for i in range(1,min(4,len(daily_bars))):
        if daily_bars[-i]['c']>daily_bars[-i]['o']: f['consecutive_up']+=1
        else: break
    for i in range(1,min(4,len(daily_bars))):
        if daily_bars[-i]['c']<daily_bars[-i]['o']: f['consecutive_down']+=1
        else: break
    X=np.array([[f.get(c,0) for c in feature_cols]])
    X=np.nan_to_num(X,nan=0,posinf=0,neginf=0)
    if current_hour<11:
        session='early'
        Xs=d['scaler_early'].transform(X)
        models=d['models_early']; weights=d['weights_early']
        prob_a=sum(m.predict_proba(Xs)[0][1]*weights[name] for name,m in models.items())
        prob_b=0.5
    else:
        session='late'
        Xs=d['scaler_late'].transform(X)
        ma=d['models_late_a'];mb=d['models_late_b'];wa=d['weights_late_a'];wb=d['weights_late_b']
        prob_a=sum(m.predict_proba(Xs)[0][1]*wa[name] for name,m in ma.items())
        prob_b=sum(m.predict_proba(Xs)[0][1]*wb[name] for name,m in mb.items())
    return dict(session=session,prob_a=prob_a,prob_b=prob_b,today_open=today_open,
                current_close=current_close,current_high=current_high,current_low=current_low,
                price_11am=price_11am,gap=gap,used_today_daily=used_today_daily,
                prev_close=prev_day['c'],last_bar_hour=last_bar_time.hour,n_hourly=len(hourly_bars))

print("="*70)
for t in TICKERS:
    hb=fetch_hourly(t); db=fetch_daily(t)
    ch=et_hour(hb[-1]['t']) if hb else None
    r=build_and_predict(t,hb,db,ch)
    if r is None: print(t,"=> insufficient bars"); continue
    action_prob = r['prob_b'] if r['session']=='late' else r['prob_a']
    if 0.25 < action_prob < 0.75: bucket='NEUTRAL/NO_TRADE'
    elif action_prob>=0.85: bucket='very_strong_bull(EXTREME)'
    elif action_prob>=0.75: bucket='strong_bull(EXTREME)'
    elif action_prob>=0.15: bucket='strong_bear(EXTREME)'
    else: bucket='very_strong_bear(EXTREME)'
    print(f"{t}: session={r['session']} current_hour(last_bar)={r['last_bar_hour']} n_hourly={r['n_hourly']}")
    print(f"   today_open={r['today_open']:.2f} (used_today_daily_bar={r['used_today_daily']}) prev_close={r['prev_close']:.2f} gap={r['gap']*100:.2f}%")
    print(f"   current_close={r['current_close']:.2f} hi={r['current_high']:.2f} lo={r['current_low']:.2f}")
    print(f"   prob_a(TargetA close>open)={r['prob_a']:.4f}  prob_b={r['prob_b']:.4f}")
    print(f"   ACTION_PROB={action_prob:.4f}  ->  {bucket}")
    print("-"*70)
