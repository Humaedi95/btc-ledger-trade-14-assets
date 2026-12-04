# SPDX-License-Identifier: MIT
"""BTC Ledger bot: deterministic MA-crossover trend follower.

Reads one JSON candle per line on stdin (asset, t, open, high, low, close,
volume) and answers exactly one JSON decision per line: hold, buy pct, or
sell pct. Prices are integer strings in pBTC per whole unit.

Strategy (per asset, independent):
  - Keep the history of close prices.
  - Short MA = mean of the last 8 closes, long MA = mean of the last 32.
  - BUY 30% of total holdings E when the short MA crosses above the long MA
    and the latest close is above the long MA (uptrend confirmation).
  - SELL 100% of that asset's position when the short MA crosses below the
    long MA, or when the latest close falls below the long MA.
  - Drawdown guard: track the peak of internal equity E; if E falls 8% or
    more below the peak, sell every open position (100%) and stop buying
    until E recovers above 98% of the peak or 24 candles have passed.
  - No trading during the first 4 candles of an asset (warm-up for the MAs).

Internal bookkeeping mirrors the ledger rules: buys fill at the next
candle's open with a 0.3% fee, sells are valued at the latest close, and
total holdings E = BTC balance + sum of positions at their latest close.
Everything is exact integer arithmetic; no randomness, no network, no clock.
"""
import json
import sys

START_PBTC = 1_000_000_000_000  # 1.0 BTC in pBTC
FEE_NUM = 9970
FEE_DEN = 10000
SCALE = 10 ** 12

SHORT_N = 8
LONG_N = 32
WARMUP = 4
BUY_PCT = 30
DD_TRIGGER_NUM = 8      # 8% drawdown from peak triggers the guard
DD_RECOVER_NUM = 98     # re-arm buying once E >= 98% of peak
DD_COOLDOWN = 24        # ... or after 24 candles have passed


def floor_div(a, b):
    return a // b


class AssetState:
    __slots__ = ("closes", "qty", "last_close", "prev_short_above")

    def __init__(self):
        self.closes = []          # close prices (pBTC per unit), oldest first
        self.qty = 0              # position in 10^-12 units
        self.last_close = 0
        self.prev_short_above = None  # None until both MAs exist


class Bot:
    def __init__(self):
        self.btc = START_PBTC
        self.assets = {}          # asset -> AssetState
        self.pending_buys = []    # (asset, spend_pbtc) waiting for next open
        self.pending_sells = []   # (asset, qty) waiting for next open
        self.peak = START_PBTC
        self.guard_on = False
        self.guard_since = 0      # candle counter when guard triggered
        self.candles_seen = 0

    def equity(self):
        total = self.btc
        for st in self.assets.values():
            if st.qty and st.last_close:
                total += st.qty * st.last_close // SCALE
        return total

    def _fill_pending(self, asset, open_price):
        """Fill orders decided on the previous step at this candle's open."""
        if open_price <= 0:
            self.pending_buys = [o for o in self.pending_buys if o[0] != asset]
            self.pending_sells = [o for o in self.pending_sells if o[0] != asset]
            return
        st = self.assets.setdefault(asset, AssetState())
        remaining_buys = []
        for a, spend in self.pending_buys:
            if a != asset:
                remaining_buys.append((a, spend))
                continue
            qty = (spend * FEE_NUM // FEE_DEN) * SCALE // open_price
            if qty > 0 and spend <= self.btc:
                self.btc -= spend
                st.qty += qty
        self.pending_buys = remaining_buys
        remaining_sells = []
        for a, qty in self.pending_sells:
            if a != asset:
                remaining_sells.append((a, qty))
                continue
            qty = min(qty, st.qty)
            if qty > 0:
                proceeds = (qty * open_price // SCALE) * FEE_NUM // FEE_DEN
                self.btc += proceeds
                st.qty -= qty
        self.pending_sells = remaining_sells

    def decide(self, line):
        asset = line["asset"]
        close = int(line["close"])
        open_price = int(line["open"])
        st = self.assets.setdefault(asset, AssetState())

        # Fills for this asset happen before this step's first line is read.
        self._fill_pending(asset, open_price)

        st.closes.append(close)
        st.last_close = close
        self.candles_seen += 1

        # Warm-up: collect candles before any trading for this asset.
        if len(st.closes) < WARMUP:
            return {"action": "hold"}

        # Equity / drawdown guard bookkeeping.
        e = self.equity()
        if e > self.peak:
            self.peak = e
        if not self.guard_on and self.peak > 0:
            if (self.peak - e) * 100 >= DD_TRIGGER_NUM * self.peak:
                self.guard_on = True
                self.guard_since = self.candles_seen
        if self.guard_on:
            recovered = e * 100 >= DD_RECOVER_NUM * self.peak
            cooled = (self.candles_seen - self.guard_since) >= DD_COOLDOWN
            if recovered or cooled:
                self.guard_on = False
            elif st.qty > 0 and not any(a == asset for a, _ in self.pending_sells):
                # Dump the whole position of this asset now (once only:
                # a second sell for the same asset before the fill would
                # try to sell the same units twice).
                self.pending_sells.append((asset, st.qty))
                return {"action": "sell", "pct": 100}

        # Moving averages over closes.
        short_ma = sum(st.closes[-SHORT_N:]) // SHORT_N
        if len(st.closes) >= LONG_N:
            long_ma = sum(st.closes[-LONG_N:]) // LONG_N
        else:
            # Not enough history for the long MA yet: use what we have.
            long_ma = sum(st.closes) // len(st.closes)
        short_above = short_ma > long_ma

        crossed_up = (
            st.prev_short_above is False and short_above
        )
        crossed_down = (
            st.prev_short_above is True and not short_above
        )
        st.prev_short_above = short_above

        if st.qty > 0 and (crossed_down or close < long_ma):
            if not any(a == asset for a, _ in self.pending_sells):
                self.pending_sells.append((asset, st.qty))
            return {"action": "sell", "pct": 100}

        if st.qty == 0 and not self.guard_on and crossed_up and close > long_ma:
            spend = e * BUY_PCT // 100
            # Reserve spends of buys still waiting to fill: the ledger
            # rejects a buy whose spend exceeds balance less pending spends.
            reserved = sum(s for _, s in self.pending_buys)
            if spend > 0 and spend + reserved <= self.btc:
                self.pending_buys.append((asset, spend))
                return {"action": "buy", "pct": BUY_PCT}

        return {"action": "hold"}


def main():
    bot = Bot()
    out = sys.stdout
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            line = json.loads(raw)
            decision = bot.decide(line)
        except Exception:
            decision = {"action": "hold"}
        out.write(json.dumps(decision, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
