#!/usr/bin/env python3
"""
Bot Trading Binance Futures avec LLM (Ollama + Mistral)

Usage:
    python main.py                  # Interface web (defaut) sur http://localhost:8080
    python main.py --terminal       # Dashboard terminal Rich
    python main.py --no-dashboard   # Logs only
    python main.py --live           # Trading reel
    python main.py --port 9090      # Port custom
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

# Ajouter le repertoire racine au path
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import BotSettings
from core.engine import TradingEngine
from utils.logger import setup_logging, get_logger


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bot Trading Crypto avec analyse LLM"
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Activer le trading reel (defaut: paper trading)",
    )
    parser.add_argument(
        "--terminal",
        action="store_true",
        help="Utiliser le dashboard terminal Rich au lieu du web",
    )
    parser.add_argument(
        "--no-dashboard",
        action="store_true",
        help="Desactiver tout dashboard (logs only)",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Modele Ollama a utiliser (defaut: mistral)",
    )
    parser.add_argument(
        "--balance",
        type=float,
        default=None,
        help="Solde initial paper trading (defaut: 10000)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Port pour l'interface web (defaut: 8080)",
    )
    return parser.parse_args()


async def run_web_dashboard(engine: TradingEngine, port: int, logger) -> None:
    """Lance le serveur web FastAPI avec uvicorn."""
    import uvicorn
    from web.app import app, set_engine

    set_engine(engine)

    config = uvicorn.Config(
        app,
        host="0.0.0.0",
        port=port,
        log_level="warning",
        access_log=False,
    )
    server = uvicorn.Server(config)

    logger.info(
        "web_dashboard_started",
        url=f"http://localhost:{port}",
    )
    print(f"\n  Dashboard web disponible sur : http://localhost:{port}\n")

    await server.serve()


async def main() -> None:
    args = parse_args()

    # Charger la configuration
    settings = BotSettings()

    if args.live:
        settings.mode = "live"
    if args.model:
        settings.ollama_model = args.model
    if args.balance:
        settings.paper_initial_balance = args.balance

    # Setup logging
    setup_logging(settings.log_level, settings.log_file)
    logger = get_logger("main")

    # Reduire le bruit du scheduler APScheduler
    import logging
    logging.getLogger("apscheduler").setLevel(logging.WARNING)

    logger.info(
        "bot_starting",
        mode=settings.mode,
        model=settings.ollama_model,
        pairs=len(settings.trading_pairs),
    )

    if settings.mode == "live":
        if not settings.binance_api_key or not settings.binance_api_secret:
            logger.error(
                "missing_api_keys",
                msg="BINANCE_API_KEY et BINANCE_API_SECRET requis en mode live. "
                "Copiez .env.example vers .env et remplissez vos cles.",
            )
            sys.exit(1)

        logger.warning(
            "LIVE_MODE_ACTIVE",
            msg="Trading reel active. De l'argent reel sera utilise!",
        )

    # Creer le moteur
    engine = TradingEngine(settings)

    # Gestion de l'arret propre (compatible Windows + Linux)
    if os.name != "nt":
        import signal
        loop = asyncio.get_event_loop()

        def shutdown_handler():
            logger.info("shutdown_requested")
            asyncio.ensure_future(engine.stop())

        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, shutdown_handler)

    try:
        # Demarrer le moteur
        await engine.start()

        if args.no_dashboard:
            # Mode sans dashboard
            logger.info("running_without_dashboard")
            while engine.is_running:
                await asyncio.sleep(1)

        elif args.terminal:
            # Dashboard terminal Rich
            from dashboard.terminal_ui import TerminalUI
            dashboard = TerminalUI(engine)
            await dashboard.run()

        else:
            # Interface web (defaut)
            await run_web_dashboard(engine, args.port, logger)

    except KeyboardInterrupt:
        logger.info("keyboard_interrupt")
    except Exception as e:
        logger.error("fatal_error", error=str(e), exc_info=True)
    finally:
        await engine.stop()
        logger.info("bot_stopped")


if __name__ == "__main__":
    asyncio.run(main())
