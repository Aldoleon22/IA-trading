from __future__ import annotations

import pandas as pd

from utils.logger import get_logger

logger = get_logger(__name__)


class CandleStore:
    """Cache in-memory des DataFrames OHLCV par (symbole, timeframe).

    Gère les mises à jour incrémentales pour éviter des appels API redondants.
    """

    def __init__(self, max_candles: int = 500) -> None:
        self._store: dict[tuple[str, str], pd.DataFrame] = {}
        self._max_candles = max_candles

    def update(
        self, symbol: str, timeframe: str, new_candles: pd.DataFrame
    ) -> pd.DataFrame:
        """Fusionne les nouvelles bougies avec le cache existant.

        Déduplique par index (timestamp) et garde les N dernières lignes.
        """
        key = (symbol, timeframe)
        existing = self._store.get(key)

        if existing is not None and not existing.empty:
            combined = pd.concat([existing, new_candles])
            combined = combined[~combined.index.duplicated(keep="last")]
            combined.sort_index(inplace=True)
            combined = combined.tail(self._max_candles)
        else:
            combined = new_candles.tail(self._max_candles).copy()

        self._store[key] = combined
        return combined

    def get(self, symbol: str, timeframe: str) -> pd.DataFrame | None:
        """Retourne le DataFrame caché, ou None."""
        return self._store.get((symbol, timeframe))

    def get_latest_price(self, symbol: str) -> float | None:
        """Retourne le dernier prix connu (close) toutes TF confondues."""
        for tf in ["5m", "15m", "1h", "4h"]:
            df = self.get(symbol, tf)
            if df is not None and not df.empty:
                return float(df["close"].iloc[-1])
        return None

    def has_data(self, symbol: str, timeframe: str) -> bool:
        """Vérifie si des données existent pour cette paire/TF."""
        df = self._store.get((symbol, timeframe))
        return df is not None and not df.empty

    def clear(self, symbol: str | None = None) -> None:
        """Vide le cache. Si symbol est fourni, ne vide que cette paire."""
        if symbol is None:
            self._store.clear()
        else:
            keys_to_remove = [k for k in self._store if k[0] == symbol]
            for k in keys_to_remove:
                del self._store[k]
