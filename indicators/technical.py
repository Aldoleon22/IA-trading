from __future__ import annotations

import pandas as pd
import pandas_ta as ta

from config.settings import IndicatorProfile
from utils.logger import get_logger

logger = get_logger(__name__)


class TechnicalAnalyzer:
    """Calcule et résume les indicateurs techniques avec paramètres configurables.

    Cette classe utilise un IndicatorProfile pour déterminer quels indicateurs
    calculer et avec quels paramètres. Elle maintient un mapping dynamique entre
    les noms logiques (ex: "rsi") et les noms de colonnes réels (ex: "RSI_14").

    Attributes:
        profile: Profile d'indicateurs contenant les paramètres
        _column_map: Mapping des noms logiques vers les noms de colonnes pandas-ta
    """

    def __init__(self, profile: IndicatorProfile):
        """Initialise l'analyzer avec un profile d'indicateurs.

        Args:
            profile: Profile contenant les paramètres d'indicateurs à utiliser
        """
        self.profile = profile
        self._column_map = self._build_column_map()

    def _build_column_map(self) -> dict[str, str]:
        """Construit le mapping nom logique → nom de colonne pandas-ta.

        Retourne un dictionnaire qui permet d'accéder aux colonnes d'indicateurs
        de manière abstraite, sans dépendre des paramètres spécifiques.

        Returns:
            Dict mappant les noms logiques vers les noms de colonnes réels.
            Exemple: {"rsi": "RSI_14", "macd_value": "MACD_12_26_9", ...}
        """
        col_map = {}

        # RSI
        if self.profile.rsi_enabled:
            col_map["rsi"] = f"RSI_{self.profile.rsi_length}"

        # MACD
        if self.profile.macd_enabled:
            macd_key = f"{self.profile.macd_fast}_{self.profile.macd_slow}_{self.profile.macd_signal}"
            col_map["macd_value"] = f"MACD_{macd_key}"
            col_map["macd_signal"] = f"MACDs_{macd_key}"
            col_map["macd_histogram"] = f"MACDh_{macd_key}"

        # Bollinger Bands
        if self.profile.bb_enabled:
            bb_key = f"{self.profile.bb_length}_{self.profile.bb_std}"
            col_map["bb_upper"] = f"BBU_{bb_key}"
            col_map["bb_middle"] = f"BBM_{bb_key}"
            col_map["bb_lower"] = f"BBL_{bb_key}"

        # ATR
        if self.profile.atr_enabled:
            col_map["atr"] = f"ATRr_{self.profile.atr_length}"

        # EMA - mapping par index ET par période
        if self.profile.ema_enabled:
            for i, period in enumerate(self.profile.ema_periods):
                col_map[f"ema_{i}"] = f"EMA_{period}"
                col_map[f"ema_period_{period}"] = f"EMA_{period}"

        # Volume SMA
        if self.profile.volume_sma_enabled:
            col_map["volume_sma"] = f"VOL_SMA_{self.profile.volume_sma_window}"

        return col_map

    def get_atr_column(self) -> str:
        """Retourne le nom de la colonne ATR pour le profile actuel.

        Returns:
            Nom de la colonne ATR (ex: "ATRr_14")
        """
        return self._column_map.get("atr", f"ATRr_{self.profile.atr_length}")

    def compute_all(self, df: pd.DataFrame) -> pd.DataFrame:
        """Ajoute les colonnes d'indicateurs au DataFrame via pandas-ta.

        Utilise les paramètres du profile pour calculer les indicateurs.

        Args:
            df: DataFrame OHLCV à enrichir

        Returns:
            DataFrame avec colonnes d'indicateurs ajoutées
        """
        if df is None or len(df) < self.profile.min_candles:
            return df

        # RSI
        if self.profile.rsi_enabled:
            df.ta.rsi(length=self.profile.rsi_length, append=True)

        # MACD
        if self.profile.macd_enabled:
            df.ta.macd(
                fast=self.profile.macd_fast,
                slow=self.profile.macd_slow,
                signal=self.profile.macd_signal,
                append=True,
            )

        # Bollinger Bands
        if self.profile.bb_enabled:
            df.ta.bbands(
                length=self.profile.bb_length,
                std=self.profile.bb_std,
                append=True,
            )

        # EMA
        if self.profile.ema_enabled:
            for period in self.profile.ema_periods:
                df.ta.ema(length=period, append=True)

        # ATR
        if self.profile.atr_enabled:
            df.ta.atr(length=self.profile.atr_length, append=True)

        # Volume SMA
        if self.profile.volume_sma_enabled:
            df[f"VOL_SMA_{self.profile.volume_sma_window}"] = (
                df["volume"].rolling(window=self.profile.volume_sma_window).mean()
            )

        return df

    def summarize(self, df: pd.DataFrame) -> dict | None:
        """Extrait les dernières valeurs d'indicateurs dans un dict pour le LLM.

        Utilise le column_map pour accéder aux colonnes de manière abstraite,
        indépendamment des paramètres spécifiques du profile.

        Args:
            df: DataFrame avec indicateurs calculés

        Returns:
            Dict avec les valeurs d'indicateurs ou None si données insuffisantes
        """
        if df is None or len(df) < self.profile.min_candles:
            return None

        latest = df.iloc[-1]
        prev = df.iloc[-2] if len(df) >= 2 else latest

        def safe_float(val, decimals: int = 4) -> float | None:
            try:
                v = float(val)
                if pd.isna(v):
                    return None
                return round(v, decimals)
            except (TypeError, ValueError):
                return None

        price = safe_float(latest["close"], 2)
        if price is None:
            return None

        result = {"price": price}

        # RSI
        if "rsi" in self._column_map:
            result["rsi"] = safe_float(latest.get(self._column_map["rsi"]), 2)

        # MACD
        if "macd_value" in self._column_map:
            result["macd_value"] = safe_float(latest.get(self._column_map["macd_value"]))
            result["macd_signal"] = safe_float(latest.get(self._column_map["macd_signal"]))
            result["macd_histogram"] = safe_float(latest.get(self._column_map["macd_histogram"]))

        # Bollinger Bands avec position
        if "bb_upper" in self._column_map:
            bb_upper = safe_float(latest.get(self._column_map["bb_upper"]))
            bb_lower = safe_float(latest.get(self._column_map["bb_lower"]))
            bb_position = None
            if bb_upper and bb_lower and bb_upper != bb_lower:
                bb_position = round((price - bb_lower) / (bb_upper - bb_lower), 3)

            result["bb_upper"] = bb_upper
            result["bb_middle"] = safe_float(latest.get(self._column_map["bb_middle"]), 2)
            result["bb_lower"] = bb_lower
            result["bb_position"] = bb_position

        # EMA avec trend
        ema_values = []
        for i in range(len(self.profile.ema_periods)):
            col_key = f"ema_{i}"
            if col_key in self._column_map:
                ema_val = safe_float(latest.get(self._column_map[col_key]), 2)
                result[f"ema_{self.profile.ema_periods[i]}"] = ema_val
                if ema_val is not None:
                    ema_values.append(ema_val)

        result["trend_emas"] = _determine_trend_from_list(ema_values)

        # ATR
        if "atr" in self._column_map:
            result["atr"] = safe_float(latest.get(self._column_map["atr"]))

        # Volume ratio
        vol = safe_float(latest["volume"])
        if "volume_sma" in self._column_map:
            vol_sma = safe_float(latest.get(self._column_map["volume_sma"]))
            if vol and vol_sma and vol_sma > 0:
                result["volume_ratio"] = round(vol / vol_sma, 2)

        # Price change
        prev_close = safe_float(prev["close"], 2)
        if price and prev_close and prev_close != 0:
            result["price_change_pct"] = round((price - prev_close) / prev_close * 100, 3)

        # Recent candles (utilise profile.recent_candles_window)
        recent_changes = []
        window = self.profile.recent_candles_window
        for i in range(-window, 0):
            if abs(i) < len(df) and abs(i) + 1 < len(df):
                c = float(df.iloc[i]["close"])
                p = float(df.iloc[i - 1]["close"])
                if p != 0:
                    recent_changes.append(round((c - p) / p * 100, 2))

        result["recent_candles_pct"] = recent_changes

        return result


def _determine_trend_from_list(ema_values: list[float]) -> str:
    """Détermine la tendance basée sur l'alignement des EMA.

    Args:
        ema_values: Liste de valeurs EMA (ex: [ema_9, ema_21, ema_50, ema_200])

    Returns:
        Tendance: "bullish", "bearish", "mixed", ou "undefined"
    """
    if len(ema_values) < 3:
        return "undefined"

    # Toutes les EMA sont en ordre décroissant = bullish (prix > EMAs courtes > EMAs longues)
    is_bullish = all(ema_values[i] >= ema_values[i + 1] for i in range(len(ema_values) - 1))
    # Toutes les EMA sont en ordre croissant = bearish (prix < EMAs courtes < EMAs longues)
    is_bearish = all(ema_values[i] <= ema_values[i + 1] for i in range(len(ema_values) - 1))

    if is_bullish:
        return "bullish"
    elif is_bearish:
        return "bearish"
    else:
        return "mixed"
