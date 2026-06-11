"""
The real-time engine.

Holds the portfolio (counterparties, trades, posted collateral) and exposes a
single ``step`` method that:

  * pulls the next market snapshot,
  * reprices every trade,
  * recomputes net exposure and margin calls per counterparty,
  * optionally settles those calls (the counterparty posts/returns cash),
  * returns a structured snapshot the UI or console can render.

Calling ``step`` repeatedly is what makes the system "real time": the book is
revalued continuously as prices move.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .collateral import evaluate_margin_call
from .market_data import MarketDataSimulator, MarketSnapshot
from .models import CollateralAsset, CollateralType, Counterparty, MarginCall, Trade
from .pricing import mark_to_market


@dataclass
class EngineSnapshot:
    """Everything the front end needs to render one frame."""
    tick: int
    market: MarketSnapshot
    trades: list[Trade]
    margin_calls: list[MarginCall]
    total_exposure: float
    total_posted: float
    new_calls: list[MarginCall]     # calls actioned this tick (for the feed)


class CollateralEngine:
    def __init__(self, market: MarketDataSimulator, auto_settle: bool = True):
        self.market = market
        self.auto_settle = auto_settle
        self.counterparties: dict[str, Counterparty] = {}
        self.trades: list[Trade] = []
        self.collateral: dict[str, list[CollateralAsset]] = defaultdict(list)

    # --- portfolio setup ---------------------------------------------------
    def add_counterparty(self, cp: Counterparty) -> None:
        self.counterparties[cp.cp_id] = cp

    def add_trade(self, trade: Trade) -> None:
        self.trades.append(trade)

    def add_collateral(self, cp_id: str, asset: CollateralAsset) -> None:
        self.collateral[cp_id].append(asset)

    def trades_for(self, cp_id: str) -> list[Trade]:
        return [t for t in self.trades if t.counterparty_id == cp_id]

    # --- real-time loop ----------------------------------------------------
    def step(self) -> EngineSnapshot:
        snap = self.market.tick()

        # 1. Reprice the whole book against the new market.
        for trade in self.trades:
            trade.mtm = mark_to_market(trade, snap)

        # 2. Evaluate collateral per counterparty.
        calls: list[MarginCall] = []
        new_calls: list[MarginCall] = []
        for cp_id, cp in self.counterparties.items():
            call = evaluate_margin_call(cp, self.trades_for(cp_id),
                                        self.collateral[cp_id])
            calls.append(call)
            if call.direction != "NONE":
                new_calls.append(call)
                if self.auto_settle:
                    self._settle(cp_id, call)

        total_exposure = sum(c.net_exposure for c in calls)
        total_posted = sum(c.posted_value for c in calls)
        return EngineSnapshot(
            tick=snap.tick,
            market=snap,
            trades=list(self.trades),
            margin_calls=calls,
            total_exposure=total_exposure,
            total_posted=total_posted,
            new_calls=new_calls,
        )

    def _settle(self, cp_id: str, call: MarginCall) -> None:
        """Counterparty meets the call in cash (or we return cash)."""
        if call.direction == "CALL":
            self.collateral[cp_id].append(
                CollateralAsset(CollateralType.CASH, call.amount))
        elif call.direction == "RETURN":
            self._return_cash(cp_id, call.amount)

    def _return_cash(self, cp_id: str, amount: float) -> None:
        """Remove up to ``amount`` of posted (cash-first) collateral."""
        remaining = amount
        kept: list[CollateralAsset] = []
        for asset in self.collateral[cp_id]:
            if remaining <= 0:
                kept.append(asset)
                continue
            take = min(asset.market_value, remaining)
            remaining -= take
            leftover = asset.market_value - take
            if leftover > 0:
                kept.append(CollateralAsset(asset.collateral_type, leftover))
        self.collateral[cp_id] = kept
