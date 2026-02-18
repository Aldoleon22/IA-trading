from __future__ import annotations

from datetime import datetime, timezone

from execution.position_tracker import Position, PositionTracker, TradeRecord
from risk.risk_manager import ValidatedOrder
from utils.logger import get_logger

logger = get_logger(__name__)


class PaperTrader:
    """Simule l'exécution d'ordres sans toucher à l'exchange.

    Maintient un solde virtuel et des positions simulées.
    """

    def __init__(
        self, initial_balance: float, position_tracker: PositionTracker
    ) -> None:
        self.balance = initial_balance
        self.initial_balance = initial_balance
        self.tracker = position_tracker

    def open_position(
        self, order: ValidatedOrder, current_price: float | None = None
    ) -> Position:
        """Simule l'ouverture d'une position.

        Utilise current_price comme prix de fill (ou entry_price du signal).
        """
        fill_price = current_price or order.entry_price

        # Déduire la marge du solde
        margin = (order.quantity * fill_price) / order.leverage
        self.balance -= margin

        position = Position(
            symbol=order.symbol,
            side=order.side,
            entry_price=fill_price,
            quantity=order.quantity,
            leverage=order.leverage,
            stop_loss=order.stop_loss,
            take_profit=order.take_profit,
            margin_used=margin,
            opened_at=datetime.now(timezone.utc),
        )

        self.tracker.add(order.symbol, position)

        logger.info(
            "paper_position_opened",
            symbol=order.symbol,
            side=order.side,
            entry=fill_price,
            qty=order.quantity,
            margin=round(margin, 2),
            balance=round(self.balance, 2),
        )

        return position

    def check_sl_tp(
        self, symbol: str, current_price: float
    ) -> TradeRecord | None:
        """Vérifie si le prix actuel a touché le SL ou TP.

        Appelé à chaque tick (~30s).
        """
        position = self.tracker.get_position(symbol)
        if position is None:
            return None

        if position.side == "LONG":
            # Vérifier trailing stop d'abord
            if (
                position.trailing_stop is not None
                and current_price <= position.trailing_stop
            ):
                return self._close_position(
                    symbol, position.trailing_stop, "TRAILING_STOP"
                )
            if current_price <= position.stop_loss:
                return self._close_position(
                    symbol, position.stop_loss, "STOP_LOSS"
                )
            if current_price >= position.take_profit:
                return self._close_position(
                    symbol, position.take_profit, "TAKE_PROFIT"
                )

        elif position.side == "SHORT":
            if (
                position.trailing_stop is not None
                and current_price >= position.trailing_stop
            ):
                return self._close_position(
                    symbol, position.trailing_stop, "TRAILING_STOP"
                )
            if current_price >= position.stop_loss:
                return self._close_position(
                    symbol, position.stop_loss, "STOP_LOSS"
                )
            if current_price <= position.take_profit:
                return self._close_position(
                    symbol, position.take_profit, "TAKE_PROFIT"
                )

        return None

    def _close_position(
        self, symbol: str, exit_price: float, reason: str
    ) -> TradeRecord | None:
        """Ferme une position et recrédite le solde."""
        position = self.tracker.get_position(symbol)
        if position is None:
            return None

        pnl = position.unrealized_pnl(exit_price)
        self.balance += position.margin_used + pnl

        record = self.tracker.close(symbol, exit_price, reason)

        if record:
            logger.info(
                "paper_position_closed",
                symbol=symbol,
                pnl=round(pnl, 2),
                reason=reason,
                balance=round(self.balance, 2),
            )

        return record

    def close_position_manual(
        self, symbol: str, current_price: float
    ) -> TradeRecord | None:
        """Ferme manuellement une position."""
        return self._close_position(symbol, current_price, "MANUAL")

    def get_balance(self) -> float:
        return self.balance

    def get_equity(self, current_prices: dict[str, float]) -> float:
        """Solde + PnL non réalisé de toutes les positions."""
        unrealized = self.tracker.get_total_unrealized_pnl(current_prices)
        return self.balance + unrealized
