from __future__ import annotations

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from typing import Literal, Any


class IndicatorProfile(BaseModel):
    """Profile d'indicateurs techniques avec paramètres configurables.

    Permet de définir différentes stratégies d'indicateurs (default, aggressive, conservative)
    sans modifier le code. Les paramètres sont utilisés par TechnicalAnalyzer pour calculer
    les indicateurs avec les bonnes périodes.

    Attributes:
        name: Nom du profile (ex: "default", "aggressive", "conservative")
        min_candles: Nombre minimum de bougies requises pour calculer les indicateurs

        rsi_enabled: Activer l'indicateur RSI
        rsi_length: Période du RSI (défaut: 14)

        macd_enabled: Activer l'indicateur MACD
        macd_fast: Période rapide du MACD (défaut: 12)
        macd_slow: Période lente du MACD (défaut: 26)
        macd_signal: Période de la ligne de signal (défaut: 9)

        bb_enabled: Activer les Bollinger Bands
        bb_length: Période des Bollinger Bands (défaut: 20)
        bb_std: Nombre d'écarts-types (défaut: 2.0)

        ema_enabled: Activer les EMAs
        ema_periods: Liste des périodes EMA (défaut: [9, 21, 50, 200])

        atr_enabled: Activer l'ATR (Average True Range)
        atr_length: Période de l'ATR (défaut: 14)

        volume_sma_enabled: Activer le SMA du volume
        volume_sma_window: Fenêtre du SMA du volume (défaut: 20)

        recent_candles_window: Nombre de bougies récentes à analyser (défaut: 5)
    """
    name: str
    min_candles: int = 50

    # RSI
    rsi_enabled: bool = True
    rsi_length: int = 14

    # MACD
    macd_enabled: bool = True
    macd_fast: int = 12
    macd_slow: int = 26
    macd_signal: int = 9

    # Bollinger Bands
    bb_enabled: bool = True
    bb_length: int = 20
    bb_std: float = 2.0

    # EMA
    ema_enabled: bool = True
    ema_periods: list[int] = [9, 21, 50, 200]

    # ATR
    atr_enabled: bool = True
    atr_length: int = 14

    # Volume
    volume_sma_enabled: bool = True
    volume_sma_window: int = 20

    # Autres
    recent_candles_window: int = 5


