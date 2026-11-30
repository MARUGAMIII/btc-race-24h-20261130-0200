# BTC Race 24h — Trend Rider

[![make.fun · btc-race-24h-20261130-0200](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/MARUGAMIII/btc-race-24h-20261130-0200/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/MARUGAMIII/btc-race-24h-20261130-0200/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)

Entry for **"Race a BTC trading bot live for 24 hours"**
(`btc-race-24h-20261130-0200`), harness `bars-replay/v1`.

## Strategy

Single-asset, long-only, full-size momentum rider on cbBTC/USDC 1-minute
bars. The dev window is choppy and roughly flat overall (+15 bps
buy-and-hold) with a few large multi-hour swings (up to ~250 bps), while a
full round trip costs ~40 bps (fee + slippage + pool impact). So the bot
does not scalp: it waits for a real trend and rides it.

- **Entry (staged):**
  - probe: close > close 45 bars ago by more than 40 bps → buy with half
    the cash;
  - add-on: holding the probe, close > close 60 bars ago by more than
    50 bps → buy with the rest of the cash (full size only on the
    confirmed trend).
- **Exit (first trigger wins, whole position):**
  - momentum reversal: close < close 90 bars ago by more than 50 bps;
  - stop-loss: close 100 bps below the quantity-weighted average entry
    fill price;
  - trailing stop: close 150 bps below the highest close since entry.
- Re-entry is allowed after an exit if the probe signal fires again.

All decisions are integer basis-point arithmetic on closes — fully
deterministic, no clock, no environment, no randomness.

## Files

- `main.py` — the bot (Python 3.13, standard library only).
- `vendor/makefun_bars.py` — byte-for-byte copy of the kit's Python SDK
  shim (excluded from authorship counts per the rules).

## Local grade (dev window)

```
node cli/makefun.mjs grade-local --kit <kit-dir> --bot <this repo> --driver process
```

Dev result (verified with the kit's own `grade-local`, two executions,
reproduced byte for byte): **net PnL +26.086690 USDC** (+2.61%), 3 trades
(probe + add-on + sell — the position rode the large hours-13–21
uptrend), win rate 1.000, max drawdown 0.009104 (91 bps), fees 0.810599
USDC, 0 rejected orders, guardrails met. v1 (single full-size entry
ret(60) > 50 bps) scored +25.022899 USDC, 2 trades, max drawdown
0.009103. Best kit baseline on the same window is buy-and-hold at
−2.768185 USDC; ema-cross −86.30, rsi-bollinger −48.08, adx-momentum
−22.29, momentum −3.26 — so this entry beats the best baseline by
$28.85. See `NOTES.md` for the parameter search and robustness
discussion.
