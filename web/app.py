from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

if TYPE_CHECKING:
    from core.engine import TradingEngine

from utils.logger import get_logger

logger = get_logger(__name__)

WEB_DIR = Path(__file__).parent
app = FastAPI(title="Trading Bot LLM")
app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
templates = Jinja2Templates(directory=WEB_DIR / "templates")

# Référence globale au moteur (injectée au démarrage)
_engine: TradingEngine | None = None
_connected_clients: set[WebSocket] = set()


def set_engine(engine: TradingEngine) -> None:
    global _engine
    _engine = engine


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/api/status")
async def api_status():
    """État complet du bot."""
    if _engine is None:
        return {"error": "Engine not initialized"}
    return _build_state()


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    """WebSocket pour les mises à jour en temps réel."""
    await ws.accept()
    _connected_clients.add(ws)
    logger.info("ws_client_connected", total=len(_connected_clients))

    try:
        # Envoyer l'état initial
        await ws.send_text(json.dumps(_build_state(), default=str))

        # Garder la connexion ouverte et envoyer des updates
        while True:
            await asyncio.sleep(2)
            if _engine and _engine.is_running:
                await ws.send_text(json.dumps(_build_state(), default=str))
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.debug("ws_error", error=str(e))
    finally:
        _connected_clients.discard(ws)
        logger.info("ws_client_disconnected", total=len(_connected_clients))


async def broadcast_update():
    """Envoie une mise à jour à tous les clients WebSocket."""
    if not _connected_clients or _engine is None:
        return

    data = json.dumps(_build_state(), default=str)
    disconnected = set()
    for ws in _connected_clients:
        try:
            await ws.send_text(data)
        except Exception:
            disconnected.add(ws)

    _connected_clients -= disconnected


def _build_state() -> dict:
    """Construit l'état complet du bot pour le frontend."""
    if _engine is None:
        return {}

    settings = _engine.settings
    tracker = _engine.position_tracker

    # Balance & equity
    balance = _engine.executor.get_balance()
    prices = {}
    for symbol in tracker.positions:
        p = _engine.candle_store.get_latest_price(symbol)
        if p:
            prices[symbol] = p
    equity = _engine.executor.get_equity(prices)

    # Drawdown
    peak = _engine.risk_manager.peak_balance
    drawdown = (peak - equity) / peak * 100 if peak > 0 else 0.0

    # Signaux
    signals = []
    for symbol in settings.trading_pairs:
        sig = _engine.last_signals.get(symbol)
        if sig:
            signals.append({
                "symbol": symbol.replace("/USDT:USDT", ""),
                "action": sig.action,
                "confidence": sig.confidence,
                "entry_price": sig.entry_price,
                "stop_loss": sig.stop_loss,
                "take_profit": sig.take_profit,
                "rr_ratio": sig.computed_rr_ratio,
                "reasoning": sig.reasoning,
                "timestamp": sig.timestamp.isoformat(),
            })
        else:
            signals.append({
                "symbol": symbol.replace("/USDT:USDT", ""),
                "action": "WAITING",
                "confidence": 0,
                "entry_price": None,
                "stop_loss": None,
                "take_profit": None,
                "rr_ratio": None,
                "reasoning": "En attente d'analyse...",
                "timestamp": None,
            })

    # Positions
    positions = []
    for symbol, pos in tracker.positions.items():
        current = prices.get(symbol, pos.entry_price)
        pnl = pos.unrealized_pnl(current)
        pnl_pct = pos.unrealized_pnl_pct(current)
        duration = (datetime.now(timezone.utc) - pos.opened_at).total_seconds() / 60

        positions.append({
            "symbol": symbol.replace("/USDT:USDT", ""),
            "side": pos.side,
            "entry_price": pos.entry_price,
            "current_price": current,
            "quantity": pos.quantity,
            "leverage": pos.leverage,
            "pnl": round(pnl, 2),
            "pnl_pct": pnl_pct,
            "stop_loss": pos.stop_loss,
            "take_profit": pos.take_profit,
            "trailing_stop": pos.trailing_stop,
            "duration_min": round(duration, 1),
        })

    # Historique trades
    history = []
    for t in tracker.trade_history[-20:]:
        history.append({
            "symbol": t.symbol.replace("/USDT:USDT", ""),
            "side": t.side,
            "entry_price": t.entry_price,
            "exit_price": t.exit_price,
            "pnl": t.pnl,
            "pnl_pct": t.pnl_pct,
            "exit_reason": t.exit_reason,
            "duration_min": t.duration_minutes,
            "closed_at": t.closed_at.isoformat(),
        })

    # Stats
    stats = tracker.get_stats()

    # Prix pour le graphique
    chart_data = {}
    for symbol in settings.trading_pairs:
        short = symbol.replace("/USDT:USDT", "")
        df = _engine.candle_store.get(symbol, settings.primary_timeframe)
        if df is not None and not df.empty:
            recent = df.tail(50)
            chart_data[short] = {
                "timestamps": [t.isoformat() for t in recent.index],
                "open": recent["open"].tolist(),
                "high": recent["high"].tolist(),
                "low": recent["low"].tolist(),
                "close": recent["close"].tolist(),
                "volume": recent["volume"].tolist(),
            }

    return {
        "status": "HALTED" if _engine.is_halted else ("RUNNING" if _engine.is_running else "STOPPED"),
        "mode": settings.mode.upper(),
        "model": settings.ollama_model,
        "balance": round(balance, 2),
        "equity": round(equity, 2),
        "initial_balance": settings.paper_initial_balance,
        "drawdown": round(drawdown, 2),
        "peak_balance": round(peak, 2),
        "open_positions": tracker.open_count,
        "max_positions": settings.max_concurrent_positions,
        "signals": signals,
        "positions": positions,
        "history": history,
        "stats": stats,
        "chart_data": chart_data,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
