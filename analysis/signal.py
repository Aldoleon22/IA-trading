from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class KeyLevels(BaseModel):
    """Niveaux de support et résistance identifiés par le LLM."""

    support: list[float] = []
    resistance: list[float] = []


class TradingSignal(BaseModel):
    """Signal de trading produit par l'analyse LLM.

    Validé par Pydantic pour garantir l'intégrité des données.
    """

    symbol: str = ""
    action: Literal["LONG", "SHORT", "NO_TRADE"]
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    entry_price: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None
    leverage_suggestion: int = Field(default=1, ge=1, le=10)
    reasoning: str = ""
    risk_reward_ratio: float | None = None
    key_levels: KeyLevels = Field(default_factory=KeyLevels)
    timeframe_alignment: str = ""
    invalidation: str = ""
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("confidence")
    @classmethod
    def round_confidence(cls, v: float) -> float:
        return round(v, 3)

    @property
    def is_tradeable(self) -> bool:
        """Vérifie si le signal est exploitable."""
        return (
            self.action != "NO_TRADE"
            and self.confidence >= 0.65
            and self.entry_price is not None
            and self.stop_loss is not None
            and self.take_profit is not None
        )

    @property
    def computed_rr_ratio(self) -> float | None:
        """Calcule le ratio risk-reward réel."""
        if not self.entry_price or not self.stop_loss or not self.take_profit:
            return None
        risk = abs(self.entry_price - self.stop_loss)
        if risk == 0:
            return None
        reward = abs(self.take_profit - self.entry_price)
        return round(reward / risk, 2)
