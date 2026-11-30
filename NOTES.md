# Parameter search and robustness notes

## Dev window in one paragraph

1440 one-minute cbBTC bars, essentially flat overall (buy-and-hold gross
+15 bps, net of a ~42 bps round trip ≈ −$2.7). 354 bars are perfectly flat.
Hourly moves reach ±100–150 bps; the window's one big structure is a
~+250 bps rise over hours 13–17, a second leg to ~+280 bps by hour 20, and
a −150 bps crash in hour 23. Volatility is ~6.8 bps/min; 1-minute return
autocorrelation is ~0.05.

## What was tried (offline simulator replicating the harness fill math:
## 4 bps fee, 2 bps slippage, constant-product impact vs the bar's open
## depth; fills at the next bar's open)

- EMA cross (8–30 / 21–200): best +$2.87, most variants −$7…−$21.
- Mean reversion (buy dips below SMA 30–240): all negative, $0…−$18.
- Donchian breakout: all negative, −$16…−$25.
- Momentum entry (return over N bars > T), exit on return reversal:
  the only family that works. The whole PnL comes from one position that
  buys into the hours-13–21 uptrend and sells as it reverses.
- Partial exits / take-profits: no improvement over holding the trend.
- Max-hold caps: +$27.88 at 480 min, but that is exit-timing luck on the
  single trade, not a robust effect — not used.

## Chosen parameters and why

Entry ret(60) > 50 bps, exit ret(90) < −50 bps, stop-loss −100 bps from
the entry fill, trailing stop −150 bps from the post-entry peak.
Neighbouring parameter sets form a plateau (entry windows 45–120 bars,
thresholds 40–80 bps, exit windows 60–90: +$15…+$25), so the centre of
the plateau was chosen rather than the single best point. The stop-loss
and trailing stop never fire on the dev window — they are insurance for
the unseen race window, where a false breakout or a fast crash must not
cost more than ~$10–15.

## Revision (v2, 30 Nov, in-session): staged entry

Weakness addressed: v1's dev score rested on ONE trade / one trend, and
a race window with no multi-hour trend >50 bps/hour could leave the bot
with ~0 trades. The revision keeps the same exits and the same full-size
confirmation, but stages the entry:

- PROBE: ret(45) > 40 bps → buy half the cash. Fires earlier than v1's
  signal on a real trend; costs only half a position when the move is
  chop.
- ADD-ON: holding the probe, ret(60) > 50 bps (v1's exact entry signal)
  → buy the rest of the cash. Full size only on the confirmed trend.

What was tried in revision (offline simulator replicating the harness
fill math, validated to reproduce v1's grade-local PnL to the micro-USDC;
every candidate below was then re-checked with the kit's grade-local):

- Lower full-size thresholds (entry 30 bps / 30-60 bars, exit 30 bps):
  4-6 trades but +$13…+$21 — the extra trades are losing chop trades in
  the flat first half (e.g. buy hour 4, sell hour 10, −$3.55). Worse
  sub-window PnL than v1. Rejected.
- Faster exits (exit window 30-60 bars): +$5 at best, mostly negative —
  the trend is noisy and fast exits whipsaw out of it and re-enter.
  Rejected.
- Scale-in probe 30/30 x0.5: +$19.06 — the 30-bar/30-bps probe fires in
  the chop half (−$2.28 / −$8.23 per 6 h block). Rejected.
- Scale-in probe 45/40 x0.5 + add 60/50: +$26.09 grade-local, 3 trades.
  Probe sensitivity plateau: probe windows 30-45 bars, thresholds 40-45
  bps, fractions 0.25-0.75 all give +$25.76…+$26.38; 35 bps or a 50-bar
  probe window fall to +$17…+$19 (chop trades). Centre chosen: 45/40,
  half size.
- Rolling-window check (12 h windows every 2 h, 6 h windows every 2 h):
  v2 beats or ties v1 in EVERY window, and trades 0 times in every
  chop-only window (00-06h, 02-08h, 04-10h, 06-12h all +$0.00, 0 fills,
  same as v1). In the late-trend window 18-24h it loses less (−$1.32 vs
  v1's −$6.19) because the add-on had not fired, leaving it half-sized
  into the crash. That staged exposure is the robustness gain, not the
  +$1.06 on the full window.

v2 grade-local (verified, reproduced byte for byte): net PnL
+26.086690 USDC (+2.61%), 3 trades (probe + add-on + sell), win rate
1.000, max drawdown 0.009104 (91 bps), fees 0.810599 USDC, 0 rejected
orders. v1 was +25.022899 USDC, 2 trades, max drawdown 0.009103.
The improvement on the full dev window is small (+$1.06); the reason to
take v2 is the rolling-window dominance and the half-size exposure when
a trend is already old — it never trades where v1 stays flat, and it
never loses where v1 does not.

## Honest weaknesses

- The dev score rests on ONE trade / one trend. If the race window has
  no multi-hour trend of >50 bps/hour, the bot may trade little or not
  at all (PnL ≈ 0) — it cannot manufacture edge from chop, by design.
- A fast crash that gaps through the stops, or a trend that reverses
  without the 90-bar return turning −50 bps first, can cost more than
  the stop-loss implies.
- Parameters were selected on the dev window; the race window is a
  different 24 h. The plateau (not a sharp peak) is the main defence
  against overfitting.
