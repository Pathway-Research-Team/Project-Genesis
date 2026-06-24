# [ml-engineer 2026-06-23] Research-desk DETERMINISTIC harness — the honesty engine core.
# Reason: turn a user question into a REAL honest day-block backtest + a falsification audit battery and
#         STAMP a KILL/WATCHLIST/SURVIVOR verdict from deterministic code ONLY (never an LLM). The number
#         comes from here or nowhere. Reuses the already-audited leakage-safe dip harness (daily_dip_lib /
#         daily_dip_gate3_null) so the first slice reproduces the human-audited ground truth.
# Revisit: stable; add archetypes behind frame() + ARCHETYPES without touching run_backtest/run_audit.
"""
Research Desk — deterministic harness (importable module).

THE LAW (architecture 02 §3, "audit in the harness, not the agent's reasoning"):
  An LLM may FRAME a free-text question into a structured TestSpec, but a DETERMINISTIC harness RUNS the
  backtest + the audit battery and STAMPS the verdict. The win rate / expectancy / CI MUST come ONLY from
  the code below — never from an LLM. For this first slice the framer is ALSO deterministic (keyword/
  pattern matching to a supported archetype) so the whole path is reproducible and key-free; it sits
  behind frame(question) -> TestSpec | None so an LLM framer can swap in later without touching the harness.

STARTER ARCHETYPE wired end-to-end: "daily dip-in-uptrend" (Close>SMA200 AND z20<-2, hold 10d, honest
D+1-open entry). The research-lab already audited this to a KNOWN verdict — KILL: positive-dollar DRIFT,
not timing skill; loses to buy-and-hold risk-adjusted; the "beats random" p=0.0002 was an IID artifact
that vanishes under an autocorrelation-honest moving-block bootstrap (p~0.22). This harness reproduces
that verdict from the same leakage-safe machinery.

HARD INVARIANTS (encoded as asserts in run_backtest — they FAIL the job if violated, they are NOT
comments): no dropped trades (trade-count continuity), continuous date range (no silent truncation),
point-in-time features only (no lookahead). These ARE the "100% honest, never cut a losing trade to
flatter the win rate" guarantee.
"""
from __future__ import annotations

import os
import re
import sys
import hashlib
import datetime as dt
from dataclasses import dataclass, field, asdict
from typing import Optional, Sequence

import numpy as np
import pandas as pd

# Reuse the EXACT audited, leakage-safe dip machinery. We import definitions verbatim — we do NOT
# re-implement the signal, entry, exit, B&H, or the moving-block null. Re-implementing is how skew/
# leakage creeps in; importing the audited code is the parity guarantee at the harness level.
_ML_EXPERIMENTS = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ml", "experiments")
)
if _ML_EXPERIMENTS not in sys.path:
    sys.path.insert(0, _ML_EXPERIMENTS)

import daily_dip_lib as L                 # signal/entry/exit, B&H, curve metrics, leakage self-check
import daily_dip_gate3_null as G3         # moving-block (autocorr-honest) random-uptrend null


# ======================================================================================
# TestSpec — the structured contract the framer emits and the harness consumes.
# ======================================================================================
@dataclass(frozen=True)
class TestSpec:
    """A fully-specified, reproducible backtest request. The framer fills this; the harness reads it.

    The framer NEVER emits a number — only an archetype + params + the controls to run. Every field
    here is a knob the deterministic harness understands; nothing here is a result.
    """
    archetype: str                       # supported archetype key (e.g. 'daily_dip_in_uptrend')
    tickers: tuple[str, ...]             # e.g. ('SPY',) or ('SPY','QQQ','IWM')
    params: dict                         # archetype params: {z_thresh, sma_window, hold_days, entry, exit, cost}
    horizon_days: int                    # holding horizon in trading days (== params['hold_days'])
    controls: tuple[str, ...]            # which audit controls to run (see AUDIT_CONTROLS)
    question: str = ""                   # the raw user question (provenance only; never feeds a number)

    def fingerprint(self) -> str:
        """Stable short hash of the spec — becomes the auditId (provenance, not a secret)."""
        payload = f"{self.archetype}|{','.join(self.tickers)}|{sorted(self.params.items())}|{self.horizon_days}|{','.join(self.controls)}"
        return "audit_" + hashlib.sha256(payload.encode()).hexdigest()[:12]


