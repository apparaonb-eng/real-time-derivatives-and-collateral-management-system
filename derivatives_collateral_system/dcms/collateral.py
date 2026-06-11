"""
Collateral engine.

Given a repriced book this module performs the core collateral-management
calculation under a CSA-style netting agreement:

  1. Net all trade MTMs facing a counterparty into a single net exposure.
  2. Value the collateral they have already posted, after haircuts.
  3. Work out how much collateral they *should* be posting given the
     threshold and independent amount.
  4. Compare the two and, respecting the minimum transfer amount and
     rounding, decide whether to CALL more collateral, RETURN some, or do
     nothing.
"""

from __future__ import annotations

import math

from .models import CollateralAsset, Counterparty, MarginCall, Trade


def net_exposure(trades: list[Trade]) -> float:
    """Net MTM across all trades with a counterparty (close-out netting)."""
    return sum(t.mtm for t in trades)


def posted_collateral_value(assets: list[CollateralAsset]) -> float:
    """Total eligible collateral value after haircuts."""
    return sum(a.collateral_value for a in assets)


def required_collateral(exposure: float, cp: Counterparty) -> float:
    """
    Credit Support Amount: the collateral a counterparty should hold against
    us.  Only positive exposure above the threshold needs covering, plus any
    independent amount.
    """
    secured_exposure = max(0.0, exposure - cp.threshold)
    return secured_exposure + cp.independent_amount


def _round_up(amount: float, rounding: float) -> float:
    if rounding <= 0:
        return amount
    return math.ceil(amount / rounding) * rounding


def evaluate_margin_call(cp: Counterparty, trades: list[Trade],
                         posted: list[CollateralAsset]) -> MarginCall:
    """Produce the margin-call decision for a single counterparty."""
    exposure = net_exposure(trades)
    required = required_collateral(exposure, cp)
    posted_value = posted_collateral_value(posted)
    delta = required - posted_value

    direction, amount = "NONE", 0.0
    if delta > cp.min_transfer_amount:
        direction = "CALL"                      # they must deliver more
        amount = _round_up(delta, cp.rounding)
    elif -delta > cp.min_transfer_amount:
        direction = "RETURN"                    # we give some back
        amount = _round_up(-delta, cp.rounding)

    return MarginCall(
        cp_id=cp.cp_id,
        cp_name=cp.name,
        direction=direction,
        amount=amount,
        net_exposure=exposure,
        required_collateral=required,
        posted_value=posted_value,
    )
