from __future__ import annotations

from analysis.signal import KeyLevels


class StopLossCalculator:
    """Calcule les niveaux de SL/TP dynamiques basés sur l'ATR et les niveaux clés."""

    def calculate(
        self,
        action: str,
        entry_price: float,
        atr: float,
        sl_multiplier: float = 1.5,
        tp_multiplier: float = 3.0,
        key_levels: KeyLevels | None = None,
    ) -> tuple[float, float]:
        """Calcule SL et TP basés sur l'ATR.

        Pour LONG:
          SL = entry - (ATR * sl_multiplier)
          TP = entry + (ATR * tp_multiplier)
        Pour SHORT:
          SL = entry + (ATR * sl_multiplier)
          TP = entry - (ATR * tp_multiplier)

        Les niveaux clés (support/résistance) peuvent ajuster les valeurs.
        """
        if action == "LONG":
            sl = entry_price - (atr * sl_multiplier)
            tp = entry_price + (atr * tp_multiplier)

            # Ajuster SL au support le plus proche si pertinent
            if key_levels and key_levels.support:
                nearest_support = max(
                    (s for s in key_levels.support if s < entry_price),
                    default=None,
                )
                if nearest_support and nearest_support > sl:
                    # Place le SL légèrement sous le support
                    sl = nearest_support - (atr * 0.2)

            # Ajuster TP à la résistance si pertinent
            if key_levels and key_levels.resistance:
                nearest_resistance = min(
                    (r for r in key_levels.resistance if r > entry_price),
                    default=None,
                )
                if nearest_resistance and nearest_resistance < tp:
                    tp = nearest_resistance

        elif action == "SHORT":
            sl = entry_price + (atr * sl_multiplier)
            tp = entry_price - (atr * tp_multiplier)

            if key_levels and key_levels.resistance:
                nearest_resistance = min(
                    (r for r in key_levels.resistance if r > entry_price),
                    default=None,
                )
                if nearest_resistance and nearest_resistance < sl:
                    sl = nearest_resistance + (atr * 0.2)

            if key_levels and key_levels.support:
                nearest_support = max(
                    (s for s in key_levels.support if s < entry_price),
                    default=None,
                )
                if nearest_support and nearest_support > tp:
                    tp = nearest_support
        else:
            return 0.0, 0.0

        return round(sl, 6), round(tp, 6)

    def calculate_trailing_stop(
        self,
        action: str,
        current_price: float,
        atr: float,
        trailing_multiplier: float = 2.0,
    ) -> float:
        """Calcule le trailing stop basé sur l'ATR."""
        if action == "LONG":
            return round(current_price - (atr * trailing_multiplier), 6)
        elif action == "SHORT":
            return round(current_price + (atr * trailing_multiplier), 6)
        return 0.0