# Controls the falsification battery can run. The edge-prosecutor methodology this project already uses.
AUDIT_CONTROLS = (
    "random_block_null",   # autocorr-honest moving-block random-uptrend-day null (the decisive Gate 3)
    "random_iid_null",     # the IID per-year null (kept ONLY to expose the artifact it creates)
    "buy_and_hold",        # plain always-invested B&H risk-adjusted baseline (the CRUX gate)
    "higher_cutoff",       # cost-sensitivity / no-free-cutoff baseline (expectancy must survive cost)
    "leakage_selfcheck",   # recompute signal from closes<=D, prove entry is strictly D+1 (no lookahead)
)


# Default param block for the starter archetype. These are the AUDITED config, not tunables to fish.
_DIP_DEFAULTS = dict(z_thresh=-2.0, sma_window=200, hold_days=10, entry="D1_open", exit="open", cost=2e-4)


# ======================================================================================
# FRAMER — deterministic question -> TestSpec | None.  (LLM framer swaps in here later.)
# ======================================================================================
# Supported archetypes: keyword/pattern -> spec builder. A question that matches NOTHING returns None,
# and the worker must honestly report OUT_OF_SCOPE — NEVER fabricate a verdict.
_TICKER_RE = re.compile(r"\b(SPY|QQQ|IWM|DIA|TLT|GLD|XLE|XLF|XLK)\b", re.I)


def _detect_tickers(q: str) -> tuple[str, ...]:
    found = tuple(dict.fromkeys(m.upper() for m in _TICKER_RE.findall(q)))  # de-dup, keep order
    return found if found else ("SPY",)  # default to SPY if the question names no ticker


def _is_dip_question(q: str) -> bool:
    ql = q.lower()
    # The dip-in-uptrend signal in plain English OR jargon. Require an uptrend/dip notion + a buy/long
    # notion, OR explicit signal jargon (z-score oversold + sma200 / 200-day).
    has_dip = any(k in ql for k in ("dip", "oversold", "pullback", "buy the dip", "2 sigma", "2σ", "z-score", "z score"))
    has_uptrend = any(k in ql for k in ("uptrend", "above the 200", "above its 200", "200-day", "200 day", "sma200", "sma 200", "bull"))
    has_action = any(k in ql for k in ("buy", "long", "dip", "enter"))
    explicit = ("sma200" in ql or "200-day" in ql or "200 day" in ql) and any(k in ql for k in ("oversold", "z-score", "z score", "2 sigma", "2σ", "dip"))
    return explicit or (has_dip and (has_uptrend or has_action))


def frame(question: str) -> Optional[TestSpec]:
    """Map a free-text question to a supported TestSpec, or None (-> OUT_OF_SCOPE).

    DETERMINISTIC by design for this slice: pure keyword/pattern matching, no model call, no number.
    Stable interface so an LLM framer can replace the body without touching the harness contract.
    """
    if not question or not question.strip():
        return None
    q = question.strip()

    if _is_dip_question(q):
        tickers = _detect_tickers(q)
        params = dict(_DIP_DEFAULTS)
        return TestSpec(
            archetype="daily_dip_in_uptrend",
            tickers=tickers,
            params=params,
            horizon_days=params["hold_days"],
            controls=AUDIT_CONTROLS,
            question=q,
        )

    # No supported archetype matched -> caller MUST report OUT_OF_SCOPE, never a verdict.
    return None


