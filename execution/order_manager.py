from __future__ import annotations

from datetime import datetime, timezone

from data.market_data import MarketDataClient
from execution.position_tracker import Position, PositionTracker, TradeRecord
from risk.risk_manager import ValidatedOrder
from utils.logger import get_logger

logger = get_logger(__name__)


class OrderManager:
    """Place des ordres réels sur Binance Futures via CCXT."""

    def __init__(
        self, market_data: MarketDataClient, position_tracker: PositionTracker
    ) -> None:
        self.market_data = market_data
        self.tracker = position_tracker

    def open_position(
        self, order: ValidatedOrder, current_price: float | None = None
    ) -> Position:
        """Ouvre une position avec ordres SL/TP.

        1. Définit le levier
        2. Place un ordre market
        3. Place un stop-loss (stop-market)
        4. Place un take-profit (take-profit-market)
        """
        # Définir le levier
        self.market_data.set_leverage(order.symbol, order.leverage)

        # Côté de l'entrée et de la sortie
        entry_side = "buy" if order.side == "LONG" else "sell"
        exit_side = "sell" if order.side == "LONG" else "buy"

        # Ordre market d'entrée
        entry_result = self.market_data.create_market_order(
            symbol=order.symbol,
            side=entry_side,
            amount=order.quantity,
        )

        fill_price = float(entry_result.get("average", order.entry_price))

        # Ordre stop-loss
        sl_result = self.market_data.create_stop_order(
            symbol=order.symbol,
            side=exit_side,
            amount=order.quantity,
            stop_price=order.stop_loss,
        )

        # Ordre take-profit
        tp_result = self.market_data.create_take_profit_order(
            symbol=order.symbol,
            side=exit_side,
            amount=order.quantity,
            stop_price=order.take_profit,
        )

        margin = (order.quantity * fill_price) / order.leverage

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
            order_ids={
                "entry": entry_result.get("id"),
                "stop_loss": sl_result.get("id"),
                "take_profit": tp_result.get("id"),
            },
        )

        self.tracker.add(order.symbol, position)

        logger.info(
            "live_position_opened",
            symbol=order.symbol,
            side=order.side,
            fill_price=fill_price,
            qty=order.quantity,
            leverage=order.leverage,
        )

        return position

    def close_position(
        self, symbol: str, current_price: float, reason: str = "MANUAL"
    ) -> TradeRecord | None:
        """Ferme une position avec un ordre market et annule les ordres SL/TP."""
        position = self.tracker.get_position(symbol)
        if position is None:
            return None

        # Annuler les ordres SL/TP existants
        self.market_data.cancel_all_orders(symbol)

        # Fermer avec un ordre market
        exit_side = "sell" if position.side == "LONG" else "buy"
        self.market_data.create_market_order(
            symbol=symbol,
            side=exit_side,
            amount=position.quantity,
            params={"reduceOnly": True},
        )

        record = self.tracker.close(symbol, current_price, reason)

        logger.info(
            "live_position_closed",
            symbol=symbol,
            reason=reason,
        )

        return record

    def get_balance(self) -> float:
        """Récupère le solde USDT du compte."""
        balance = self.market_data.fetch_balance()
        return float(balance.get("total", {}).get("USDT", 0.0))

    def get_equity(self, current_prices: dict[str, float]) -> float:
        """Solde + PnL non réalisé."""
        balance = self.get_balance()
        unrealized = self.tracker.get_total_unrealized_pnl(current_prices)
        return balance + unrealized
