"""
Real-time market data feed.

In production this module would subscribe to a live price feed (Bloomberg,
Refinitiv, an internal pricing service, etc.).  Here we simulate one with a
geometric Brownian motion so the rest of the system can be driven by a
continuously changing market without any external dependency.

Each ``tick`` advances a small slice of time and returns an immutable
snapshot of the market: spot prices, per-underlying volatility, and the
risk-free rate.  The engine consumes these snapshots to reprice the book.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field


@dataclass
class MarketSnapshot:
    """An instantaneous picture of the market used to price the book."""
    spots: dict[str, float]
    vols: dict[str, float]
    risk_free_rate: float
    elapsed_years: float            # time elapsed since the simulation start
    tick: int


@dataclass
class Underlying:
    spot: float
    vol: float          # annualised volatility, used both to evolve and to price
    drift: float = 0.05  # annualised expected return


class MarketDataSimulator:
    """Generates a stream of correlated-enough-for-a-demo market snapshots."""

    def __init__(
        self,
        underlyings: dict[str, Underlying],
        risk_free_rate: float = 0.04,
        dt: float = 1.0 / 252.0,     # one trading day per tick
        seed: int | None = 42,
    ):
        self._underlyings = {k: Underlying(u.spot, u.vol, u.drift)
                             for k, u in underlyings.items()}
        self._base_rate = risk_free_rate
        self._rate = risk_free_rate
        self._dt = dt
        self._rng = random.Random(seed)
        self._tick = 0
        self._elapsed = 0.0

    def snapshot(self) -> MarketSnapshot:
        return MarketSnapshot(
            spots={k: u.spot for k, u in self._underlyings.items()},
            vols={k: u.vol for k, u in self._underlyings.items()},
            risk_free_rate=self._rate,
            elapsed_years=self._elapsed,
            tick=self._tick,
        )

    def tick(self) -> MarketSnapshot:
        """Evolve every underlying one step and return the new snapshot."""
        sqrt_dt = math.sqrt(self._dt)
        for u in self._underlyings.values():
            z = self._rng.gauss(0.0, 1.0)
            # Exact GBM step: S_{t+dt} = S_t * exp((mu - 0.5 sigma^2) dt + sigma sqrt(dt) Z)
            growth = (u.drift - 0.5 * u.vol ** 2) * self._dt + u.vol * sqrt_dt * z
            u.spot *= math.exp(growth)

        # Let the short rate wander slightly around its base via mean reversion.
        rate_shock = self._rng.gauss(0.0, 0.0015)
        self._rate += 0.1 * (self._base_rate - self._rate) + rate_shock
        self._rate = max(0.0, self._rate)

        self._tick += 1
        self._elapsed += self._dt
        return self.snapshot()
