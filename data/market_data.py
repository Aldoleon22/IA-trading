from __future__ import annotations

import ccxt
import pandas as pd

from config.settings import BotSettings
from utils.logger import get_logger

logger = get_logger(__name__)


class MarketDataClient:
    """Wrapper CCXT pour Binance Futures."""

    def __init__(self, settings: BotSettings) -> None:
        self.settings = settings
        self.exchange = ccxt.binance(
            {
                "apiKey": settings.binance_api_key,
                "secret": settings.binance_api_secret,
                "options": {"defaultType": "swap"},
                "sandbox": settings.binance_testnet,
                "enableRateLimit": True,
            }
        )
        if settings.binance_testnet:
            self.exchange.set_sandbox_mode(True)
        logger.info(
            "exchange_initialized",
            testnet=settings.binance_testnet,
            mode=settings.mode,
        )

    def fetch_ohlcv(
        self, symbol: str, timeframe: str, limit: int | None = None
    ) -> pd.DataFrame:
        """Récupère les bougies OHLCV et retourne un DataFrame."""
        limit = limit or self.settings.candle_limit
        raw = self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
        df = pd.DataFrame(
            raw, columns=["timestamp", "open", "high", "low", "close", "volume"]
        )
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
        df.set_index("timestamp", inplace=True)
        df = df.astype(float)
        return df

    def fetch_ticker(self, symbol: str) -> dict:
        """Prix actuel, volume 24h, bid/ask."""
        return self.exchange.fetch_ticker(symbol)

    def fetch_funding_rate(self, symbol: str) -> float:
        """Taux de funding actuel."""
        try:
            funding = self.exchange.fetch_funding_rate(symbol)
            return float(funding.get("fundingRate", 0.0))
        except Exception as e:
            logger.warning("funding_rate_fetch_failed", symbol=symbol, error=str(e))
            return 0.0

    def fetch_orderbook(self, symbol: str, limit: int = 20) -> dict:
        """Carnet d'ordres (top N bids/asks)."""
        return self.exchange.fetch_order_book(symbol, limit=limit)

    def fetch_balance(self) -> dict:
        """Solde du compte (total, libre, utilisé)."""
        return self.exchange.fetch_balance()

    def set_leverage(self, symbol: str, leverage: int) -> None:
        """Définit le levier pour un symbole."""
        try:
            self.exchange.set_leverage(leverage, symbol)
        except Exception as e:
            logger.warning(
                "set_leverage_failed",
                symbol=symbol,
                leverage=leverage,
                error=str(e),
            )

    def create_market_order(
        self, symbol: str, side: str, amount: float, params: dict | None = None
    ) -> dict:
        """Place un ordre market."""
        return self.exchange.create_order(
            symbol=symbol,
            type="market",
            side=side,
            amount=amount,
            params=params or {},
        )

    def create_stop_order(
        self,
        symbol: str,
        side: str,
        amount: float,
        stop_price: float,
        params: dict | None = None,
    ) -> dict:
        """Place un ordre stop-market."""
        order_params = {"stopPrice": stop_price, "reduceOnly": True}
        if params:
            order_params.update(params)
        return self.exchange.create_order(
            symbol=symbol,
            type="stop_market",
            side=side,
            amount=amount,
            params=order_params,
        )

    def create_take_profit_order(
        self,
        symbol: str,
        side: str,
        amount: float,
        stop_price: float,
        params: dict | None = None,
    ) -> dict:
        """Place un ordre take-profit-market."""
        order_params = {"stopPrice": stop_price, "reduceOnly": True}
        if params:
            order_params.update(params)
        return self.exchange.create_order(
            symbol=symbol,
            type="take_profit_market",
            side=side,
            amount=amount,
            params=order_params,
        )

    def cancel_all_orders(self, symbol: str) -> None:
        """Annule tous les ordres ouverts pour un symbole."""
        try:
            self.exchange.cancel_all_orders(symbol)
        except Exception as e:
            logger.warning(
                "cancel_orders_failed", symbol=symbol, error=str(e)
            )
