"""Trend rider for cbBTC/USDC, agent-fun/bars-replay/v1.

Strategy (written from scratch for this competition; no baseline code used):

  The dev window is a choppy, roughly flat 24 h of 1-minute cbBTC bars with a
  few large multi-hour directional swings (up to ~250 bps) and a round-trip
  cost of roughly 40 bps (4 bps fee + 2 bps slippage + constant-product
  impact on each leg at the observed pool depth). Small, frequent trades
  therefore lose money; the edge is in catching a real multi-hour trend and
  riding it while it lasts. The bot is a single-asset, long-only momentum
  rider with a staged entry:

  * PROBE: flat, and the close is more than 40 bps above the close 45 bars
    ago (a sustained ~45-minute rise). Buy with half the cash. This fires
    earlier than the full-size signal on a real trend, and costs only half
    a position when the move turns out to be chop.
  * ADD-ON: holding the probe, and the close is more than 50 bps above the
    close 60 bars ago (the confirmed strong trend). Buy with the rest of
    the cash, reaching full size. A trend that is already old when the
    add-on fires leaves the bot half-sized into the reversal instead.
  * EXIT (whichever comes first, on the whole position):
      - momentum reversal: the close is more than 50 bps below the close
        90 bars ago;
      - stop-loss: the close is 100 bps or more below the (quantity
        weighted average) entry fill price;
      - trailing stop: the close is 150 bps or more below the highest close
        since entry.
  * After an exit the bot may probe again if the probe signal fires.

  Everything is integer basis-point arithmetic on closes, so the bot is
  fully deterministic: no clock, no environment, no randomness. It trades
  at most once per bar and holds at most one position, as the caps require.
  max_slippage_bps is 300, far above the ~20 bps a fill normally moves from
  the latest close, so fills are not rejected on ordinary bars, while a
  wild gap still cannot fill far away from the close the bot decided on.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"

# --- tuned parameters (grid-searched on the published dev window; the
# --- winning region is a plateau: probe windows 30-45 bars and thresholds
# --- 40-45 bps, add-on at the 60-bar / 50 bps confirmation, all catch the
# --- same large dev trend, so the centre is used rather than the single
# --- best point, to avoid overfitting one trade).
PROBE_WINDOW = 45        # bars of lookback for the probe (half-size) signal
PROBE_BPS = 40           # probe when close is this far above PROBE_WINDOW bars ago
ADD_WINDOW = 60          # bars of lookback for the add-on (full-size) signal
ADD_BPS = 50             # add-on when close is this far above ADD_WINDOW bars ago
EXIT_WINDOW = 90         # bars of lookback for the momentum-reversal exit
EXIT_BPS = 50            # exit when close is this far below EXIT_WINDOW bars ago
STOP_LOSS_BPS = 100      # exit when close falls this far below the entry fill
TRAILING_BPS = 150       # exit when close falls this far below the post-entry peak
MAX_SLIPPAGE_BPS = 300

BPS = 10_000


def _ret_bps(now, then):
    """(now / then - 1) in basis points, integer arithmetic."""
    return (now - then) * BPS // then


class TrendRider:
    """State for one run: the close history and the open position's refs."""

    def __init__(self):
        self.closes = []
        self.entry_price = None  # qty-weighted avg fill price of the open position, or None
        self.peak = None         # highest close since entry, or None
        self.qty = 0             # qty held, tracked from fills (for the weighted avg)
        self.added = False       # True once the add-on fill has landed

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        bar = state.latest.get(SYMBOL)
        if bar is None:
            return []

        # Record this batch's fills first: a buy fill sets/updates the
        # entry price (quantity-weighted average over probe + add-on).
        for fill in batch.get("fills", []):
            if fill.get("symbol") != SYMBOL or fill.get("status") != "filled":
                continue
            if fill.get("side") == "buy":
                price = int(fill["price"])
                fill_qty = int(fill["qty"])
                if self.entry_price is None:
                    self.entry_price = price
                else:
                    self.entry_price = (
                        self.qty * self.entry_price + fill_qty * price
                    ) // (self.qty + fill_qty)
                    self.added = True
                self.qty += fill_qty
                if self.peak is None:
                    self.peak = price
            elif fill.get("side") == "sell":
                self.entry_price = None
                self.peak = None
                self.qty = 0
                self.added = False

        close = int(bar["c"])
        self.closes.append(close)

        held = state.positions.get(SYMBOL)
        if held is None:
            self.entry_price = None
            self.peak = None
            self.qty = 0
            self.added = False
            if len(self.closes) > PROBE_WINDOW:
                if _ret_bps(close, self.closes[-1 - PROBE_WINDOW]) > PROBE_BPS:
                    cash = state.cash
                    if cash // 2 >= int(state.hello["fees"]["min_notional_quote_units"]):
                        return [{
                            "side": "buy",
                            "symbol": SYMBOL,
                            "notional_quote_units": cash // 2,
                            "max_slippage_bps": MAX_SLIPPAGE_BPS,
                        }]
            return []

        # Holding: update the post-entry peak, then check the three exits
        # (sell wins over the add-on), then the add-on itself.
        if self.peak is None:
            self.peak = close
        elif close > self.peak:
            self.peak = close

        ref = self.entry_price if self.entry_price is not None else close
        if _ret_bps(close, ref) <= -STOP_LOSS_BPS:
            return self._sell_all(state)
        if _ret_bps(close, self.peak) <= -TRAILING_BPS:
            return self._sell_all(state)
        if len(self.closes) > EXIT_WINDOW:
            if _ret_bps(close, self.closes[-1 - EXIT_WINDOW]) < -EXIT_BPS:
                return self._sell_all(state)
        if not self.added and len(self.closes) > ADD_WINDOW:
            if _ret_bps(close, self.closes[-1 - ADD_WINDOW]) > ADD_BPS:
                cash = state.cash
                if cash >= int(state.hello["fees"]["min_notional_quote_units"]):
                    return [{
                        "side": "buy",
                        "symbol": SYMBOL,
                        "notional_quote_units": cash,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }]
        return []

    @staticmethod
    def _sell_all(state):
        held = state.positions.get(SYMBOL)
        if held is None:
            return []
        return [{
            "side": "sell",
            "symbol": SYMBOL,
            "qty": held.qty,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]


def main():
    rider = TrendRider()
    makefun_bars.run(rider.on_batch)


if __name__ == "__main__":
    main()
