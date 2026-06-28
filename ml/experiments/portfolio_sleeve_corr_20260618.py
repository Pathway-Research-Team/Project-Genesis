"""[portfolio-risk-architect 2026-06-18] THROWAWAY portfolio-risk analysis.
Question: do the Research-Lab's real-but-thin sleeves DIVERSIFY or crash together?
  Sleeve A = OVERNIGHT beta (buy SPY MOC, sell next MOO) -- raw close->open leg.
  Sleeve B = 0DTE SPY PUT CREDIT SPREAD (sell ~0.6% OTM put, buy $5 lower), hold to expiry.
            PnL reconstructed deterministically from the day's SPY return vs the short strike,
            using the EXACT same proxy the watchlist used (avgCredit/avgLoss anchored to the
            real-fill numbers in cspread_rep.log: credit ~$46, breach loss scales with depth).
Method: align both sleeves on the SAME calendar days (the 160 cspread days, 2022-2026), measure
  Pearson + Spearman corr, corr in the LEFT TAIL (worst-decile overnight days), and a combined
  equity curve / maxDD vs each standalone. Fractional-Kelly sizing for the credit-spread tail.
NOT production. Reads only .cache/. Numbers are BACKTEST-PROXY, n=160 SPY days, 2022-2026.
Reason: portfolio-construction question for the parent agent; reuses the lab's own substrate.
Revisit: replace credit-spread proxy with the real per-day Theta-priced PnL when that vector is saved.
"""
import os, glob
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
RNG = np.random.default_rng(20260618)
WIDTH = 5.0          # $5-wide spread
OFFSET = 0.006       # 0.6% OTM short put (the watchlist headline cell)
# Anchor the spread economics to the REAL-fill numbers from cspread_rep.log (0.6% cell):
#   avgCredit=$46, win 87%, avgLoss=-$188, worst -$354..-388 (~8x credit). Tail = capped at width-credit.
CREDIT = 0.46        # $ per share (x100 = $46/spread), real-fill anchored


def spy_minute():
    fs = sorted(glob.glob(os.path.join(CACHE, 'min_SPY_*.parquet')))
    parts = [pd.read_parquet(f) for f in fs]
    df = pd.concat(parts).sort_index()
    df = df[~df.index.duplicated(keep='first')]
    return df


def daily_legs(df):
    """Regular-session open (09:30) and close (16:00) per day -> overnight & intraday legs."""
    idx = df.index
    mins = idx.strftime('%H:%M')
    rth = df[(mins >= '09:30') & (mins <= '16:00')].copy()
    g = rth.groupby(rth.index.normalize())
    o = g['Open'].first()
    c = g['Close'].last()
    daily = pd.DataFrame({'open': o, 'close': c})
    daily['prev_close'] = daily['close'].shift(1)
    daily['overnight'] = daily['open'] / daily['prev_close'] - 1.0   # close[d-1]->open[d]
    daily['intraday'] = daily['close'] / daily['open'] - 1.0
    daily['daykey'] = daily.index.strftime('%Y%m%d')
    return daily.dropna(subset=['overnight'])


def cspread_pnl_per_share(ret_today, spot):
    """0DTE put credit spread PnL per share (x100 = per spread), hold-to-expiry, deterministic in close.
    Short strike Ks = spot*(1-OFFSET); long Kl=Ks-WIDTH. close = spot*(1+ret_today).
    owed = max(Ks-close,0)-max(Kl-close,0); pnl = credit - owed (capped loss = WIDTH-credit)."""
    Ks = round(spot * (1 - OFFSET))
    Kl = Ks - WIDTH
    close = spot * (1 + ret_today)
    owed = max(Ks - close, 0.0) - max(Kl - close, 0.0)
    return CREDIT - owed   # per share


def ann(mean_daily, n=252):
    return (1 + mean_daily) ** n - 1


def maxdd(net):
    eq = np.cumprod(1 + net); peak = np.maximum.accumulate(eq)
    return float(((eq - peak) / peak).min()) if len(net) else np.nan


