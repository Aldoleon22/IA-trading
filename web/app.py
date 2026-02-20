from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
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


@app.post("/api/positions/{symbol}/close")
async def close_position(symbol: str):
    """Ferme manuellement une position ouverte."""
    if _engine is None:
        return {"error": "Engine not initialized"}

    full_symbol = f"{symbol}/USDT:USDT"
    tracker = _engine.position_tracker

    if not tracker.has_position(full_symbol):
        return JSONResponse(status_code=404, content={"error": f"No open position for {symbol}"})

    price = _engine.candle_store.get_latest_price(full_symbol)
    if not price:
        pos = tracker.get_position(full_symbol)
        price = pos.entry_price if pos else 0

    if _engine.settings.mode == "paper":
        record = _engine.executor.close_position_manual(full_symbol, price)
    else:
        record = _engine.executor.close_position(full_symbol, price, "MANUAL")

    if record:
        return {"success": True, "trade": record.model_dump(mode="json")}
    return JSONResponse(status_code=500, content={"error": "Failed to close position"})


@app.get("/api/settings")
async def get_settings():
    """Retourne les parametres editables."""
    if _engine is None:
        return {"error": "Engine not initialized"}

    s = _engine.settings
    return {
        "max_risk_per_trade_pct": s.max_risk_per_trade_pct,
        "max_total_exposure_pct": s.max_total_exposure_pct,
        "max_concurrent_positions": s.max_concurrent_positions,
        "max_drawdown_pct": s.max_drawdown_pct,
        "default_leverage": s.default_leverage,
        "min_risk_reward_ratio": s.min_risk_reward_ratio,
        "min_confidence": s.min_confidence,
        "min_volume_24h_usdt": s.min_volume_24h_usdt,
        "max_volume_24h_usdt": s.max_volume_24h_usdt,
        "sl_atr_multiplier": s.sl_atr_multiplier,
        "tp_atr_multiplier": s.tp_atr_multiplier,
        "trailing_stop_enabled": s.trailing_stop_enabled,
        "trailing_stop_atr_multiplier": s.trailing_stop_atr_multiplier,
        "llm_temperature": s.llm_temperature,
    }


EDITABLE_FIELDS = {
    "max_risk_per_trade_pct": (0.1, 10.0),
    "max_total_exposure_pct": (1.0, 100.0),
    "max_concurrent_positions": (1, 20),
    "max_drawdown_pct": (1.0, 100.0),
    "default_leverage": (1, None),  # max checked dynamically
    "min_risk_reward_ratio": (0.5, 10.0),
    "min_confidence": (0.0, 1.0),
    "min_volume_24h_usdt": (0, None),  # 0 = disabled
    "max_volume_24h_usdt": (0, None),  # 0 = disabled
    "sl_atr_multiplier": (0.5, 5.0),
    "tp_atr_multiplier": (0.5, 10.0),
    "trailing_stop_enabled": None,  # boolean, no range
    "trailing_stop_atr_multiplier": (0.5, 5.0),
    "llm_temperature": (0.0, 2.0),
}


@app.put("/api/settings")
async def update_settings(request: Request):
    """Met a jour les parametres editables en temps reel."""
    if _engine is None:
        return {"error": "Engine not initialized"}

    body = await request.json()
    updated = {}
    errors = {}

    for key, value in body.items():
        if key not in EDITABLE_FIELDS:
            errors[key] = "Not an editable field"
            continue

        bounds = EDITABLE_FIELDS[key]

        if bounds is None:
            # Boolean field
            setattr(_engine.settings, key, bool(value))
            updated[key] = bool(value)
        else:
            lo, hi = bounds
            if key == "default_leverage":
                hi = _engine.settings.max_leverage
            if key == "max_concurrent_positions":
                value = int(value)
            else:
                value = float(value)

            if lo is not None and value < lo:
                errors[key] = f"Min value is {lo}"
                continue
            if hi is not None and value > hi:
                errors[key] = f"Max value is {hi}"
                continue

            setattr(_engine.settings, key, value)
            updated[key] = value

    return {"updated": updated, "errors": errors}


@app.get("/api/history")
async def get_history(page: int = 1, per_page: int = 50, side: str = "all", symbol: str = "all"):
    """Retourne l'historique des trades avec pagination et filtres."""
    if _engine is None:
        return {"error": "Engine not initialized"}

    trades = list(_engine.position_tracker.trade_history)

    # Filtres
    if side != "all":
        trades = [t for t in trades if t.side == side.upper()]
    if symbol != "all":
        full = f"{symbol.upper()}/USDT:USDT"
        trades = [t for t in trades if t.symbol == full]

    # Tri par date decroissante
    trades.sort(key=lambda t: t.closed_at, reverse=True)

    total = len(trades)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    page_trades = trades[start:start + per_page]

    # Symboles uniques pour les filtres
    all_symbols = sorted({t.symbol.replace("/USDT:USDT", "") for t in _engine.position_tracker.trade_history})

    return {
        "trades": [
            {
                "symbol": t.symbol.replace("/USDT:USDT", ""),
                "side": t.side,
                "entry_price": t.entry_price,
                "exit_price": t.exit_price,
                "quantity": t.quantity,
                "leverage": t.leverage,
                "pnl": t.pnl,
                "pnl_pct": t.pnl_pct,
                "exit_reason": t.exit_reason,
                "duration_min": t.duration_minutes,
                "closed_at": t.closed_at.isoformat(),
            }
            for t in page_trades
        ],
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": total_pages,
        "symbols": all_symbols,
        "filters": {"side": side, "symbol": symbol},
    }


@app.get("/api/history/export")
async def export_history():
    """Exporte tout l'historique en CSV."""
    if _engine is None:
        return {"error": "Engine not initialized"}

    import io
    import csv

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Symbol", "Side", "Entry Price", "Exit Price", "Quantity", "Leverage",
                      "PnL", "PnL %", "Exit Reason", "Duration (min)", "Closed At"])

    for t in _engine.position_tracker.trade_history:
        writer.writerow([
            t.symbol.replace("/USDT:USDT", ""),
            t.side, t.entry_price, t.exit_price, t.quantity, t.leverage,
            t.pnl, t.pnl_pct, t.exit_reason, t.duration_minutes,
            t.closed_at.isoformat(),
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=trade_history.csv"},
    )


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
            "leverage": t.leverage,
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
