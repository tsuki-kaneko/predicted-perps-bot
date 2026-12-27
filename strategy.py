"""Steady perp strategy tuned for MPPM(gamma=10).

MPPM with high risk aversion punishes variance far more than it rewards
raw return, so this strategy trades small, diversified and rarely:
hourly mean reversion on liquid perps, gated by a slow trend filter so
we never fade a strong move, with volatility-scaled position sizes and
hard caps on gross exposure and daily loss.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

SYMBOLS = ("BTC-PERP.HYPERLIQUID", "ETH-PERP.HYPERLIQUID", "SOL-PERP.HYPERLIQUID")

# Risk budget: fractions of paper equity.
MAX_GROSS = 0.20          # never more than 20% of equity in perps
MAX_PER_SYMBOL = 0.08     # 8% cap per symbol
DAILY_LOSS_HALT = 0.01    # stop opening new trades after -1% in a UTC day
TARGET_DAILY_VOL = 0.004  # aim for ~0.4% daily portfolio volatility

LOOKBACK = 48        # hours for mean/std of log price
TREND_LOOKBACK = 168  # one week for the trend gate
ENTRY_Z = 1.6        # enter when |z| exceeds this
EXIT_Z = 0.4         # exit when z reverts inside this band
TREND_GATE = 0.06    # skip fading if 1w trend exceeds 6% against us


@dataclass
class Signal:
    symbol: str
    target_weight: float  # signed fraction of equity, -MAX_PER_SYMBOL..+MAX_PER_SYMBOL
    z: float
    reason: str


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs)


def _std(xs: list[float]) -> float:
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / max(len(xs) - 1, 1))


def hourly_vol(closes: list[float]) -> float:
    """Std of hourly log returns over the lookback window."""
    rets = [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]
    return _std(rets[-LOOKBACK:]) if len(rets) >= 8 else 0.0


def signal_for(symbol: str, closes: list[float], current_weight: float) -> Signal:
    """Decide the target weight for one symbol from hourly closes.

    closes: oldest..newest hourly closes, at least TREND_LOOKBACK+1 long
    for a full decision; with less history we stay flat.
    """
    if len(closes) < TREND_LOOKBACK + 1 or closes[-1] <= 0:
        return Signal(symbol, 0.0, 0.0, "insufficient history")

    logp = [math.log(c) for c in closes]
    window = logp[-LOOKBACK:]
    sd = _std(window)
    if sd <= 0:
        return Signal(symbol, 0.0, 0.0, "flat series")
    z = (logp[-1] - _mean(window)) / sd

    # 1-week trend ending where the mean-reversion window starts, so the
    # stretch itself does not masquerade as a trend.
    trend = logp[-LOOKBACK] - logp[-TREND_LOOKBACK - 1]

    # Holding: exit on reversion, or if the trend turns hard against us.
    if current_weight != 0.0:
        if abs(z) <= EXIT_Z:
            return Signal(symbol, 0.0, z, "reverted, exit")
        if current_weight > 0 and trend < -TREND_GATE:
            return Signal(symbol, 0.0, z, "trend broke down, exit long")
        if current_weight < 0 and trend > TREND_GATE:
            return Signal(symbol, 0.0, z, "trend broke up, exit short")
        return Signal(symbol, current_weight, z, "hold")

    if abs(z) < ENTRY_Z:
        return Signal(symbol, 0.0, z, "no stretch")

    # Fade the stretch, but never against a strong weekly trend.
    direction = -1.0 if z > 0 else 1.0
    if direction > 0 and trend < -TREND_GATE:
        return Signal(symbol, 0.0, z, "stretch is a downtrend, skip")
    if direction < 0 and trend > TREND_GATE:
        return Signal(symbol, 0.0, z, "stretch is an uptrend, skip")

    # Size by volatility: quieter symbol, bigger slice; hard-capped.
    vol = hourly_vol(closes)
    daily_vol = vol * math.sqrt(24)
    if daily_vol <= 0:
        return Signal(symbol, 0.0, z, "no volatility estimate")
    weight = TARGET_DAILY_VOL / daily_vol / len(SYMBOLS)
    weight = min(weight, MAX_PER_SYMBOL)
    # Scale a little with stretch, capped, so extreme z is not a lottery bet.
    weight *= min(abs(z) / ENTRY_Z, 1.5)
    weight = min(weight, MAX_PER_SYMBOL)
    return Signal(symbol, direction * weight, z,
                  f"fade z={z:.2f} trend={trend:.3f} dvol={daily_vol:.3f}")


def plan(closes_by_symbol: dict[str, list[float]],
         weights: dict[str, float],
         day_pnl_frac: float) -> list[Signal]:
    """Signals for all symbols, with portfolio-level risk caps applied."""
    if day_pnl_frac <= -DAILY_LOSS_HALT:
        return [Signal(s, 0.0, 0.0, "daily loss halt, flatten")
                for s in closes_by_symbol]
    signals = [signal_for(s, closes_by_symbol[s], weights.get(s, 0.0))
               for s in closes_by_symbol]
    gross = sum(abs(s.target_weight) for s in signals)
    if gross > MAX_GROSS:
        scale = MAX_GROSS / gross
        for s in signals:
            s.target_weight *= scale
            s.reason += f" (gross-capped x{scale:.2f})"
    return signals
