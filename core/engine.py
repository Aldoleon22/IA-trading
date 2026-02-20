from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from analysis.llm_client import LLMClient
from analysis.prompt_builder import PromptBuilder
from analysis.response_parser import ResponseParser
from analysis.signal import TradingSignal
from config.settings import BotSettings
from config.trading_pairs import get_pair_config
from data.candle_store import CandleStore
from data.market_data import MarketDataClient
from execution.order_manager import OrderManager
from execution.paper_trader import PaperTrader
from execution.position_tracker import PositionTracker
from indicators.multi_timeframe import MultiTimeframeAnalyzer
from risk.risk_manager import RiskManager
from risk.stop_loss import StopLossCalculator
from utils.logger import get_logger

logger = get_logger(__name__)

# Intervalle en minutes pour chaque timeframe
TF_INTERVALS = {
    "5m": 5,
    "15m": 15,
    "1h": 60,
    "4h": 240,
}


class TradingEngine:
    """Orchestrateur principal. Connecte tous les composants et gère les boucles."""

    def __init__(self, settings: BotSettings) -> None:
        self.settings = settings

        # Data
        self.market_data = MarketDataClient(settings)
        self.candle_store = CandleStore()

        # Analysis - utilise le profile d'indicateurs actif
        self.mtf_analyzer = MultiTimeframeAnalyzer(settings.active_indicators)
        self.prompt_builder = PromptBuilder()
        self.llm_client = LLMClient(
            provider=settings.llm_provider,
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            temperature=settings.llm_temperature,
            timeout=settings.llm_timeout_seconds,
        )
        self.response_parser = ResponseParser()
        self.sl_calculator = StopLossCalculator()

        # Execution
        self.position_tracker = PositionTracker()

        if settings.mode == "paper":
            self.executor = PaperTrader(
                initial_balance=settings.paper_initial_balance,
                position_tracker=self.position_tracker,
            )
        else:
            self.executor = OrderManager(
                market_data=self.market_data,
                position_tracker=self.position_tracker,
            )

        # Risk
        self.risk_manager = RiskManager(settings, self.position_tracker)

        # State
        self._last_signals: dict[str, TradingSignal | None] = {}
        self._running = False
        self._scheduler: AsyncIOScheduler | None = None
        self._scheduler_started = False

        # Dashboard callback (set by terminal_ui)
        self.on_update: callable | None = None

        # Semaphore pour limiter les appels LLM concurrents
        self._llm_semaphore = asyncio.Semaphore(
            settings.max_concurrent_llm_requests
        )

    async def start(self) -> None:
        """Démarre le moteur de trading.

        1. Vérifie la connexion à Ollama
        2. Charge les données historiques
        3. Lance le scheduler
        4. Lance la première analyse en arrière-plan (non bloquant)
        """
        logger.info(
            "engine_starting",
            mode=self.settings.mode,
            pairs=self.settings.trading_pairs,
            timeframes=self.settings.timeframes,
        )

        # Vérifier que le LLM est disponible
        if not await self.llm_client.is_available():
            provider_name = self.settings.llm_provider.upper()
            logger.error(
                "llm_not_available",
                provider=self.settings.llm_provider,
                url=self.settings.llm_base_url,
                model=self.settings.llm_model,
            )

            if self.settings.llm_provider == "lmstudio":
                raise RuntimeError(
                    f"LM Studio non disponible sur {self.settings.llm_base_url}.\n"
                    f"Installez et lancez LM Studio, puis chargez un modèle.\n"
                    f"Consultez le guide : GUIDE_LMSTUDIO.md"
                )
            else:
                raise RuntimeError(
                    f"{provider_name} non disponible ou modèle '{self.settings.llm_model}' "
                    f"non trouvé. Vérifiez que {provider_name} est lancé avec le bon modèle."
                )

        # Warmup : charger les données historiques
        await self._warmup()

        # Scheduler
        self._scheduler = AsyncIOScheduler()
        self._running = True

        for tf in self.settings.timeframes:
            interval = TF_INTERVALS.get(tf, 5)
            self._scheduler.add_job(
                self._analyze_all_pairs,
                "interval",
                minutes=interval,
                args=[tf],
                id=f"analysis_{tf}",
            )

        # Monitoring des positions (SL/TP) toutes les 30s
        self._scheduler.add_job(
            self._monitor_positions,
            "interval",
            seconds=30,
            id="monitor",
        )

        self._scheduler.start()
        self._scheduler_started = True

        # Lancer la première analyse en tâche de fond (NON bloquant)
        logger.info("running_initial_analysis_background")
        asyncio.create_task(self._initial_analysis())

        logger.info("engine_started")

    async def _initial_analysis(self) -> None:
        """Première analyse lancée en arrière-plan."""
        try:
            await self._analyze_all_pairs(self.settings.primary_timeframe)
        except Exception as e:
            logger.error("initial_analysis_error", error=str(e))

    async def stop(self) -> None:
        """Arrête le moteur proprement."""
        self._running = False
        if self._scheduler and self._scheduler_started:
            try:
                self._scheduler.shutdown(wait=False)
            except Exception:
                pass
            self._scheduler_started = False
        logger.info("engine_stopped")

    async def _warmup(self) -> None:
        """Charge les données historiques pour toutes les paires et timeframes."""
        logger.info("warmup_starting")
        for symbol in self.settings.trading_pairs:
            for tf in self.settings.timeframes:
                try:
                    df = self.market_data.fetch_ohlcv(symbol, tf)
                    self.candle_store.update(symbol, tf, df)
                    logger.debug(
                        "warmup_loaded",
                        symbol=symbol,
                        tf=tf,
                        candles=len(df),
                    )
                except Exception as e:
                    logger.warning(
                        "warmup_failed",
                        symbol=symbol,
                        tf=tf,
                        error=str(e),
                    )
            # Rate limit
            await asyncio.sleep(0.5)
        logger.info("warmup_complete")

    async def _analyze_all_pairs(self, trigger_timeframe: str) -> None:
        """Analyse toutes les paires pour un timeframe donné.

        Si enable_parallel_analysis=True, analyse plusieurs cryptos en parallèle.
        Sinon, analyse séquentielle (legacy mode).
        """
        if not self._running:
            return

        logger.info("analysis_cycle_start", trigger_tf=trigger_timeframe)

        if self.settings.enable_parallel_analysis:
            # Mode parallèle : analyse plusieurs cryptos simultanément
            await self._analyze_all_pairs_parallel(trigger_timeframe)
        else:
            # Mode séquentiel : ancienne méthode
            await self._analyze_all_pairs_sequential(trigger_timeframe)

        logger.info("analysis_cycle_complete", trigger_tf=trigger_timeframe)
        self._notify_update()

    async def _analyze_all_pairs_sequential(
        self, trigger_timeframe: str
    ) -> None:
        """Analyse séquentielle (ancienne méthode, legacy)."""
        for symbol in self.settings.trading_pairs:
            if not self._running:
                break
            try:
                await self._analyze_pair(symbol, trigger_timeframe)
            except Exception as e:
                logger.error(
                    "analysis_failed",
                    symbol=symbol,
                    error=str(e),
                )
            # Rate limit entre les paires
            await asyncio.sleep(1)

    async def _analyze_all_pairs_parallel(self, trigger_timeframe: str) -> None:
        """Analyse parallèle optimisée pour gérer beaucoup de cryptos.

        Utilise asyncio.gather() avec max_concurrent_analyses pour limiter
        le nombre d'analyses simultanées et éviter la surcharge.
        """
        # Créer les tâches d'analyse pour toutes les paires
        tasks = []
        for symbol in self.settings.trading_pairs:
            if not self._running:
                break
            task = self._analyze_pair_safe(symbol, trigger_timeframe)
            tasks.append(task)

        # Lancer toutes les analyses en parallèle
        # asyncio.gather() respecte le semaphore LLM automatiquement
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _analyze_pair_safe(
        self, symbol: str, trigger_timeframe: str
    ) -> None:
        """Wrapper safe pour _analyze_pair qui catch les exceptions."""
        try:
            await self._analyze_pair(symbol, trigger_timeframe)
        except Exception as e:
            logger.error(
                "analysis_failed",
                symbol=symbol,
                error=str(e),
                error_type=type(e).__name__,
            )

    async def _analyze_pair(self, symbol: str, trigger_timeframe: str) -> None:
        """Pipeline complet d'analyse pour une paire."""

        # 1. Mise à jour des données pour tous les timeframes
        for tf in self.settings.timeframes:
            try:
                df = self.market_data.fetch_ohlcv(symbol, tf)
                self.candle_store.update(symbol, tf, df)
            except Exception as e:
                logger.warning(
                    "fetch_failed", symbol=symbol, tf=tf, error=str(e)
                )

        # 2. Récupérer le funding rate et le volume 24h
        funding_rate = self.market_data.fetch_funding_rate(symbol)
        volume_24h = 0.0
        try:
            ticker = self.market_data.fetch_ticker(symbol)
            volume_24h = float(ticker.get("quoteVolume", 0) or 0)
        except Exception:
            pass

        # 2b. Vérification liquidité (volume 24h)
        if not self._check_volume(symbol, volume_24h):
            return

        # 3. Agrégation multi-timeframe
        context = self.mtf_analyzer.aggregate(
            symbol=symbol,
            candle_store=self.candle_store,
            timeframes=self.settings.timeframes,
            funding_rate=funding_rate,
            volume_24h=volume_24h,
        )

        if context is None:
            logger.info("no_context", symbol=symbol)
            return

        # 4. Construire le prompt et interroger le LLM
        prompt = self.prompt_builder.build_user_prompt(context)
        signal = await self._get_llm_signal(prompt, symbol)

        self._last_signals[symbol] = signal
        self._notify_update()

        if signal is None or not signal.is_tradeable:
            logger.info(
                "no_trade_signal",
                symbol=symbol,
                action=signal.action if signal else "PARSE_FAIL",
                confidence=signal.confidence if signal else 0,
            )
            return

        # 5. Risk check
        balance = self.executor.get_balance()
        validated = self.risk_manager.evaluate(signal, balance)

        if validated is None:
            return

        # 6. Exécuter
        current_price = context["current_price"]
        self.executor.open_position(validated, current_price)

    async def _get_llm_signal(
        self, prompt: str, symbol: str
    ) -> TradingSignal | None:
        """Interroge le LLM avec retry en cas d'échec de parsing.

        Utilise un semaphore pour limiter le nombre d'appels LLM concurrents
        et éviter de surcharger le serveur LM Studio.
        """
        for attempt in range(1 + self.settings.llm_max_retries):
            try:
                # Utiliser le semaphore pour limiter les appels concurrents
                async with self._llm_semaphore:
                    raw = await self.llm_client.generate(
                        prompt if attempt == 0
                        else self.prompt_builder.build_retry_prompt(
                            prompt, "Invalid JSON"
                        ),
                        PromptBuilder.SYSTEM_PROMPT,
                    )
                signal = self.response_parser.parse(raw, symbol)
                if signal is not None:
                    logger.info(
                        "llm_signal_parsed",
                        symbol=symbol,
                        action=signal.action,
                        confidence=signal.confidence,
                    )
                    return signal
                logger.warning(
                    "llm_parse_retry",
                    symbol=symbol,
                    attempt=attempt + 1,
                )
            except Exception as e:
                logger.error(
                    "llm_call_failed",
                    symbol=symbol,
                    attempt=attempt + 1,
                    error_type=type(e).__name__,
                    error=str(e) or "unknown",
                )

        # Échec total → NO_TRADE
        return TradingSignal(
            symbol=symbol,
            action="NO_TRADE",
            confidence=0.0,
            reasoning="LLM analysis failed after retries",
        )

    async def _monitor_positions(self) -> None:
        """Vérifie les SL/TP et le trailing stop pour toutes les positions ouvertes."""
        if not self._running:
            return

        symbols_with_positions = list(self.position_tracker.positions.keys())
        if not symbols_with_positions:
            return

        current_prices: dict[str, float] = {}

        for symbol in symbols_with_positions:
            try:
                ticker = self.market_data.fetch_ticker(symbol)
                price = float(ticker.get("last", 0))
                current_prices[symbol] = price

                # Paper trader : vérifier SL/TP
                if isinstance(self.executor, PaperTrader):
                    record = self.executor.check_sl_tp(symbol, price)
                    if record and record.pnl < 0:
                        self.risk_manager.register_loss(symbol)

                # Trailing stop
                if self.settings.trailing_stop_enabled:
                    self._update_trailing_stop(symbol, price)

            except Exception as e:
                logger.warning(
                    "monitor_error", symbol=symbol, error=str(e)
                )

        # Vérification drawdown globale
        if current_prices:
            equity = self.executor.get_equity(current_prices)
            self.risk_manager.check_drawdown(equity)

        self._notify_update()

    def _check_volume(self, symbol: str, volume_24h: float) -> bool:
        """Vérifie que le volume 24h est dans les limites configurées.

        Utilise la config par paire si définie, sinon les paramètres globaux.
        Retourne True si le volume est acceptable, False sinon.
        """
        pair_cfg = get_pair_config(symbol)

        # Min volume : priorité paire > global
        min_vol = pair_cfg.min_volume_24h_usdt or self.settings.min_volume_24h_usdt
        if min_vol > 0 and volume_24h < min_vol:
            logger.info(
                "signal_skipped_low_volume",
                symbol=symbol,
                volume_24h=round(volume_24h, 0),
                min_required=min_vol,
            )
            return False

        # Max volume : priorité paire > global
        max_vol = pair_cfg.max_volume_24h_usdt or self.settings.max_volume_24h_usdt
        if max_vol > 0 and volume_24h > max_vol:
            logger.info(
                "signal_skipped_high_volume",
                symbol=symbol,
                volume_24h=round(volume_24h, 0),
                max_allowed=max_vol,
            )
            return False

        return True

    def _update_trailing_stop(self, symbol: str, current_price: float) -> None:
        """Met à jour le trailing stop basé sur l'ATR."""
        position = self.position_tracker.get_position(symbol)
        if position is None:
            return

        # Récupérer l'ATR du timeframe primaire
        df = self.candle_store.get(symbol, self.settings.primary_timeframe)
        if df is None or df.empty:
            return

        # Utiliser le nom de colonne dynamique basé sur le profile actif
        atr_col = self.mtf_analyzer.analyzer.get_atr_column()
        if atr_col not in df.columns:
            return

        atr = float(df[atr_col].iloc[-1])
        if atr == 0:
            return

        new_trailing = self.sl_calculator.calculate_trailing_stop(
            action=position.side,
            current_price=current_price,
            atr=atr,
            trailing_multiplier=self.settings.trailing_stop_atr_multiplier,
        )

        self.position_tracker.update_trailing_stop(symbol, new_trailing)

    def _notify_update(self) -> None:
        """Notifie le dashboard d'une mise à jour."""
        if self.on_update:
            self.on_update()

    # --- Propriétés pour le dashboard ---

    @property
    def last_signals(self) -> dict[str, TradingSignal | None]:
        return self._last_signals

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_halted(self) -> bool:
        return self.risk_manager.halted
