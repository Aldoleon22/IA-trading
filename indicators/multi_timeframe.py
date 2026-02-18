from __future__ import annotations

from config.settings import IndicatorProfile
from data.candle_store import CandleStore
from indicators.technical import TechnicalAnalyzer
from utils.logger import get_logger

logger = get_logger(__name__)


class MultiTimeframeAnalyzer:
    """Agrège les indicateurs techniques sur plusieurs timeframes pour une paire.

    Utilise un IndicatorProfile pour calculer les indicateurs de manière cohérente
    sur tous les timeframes.

    Attributes:
        analyzer: Instance de TechnicalAnalyzer avec le profile configuré
        profile: Profile d'indicateurs utilisé
    """

    def __init__(self, indicator_profile: IndicatorProfile) -> None:
        """Initialise l'analyzer multi-timeframe.

        Args:
            indicator_profile: Profile d'indicateurs à utiliser pour tous les TFs
        """
        self.profile = indicator_profile
        self.analyzer = TechnicalAnalyzer(indicator_profile)

    def aggregate(
        self,
        symbol: str,
        candle_store: CandleStore,
        timeframes: list[str],
        funding_rate: float = 0.0,
        volume_24h: float = 0.0,
    ) -> dict | None:
        """Construit le contexte marché complet pour une paire.

        Retourne un dict avec :
        - symbol, current_price
        - timeframes: {tf: {indicators...}}
        - overall_trend, trend_alignment_score
        - funding_rate, volume_24h_usdt
        """
        tf_data: dict[str, dict] = {}
        current_price = None

        for tf in timeframes:
            df = candle_store.get(symbol, tf)
            if df is None or df.empty:
                continue

            # Calcul des indicateurs
            self.analyzer.compute_all(df)
            summary = self.analyzer.summarize(df)
            if summary is None:
                continue

            tf_data[tf] = summary
            if current_price is None:
                current_price = summary["price"]

        if not tf_data or current_price is None:
            logger.warning("insufficient_data", symbol=symbol)
            return None

        # Consensus de tendance
        trends = [d.get("trend_emas", "undefined") for d in tf_data.values()]
        overall_trend, alignment_score = _compute_trend_consensus(trends)

        return {
            "symbol": symbol,
            "current_price": current_price,
            "timeframes": tf_data,
            "overall_trend": overall_trend,
            "trend_alignment_score": alignment_score,
            "funding_rate": funding_rate,
            "volume_24h_usdt": volume_24h,
        }


def _compute_trend_consensus(trends: list[str]) -> tuple[str, float]:
    """Calcule le consensus de tendance et le score d'alignement.

    Retourne (trend, score) où score est entre 0.0 et 1.0.
    """
    if not trends:
        return "undefined", 0.0

    valid = [t for t in trends if t != "undefined"]
    if not valid:
        return "undefined", 0.0

    bullish_count = sum(1 for t in valid if t == "bullish")
    bearish_count = sum(1 for t in valid if t == "bearish")
    total = len(valid)

    if bullish_count > bearish_count:
        return "bullish", round(bullish_count / total, 2)
    elif bearish_count > bullish_count:
        return "bearish", round(bearish_count / total, 2)
    else:
        return "mixed", round(max(bullish_count, bearish_count) / total, 2)
