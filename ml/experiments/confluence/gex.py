"""Dealer Gamma Exposure (GEX) from a Theta Data chain snapshot + Polygon spot.

[research-lab 2026-06-17] The keystone NEW signal: GEX regime. Hypothesis to re-test every killed setup against:
  positive GEX  -> dealers long gamma  -> they fade moves -> intraday MEAN-REVERSION regime
  negative GEX  -> dealers short gamma -> they chase moves -> intraday MOMENTUM/TREND regime

We don't depend on a vendor gamma field — we compute Black-Scholes gamma from (spot, strike, T, r, IV),
backing IV out of the option mid. Spot comes from the existing Polygon cache, so no new stock data needed.

GEX convention (SqueezeMetrics-style, documented as an ASSUMPTION to refine once live):
  GEX = Σ_calls (gamma·OI·100·S²·0.01) − Σ_puts (gamma·OI·100·S²·0.01)
Reported in $ per 1% move. Refine the call+/put− dealer sign assumption when you have live data.
"""
import numpy as np
import pandas as pd
from math import log, sqrt, exp, erf, pi

N_pdf = lambda x: exp(-0.5 * x * x) / sqrt(2 * pi)
N_cdf = lambda x: 0.5 * (1 + erf(x / sqrt(2)))


def _bs_price(S, K, T, r, sig, right):
    if T <= 0 or sig <= 0:
        intrinsic = max(0.0, S - K) if right == 'C' else max(0.0, K - S)
        return intrinsic
    d1 = (log(S / K) + (r + 0.5 * sig * sig) * T) / (sig * sqrt(T))
    d2 = d1 - sig * sqrt(T)
    if right == 'C':
        return S * N_cdf(d1) - K * exp(-r * T) * N_cdf(d2)
    return K * exp(-r * T) * N_cdf(-d2) - S * N_cdf(-d1)


def implied_vol(price, S, K, T, r, right, lo=1e-4, hi=5.0, tol=1e-5):
    """Bisection IV from option mid. Returns nan if price is below intrinsic / unsolvable."""
    if price <= 0 or T <= 0:
        return np.nan
    if _bs_price(S, K, T, r, hi, right) < price:      # price above model max -> unsolvable
        return np.nan
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if _bs_price(S, K, T, r, mid, right) > price:
            hi = mid
        else:
            lo = mid
        if hi - lo < tol:
            break
    return 0.5 * (lo + hi)


def bs_gamma(S, K, T, r, sig):
    if T <= 0 or sig <= 0 or S <= 0:
        return 0.0
    d1 = (log(S / K) + (r + 0.5 * sig * sig) * T) / (sig * sqrt(T))
    return N_pdf(d1) / (S * sig * sqrt(T))


def compute_gex(chain, spot, asof_date, r=0.05, dealer_sign=('C', +1)):
    """chain: DataFrame from theta_client.chain_eod (root,exp,strike,right,open_interest,mid[,gamma,iv]).
       spot: underlying price on asof_date. Returns (total_gex, per_strike_df).
       Uses Theta-provided `gamma` when present; otherwise computes it via Black-Scholes from the mid."""
    c = chain.copy()
    asof = pd.Timestamp(str(asof_date))
    c['T'] = (pd.to_datetime(c['exp'].astype(str)) - asof).dt.days.clip(lower=0) / 365.0
    have_gamma = 'gamma' in c.columns and c['gamma'].notna().any()
    if have_gamma:
        c['gamma'] = c['gamma'].fillna(0.0)
        if 'iv' not in c.columns:
            c['iv'] = np.nan
    else:
        iv, gamma = [], []
        for _, row in c.iterrows():
            v = implied_vol(row['mid'], spot, row['strike'], row['T'], r, row['right'])
            iv.append(v)
            gamma.append(bs_gamma(spot, row['strike'], row['T'], r, v) if v == v else 0.0)
        c['iv'] = iv
        c['gamma'] = gamma
    # $ gamma per 1% move, signed by dealer convention
    sign = np.where(c['right'].values == dealer_sign[0], dealer_sign[1], -dealer_sign[1])
    c['gex'] = sign * c['gamma'].values * c['open_interest'].values * 100.0 * (spot ** 2) * 0.01
    total = float(np.nansum(c['gex'].values))
    return total, c


def gex_regime(total_gex):
    """Coarse label for conditioning. Refine the zero-flip threshold once you have a live GEX history."""
    return 'positive_meanrevert' if total_gex >= 0 else 'negative_trend'


if __name__ == '__main__':
    # tiny self-test of the BS math (no data needed)
    S, K, T, r, sig = 450.0, 450.0, 7 / 365, 0.05, 0.18
    g = bs_gamma(S, K, T, r, sig)
    px = _bs_price(S, K, T, r, sig, 'C')
    back = implied_vol(px, S, K, T, r, 'C')
    print(f"ATM gamma={g:.6f}  call px={px:.3f}  IV roundtrip={back:.4f} (want ~{sig})")