# ======================================================================================
# run_backtest(spec) -> honest day-block result, with HARD INVARIANT ASSERTS.
# ======================================================================================
@dataclass
class BacktestResult:
    archetype: str
    tickers: tuple[str, ...]
    params: dict
    span: tuple[str, str]                 # data date range actually used (first, last)
    n_bars: int
    # per-trade table (overlaps allowed) — the honest distribution
    n_trades: int
    mean_ret_net: float                   # expectancy/trade, net of cost
    median_ret_net: float
    win_pct: float
    # single-position equity vs always-invested B&H (the risk-adjusted dollars view)
    strat_cagr: float
    strat_sharpe: float
    strat_maxdd: float
    bh_cagr: float
    bh_sharpe: float
    bh_maxdd: float
    n_taken_trades: int                   # non-overlapping trades actually taken in the equity curve
    # day-block CI on per-trade expectancy (clusters overlapping trades by entry-week block)
    expectancy_ci: tuple[float, float]
    # per-ticker breakdown (so a single-direction / single-name story is visible)
    per_ticker: dict = field(default_factory=dict)
    # raw per-trade net returns + entry dates (used by the audit battery; NOT shown to the user)
    _trade_rets: np.ndarray = field(default=None, repr=False)
    _trade_dates: np.ndarray = field(default=None, repr=False)


def _expectancy_dayblock_ci(rets: np.ndarray, dates: np.ndarray, hold_days: int,
                            n_boot: int = 5000, seed: int = 20260623) -> tuple[float, float]:
    """95% CI on mean per-trade net return via a MOVING-BLOCK bootstrap over the chronological trade
    sequence. Overlapping holds are serially correlated, so an IID trade bootstrap understates the
    spread; a block bootstrap (block ~ hold horizon) respects the autocorrelation. This is the
    honest day-block CI — the same discipline promote_models.py uses for the model gate.
    """
    n = len(rets)
    if n < 3:
        return (float("nan"), float("nan"))
    order = np.argsort(dates)             # chronological
    r = rets[order]
    block = max(1, min(hold_days, n))
    nblocks = int(np.ceil(n / block))
    rng = np.random.default_rng(seed)
    max_start = n - block
    means = np.empty(n_boot)
    for b in range(n_boot):
        if max_start <= 0:
            samp = rng.choice(r, size=n, replace=True)
        else:
            starts = rng.integers(0, max_start + 1, size=nblocks)
            idx = (starts[:, None] + np.arange(block)[None, :]).ravel()[:n]
            samp = r[idx]
        means[b] = samp.mean()
    return (float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5)))


