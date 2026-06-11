"""
Domain models for the Real-Time Derivatives and Collateral Management System.

These dataclasses describe the static "reference data" of the system:
who we trade with (counterparties), what we trade (derivative positions),
and what backs those trades (collateral).  Market prices live in
``market_data.py`` and are intentionally kept separate so they can change
in real time without touching the contracts themselves.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class InstrumentType(str, Enum):
    FORWARD = "FORWARD"            # forward / future on an underlying
    OPTION = "OPTION"             # European option (Black-Scholes)
    SWAP = "SWAP"                 # vanilla interest-rate swap


class OptionType(str, Enum):
    CALL = "CALL"
    PUT = "PUT"


class Side(str, Enum):
    """Direction of the position from *our* point of view."""
    LONG = "LONG"     # we are long the forward / option, or pay-fixed on a swap
    SHORT = "SHORT"   # we are short the forward / option, or receive-fixed


class CollateralType(str, Enum):
    CASH = "CASH"
    GOVT_BOND = "GOVT_BOND"
    CORP_BOND = "CORP_BOND"
    EQUITY = "EQUITY"
    GOLD = "GOLD"


# Standard supervisory-style haircuts applied to posted collateral.
# A 15% haircut means $100 of equity only counts as $85 of cover.
HAIRCUTS: dict[CollateralType, float] = {
    CollateralType.CASH: 0.00,
    CollateralType.GOVT_BOND: 0.02,
    CollateralType.CORP_BOND: 0.08,
    CollateralType.EQUITY: 0.15,
    CollateralType.GOLD: 0.15,
}


@dataclass
class Counterparty:
    """
    A trading counterparty governed by an ISDA Credit Support Annex (CSA).

    threshold
        Unsecured exposure we are willing to run before any collateral is
        demanded.  A lower threshold means tighter collateralisation.
    min_transfer_amount (MTA)
        Margin calls smaller than this are not made, to avoid operational
        noise over trivial amounts.
    rounding
        Calls are rounded up to the nearest multiple of this amount.
    independent_amount (IA)
        Extra collateral required on top of mark-to-market exposure,
        regardless of how the trades are performing.
    """
    cp_id: str
    name: str
    rating: str = "A"
    threshold: float = 1_000_000.0
    min_transfer_amount: float = 250_000.0
    rounding: float = 50_000.0
    independent_amount: float = 0.0


@dataclass
class Trade:
    """A single derivative position facing one counterparty."""
    trade_id: str
    counterparty_id: str
    instrument: InstrumentType
    underlying: str                 # ticker / curve name priced by market data
    side: Side
    quantity: float = 1.0           # contracts (forward/option) or notional units
    strike: float = 0.0             # strike / forward price / fixed swap rate
    notional: float = 0.0           # used by SWAP
    maturity_years: float = 1.0     # time to maturity at trade inception
    option_type: OptionType | None = None  # only for OPTION

    # Filled in by the pricing engine on every tick:
    mtm: float = 0.0                # current mark-to-market value to us


@dataclass
class CollateralAsset:
    """A single piece of collateral a counterparty has posted to us."""
    collateral_type: CollateralType
    market_value: float             # raw market value before haircut

    @property
    def haircut(self) -> float:
        return HAIRCUTS[self.collateral_type]

    @property
    def collateral_value(self) -> float:
        """Eligible value after applying the haircut."""
        return self.market_value * (1.0 - self.haircut)


@dataclass
class MarginCall:
    """The output of the collateral process for one counterparty on one tick."""
    cp_id: str
    cp_name: str
    direction: str                  # "CALL", "RETURN" or "NONE"
    amount: float                   # always >= 0; meaning depends on direction
    net_exposure: float
    required_collateral: float
    posted_value: float

    def describe(self) -> str:
        if self.direction == "CALL":
            return f"CALL {self.cp_name}: deliver {self.amount:,.0f}"
        if self.direction == "RETURN":
            return f"RETURN to {self.cp_name}: {self.amount:,.0f}"
        return f"{self.cp_name}: in balance"
