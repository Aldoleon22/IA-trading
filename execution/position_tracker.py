from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

from utils.logger import get_logger

logger = get_logger(__name__)


class Position(BaseModel):
    """Représente une position ouverte."""

    symbol: str
    side: Literal["LONG", "SHORT"]
    entry_price: float
    quantity: float
    leverage: int
    stop_loss: float
    take_profit: float
    margin_used: float
    opened_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    trailing_stop: float | None = None
    order_ids: dict = Field(default_factory=dict)

    @property
    def notional_value(self) -> float:
        return self.quantity * self.entry_price

    def unrealized_pnl(self, current_price: float) -> float:
        """Calcule le PnL non réalisé."""
        if self.side == "LONG":
            return (current_price - self.entry_price) * self.quantity
        else:
            return (self.entry_price - current_price) * self.quantity

    def unrealized_pnl_pct(self, current_price: float) -> float:
        """PnL en pourcentage de la marge utilisée."""
        pnl = self.unrealized_pnl(current_price)
        if self.margin_used == 0:
            return 0.0
        return round(pnl / self.margin_used * 100, 2)


class TradeRecord(BaseModel):
    """Enregistrement d'un trade terminé."""

    symbol: str
    side: Literal["LONG", "SHORT"]
    entry_price: float
    exit_price: float
    quantity: float
    leverage: int
    pnl: float
    pnl_pct: float
    exit_reason: str  # "STOP_LOSS", "TAKE_PROFIT", "MANUAL", "TRAILING_STOP"
    opened_at: datetime
    closed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    duration_minutes: float = 0.0


class PositionTracker:
    """Suit les positions ouvertes et l'historique des trades."""

    def __init__(self) -> None:
        self.positions: dict[str, Position] = {}
        self.trade_history: list[TradeRecord] = []

    @property
    def open_count(self) -> int:
        return len(self.positions)

    @property
    def total_margin_used(self) -> float:
        return sum(p.margin_used for p in self.positions.values())

    def has_position(self, symbol: str) -> bool:
        return symbol in self.positions

    def count_by_side(self, side: str) -> int:
        return sum(1 for p in self.positions.values() if p.side == side)

    def add(self, symbol: str, position: Position) -> None:
        """Ajoute une position ouverte."""
        self.positions[symbol] = position
        logger.info(
            "position_opened",
            symbol=symbol,
            side=position.side,
            entry=position.entry_price,
            qty=position.quantity,
            leverage=position.leverage,
        )

    def close(
        self,
        symbol: str,
        exit_price: float,
        exit_reason: str,
    ) -> TradeRecord | None:
        """Ferme une position et crée un TradeRecord."""
        position = self.positions.pop(symbol, None)
        if position is None:
            return None

        pnl = position.unrealized_pnl(exit_price)
        pnl_pct = position.unrealized_pnl_pct(exit_price)
        now = datetime.now(timezone.utc)
        duration = (now - position.opened_at).total_seconds() / 60

        record = TradeRecord(
            symbol=symbol,
            side=position.side,
            entry_price=position.entry_price,
            exit_price=exit_price,
            quantity=position.quantity,
            leverage=position.leverage,
            pnl=round(pnl, 4),
            pnl_pct=pnl_pct,
            exit_reason=exit_reason,
            opened_at=position.opened_at,
            closed_at=now,
            duration_minutes=round(duration, 1),
        )

        self.trade_history.append(record)
        logger.info(
            "position_closed",
            symbol=symbol,
            side=record.side,
            pnl=record.pnl,
            pnl_pct=record.pnl_pct,
            reason=exit_reason,
            duration_min=record.duration_minutes,
        )

        return record

    def get_position(self, symbol: str) -> Position | None:
        return self.positions.get(symbol)

    def update_trailing_stop(self, symbol: str, new_trailing: float) -> None:
        """Met à jour le trailing stop d'une position."""
        pos = self.positions.get(symbol)
        if pos is None:
            return

        if pos.side == "LONG":
            if pos.trailing_stop is None or new_trailing > pos.trailing_stop:
                pos.trailing_stop = new_trailing
        elif pos.side == "SHORT":
            if pos.trailing_stop is None or new_trailing < pos.trailing_stop:
                pos.trailing_stop = new_trailing

    def get_total_unrealized_pnl(self, prices: dict[str, float]) -> float:
        """PnL total non réalisé sur toutes les positions."""
        total = 0.0
        for symbol, pos in self.positions.items():
            price = prices.get(symbol)
            if price:
                total += pos.unrealized_pnl(price)
        return round(total, 4)

    def get_stats(self) -> dict:
        """Statistiques de performance."""
        if not self.trade_history:
            return {
                "total_trades": 0,
                "wins": 0,
                "losses": 0,
                "win_rate": 0.0,
                "total_pnl": 0.0,
                "avg_pnl": 0.0,
                "best_trade": 0.0,
                "worst_trade": 0.0,
            }

        wins = [t for t in self.trade_history if t.pnl > 0]
        losses = [t for t in self.trade_history if t.pnl <= 0]
        total_pnl = sum(t.pnl for t in self.trade_history)

        return {
            "total_trades": len(self.trade_history),
            "wins": len(wins),
            "losses": len(losses),
            "win_rate": round(len(wins) / len(self.trade_history) * 100, 1),
            "total_pnl": round(total_pnl, 2),
            "avg_pnl": round(total_pnl / len(self.trade_history), 2),
            "best_trade": max(t.pnl for t in self.trade_history),
            "worst_trade": min(t.pnl for t in self.trade_history),
        }