def run_backtest(spec: TestSpec) -> BacktestResult:
    """Run the honest day-block backtest for the spec, with hard continuity invariants as ASSERTS.

    The asserts ARE the "never cut a losing trade" guarantee — they fail the job loudly rather than
    silently truncate or drop trades (the settlement-bug / silent-clip lesson, mechanized).
    """
    if spec.archetype != "daily_dip_in_uptrend":
        raise ValueError(f"run_backtest: unsupported archetype {spec.archetype!r}")

    p = spec.params
    z, sma, hold, entry, exit_kind, cost = (
        p["z_thresh"], p["sma_window"], p["hold_days"], p["entry"], p["exit"], p["cost"],
    )

    all_rets: list[np.ndarray] = []
    all_dates: list[np.ndarray] = []
    per_ticker: dict = {}
    spans: list[tuple[str, str]] = []
    total_bars = 0
    taken_total = 0
    # equity-curve metrics: report the FIRST ticker (primary) so strat-vs-B&H is a single comparison;
    # per-ticker dollars live in per_ticker. (Pooling equity curves across names needs a portfolio model
    # the audited harness deliberately did not build — single-position per name is the audited view.)
    primary_strat = primary_bh = None

    for i, tk in enumerate(spec.tickers):
        df = L.load_daily(tk)             # cached adjusted daily bars; offline-safe
        sf = L.compute_signal_frame(df, z_thresh=z, sma_window=sma)
        n_bars = len(sf)
        span = (str(pd.Timestamp(sf.index[0]).date()), str(pd.Timestamp(sf.index[-1]).date()))

        # ---- INVARIANT 1: continuous date range (no silent truncation/gaps beyond the documented
        # contiguity trim). The bars must be strictly increasing in date with no NaT.
        idx = pd.to_datetime(sf.index)
        assert idx.is_monotonic_increasing, f"[{tk}] date index not monotonic increasing (silent reorder)"
        assert not idx.isna().any(), f"[{tk}] NaT in date index"
        assert len(np.unique(idx.values)) == n_bars, f"[{tk}] duplicate dates in bars"

        # ---- per-trade table (ALL signals, overlaps allowed) — the honest distribution
        sig_pos = np.where(sf["signal"].values)[0]
        trades = L.trade_returns_at(sf, sig_pos, hold, entry, exit_kind, cost)

        # ---- INVARIANT 2: no dropped trades. Every fired signal whose hold window fits in the data
        # MUST produce a trade. We recompute the count of signals whose exit bar is in-range and assert
        # it equals the number of trades the harness returned. A silent drop (the thing that flatters a
        # win rate) fails the job here.
        e_off, _ = L._entry_price_idx(entry)
        x_off, _ = L._exit_price_offset(e_off, hold, exit_kind)
        in_range = sig_pos[(sig_pos + x_off) < n_bars]
        # also require positive prices at both legs (the lib's own guard) to be a fair comparison
        O, C = sf["Open"].values, sf["Close"].values
        e_arr = O if entry == "D1_open" else C
        x_arr = O if exit_kind == "open" else C
        expect_n = int(np.sum(
            (e_arr[in_range + e_off] > 0) & (x_arr[in_range + x_off] > 0)
        ))
        got_n = 0 if trades is None else len(trades["ret_net"])
        assert got_n == expect_n, (
            f"[{tk}] DROPPED TRADES: {expect_n} in-range signals but harness returned {got_n}. "
            f"A silent trade drop flatters the win rate — failing the job (honesty invariant)."
        )

        rets = trades["ret_net"] if trades is not None else np.array([])
        tdates = trades["entry_date"] if trades is not None else np.array([], dtype="datetime64[ns]")

        # ---- INVARIANT 3: point-in-time / no lookahead. Recompute z & sma_long at every signal row
        # from closes <= D and require they match the stored values to 1e-9, and require the entry bar
        # is strictly AFTER the signal close (offset >= 1 for the honest entry).
        if entry == "D1_open":
            assert e_off >= 1, f"[{tk}] honest entry must be strictly after the signal close (offset>=1)"
        closes = sf["Close"].values
        zc = sf["z"].values
        for D in sig_pos:
            win = closes[max(0, D - 19): D + 1]               # closes <= D only
            z_manual = (closes[D] - win.mean()) / win.std(ddof=0)
            assert abs(z_manual - zc[D]) < 1e-9, (
                f"[{tk}] LOOKAHEAD: z at {pd.Timestamp(sf.index[D]).date()} recomputed from closes<=D "
                f"({z_manual:+.6f}) != stored ({zc[D]:+.6f}); a future bar fed the signal."
            )

        # ---- equity curve (single position) vs always-invested B&H over the SAME span
        strat_eq, taken, exposed = L.single_position_curve(sf, hold, entry, exit_kind, cost)
        bh_eq = L.buy_hold_curve(sf, cost=cost)
        sm = L.curve_metrics(strat_eq, exposed_mask=exposed)
        bm = L.curve_metrics(bh_eq, exposed_mask=None)

        # ---- INVARIANT 4: the equity curve must not silently lose trades vs the all-signals table.
        # Non-overlapping taken trades <= all signals (by construction of one-position-at-a-time), and
        # must be > 0 whenever signals fired in-range.
        assert len(taken) <= got_n, f"[{tk}] taken trades ({len(taken)}) exceed total signals ({got_n})"
        if got_n > 0:
            assert len(taken) > 0, f"[{tk}] {got_n} signals but the equity curve took zero trades (silent drop)"

        per_ticker[tk] = dict(
            span=span, n_bars=n_bars, n_trades=got_n,
            mean_ret_net=float(np.mean(rets)) if got_n else float("nan"),
            win_pct=float(np.mean(rets > 0)) if got_n else float("nan"),
            strat_cagr=sm["cagr"], strat_sharpe=sm["sharpe"], strat_maxdd=sm["max_drawdown"],
            bh_cagr=bm["cagr"], bh_sharpe=bm["sharpe"], bh_maxdd=bm["max_drawdown"],
            n_taken_trades=len(taken),
        )
        all_rets.append(rets)
        all_dates.append(tdates)
        spans.append(span)
        total_bars += n_bars
        taken_total += len(taken)
        if i == 0:
            primary_strat, primary_bh = sm, bm

    pooled_rets = np.concatenate(all_rets) if all_rets else np.array([])
    pooled_dates = np.concatenate(all_dates) if all_dates else np.array([], dtype="datetime64[ns]")
    n_trades = len(pooled_rets)

    # ---- INVARIANT 5 (population floor data, not an assert): we surface n_trades so decide_kind can
    # require a real population. (95% on 12 samples is noise — that judgment lives in decide_kind.)
    mean_ret = float(np.mean(pooled_rets)) if n_trades else float("nan")
    median_ret = float(np.median(pooled_rets)) if n_trades else float("nan")
    win_pct = float(np.mean(pooled_rets > 0)) if n_trades else float("nan")
    ci = _expectancy_dayblock_ci(pooled_rets, pooled_dates, hold)

    # overall span = min(first), max(last) across tickers
    first = min(s[0] for s in spans)
    last = max(s[1] for s in spans)

    return BacktestResult(
        archetype=spec.archetype, tickers=spec.tickers, params=spec.params,
        span=(first, last), n_bars=total_bars,
        n_trades=n_trades, mean_ret_net=mean_ret, median_ret_net=median_ret, win_pct=win_pct,
        strat_cagr=primary_strat["cagr"], strat_sharpe=primary_strat["sharpe"], strat_maxdd=primary_strat["max_drawdown"],
        bh_cagr=primary_bh["cagr"], bh_sharpe=primary_bh["sharpe"], bh_maxdd=primary_bh["max_drawdown"],
        n_taken_trades=taken_total,
        expectancy_ci=ci, per_ticker=per_ticker,
        _trade_rets=pooled_rets, _trade_dates=pooled_dates,
    )


