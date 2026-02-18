from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import TYPE_CHECKING

from pydantic import BaseModel

from analysis.signal import TradingSignal
from config.settings import BotSettings
from config.trading_pairs import get_pair_config
from utils.logger import get_logger

if TYPE_CHECKING:
    from execution.position_tracker import PositionTracker

logger = get_logger(__name__)


class ValidatedOrder(BaseModel):
    """Ordre validé par le risk manager, prêt à être exécuté."""

    symbol: str
    side: str  # "LONG" or "SHORT"
    entry_price: float
    stop_loss: float
    take_profit: float
    quantity: float
    leverage: int
    margin_required: float
    risk_amount: float
    confidence: float
    reasoning: str = ""


class RiskManager:
    """Gate central de risque. Chaque signal doit passer par ici avant exécution."""

    def __init__(self, settings: BotSettings, position_tracker: PositionTracker) -> None:
        self.settings = settings
        self.tracker = position_tracker
        self.peak_balance: float = settings.paper_initial_balance
        self.halted: bool = False
        self._loss_cooldowns: dict[str, datetime] = {}

    def evaluate(
        self, signal: TradingSignal, balance: float
    ) -> ValidatedOrder | None:
        """Évalue un signal et retourne un ordre validé ou None.

        Vérifie dans l'ordre :
        1. Bot non stoppé (drawdown)
        2. Confiance >= seuil
        3. Max positions simultanées
        4. Pas déjà en position sur ce symbole
        5. Exposition totale < max
        6. Ratio risk-reward >= 1.5
        7. Cooldown après perte
        8. Levier dans les limites
        9. Max positions même direction
        10. Calcul taille position
        """
        if self.halted:
            logger.warning("bot_halted", reason="max_drawdown_reached")
            return None

        if not signal.is_tradeable:
            return None

        # 1. Confiance minimum
        if signal.confidence < self.settings.min_confidence:
            logger.info(
                "signal_rejected",
                symbol=signal.symbol,
                reason="low_confidence",
                confidence=signal.confidence,
            )
            return None

        # 2. Max positions simultanées
        open_count = self.tracker.open_count
        if open_count >= self.settings.max_concurrent_positions:
            logger.info(
                "signal_rejected",
                symbol=signal.symbol,
                reason="max_positions_reached",
                current=open_count,
            )
            return None

        # 3. Pas de doublon
        if self.tracker.has_position(signal.symbol):
            logger.info(
                "signal_rejected",
                symbol=signal.symbol,
                reason="already_in_position",
            )
            return None

        # 4. Cooldown après perte
        cooldown_until = self._loss_cooldowns.get(signal.symbol)
        if cooldown_until and datetime.now(timezone.utc) < cooldown_until:
            logger.info(
                "signal_rejected",
                symbol=signal.symbol,
                reason="loss_cooldown",
                until=cooldown_until.isoformat(),
            )
            return None

        # 5. Ratio risk-reward
        rr = signal.computed_rr_ratio
        if rr is not None and rr < self.settings.min_risk_reward_ratio:
            logger.info(
                "signal_rejected",
                symbol=signal.symbol,
                reason="low_rr_ratio",
                ratio=rr,
            )
            return None

        # 6. Levier
        pair_config = get_pair_config(signal.symbol)
        leverage = min(
            signal.leverage_suggestion,
            pair_config.max_leverage,
            self.settings.max_leverage,
        )

        # 7. Max même direction
        direction_count = self.tracker.count_by_side(signal.action)
        if direction_count >= self.settings.max_same_direction:
            logger.info(
                "signal_rejected",
                symbol=signal.symbol,
                reason="max_same_direction",
                side=signal.action,
                count=direction_count,
            )
            return None

        # 8. Calcul taille position
        position_size = self._calculate_position_size(
            balance=balance,
            entry=signal.entry_price,
            stop_loss=signal.stop_loss,
            leverage=leverage,
        )

        if position_size <= 0:
            logger.info(
                "signal_rejected",
                symbol=signal.symbol,
                reason="zero_position_size",
            )
            return None

        # 9. Vérification exposition totale
        margin_required = (position_size * signal.entry_price) / leverage
        current_exposure = self.tracker.total_margin_used
        total_exposure_pct = (
            (current_exposure + margin_required) / balance * 100
            if balance > 0
            else 100
        )

        if total_exposure_pct > self.settings.max_total_exposure_pct:
            logger.info(
                "signal_rejected",
                symbol=signal.symbol,
                reason="max_exposure",
                exposure_pct=total_exposure_pct,
            )
            return None

        risk_amount = balance * (self.settings.max_risk_per_trade_pct / 100)

        logger.info(
            "signal_approved",
            symbol=signal.symbol,
            side=signal.action,
            confidence=signal.confidence,
            leverage=leverage,
            quantity=position_size,
            margin=margin_required,
        )

        return ValidatedOrder(
            symbol=signal.symbol,
            side=signal.action,
            entry_price=signal.entry_price,
            stop_loss=signal.stop_loss,
            take_profit=signal.take_profit,
            quantity=position_size,
            leverage=leverage,
            margin_required=margin_required,
            risk_amount=risk_amount,
            confidence=signal.confidence,
            reasoning=signal.reasoning,
        )

    def _calculate_position_size(
        self,
        balance: float,
        entry: float,
        stop_loss: float,
        leverage: int,
    ) -> float:
        """Calcule la taille de position basée sur le risque.

        position_size = (balance * risk_pct) / |entry - stop_loss|
        """
        risk_amount = balance * (self.settings.max_risk_per_trade_pct / 100)
        price_risk = abs(entry - stop_loss)

        if price_risk == 0 or entry == 0:
            return 0.0

        # Taille notionnelle basée sur le risque
        position_size = risk_amount / price_risk

        # Vérifier que la marge ne dépasse pas le max par trade
        margin = (position_size * entry) / leverage
        max_margin = balance * (self.settings.max_total_exposure_pct / 100) / 2

        if margin > max_margin:
            position_size = (max_margin * leverage) / entry

        return round(position_size, 6)

    def check_drawdown(self, current_balance: float) -> bool:
        """Vérifie le drawdown. Stoppe le bot si le max est atteint."""
        self.peak_balance = max(self.peak_balance, current_balance)
        if self.peak_balance == 0:
            return True

        drawdown_pct = (
            (self.peak_balance - current_balance) / self.peak_balance * 100
        )

        if drawdown_pct >= self.settings.max_drawdown_pct:
            self.halted = True
            logger.critical(
                "MAX_DRAWDOWN_REACHED",
                drawdown_pct=round(drawdown_pct, 2),
                peak=self.peak_balance,
                current=current_balance,
            )
            return False

        return True

    def reset_drawdown(self, current_balance: float) -> None:
        """Réinitialise le drawdown et réactive le bot.

        Utile pour repartir à zéro après des tests ou ajustements.
        """
        self.peak_balance = current_balance
        self.halted = False
        logger.info(
            "drawdown_reset",
            new_peak_balance=current_balance,
            halted=False,
        )

    def register_loss(self, symbol: str) -> None:
        """Enregistre une perte et active le cooldown pour ce symbole."""
        if self.settings.cooldown_after_loss_minutes == 0:
            # Cooldown désactivé
            return

        cooldown = timedelta(minutes=self.settings.cooldown_after_loss_minutes)
        self._loss_cooldowns[symbol] = datetime.now(timezone.utc) + cooldown
        logger.info(
            "loss_cooldown_set",
            symbol=symbol,
            minutes=self.settings.cooldown_after_loss_minutes,
        )

    def reset_halt(self) -> None:
        """Réinitialise le halt du bot (manuellement)."""
        self.halted = False
        logger.info("bot_halt_reset")