def block_boot_corr(a, b, reps=2000, block=5):
    n = len(a); nb = int(np.ceil(n / block)); out = []
    for _ in range(reps):
        starts = RNG.integers(0, n, size=nb)
        idx = np.concatenate([np.arange(s, s + block) % n for s in starts])[:n]
        aa, bb = a[idx], b[idx]
        if aa.std() > 0 and bb.std() > 0:
            out.append(np.corrcoef(aa, bb)[0, 1])
    out = np.array(out)
    return np.percentile(out, 2.5), np.percentile(out, 97.5)


def main():
    print("=" * 78)
    print("PORTFOLIO SLEEVE CORRELATION / STRESS  (BACKTEST-PROXY, SPY, 2022-2026, n<=160)")
    print("=" * 78)

    tab = pd.read_parquet(os.path.join(CACHE, 'cspread_days.parquet'))
    tab['daykey'] = tab['day'].astype(str)
    daily = daily_legs(spy_minute())

    m = tab.merge(daily[['daykey', 'overnight', 'intraday']], on='daykey', how='inner')
    m = m.sort_values('daykey').reset_index(drop=True)
    print(f"aligned days: {len(m)}  range {m.daykey.min()}..{m.daykey.max()}")

    # ---- per-day sleeve returns ----
    # Sleeve A: overnight beta, raw leg (gross). We report at 1bp cost (the honest auction-fill assumption).
    on = m['overnight'].values - 0.0001
    # Sleeve B: credit-spread PnL per share, then expressed as RETURN ON RISK CAPITAL (width-credit collateral).
    spread_dollar = np.array([cspread_pnl_per_share(r, s) for r, s in zip(m['ret'].values, m['spot'].values)]) * 100.0
    risk_capital = (WIDTH - CREDIT) * 100.0  # $454 collateral per spread
    spread_ret = spread_dollar / risk_capital  # return on the $454 at risk

    print("\n--- standalone sleeve stats (same 2022-26 calendar) ---")
    for name, x in [('OVERNIGHT(@1bp)', on), ('CSPREAD($/spread)', spread_dollar / 100.0)]:
        unit = 'ret' if name.startswith('OVER') else '$'
        print(f"  {name:20s} mean={x.mean():+.4f}{unit}  std={x.std():.4f}  win={np.mean(x>0)*100:.0f}%  "
              f"min={x.min():+.4f}  worst1%={np.percentile(x,1):+.4f}")

    # ---- correlation ----
    pear = np.corrcoef(on, spread_ret)[0, 1]
    ra = pd.Series(on).rank().values; rb = pd.Series(spread_ret).rank().values
    sp = np.corrcoef(ra, rb)[0, 1]
    lo, hi = block_boot_corr(on, spread_ret)
    print(f"\n--- CORRELATION (overnight vs credit-spread return-on-risk) ---")
    print(f"  Pearson={pear:+.3f}   Spearman={sp:+.3f}   block-boot 95% CI Pearson=[{lo:+.3f},{hi:+.3f}]")

    # ---- LEFT-TAIL co-movement (the diversification-killer test) ----
    worst = np.argsort(on)[:max(8, len(on)//10)]   # worst-decile overnight days
    print(f"\n--- LEFT TAIL: on the {len(worst)} WORST overnight days ---")
    print(f"  overnight mean on those days  = {on[worst].mean():+.4f} (ret)")
    print(f"  credit-spread mean on SAME days = ${spread_dollar[worst].mean():+.0f}/spread  "
          f"(vs full-sample ${spread_dollar.mean():+.0f})")
    print(f"  credit-spread breach rate those days = {np.mean(spread_dollar[worst]<0)*100:.0f}%  "
          f"(full-sample {np.mean(spread_dollar<0)*100:.0f}%)")

    # ---- worst single days for the spread: where does overnight sit? ----
    sworst = np.argsort(spread_dollar)[:8]
    print(f"\n--- the 8 WORST credit-spread days, and the overnight leg that day ---")
    for i in sworst:
        print(f"  {m.daykey.iloc[i]}: SPYret={m.ret.iloc[i]:+.3f}  spread=${spread_dollar[i]:+.0f}  "
              f"overnight={on[i]:+.4f}")

    # ---- COMBINED equity: fractional-Kelly-sized credit-spread sleeve + overnight sleeve ----
    print(f"\n--- COMBINED PORTFOLIO (equal-risk vs Kelly-capped credit sleeve) ---")
    # Kelly for the credit spread on return-on-risk basis:
    p = np.mean(spread_dollar > 0); b_win = spread_dollar[spread_dollar > 0].mean()/risk_capital
    b_loss = -spread_dollar[spread_dollar < 0].mean()/risk_capital
    # full-Kelly fraction f* = p/|loss| - (1-p)/win  (per-unit odds form)
    if b_loss > 0 and b_win > 0:
        kelly = p / b_loss - (1 - p) / b_win
    else:
        kelly = float('nan')
    print(f"  credit-spread: p(win)={p:.3f}  win/risk={b_win:.3f}  loss/risk={b_loss:.3f}  full-Kelly f*={kelly:+.3f}")
    # Honest combined: $1000-account, overnight sleeve = X% of equity in SPY overnight;
    # credit sleeve = N spreads sized by fractional Kelly on the $454 collateral.
    print("\n--- $1000 retail account, ~3 cspread trades/day, fractional-Kelly sizing ---")
    acct = 1000.0
    for frac, lbl in [(0.5,'HALF-Kelly'), (0.25,'QUARTER-Kelly'), (0.10,'TENTH-Kelly')]:
        f = max(0.0, kelly) * frac
        bet_per_trade = acct * f                     # $ risked per spread by Kelly
        n_spreads = bet_per_trade / risk_capital     # fractional spreads (can't do <1 in reality)
        # daily PnL if you put f*acct of RISK on each of 3 spreads (independent draws from the empirical pnl)
        daily_pnls = []
        for _ in range(4000):
            draws = RNG.choice(spread_dollar, size=3, replace=True)  # 3 trades/day
            # scale: each spread risks $454; we hold n_spreads of them
            daily_pnls.append(draws.sum() * n_spreads)
        dp = np.array(daily_pnls)
        ann_ret = dp.mean() * 252 / acct * 100
        worst_day = np.percentile(dp, 0.5)
        print(f"  {lbl:14s} f={f:.3f}  n_spreads/trade={n_spreads:.2f}  "
              f"ann $={dp.mean()*252:+.0f} ({ann_ret:+.1f}%/yr)  worst-day(0.5pct)=${worst_day:+.0f}  "
              f"single-spread-tail=${spread_dollar.min():+.0f}")

    # ---- regime-off (sit out high prior-range / neg-gamma) effect on the spread sleeve ----
    print(f"\n--- REGIME-OFF overlay test (does sitting out wild days help the SPREAD?) ---")
    calm = m['prev_gex'].values >= 0
    print(f"  calm(pos-gamma) days: n={calm.sum()}  spread mean=${spread_dollar[calm].mean():+.0f}  "
          f"win={np.mean(spread_dollar[calm]>0)*100:.0f}%")
    print(f"  wild(neg-gamma) days: n={(~calm).sum()}  spread mean=${spread_dollar[~calm].mean():+.0f}  "
          f"win={np.mean(spread_dollar[~calm]>0)*100:.0f}%")
    lowr = m['prev_rng'].values <= np.median(m['prev_rng'].values)
    print(f"  low prior-range days: n={lowr.sum()}  spread mean=${spread_dollar[lowr].mean():+.0f}")
    print(f"  high prior-range days: n={(~lowr).sum()}  spread mean=${spread_dollar[~lowr].mean():+.0f}")


if __name__ == '__main__':
    main()