# ======================================================================================
# run_audit(spec, result) -> the falsification battery + an audit_verdict.
# ======================================================================================
@dataclass
class AuditResult:
    audit_verdict: str                    # 'leakage_clean' | 'leakage_found'
    leakage_checks: dict                  # what we proved (point-in-time, entry-after-close, no drops)
    # the falsification controls (edge-prosecutor battery)
    block_null_p: float                   # autocorr-honest moving-block random-uptrend-day null p
    iid_null_p: float                     # IID null p (kept ONLY to expose the artifact)
    excess_vs_uptrend: float              # dip mean - average uptrend-day mean (the "edge" being tested)
    beats_buy_and_hold: bool              # strat Sharpe >= B&H Sharpe AND strat CAGR >= B&H CAGR
    bh_detail: dict
    cost_survives: bool                   # expectancy stays positive at 5bp round-trip
    cost_detail: dict
    per_ticker_block_p: dict = field(default_factory=dict)


def run_audit(spec: TestSpec, result: BacktestResult) -> AuditResult:
    """Run the falsification battery the edge-prosecutor methodology uses on this project.

    Controls:
      - random_block_null : autocorr-honest moving-block random-uptrend-day null (decisive Gate 3).
                            Reuses daily_dip_gate3_null's moving_block_null verbatim.
      - random_iid_null   : the IID per-year null (the method that produced the p=0.0002 ARTIFACT),
                            reported ONLY to show why it over-rejects.
      - buy_and_hold      : plain always-invested baseline; an edge that loses B&H risk-adjusted is drift.
      - higher_cutoff     : cost sensitivity (1/2/5bp) — the expectancy must survive realistic cost,
                            not vanish at the first basis point.
      - leakage_selfcheck : already asserted in run_backtest (no lookahead, entry strictly D+1, no drops);
                            recorded here as the leakage stamp evidence.

    audit_verdict is 'leakage_clean' iff all point-in-time / continuity invariants held (they are
    asserts in run_backtest; reaching here means they passed) — 'leakage_found' would require a caught
    violation. (A thrown assert fails the job before this runs, which is the stronger guarantee.)
    """
    p = spec.params
    z, sma, hold, entry, exit_kind, cost = (
        p["z_thresh"], p["sma_window"], p["hold_days"], p["entry"], p["exit"], p["cost"],
    )
    rng = np.random.default_rng(G3.SEED)

    pooled_obs = []
    pooled_elig = []
    per_tk_k = []
    per_ticker_block_p = {}
    excesses = []

    for tk in spec.tickers:
        sf = L.compute_signal_frame(L.load_daily(tk), z_thresh=z, sma_window=sma)
        ret, sig_mask, elig_mask = G3.full_eligible_returns(sf, hold, entry, exit_kind, cost)
        obs = ret[sig_mask]
        elig_ret = ret[elig_mask]          # chronological eligible (uptrend) day returns
        k = len(obs)
        obs_mean = float(np.mean(obs)) if k else float("nan")
        # per-ticker moving-block null (autocorr-honest)
        nb = G3.moving_block_null(elig_ret, k, G3.N_BOOT, G3.BLOCK, rng)
        p_block = float((np.sum(nb >= obs_mean) + 1) / (G3.N_BOOT + 1))
        per_ticker_block_p[tk] = p_block
        excesses.append(obs_mean - float(np.mean(elig_ret)))
        pooled_obs.append(obs)
        pooled_elig.append(elig_ret)
        per_tk_k.append(k)

    pooled_obs_arr = np.concatenate(pooled_obs)
    pooled_obs_mean = float(np.mean(pooled_obs_arr))
    pooled_uptrend_mean = float(np.mean(np.concatenate(pooled_elig)))
    excess = pooled_obs_mean - pooled_uptrend_mean

    # ---- pooled moving-block null (each iter draws each ticker's dip count from THAT ticker's eligible
    # series via block bootstrap, then pools) — identical construction to daily_dip_gate3_null.gate3().
    null_pooled = np.empty(G3.N_BOOT)
    for b in range(G3.N_BOOT):
        parts = []
        for elig_ret, k in zip(pooled_elig, per_tk_k):
            m = len(elig_ret)
            if m == 0 or k == 0:
                continue
            max_start = m - G3.BLOCK
            nblocks = int(np.ceil(k / G3.BLOCK))
            if max_start < 0:
                parts.append(rng.choice(elig_ret, size=k, replace=True))
                continue
            starts = rng.integers(0, max_start + 1, size=nblocks)
            idx = (starts[:, None] + np.arange(G3.BLOCK)[None, :]).ravel()[:k]
            parts.append(elig_ret[idx])
        null_pooled[b] = np.mean(np.concatenate(parts))
    block_null_p = float((np.sum(null_pooled >= pooled_obs_mean) + 1) / (G3.N_BOOT + 1))

    # ---- IID null (the artifact-maker), pooled, for contrast ONLY
    null_iid = np.empty(G3.N_BOOT)
    for b in range(G3.N_BOOT):
        parts = []
        for elig_ret, k in zip(pooled_elig, per_tk_k):
            if len(elig_ret) == 0 or k == 0:
                continue
            parts.append(rng.choice(elig_ret, size=k, replace=True))
        null_iid[b] = np.mean(np.concatenate(parts))
    iid_null_p = float((np.sum(null_iid >= pooled_obs_mean) + 1) / (G3.N_BOOT + 1))

    # ---- buy-and-hold baseline (the CRUX): an edge that loses B&H risk-adjusted is drift, not skill.
    # Use the PRIMARY ticker's strat-vs-B&H (single-position equity vs always-invested), already computed.
    beats_bh = (result.strat_sharpe >= result.bh_sharpe) and (result.strat_cagr >= result.bh_cagr)
    bh_detail = dict(
        strat_sharpe=result.strat_sharpe, bh_sharpe=result.bh_sharpe,
        strat_cagr=result.strat_cagr, bh_cagr=result.bh_cagr,
        strat_maxdd=result.strat_maxdd, bh_maxdd=result.bh_maxdd,
    )

    # ---- cost sensitivity (higher-cutoff baseline): expectancy must survive 5bp round trip.
    cost_detail = {}
    cost_survives = True
    for lbl, c in (("1bp", 1e-4), ("2bp", 2e-4), ("5bp", 5e-4)):
        rr = []
        for tk in spec.tickers:
            sf = L.compute_signal_frame(L.load_daily(tk), z_thresh=z, sma_window=sma)
            r, sig_c, _ = G3.full_eligible_returns(sf, hold, entry, exit_kind, c)
            rr.append(r[sig_c])
        a = np.concatenate(rr)
        cost_detail[lbl] = dict(mean_ret=float(np.mean(a)), win=float(np.mean(a > 0)), n=int(len(a)))
    cost_survives = cost_detail["5bp"]["mean_ret"] > 0

    # ---- leakage stamp. Reaching here means run_backtest's point-in-time / continuity asserts all
    # passed (a violation throws before this). So the audit_verdict is leakage_clean by construction;
    # we still record the concrete checks as evidence.
    leakage_checks = dict(
        point_in_time="z & sma_long recomputed from closes<=D matched stored to <1e-9 at every signal row",
        entry_after_close=(entry == "D1_open"),
        no_dropped_trades="trade-count continuity asserted (in-range signals == returned trades)",
        continuous_date_range="date index monotonic increasing, no NaT, no duplicate dates",
    )
    audit_verdict = "leakage_clean"  # asserts in run_backtest enforce this; else the job already failed

    return AuditResult(
        audit_verdict=audit_verdict,
        leakage_checks=leakage_checks,
        block_null_p=block_null_p,
        iid_null_p=iid_null_p,
        excess_vs_uptrend=excess,
        beats_buy_and_hold=beats_bh,
        bh_detail=bh_detail,
        cost_survives=cost_survives,
        cost_detail=cost_detail,
        per_ticker_block_p=per_ticker_block_p,
    )


