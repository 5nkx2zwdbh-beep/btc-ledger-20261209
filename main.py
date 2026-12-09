#!/usr/bin/env python3
"""BTC Ledger bot: concentrated relative-strength trend following.

Reads one JSON candle line per asset (ETH, SOL, RAY quoted in BTC) on
stdin and answers each line with exactly one JSON decision:
{"action":"hold"}, {"action":"buy","pct":N} or {"action":"sell","pct":N}.

Idea: the score is final BTC times (1 - worst drawdown), and every
trade pays 0.3%, so churn is poison. The bot therefore waits for a
strong, confirmed uptrend against BTC (4-hour momentum at least
+1.2%, price above its 8-hour EMA, fast EMA above slow EMA, RSI in a
healthy band, and the asset the strongest of the three), then puts
90% of holdings into that single asset. It exits on a 3% hard stop, a
2.5% trailing stop from the peak close since entry, a confirmed trend
break (fast EMA below slow EMA with negative 4-hour momentum), or
near the end of the 288-step window so the exit fills instead of
being force-sold. After an exit it cools down for 8 bars (2 hours)
before re-entering the same asset. If no signal ever fires, a small
20% trade late in the window guarantees at least one filled trade,
which the rules require for prize eligibility.

Deterministic, standard library only, no network, no clock.
"""

import json
import math
import sys

ASSETS = ("ETH", "SOL", "RAY")
BUY_PCT = 90
FORCED_PCT = 20
MOMENTUM_MIN = 0.012      # +1.2% over the last 16 bars (4 hours)
MOMENTUM_BARS = 16
SHORT_BARS = 4
FAST_EMA = 8              # 2 hours
SLOW_EMA = 32             # 8 hours
RSI_BARS = 14
RSI_LOW = 50.0
RSI_HIGH = 80.0
HARD_STOP = 0.03
TRAIL_STOP = 0.025
COOLDOWN_BARS = 8
EXIT_BAR = 276            # sell out by here; orders on the last step never fill
FORCED_BAR = 200          # guarantee one filled trade if nothing fired
MIN_HOLD_BARS = 4


def ema(values, period):
    """Exponential moving average of the tail of `values`."""
    tail = values[-(period * 3):]
    k = 2.0 / (period + 1)
    result = tail[0]
    for value in tail[1:]:
        result = value * k + result * (1.0 - k)
    return result


def rsi(values, period=RSI_BARS):
    """Simple RSI over the last `period` close-to-close moves."""
    if len(values) <= period:
        return 50.0
    gains = 0.0
    losses = 0.0
    for i in range(len(values) - period, len(values)):
        move = values[i] - values[i - 1]
        if move > 0:
            gains += move
        else:
            losses -= move
    if losses == 0.0:
        return 100.0
    relative = (gains / period) / (losses / period)
    return 100.0 - 100.0 / (1.0 + relative)


def momentum(values, bars):
    if len(values) <= bars:
        return 0.0
    return values[-1] / values[-1 - bars] - 1.0


class Bot:
    def __init__(self):
        self.closes = {asset: [] for asset in ASSETS}
        self.holding = None        # asset we believe we hold, or None
        self.entry_close = 0.0
        self.peak_close = 0.0
        self.bars_held = 0
        self.cooldown_until = {asset: 0 for asset in ASSETS}
        self.traded = False

    def decide(self, asset, close):
        history = self.closes[asset]
        history.append(close)
        bar = len(history) - 1

        if self.holding == asset:
            return self._exit_decision(asset, close, history, bar)
        if self.holding is not None:
            return {"action": "hold"}
        return self._entry_decision(asset, close, history, bar)

    def _exit_decision(self, asset, close, history, bar):
        self.bars_held += 1
        self.peak_close = max(self.peak_close, close)
        stop_hit = close < self.entry_close * (1.0 - HARD_STOP)
        trail_hit = close < self.peak_close * (1.0 - TRAIL_STOP)
        trend_broken = (
            len(history) > SLOW_EMA
            and ema(history, FAST_EMA) < ema(history, SLOW_EMA)
            and momentum(history, MOMENTUM_BARS) < 0.0
        )
        time_up = bar >= EXIT_BAR
        if time_up or stop_hit or (self.bars_held >= MIN_HOLD_BARS
                                   and (trail_hit or trend_broken)):
            self.holding = None
            self.cooldown_until[asset] = bar + COOLDOWN_BARS
            # Selling 100% of total holdings closes the whole position,
            # however small it has shrunk.
            return {"action": "sell", "pct": 100}
        return {"action": "hold"}

    def _entry_decision(self, asset, close, history, bar):
        if bar >= EXIT_BAR:
            return {"action": "hold"}
        if (not self.traded and bar >= FORCED_BAR and asset == "ETH"):
            return self._buy(asset, close, FORCED_PCT)
        if len(history) <= SLOW_EMA or bar < self.cooldown_until[asset]:
            return {"action": "hold"}
        mom = momentum(history, MOMENTUM_BARS)
        if mom < MOMENTUM_MIN:
            return {"action": "hold"}
        if momentum(history, SHORT_BARS) < -0.002:
            return {"action": "hold"}
        if close <= ema(history, SLOW_EMA):
            return {"action": "hold"}
        if ema(history, FAST_EMA) <= ema(history, SLOW_EMA):
            return {"action": "hold"}
        strength = rsi(history)
        if not RSI_LOW < strength < RSI_HIGH:
            return {"action": "hold"}
        # Only buy the strongest asset against BTC (within a small
        # tolerance, since the other assets' latest closes this step
        # may not have arrived yet).
        for other in ASSETS:
            if other == asset:
                continue
            other_mom = momentum(self.closes[other], MOMENTUM_BARS)
            if mom < other_mom - 0.001:
                return {"action": "hold"}
        return self._buy(asset, close, BUY_PCT)

    def _buy(self, asset, close, pct):
        self.holding = asset
        self.entry_close = close
        self.peak_close = close
        self.bars_held = 0
        self.traded = True
        return {"action": "buy", "pct": pct}


def main():
    bot = Bot()
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            candle = json.loads(line)
            asset = candle["asset"]
            close = float(candle["close"])
        except (ValueError, KeyError, TypeError):
            out.write('{"action":"hold"}\n')
            out.flush()
            continue
        if asset not in ASSETS or not math.isfinite(close) or close <= 0:
            out.write('{"action":"hold"}\n')
            out.flush()
            continue
        decision = bot.decide(asset, close)
        out.write(json.dumps(decision, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
