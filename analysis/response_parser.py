from __future__ import annotations

import re

import orjson
from pydantic import ValidationError

from analysis.signal import TradingSignal
from utils.logger import get_logger

logger = get_logger(__name__)


class ResponseParser:
    """Parse et valide les réponses JSON du LLM en objets TradingSignal."""

    def parse(self, raw_response: str, symbol: str) -> TradingSignal | None:
        """Parse une réponse brute du LLM en TradingSignal.

        Retourne None si le parsing échoue.
        """
        try:
            cleaned = self._strip_markdown_fences(raw_response)
            data = orjson.loads(cleaned)
            data["symbol"] = symbol
            return TradingSignal.model_validate(data)
        except orjson.JSONDecodeError as e:
            logger.warning(
                "json_parse_failed",
                symbol=symbol,
                error=str(e),
                raw=raw_response[:300],
            )
            return None
        except ValidationError as e:
            logger.warning(
                "signal_validation_failed",
                symbol=symbol,
                error=str(e),
                raw=raw_response[:300],
            )
            return None
        except Exception as e:
            logger.error(
                "unexpected_parse_error",
                symbol=symbol,
                error=str(e),
            )
            return None

    @staticmethod
    def _strip_markdown_fences(text: str) -> str:
        """Supprime les blocs markdown ```json ... ``` si présents."""
        text = text.strip()
        # Supprime les fences markdown
        text = re.sub(r"^```(?:json)?\s*\n?", "", text)
        text = re.sub(r"\n?```\s*$", "", text)
        return text.strip()
