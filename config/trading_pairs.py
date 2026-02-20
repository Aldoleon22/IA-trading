from __future__ import annotations

from pydantic import BaseModel


class PairConfig(BaseModel):
    """Configuration spécifique par paire de trading."""

    symbol: str
    max_leverage: int = 5
    min_volume_24h_usdt: float = 50_000_000  # Override par paire (0 = utiliser global)
    max_volume_24h_usdt: float = 0  # Override par paire (0 = utiliser global)
    sl_atr_mult_override: float | None = None
    tp_atr_mult_override: float | None = None
    enabled: bool = True


PAIR_CONFIGS: dict[str, PairConfig] = {
    "BTC/USDT:USDT": PairConfig(symbol="BTC/USDT:USDT", max_leverage=5),
    "ETH/USDT:USDT": PairConfig(symbol="ETH/USDT:USDT", max_leverage=5),
    "SOL/USDT:USDT": PairConfig(symbol="SOL/USDT:USDT", max_leverage=3),
    "BNB/USDT:USDT": PairConfig(symbol="BNB/USDT:USDT", max_leverage=3),
    "XRP/USDT:USDT": PairConfig(symbol="XRP/USDT:USDT", max_leverage=3),
    "ADA/USDT:USDT": PairConfig(symbol="ADA/USDT:USDT", max_leverage=3),
}


def get_pair_config(symbol: str) -> PairConfig:
    """Retourne la config d'une paire, ou une config par défaut."""
    return PAIR_CONFIGS.get(symbol, PairConfig(symbol=symbol))
