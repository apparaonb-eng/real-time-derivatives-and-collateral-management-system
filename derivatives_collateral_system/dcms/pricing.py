"""
Valuation engine: mark-to-market (MTM) of each instrument type.

All values are expressed *from our perspective* and signed: a positive MTM
means the position is an asset to us (the counterparty owes us), a negative
MTM means it is a liability.  This sign convention is what feeds the
collateral exposure calculation.

The maths is deliberately standard and self-contained (no SciPy needed):
  * Forwards   -> discounted (spot - strike) payoff.
  * Options    -> closed-form Black-Scholes.
  * Swaps      -> par-rate vs fixed-rate over an annuity (simplified single
                  curve).  This is an approximation suitable for a base model.
"""

from __future__ import annotations

import math

from .market_data import MarketSnapshot
from .models import InstrumentType, OptionType, Side, Trade


def norm_cdf(x: float) -> float:
    """Standard normal cumulative distribution via the error function."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def time_to_maturity(trade: Trade, market: MarketSnapshot) -> float:
    """Remaining life of the trade, never negative."""
    return max(trade.maturity_years - market.elapsed_years, 1e-6)


# --------------------------------------------------------------------------- #
# Per-instrument valuation
# --------------------------------------------------------------------------- #
def price_forward(spot: float, strike: float, rate: float, ttm: float,
                  quantity: float, side: Side) -> float:
    """Value of a forward to the long holder, discounted to today."""
    discount = math.exp(-rate * ttm)
    long_value = (spot - strike) * discount * quantity
    return long_value if side is Side.LONG else -long_value


def black_scholes(spot: float, strike: float, rate: float, vol: float,
                  ttm: float, option_type: OptionType) -> float:
    """Black-Scholes price of one European option (no dividends)."""
    if ttm <= 0 or vol <= 0:
        intrinsic = (spot - strike if option_type is OptionType.CALL
                     else strike - spot)
        return max(intrinsic, 0.0)

    d1 = (math.log(spot / strike) + (rate + 0.5 * vol ** 2) * ttm) / (vol * math.sqrt(ttm))
    d2 = d1 - vol * math.sqrt(ttm)
    if option_type is OptionType.CALL:
        return spot * norm_cdf(d1) - strike * math.exp(-rate * ttm) * norm_cdf(d2)
    return strike * math.exp(-rate * ttm) * norm_cdf(-d2) - spot * norm_cdf(-d1)


def price_option(spot: float, strike: float, rate: float, vol: float, ttm: float,
                 quantity: float, side: Side, option_type: OptionType) -> float:
    """Value of an option position to us, signed by side."""
    premium = black_scholes(spot, strike, rate, vol, ttm, option_type)
    long_value = premium * quantity
    return long_value if side is Side.LONG else -long_value


def price_swap(notional: float, fixed_rate: float, par_rate: float,
               ttm: float, side: Side) -> float:
    """
    Simplified vanilla interest-rate swap value.

    We treat the current short rate as the prevailing par swap rate and value
    the swap as ``notional * (par_rate - fixed_rate) * annuity`` for the
    fixed-rate payer (Side.LONG).  The annuity is the continuous-coupon
    approximation ``(1 - e^{-r T}) / r`` (≈ T as r -> 0).
    """
    if par_rate > 1e-9:
        annuity = (1.0 - math.exp(-par_rate * ttm)) / par_rate
    else:
        annuity = ttm
    payer_value = notional * (par_rate - fixed_rate) * annuity
    return payer_value if side is Side.LONG else -payer_value


# --------------------------------------------------------------------------- #
# Dispatch
# --------------------------------------------------------------------------- #
def mark_to_market(trade: Trade, market: MarketSnapshot) -> float:
    """Reprice a single trade against the latest market snapshot."""
    ttm = time_to_maturity(trade, market)
    rate = market.risk_free_rate

    if trade.instrument is InstrumentType.FORWARD:
        spot = market.spots[trade.underlying]
        return price_forward(spot, trade.strike, rate, ttm, trade.quantity, trade.side)

    if trade.instrument is InstrumentType.OPTION:
        spot = market.spots[trade.underlying]
        vol = market.vols[trade.underlying]
        return price_option(spot, trade.strike, rate, vol, ttm,
                            trade.quantity, trade.side, trade.option_type)

    if trade.instrument is InstrumentType.SWAP:
        # The "underlying" of a swap is the rate curve; we use the short rate.
        return price_swap(trade.notional, trade.strike, rate, ttm, trade.side)

    raise ValueError(f"Unknown instrument type: {trade.instrument}")
