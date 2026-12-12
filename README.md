# OKX SOL-USDT-SWAP Research

A reproducible research framework for discovering and validating limit-entry perpetual-futures strategies on **OKX SOL-USDT-SWAP**.

## Research objective

Find strategies that satisfy both hard filters on a properly simulated out-of-sample sample:

- Win rate >= 60%
- Annualized return >= 25%

These are screening thresholds, not promised outcomes. If no strategy passes, the report must say so.

## Data-source contract

| Component | Source | Permitted use |
|---|---|---|
| Historical OHLCV, mark-price candles, funding history | OKX public REST API | Sole source of backtest market data |
| Technical ideas and signal research | TraderSpy | Hypothesis generation only; its futures candle feed is not substituted for OKX |
| Current derivatives positioning and cross-check | Sperax Trading Desk | Context and validation only; current snapshots are not historical backtest data |

The project must never mix Binance or CoinGecko candles into the OKX backtest.

## Initial research universe

Instrument: `SOL-USDT-SWAP`

Primary signal intervals: 15m and 30m.  
Context intervals: 1h, 2h and 4h.  
Execution/validation interval: 5m.  
Lookback: rolling 180 calendar days.

Data collection also stores historical funding rates. Where available, mark-price candles are retained for liquidation/stop sensitivity checks.

## Execution model

- Entry: limit order, not assumed filled merely because the signal fired.
- Entry validity: 60 minutes; unfilled orders expire.
- TP/SL: evaluated from 5m bars after entry.
- Position outcome horizon: 4 hours after fill; timeout is `expired`, not win/loss.
- If TP and SL are both touched in one 5m bar and ordering cannot be established, use the conservative SL-first assumption.
- Include maker/taker fees as configured, funding payments, and configurable slippage.
- Long and short results are reported independently.
- Same strategy/direction setup is deduplicated until its prior signal expires.

A candle-touch fill model is an approximation; it does not reconstruct queue priority. Results must label this limitation.

## Research workflow

1. Download and validate OKX history with pagination, retry/backoff and a fixed rate limiter.
2. Cache temporary raw files under `data/tmp/`; remove stale/intermediate files after successful normalization.
3. Generate candidate strategies from technical hypotheses.
4. Simulate limit fills and TP/SL using 5m execution bars.
5. Split data chronologically into development and untouched test windows; do not optimize on the test window.
6. Report win rate, annualized return, max drawdown, profit factor, expectancy, trade count, fill rate, fees and funding.
7. Promote a strategy only if it passes both thresholds on the untouched test set and has adequate sample size.

## Current status

Framework initialization only. No 180-day dataset has yet been downloaded and no strategy has passed backtesting. The first implementation milestone is OKX data acquisition and integrity checks.

## Run locally

```bash
python -m pip install -r requirements.txt
python -m src.sol_okx.data.download
```

The data collector uses public endpoints and does not require an API key. Never add trading or withdrawal credentials to this research project.