class BotSettings(BaseSettings):
    """Configuration centrale du bot. Charge les valeurs depuis .env."""

    # --- Exchange ---
    binance_api_key: str = Field(default="", alias="BINANCE_API_KEY")
    binance_api_secret: str = Field(default="", alias="BINANCE_API_SECRET")
    binance_testnet: bool = Field(default=True, alias="BINANCE_TESTNET")

    # --- Mode ---
    mode: Literal["paper", "live"] = "paper"

    # --- Paires et timeframes ---
    trading_pairs: list[str] = [
        # Top market cap
        "BTC/USDT:USDT",
        "ETH/USDT:USDT",
        "BNB/USDT:USDT",
        "SOL/USDT:USDT",
        "XRP/USDT:USDT",
        "ADA/USDT:USDT",
        # Autres majors
        "DOGE/USDT:USDT",
        "AVAX/USDT:USDT",
        "DOT/USDT:USDT",
        # DeFi
        "UNI/USDT:USDT",
        "LINK/USDT:USDT",
        # Layer 1/2
        "ATOM/USDT:USDT",
        "ARB/USDT:USDT",
        "OP/USDT:USDT",
        # Ajoutez plus de cryptos ici si besoin
        # Total: 15 cryptos (bon début pour l'analyse parallèle)
    ]
    timeframes: list[str] = ["5m", "15m", "1h", "4h"]
    primary_timeframe: str = "5m"

    # --- Risk Management ---
    # CONFIGURATION AGGRESSIVE - Gains/Pertes Rapides
    max_risk_per_trade_pct: float = 0.5  # 3% par trade (était 1%)
    max_total_exposure_pct: float = 10.0  # 40% exposition totale (était 15%)
    max_concurrent_positions: int = 2  # 8 positions simultanées (était 4)
    # Max drawdown avant arrêt du bot
    # Paper trading : 100% (désactivé) pour continuer à tester
    # Live trading : 5-15% pour protéger le capital
    max_drawdown_pct: float = 15.0
    default_leverage: int = 2  # Levier x8 (était x3)
    max_leverage: int = 10
    max_same_direction: int = 6  # 6 positions dans la même direction (était 3)
    # Cooldown après une perte (0 = désactivé)
    cooldown_after_loss_minutes: int = 0
    # Filtre liquidité : volume 24h minimum/maximum (USDT). 0 = désactivé
    min_volume_24h_usdt: float = 50_000_000  # 50M USDT minimum
    max_volume_24h_usdt: float = 0  # 0 = pas de max
    min_risk_reward_ratio: float = 1.2  # Ratio 1:1.2 minimum (était 1.5)
    min_confidence: float = 0.55  # Prend plus de trades (était 0.65)

    # --- Stop-loss / Take-profit ---
    # CONFIGURATION AGGRESSIVE - Sorties Rapides
    sl_atr_multiplier: float = 1.0  # SL plus serré (était 1.5)
    tp_atr_multiplier: float = 1.5  # TP plus proche (était 3.0)
    trailing_stop_enabled: bool = True
    trailing_stop_atr_multiplier: float = 1.2  # Trailing stop serré (était 2.0)

    # --- LLM (Ollama / LM Studio) ---
    llm_provider: Literal["ollama", "lmstudio"] = Field(
        default="ollama", alias="LLM_PROVIDER"
    )
    ollama_base_url: str = Field(
        default="http://localhost:11434", alias="OLLAMA_BASE_URL"
    )
    lmstudio_base_url: str = Field(
        default="http://localhost:1234", alias="LMSTUDIO_BASE_URL"
    )
    ollama_model: str = Field(default="mistral", alias="OLLAMA_MODEL")
    lmstudio_model: str = Field(
        default="local-model", alias="LMSTUDIO_MODEL"
    )  # Le nom du modèle dans LM Studio
    llm_temperature: float = Field(default=0.1, alias="LLM_TEMPERATURE")
    llm_timeout_seconds: int = Field(default=120, alias="LLM_TIMEOUT_SECONDS")
    llm_max_retries: int = 1

    # --- Performance / Parallélisme ---
    max_concurrent_llm_requests: int = Field(
        default=3, alias="MAX_CONCURRENT_LLM_REQUESTS"
    )  # Nombre max d'appels LLM en parallèle
    max_concurrent_analyses: int = Field(
        default=6, alias="MAX_CONCURRENT_ANALYSES"
    )  # Nombre max d'analyses de cryptos en parallèle
    enable_parallel_analysis: bool = Field(
        default=True, alias="ENABLE_PARALLEL_ANALYSIS"
    )  # Activer l'analyse parallèle

    @property
    def llm_base_url(self) -> str:
        """Retourne l'URL de base selon le provider."""
        return (
            self.lmstudio_base_url
            if self.llm_provider == "lmstudio"
            else self.ollama_base_url
        )

    @property
    def llm_model(self) -> str:
        """Retourne le nom du modèle selon le provider."""
        return (
            self.lmstudio_model
            if self.llm_provider == "lmstudio"
            else self.ollama_model
        )

    # --- Dashboard ---
    dashboard_refresh_seconds: float = 2.0

    # --- Logging ---
    log_level: str = "INFO"
    log_file: str = "logs/bot.log"

    # --- Paper trading ---
    paper_initial_balance: float = 10000.0

    # --- Candles ---
    candle_limit: int = 200

    # --- Indicator Profiles ---
    indicator_profile: str = Field(default="default", alias="INDICATOR_PROFILE")

    indicator_profiles: dict[str, IndicatorProfile] = Field(
        default_factory=lambda: {
            "default": IndicatorProfile(
                name="default",
                # Utilise les valeurs par défaut (RSI=14, MACD=12/26/9, etc.)
            ),
            "aggressive": IndicatorProfile(
                name="aggressive",
                min_candles=50,
                # Indicateurs plus réactifs avec périodes courtes
                rsi_length=7,
                macd_fast=6,
                macd_slow=13,
                macd_signal=5,
                bb_length=10,
                bb_std=2.5,
                ema_periods=[5, 13, 34, 100],
                atr_length=7,
                volume_sma_window=10,
                recent_candles_window=3,
            ),
            "conservative": IndicatorProfile(
                name="conservative",
                min_candles=200,
                # Indicateurs plus lents avec périodes longues
                rsi_length=21,
                macd_fast=19,
                macd_slow=39,
                macd_signal=14,
                bb_length=30,
                bb_std=2.0,
                ema_periods=[13, 34, 89, 200],
                atr_length=21,
                volume_sma_window=30,
                recent_candles_window=10,
            ),
        }
    )

    @property
    def active_indicators(self) -> IndicatorProfile:
        """Retourne le profile d'indicateurs actuellement actif."""
        return self.indicator_profiles.get(
            self.indicator_profile,
            self.indicator_profiles["default"]
        )

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "populate_by_name": True,
    }
