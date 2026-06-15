import { describe, it } from 'node:test'
import assert from 'node:assert/strict'
import {
  isExtremeBucket,
  directionFor,
  referencePriceFor,
  mapToLedgerSignal,
  realizedDirection,
  tradingDayFromGeneratedAt,
  type TradingDirectionsResponse,
} from '@/lib/predictionLedger'

// Captured-shape open-market payload mirroring ml/server/routes/signals.py:114-129.
const OPEN_PAYLOAD: TradingDirectionsResponse = {
  generated_at: '2026-06-15T11:30:00-04:00', // Monday, late session (hour > 11)
  market_open: true,
  current_hour: 11,
  session: 'late',
  tickers: {
    // Extreme bullish, late session -> LONG, reference = price_11am
    SPY: {
      action: 'LONG',
      active_target: 'B',
      probability: 0.91,
      target_a_prob: 0.88,
      target_b_prob: 0.91,
      session: 'late',
      price_11am: 601.25,
      today_open: 598.1,
      bucket: 'very_strong_bull',
    },
    // Extreme bearish -> SHORT, reference = price_11am
    QQQ: {
      action: 'SHORT',
      active_target: 'B',
      probability: 0.12,
      target_a_prob: 0.2,
      target_b_prob: 0.12,
      session: 'late',
      price_11am: 530.0,
      today_open: 533.0,
      bucket: 'strong_bear',
    },
    // Neutral -> must be skipped (not logged)
    IWM: {
      action: 'NO_TRADE',
      active_target: 'A',
      probability: 0.52,
      target_a_prob: 0.52,
      target_b_prob: 0.49,
      session: 'late',
      price_11am: 210.0,
      today_open: 209.5,
      bucket: 'neutral',
    },
  },
}

const SHAS = {
  SPY: 'fee7aa0b1db21654548cf4885db2a80335992fd961e45aaa33e9051dcd2b8240',
  QQQ: '60e9ae217bbde03440ab7443c50d3833c34999f20994d2e2072b22c20ad7f711',
  IWM: 'f68fc8d95a4ebd923dd241a019f992b5f3c50e068f933cebaa94846eb6bdfa6a',
}

describe('isExtremeBucket', () => {
  it('flags >= 0.75 and <= 0.25 as extreme', () => {
    assert.equal(isExtremeBucket(0.75), true)
    assert.equal(isExtremeBucket(0.91), true)
    assert.equal(isExtremeBucket(0.25), true)
    assert.equal(isExtremeBucket(0.12), true)
  })
  it('rejects the neutral zone and bad values', () => {
    assert.equal(isExtremeBucket(0.52), false)
    assert.equal(isExtremeBucket(0.74), false)
    assert.equal(isExtremeBucket(0.26), false)
    assert.equal(isExtremeBucket(null), false)
    assert.equal(isExtremeBucket(undefined), false)
    assert.equal(isExtremeBucket(NaN), false)
  })
})

describe('directionFor', () => {
  it('LONG at high extreme, SHORT at low extreme, null in neutral', () => {
    assert.equal(directionFor(0.91), 'LONG')
    assert.equal(directionFor(0.12), 'SHORT')
    assert.equal(directionFor(0.5), null)
  })
})

describe('referencePriceFor', () => {
  it('late session uses price_11am', () => {
    assert.equal(referencePriceFor({ session: 'late', price_11am: 601.25, today_open: 598.1 }), 601.25)
  })
  it('early session uses today_open', () => {
    assert.equal(referencePriceFor({ session: 'early', price_11am: 601.25, today_open: 598.1 }), 598.1)
  })
  it('late session falls back to today_open when price_11am missing', () => {
    assert.equal(referencePriceFor({ session: 'late', price_11am: null, today_open: 598.1 }), 598.1)
  })
  it('returns null when no usable price', () => {
    assert.equal(referencePriceFor({ session: 'late', price_11am: null, today_open: null }), null)
  })
})

describe('mapToLedgerSignal (filter + mapping)', () => {
  it('maps an extreme LONG with sha provenance and price_11am reference', () => {
    const s = mapToLedgerSignal('SPY', OPEN_PAYLOAD.tickers!.SPY, SHAS)
    assert.ok(s)
    assert.equal(s!.ticker, 'SPY')
    assert.equal(s!.predictedDirection, 'LONG')
    assert.equal(s!.probability, 0.91)
    assert.equal(s!.referencePrice, 601.25)
    assert.equal(s!.timeframe, 'intraday')
    assert.equal(s!.session, 'late')
    assert.equal(s!.modelName, 'spy_intraday_v6')
    assert.equal(s!.modelSha256, SHAS.SPY)
  })

  it('maps an extreme SHORT', () => {
    const s = mapToLedgerSignal('QQQ', OPEN_PAYLOAD.tickers!.QQQ, SHAS)
    assert.ok(s)
    assert.equal(s!.predictedDirection, 'SHORT')
    assert.equal(s!.referencePrice, 530.0)
  })

  it('SKIPS a neutral-bucket ticker (returns null)', () => {
    const s = mapToLedgerSignal('IWM', OPEN_PAYLOAD.tickers!.IWM, SHAS)
    assert.equal(s, null)
  })

  it('SKIPS when reference price is unavailable', () => {
    const s = mapToLedgerSignal(
      'SPY',
      { probability: 0.9, session: 'late', price_11am: null, today_open: null, bucket: 'very_strong_bull' },
      SHAS
    )
    assert.equal(s, null)
  })

  it('tolerates missing sha (provenance best-effort)', () => {
    const s = mapToLedgerSignal('SPY', OPEN_PAYLOAD.tickers!.SPY, {})
    assert.ok(s)
    assert.equal(s!.modelSha256, null)
  })

  it('whole payload yields exactly the two extreme signals', () => {
    const mapped = Object.entries(OPEN_PAYLOAD.tickers!)
      .map(([t, td]) => mapToLedgerSignal(t, td, SHAS))
      .filter((x) => x !== null)
    assert.equal(mapped.length, 2)
    assert.deepEqual(
      mapped.map((m) => m!.ticker).sort(),
      ['QQQ', 'SPY']
    )
  })
})

describe('realizedDirection (outcome resolution)', () => {
  it('close above reference is LONG, below is SHORT, equal is FLAT', () => {
    assert.equal(realizedDirection(601.25, 605.0), 'LONG')
    assert.equal(realizedDirection(601.25, 598.0), 'SHORT')
    assert.equal(realizedDirection(601.25, 601.25), 'FLAT')
  })
})

describe('tradingDayFromGeneratedAt', () => {
  it('derives the ET calendar date as UTC-midnight date', () => {
    const d = tradingDayFromGeneratedAt('2026-06-15T11:30:00-04:00')
    assert.equal(d.toISOString().slice(0, 10), '2026-06-15')
  })
  it('handles a late-evening ET timestamp without rolling the date', () => {
    const d = tradingDayFromGeneratedAt('2026-06-15T15:59:00-04:00')
    assert.equal(d.toISOString().slice(0, 10), '2026-06-15')
  })
})