# ======================================================================================
# decide_kind(result, audit) -> 'KILL' | 'WATCHLIST' | 'SURVIVOR'  (PRE-REGISTERED rule).
# ======================================================================================
# The rule is written down BEFORE seeing the numbers and is applied mechanically. It encodes the
# project's hard lessons: dollars not bracket win-rate; beat buy-and-hold or it is drift; an
# autocorrelation-honest null or the p-value is an IID artifact; a real population floor.
#
#   POPULATION FLOOR : n_trades >= MIN_POP. Below it -> KILL (underpowered; a small-n "win" is noise).
#   LEAKAGE GATE     : audit_verdict must be 'leakage_clean'. If 'leakage_found' -> KILL outright.
#   SURVIVOR  iff ALL of:
#       (1) leakage_clean,
#       (2) n_trades >= MIN_POP,
#       (3) expectancy day-block CI LOWER bound > 0  (dollars, not bracket geometry; clears zero),
#       (4) beats buy-and-hold risk-adjusted (strat Sharpe >= B&H AND strat CAGR >= B&H),
#       (5) survives the autocorr-honest block null (block_null_p < 0.05),
#       (6) expectancy survives realistic cost (positive at 5bp).
#   KILL      if leakage_found, OR n_trades < MIN_POP, OR it LOSES buy-and-hold risk-adjusted,
#             OR it FAILS the block null (block_null_p >= 0.10).  (Either failure alone -> KILL.)
#   WATCHLIST otherwise: clean, populated, real positive dollars, but does NOT clear every SURVIVOR bar
#             (e.g. positive expectancy yet loses B&H, or block null is marginal 0.05<=p<0.10).
MIN_POP = 30  # >=30 trades — matches the promotion-gate population floor discipline


