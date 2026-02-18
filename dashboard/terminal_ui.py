from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from rich.console import Console
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

if TYPE_CHECKING:
    from core.engine import TradingEngine


class TerminalUI:
    """Dashboard Rich en terminal avec mise à jour live."""

    def __init__(self, engine: TradingEngine) -> None:
        self.engine = engine
        self.console = Console()
        self._live: Live | None = None

    async def run(self) -> None:
        """Lance le dashboard avec rafraîchissement automatique."""
        layout = self._build_layout()
        refresh = self.engine.settings.dashboard_refresh_seconds

        with Live(
            layout,
            console=self.console,
            refresh_per_second=int(1 / refresh),
            screen=True,
        ) as live:
            self._live = live
            while self.engine.is_running:
                live.update(self._build_layout())
                await asyncio.sleep(refresh)

    def _build_layout(self) -> Layout:
        """Construit le layout complet du dashboard."""
        layout = Layout()
        layout.split_column(
            Layout(name="header", size=5),
            Layout(name="body"),
            Layout(name="footer", size=8),
        )
        layout["body"].split_row(
            Layout(name="signals", ratio=1),
            Layout(name="positions", ratio=1),
        )

        layout["header"].update(self._build_header())
        layout["signals"].update(self._build_signals_panel())
        layout["positions"].update(self._build_positions_panel())
        layout["footer"].update(self._build_stats_panel())

        return layout

    def _build_header(self) -> Panel:
        """En-tête : mode, solde, équité, drawdown, statut."""
        settings = self.engine.settings
        mode = settings.mode.upper()

        # Solde et équité
        balance = self.engine.executor.get_balance()

        # Prix actuels pour le calcul d'équité
        prices = {}
        for symbol in self.engine.position_tracker.positions:
            p = self.engine.candle_store.get_latest_price(symbol)
            if p:
                prices[symbol] = p
        equity = self.engine.executor.get_equity(prices)

        # Drawdown
        peak = self.engine.risk_manager.peak_balance
        drawdown = 0.0
        if peak > 0:
            drawdown = (peak - equity) / peak * 100

        # Statut
        if self.engine.is_halted:
            status = "[bold red]HALTED - MAX DRAWDOWN[/]"
        elif self.engine.is_running:
            status = "[bold green]RUNNING[/]"
        else:
            status = "[bold yellow]STOPPED[/]"

        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        header_text = (
            f"  [bold cyan]Trading Bot LLM[/] | "
            f"Mode: [bold]{mode}[/] | "
            f"Balance: [bold]${balance:,.2f}[/] | "
            f"Equity: [bold]${equity:,.2f}[/] | "
            f"Drawdown: [bold {'red' if drawdown > 5 else 'yellow' if drawdown > 2 else 'green'}]"
            f"{drawdown:.1f}%[/] | "
            f"Status: {status}\n"
            f"  Model: [dim]{settings.ollama_model}[/] | "
            f"Pairs: [dim]{len(settings.trading_pairs)}[/] | "
            f"Positions: [dim]{self.engine.position_tracker.open_count}"
            f"/{settings.max_concurrent_positions}[/] | "
            f"{now}"
        )

        return Panel(
            Text.from_markup(header_text),
            title="[bold]Dashboard[/]",
            border_style="cyan",
        )

    def _build_signals_panel(self) -> Panel:
        """Table des derniers signaux LLM."""
        table = Table(
            show_header=True,
            header_style="bold magenta",
            expand=True,
            padding=(0, 1),
        )
        table.add_column("Pair", style="cyan", width=14)
        table.add_column("Signal", width=8)
        table.add_column("Conf.", width=6)
        table.add_column("Entry", width=12)
        table.add_column("SL", width=12)
        table.add_column("TP", width=12)
        table.add_column("R:R", width=5)
        table.add_column("Reasoning", ratio=1)

        for symbol in self.engine.settings.trading_pairs:
            signal = self.engine.last_signals.get(symbol)
            if signal is None:
                table.add_row(
                    symbol.replace("/USDT:USDT", ""),
                    "[dim]---[/]",
                    "[dim]---[/]",
                    "", "", "", "", "[dim]Waiting...[/]",
                )
                continue

            # Couleur du signal
            if signal.action == "LONG":
                action_str = "[bold green]LONG[/]"
            elif signal.action == "SHORT":
                action_str = "[bold red]SHORT[/]"
            else:
                action_str = "[dim]NO TRADE[/]"

            # Confiance
            conf = signal.confidence
            if conf >= 0.8:
                conf_str = f"[bold green]{conf:.0%}[/]"
            elif conf >= 0.65:
                conf_str = f"[yellow]{conf:.0%}[/]"
            else:
                conf_str = f"[dim]{conf:.0%}[/]"

            entry = f"${signal.entry_price:,.2f}" if signal.entry_price else ""
            sl = f"${signal.stop_loss:,.2f}" if signal.stop_loss else ""
            tp = f"${signal.take_profit:,.2f}" if signal.take_profit else ""
            rr = f"{signal.computed_rr_ratio:.1f}" if signal.computed_rr_ratio else ""

            reasoning = signal.reasoning[:50] + "..." if len(signal.reasoning) > 50 else signal.reasoning

            table.add_row(
                symbol.replace("/USDT:USDT", ""),
                action_str,
                conf_str,
                entry, sl, tp, rr,
                f"[dim]{reasoning}[/]",
            )

        return Panel(table, title="[bold]LLM Signals[/]", border_style="magenta")

    def _build_positions_panel(self) -> Panel:
        """Table des positions ouvertes."""
        table = Table(
            show_header=True,
            header_style="bold blue",
            expand=True,
            padding=(0, 1),
        )
        table.add_column("Pair", style="cyan", width=14)
        table.add_column("Side", width=6)
        table.add_column("Entry", width=12)
        table.add_column("Current", width=12)
        table.add_column("PnL", width=10)
        table.add_column("PnL %", width=8)
        table.add_column("SL", width=12)
        table.add_column("TP", width=12)

        positions = self.engine.position_tracker.positions
        if not positions:
            table.add_row(
                "[dim]No open positions[/]",
                "", "", "", "", "", "", "",
            )
        else:
            for symbol, pos in positions.items():
                current = self.engine.candle_store.get_latest_price(symbol)
                if current is None:
                    current = pos.entry_price

                pnl = pos.unrealized_pnl(current)
                pnl_pct = pos.unrealized_pnl_pct(current)

                side_str = (
                    "[bold green]LONG[/]"
                    if pos.side == "LONG"
                    else "[bold red]SHORT[/]"
                )

                pnl_color = "green" if pnl >= 0 else "red"
                pnl_str = f"[{pnl_color}]${pnl:+,.2f}[/]"
                pnl_pct_str = f"[{pnl_color}]{pnl_pct:+.1f}%[/]"

                table.add_row(
                    symbol.replace("/USDT:USDT", ""),
                    side_str,
                    f"${pos.entry_price:,.2f}",
                    f"${current:,.2f}",
                    pnl_str,
                    pnl_pct_str,
                    f"${pos.stop_loss:,.2f}",
                    f"${pos.take_profit:,.2f}",
                )

        return Panel(table, title="[bold]Open Positions[/]", border_style="blue")

    def _build_stats_panel(self) -> Panel:
        """Statistiques de performance."""
        stats = self.engine.position_tracker.get_stats()

        if stats["total_trades"] == 0:
            text = "[dim]No trades yet. Waiting for signals...[/]"
        else:
            wr_color = "green" if stats["win_rate"] >= 50 else "red"
            pnl_color = "green" if stats["total_pnl"] >= 0 else "red"

            text = (
                f"  Trades: [bold]{stats['total_trades']}[/] | "
                f"Wins: [green]{stats['wins']}[/] | "
                f"Losses: [red]{stats['losses']}[/] | "
                f"Win Rate: [{wr_color}]{stats['win_rate']:.1f}%[/]\n"
                f"  Total PnL: [{pnl_color}]${stats['total_pnl']:+,.2f}[/] | "
                f"Avg PnL: [{pnl_color}]${stats['avg_pnl']:+,.2f}[/] | "
                f"Best: [green]${stats['best_trade']:+,.2f}[/] | "
                f"Worst: [red]${stats['worst_trade']:+,.2f}[/]"
            )

        # Derniers trades
        history = self.engine.position_tracker.trade_history[-5:]
        if history:
            text += "\n\n  [bold]Recent Trades:[/]\n"
            for t in reversed(history):
                color = "green" if t.pnl >= 0 else "red"
                text += (
                    f"  [{color}]{t.symbol.replace('/USDT:USDT', '')} "
                    f"{t.side} ${t.pnl:+,.2f} ({t.exit_reason}) "
                    f"{t.duration_minutes:.0f}min[/]\n"
                )

        return Panel(
            Text.from_markup(text),
            title="[bold]Performance[/]",
            border_style="green",
        )
