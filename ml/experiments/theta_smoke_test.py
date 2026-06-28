"""Smoke test: ThetaData (Python library) -> option chain -> dealer-gamma GEX, end to end.

Run AFTER:  set -a && source .env.research.local && set +a
    ml/venv_theta/bin/python ml/experiments/theta_smoke_test.py 20260612
(arg = a recent TRADING day YYYYMMDD)
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import theta_client as TC
import gex as GEX


def main():
    day = int(sys.argv[1]) if len(sys.argv) > 1 else 20260612
    print(f"=== Theta -> GEX smoke test for {day} ===")
    for root in TC.ROOTS:
        chain = TC.chain_eod(root, day, max_dte=45)
        if chain is None or chain.empty:
            print(f"  {root}: no chain (is {day} a trading day with settled EOD data?)"); continue
        spot = TC.spot_from_chain(chain)
        total, per = GEX.compute_gex(chain, spot, day)
        oi = chain['open_interest'].sum()
        print(f"  {root}: spot {spot:7.2f} | {len(chain):5d} contracts | OI {oi:11,.0f} | "
              f"GEX {total/1e9:+7.3f} $bn/1% | regime = {GEX.gex_regime(total)}")
    print("\nIf GEX numbers print, the pipeline is live end-to-end.")


if __name__ == '__main__':
    main()
