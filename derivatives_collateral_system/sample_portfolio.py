"""
A small but realistic sample portfolio used by both the console runner and the
web dashboard.  Three counterparties of differing credit quality, a mix of
forwards, options and swaps, and some collateral already posted.
"""

from __future__ import annotations

from dcms import (
    CollateralAsset,
    CollateralEngine,
    CollateralType,
    Counterparty,
    InstrumentType,
    MarketDataSimulator,
    OptionType,
    Side,
    Trade,
    Underlying,
)


def build_engine(auto_settle: bool = True) -> CollateralEngine:
    market = MarketDataSimulator(
        underlyings={
            "EQ_INDEX": Underlying(spot=4_500.0, vol=0.18, drift=0.06),
            "OIL": Underlying(spot=82.0, vol=0.35, drift=0.02),
            "FX_EURUSD": Underlying(spot=1.08, vol=0.09, drift=0.00),
        },
        risk_free_rate=0.04,
        seed=7,
    )
    engine = CollateralEngine(market, auto_settle=auto_settle)

    # --- Counterparties (tighter CSA for weaker credits) -------------------
    engine.add_counterparty(Counterparty(
        "CP1", "Meridian Capital", rating="AA",
        threshold=2_000_000, min_transfer_amount=250_000, rounding=50_000))
    engine.add_counterparty(Counterparty(
        "CP2", "Halcyon Securities", rating="A",
        threshold=1_000_000, min_transfer_amount=100_000, rounding=25_000))
    engine.add_counterparty(Counterparty(
        "CP3", "Ironwood Partners", rating="BBB",
        threshold=250_000, min_transfer_amount=50_000, rounding=25_000,
        independent_amount=500_000))

    # --- Trades ------------------------------------------------------------
    engine.add_trade(Trade("T1", "CP1", InstrumentType.FORWARD, "EQ_INDEX",
                           Side.LONG, quantity=2_000, strike=4_300,
                           maturity_years=1.0))
    engine.add_trade(Trade("T2", "CP1", InstrumentType.OPTION, "OIL",
                           Side.SHORT, quantity=50_000, strike=85,
                           maturity_years=0.75, option_type=OptionType.CALL))
    engine.add_trade(Trade("T3", "CP2", InstrumentType.OPTION, "EQ_INDEX",
                           Side.LONG, quantity=1_000, strike=4_400,
                           maturity_years=0.5, option_type=OptionType.PUT))
    engine.add_trade(Trade("T4", "CP2", InstrumentType.SWAP, "RATES",
                           Side.LONG, notional=50_000_000, strike=0.035,
                           maturity_years=5.0))
    engine.add_trade(Trade("T5", "CP3", InstrumentType.FORWARD, "FX_EURUSD",
                           Side.LONG, quantity=20_000_000, strike=1.05,
                           maturity_years=0.25))
    engine.add_trade(Trade("T6", "CP3", InstrumentType.OPTION, "OIL",
                           Side.LONG, quantity=30_000, strike=80,
                           maturity_years=1.0, option_type=OptionType.CALL))

    # --- Pre-existing posted collateral ------------------------------------
    engine.add_collateral("CP1", CollateralAsset(CollateralType.CASH, 1_000_000))
    engine.add_collateral("CP2", CollateralAsset(CollateralType.GOVT_BOND, 800_000))
    engine.add_collateral("CP3", CollateralAsset(CollateralType.CASH, 500_000))
    engine.add_collateral("CP3", CollateralAsset(CollateralType.EQUITY, 400_000))

    return engine
