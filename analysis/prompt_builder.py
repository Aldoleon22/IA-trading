from __future__ import annotations


class PromptBuilder:
    """Construit les prompts optimisés pour vitesse sur CPU."""

    SYSTEM_PROMPT = """You are a crypto futures trading analyst. Respond ONLY with valid JSON.

JSON format:
{"action":"LONG"|"SHORT"|"NO_TRADE","confidence":0.0-1.0,"entry_price":float,"stop_loss":float,"take_profit":float,"leverage_suggestion":1-10,"reasoning":"brief text","risk_reward_ratio":float,"key_levels":{"support":[],"resistance":[]},"timeframe_alignment":"text","invalidation":"text"}

Rules: min risk-reward 1.5:1. Only trade with clear confluence. If unclear return {"action":"NO_TRADE","confidence":0.0,"reasoning":"why"}"""

    def build_user_prompt(self, market_context: dict) -> str:
        """Prompt compact pour réduire les tokens et accélérer l'inférence."""
        symbol = market_context["symbol"]
        price = market_context["current_price"]
        funding = market_context.get("funding_rate", 0.0)
        trend = market_context.get("overall_trend", "?")
        alignment = market_context.get("trend_alignment_score", 0.0)

        lines = [
            f"{symbol} ${price:,.2f} funding={funding:.4%} trend={trend} align={alignment:.0%}",
        ]

        for tf, d in market_context.get("timeframes", {}).items():
            parts = [f"[{tf}]"]

            rsi = d.get("rsi_14")
            if rsi is not None:
                parts.append(f"RSI={rsi}")

            macd_h = d.get("macd_histogram")
            if macd_h is not None:
                parts.append(f"MACD_h={macd_h}")

            bb_pos = d.get("bb_position")
            if bb_pos is not None:
                parts.append(f"BB={bb_pos:.0%}")

            ema_trend = d.get("trend_emas", "?")
            parts.append(f"trend={ema_trend}")

            atr = d.get("atr_14")
            if atr is not None:
                parts.append(f"ATR={atr}")

            vol = d.get("volume_ratio")
            if vol is not None:
                parts.append(f"vol={vol}x")

            recent = d.get("recent_candles_pct", [])
            if recent:
                candles = "/".join(f"{c:+.1f}" for c in recent)
                parts.append(f"last5=[{candles}]")

            lines.append(" ".join(parts))

        lines.append("Analyze and respond with JSON signal.")
        return "\n".join(lines)

    def build_retry_prompt(self, original_prompt: str, error: str) -> str:
        """Prompt simplifié pour réessai."""
        return (
            f"{original_prompt}\n"
            f"RESPOND WITH VALID JSON ONLY. Error: {error}"
        )