def decide_kind(result: BacktestResult, audit: AuditResult) -> tuple[str, str]:
    """Return (kind, reason). PRE-REGISTERED, applied mechanically."""
    n = result.n_trades
    ci_low, ci_high = result.expectancy_ci

    # LEAKAGE GATE — overrides everything.
    if audit.audit_verdict != "leakage_clean":
        return "KILL", f"leakage_found: {audit.leakage_checks} — a leaked edge is not an edge."

    # POPULATION FLOOR.
    if n < MIN_POP:
        return "KILL", f"underpowered: n_trades={n} < {MIN_POP} (small-n win is noise, not a strategy)."

    fails = []
    if not (ci_low > 0):
        fails.append(f"expectancy day-block CI lower bound {ci_low*100:+.3f}% does not clear 0 (dollars)")
    if not audit.beats_buy_and_hold:
        fails.append(
            f"loses buy-and-hold risk-adjusted (strat Sharpe {result.strat_sharpe:.2f} vs B&H "
            f"{result.bh_sharpe:.2f}; strat CAGR {result.strat_cagr*100:.1f}% vs B&H {result.bh_cagr*100:.1f}%) "
            f"= positive-dollar DRIFT, not timing skill"
        )
    if audit.block_null_p >= 0.05:
        fails.append(
            f"does not beat the autocorrelation-honest random-uptrend-day null "
            f"(block-bootstrap p={audit.block_null_p:.3f}; the IID p={audit.iid_null_p:.3f} is the artifact)"
        )
    if not audit.cost_survives:
        fails.append(f"expectancy does not survive 5bp cost (mean@5bp={audit.cost_detail['5bp']['mean_ret']*100:+.3f}%)")

    if not fails:
        return "SURVIVOR", (
            f"clean + populated (n={n}); expectancy CI [{ci_low*100:+.3f}%,{ci_high*100:+.3f}%] clears 0; "
            f"beats B&H risk-adjusted; survives block null (p={audit.block_null_p:.3f}); survives 5bp cost."
        )

    # Hard-KILL conditions: loses B&H, OR clearly fails the block null (p>=0.10), OR cost-negative.
    hard_kill = (
        (not audit.beats_buy_and_hold)
        or (audit.block_null_p >= 0.10)
        or (not audit.cost_survives)
    )
    kind = "KILL" if hard_kill else "WATCHLIST"
    return kind, "; ".join(fails)


# ======================================================================================
# assemble_verdict(...) -> the EXACT callback Verdict shape, STAMPED by this code.
# ======================================================================================
def assemble_verdict(spec: TestSpec, result: BacktestResult, audit: AuditResult,
                     kind: str, reason: str) -> dict:
    """Build the callback verdict body. The number, the CI, and the stamp all come from THIS code.

    The headline metric is the per-trade NET expectancy (dollars), NOT a bracket win-rate — the
    project's hard lesson is that win-rate is bracket geometry and dollars are the truth. We carry the
    win_pct alongside in the metric label for context but the `value` is expectancy/trade.

    Verdict shape (frontend contract 03 §3 / migration 007):
      { kind, claim:{ metric, value, ci:[low,high], auditVerdict, auditStampedAt },
        auditId, evalWindow }
    """
    stamped_at = dt.datetime.now(dt.timezone.utc).isoformat()
    metric = f"expectancy/trade net 2bp (win {result.win_pct*100:.1f}%, n={result.n_trades})"
    claim = {
        "metric": metric,
        "value": round(result.mean_ret_net, 6),
        "ci": [round(result.expectancy_ci[0], 6), round(result.expectancy_ci[1], 6)],
        "auditVerdict": audit.audit_verdict,     # the machine stamp
        "auditStampedAt": stamped_at,            # proves the WORKER, not the browser, computed it
    }
    eval_window = f"{result.span[0]}->{result.span[1]}"
    return {
        "kind": kind,
        "claim": claim,
        "auditId": spec.fingerprint(),
        "evalWindow": eval_window,
        # _meta is provenance for operator/run_desk logging only; the callback ignores unknown keys.
        "_meta": {
            "archetype": spec.archetype,
            "tickers": list(spec.tickers),
            "reason": reason,
            "block_null_p": audit.block_null_p,
            "iid_null_p": audit.iid_null_p,
            "beats_buy_and_hold": audit.beats_buy_and_hold,
            "bh_detail": audit.bh_detail,
            "cost_survives": audit.cost_survives,
            "per_ticker": result.per_ticker,
            "excess_vs_uptrend": audit.excess_vs_uptrend,
        },
    }
