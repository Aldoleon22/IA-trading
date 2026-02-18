// ============================================================
// Trading Bot Dashboard - WebSocket Real-time Updates
// ============================================================

let ws = null;
let chart = null;
let currentChartSymbol = 'BTC';
let candleSeries = null;
let volumeSeries = null;
let state = {};

// ---- WebSocket ----
function connectWebSocket() {
    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    ws = new WebSocket(`${protocol}//${location.host}/ws`);

    ws.onopen = () => {
        updateConnectionStatus(true);
        console.log('WebSocket connected');
    };

    ws.onmessage = (event) => {
        try {
            state = JSON.parse(event.data);
            updateDashboard(state);
        } catch (e) {
            console.error('Parse error:', e);
        }
    };

    ws.onclose = () => {
        updateConnectionStatus(false);
        console.log('WebSocket disconnected, reconnecting...');
        setTimeout(connectWebSocket, 3000);
    };

    ws.onerror = () => {
        updateConnectionStatus(false);
    };
}

function updateConnectionStatus(connected) {
    const dot = document.getElementById('connDot');
    const text = document.getElementById('connText');
    if (dot && text) {
        dot.className = connected ? 'dot dot-green' : 'dot dot-red';
        text.textContent = connected ? 'Live' : 'Reconnecting...';
    }
}

// ---- Dashboard Update ----
function updateDashboard(data) {
    // Header badges
    updateBadges(data);

    // Stats bar
    updateStats(data);

    // Signals table
    updateSignals(data.signals || []);

    // Positions table
    updatePositions(data.positions || []);

    // Trade history
    updateHistory(data.history || []);

    // Chart
    updateChart(data.chart_data || {});

    // Timestamp
    const ts = document.getElementById('lastUpdate');
    if (ts && data.timestamp) {
        const d = new Date(data.timestamp);
        ts.textContent = d.toLocaleTimeString();
    }
}

function updateBadges(data) {
    const modeBadge = document.getElementById('modeBadge');
    const statusBadge = document.getElementById('statusBadge');

    if (modeBadge) {
        modeBadge.textContent = data.mode || 'PAPER';
        modeBadge.className = `badge ${data.mode === 'LIVE' ? 'badge-live' : 'badge-paper'}`;
    }

    if (statusBadge) {
        statusBadge.textContent = data.status || 'STOPPED';
        statusBadge.className = `badge ${
            data.status === 'RUNNING' ? 'badge-running' :
            data.status === 'HALTED' ? 'badge-halted' : 'badge-paper'
        }`;
    }
}

function updateStats(data) {
    // Balance
    setStatValue('balance', `$${formatNum(data.balance)}`, null,
        data.mode === 'PAPER' ? `Initial: $${formatNum(data.initial_balance)}` : null);

    // Equity
    const eqChange = data.equity - (data.initial_balance || 10000);
    const eqPct = ((data.equity / (data.initial_balance || 10000)) - 1) * 100;
    setStatValue('equity', `$${formatNum(data.equity)}`,
        eqChange >= 0 ? 'positive' : 'negative',
        `${eqChange >= 0 ? '+' : ''}${formatNum(eqChange)} (${eqPct >= 0 ? '+' : ''}${eqPct.toFixed(1)}%)`);

    // Drawdown
    const ddClass = data.drawdown > 5 ? 'negative' : data.drawdown > 2 ? 'neutral' : 'positive';
    setStatValue('drawdown', `${data.drawdown?.toFixed(1) || 0}%`, ddClass,
        `Max: 10% | Peak: $${formatNum(data.peak_balance)}`);

    // Update drawdown bar
    const ddBar = document.getElementById('ddBar');
    if (ddBar) {
        ddBar.style.width = `${Math.min(data.drawdown || 0, 10) * 10}%`;
        ddBar.style.background = data.drawdown > 5 ? 'var(--red)' : data.drawdown > 2 ? 'var(--yellow)' : 'var(--green)';
    }

    // Positions
    setStatValue('posCount', `${data.open_positions || 0} / ${data.max_positions || 4}`);

    // Win rate
    const stats = data.stats || {};
    const wr = stats.win_rate || 0;
    setStatValue('winRate', `${wr.toFixed(1)}%`,
        wr >= 50 ? 'positive' : wr > 0 ? 'negative' : 'neutral',
        `${stats.wins || 0}W / ${stats.losses || 0}L (${stats.total_trades || 0} total)`);

    // Total PnL
    const pnl = stats.total_pnl || 0;
    setStatValue('totalPnl', `$${formatNum(pnl)}`,
        pnl >= 0 ? 'positive' : 'negative',
        `Avg: $${formatNum(stats.avg_pnl || 0)} per trade`);
}

function setStatValue(id, value, colorClass, sub) {
    const el = document.getElementById(id);
    if (el) {
        el.textContent = value;
        if (colorClass) el.className = `stat-value ${colorClass}`;
    }
    if (sub !== null && sub !== undefined) {
        const subEl = document.getElementById(id + 'Sub');
        if (subEl) subEl.textContent = sub;
    }
}

// ---- Signals Table ----
function updateSignals(signals) {
    const tbody = document.getElementById('signalsBody');
    if (!tbody) return;

    if (!signals.length) {
        tbody.innerHTML = '<tr><td colspan="7" class="empty-state">En attente de signaux...</td></tr>';
        return;
    }

    tbody.innerHTML = signals.map(s => {
        const actionClass = s.action === 'LONG' ? 'signal-long' :
                           s.action === 'SHORT' ? 'signal-short' : 'signal-none';
        const actionIcon = s.action === 'LONG' ? '&#9650;' :
                          s.action === 'SHORT' ? '&#9660;' : '&#8212;';

        const conf = s.confidence || 0;
        const confColor = conf >= 0.8 ? 'var(--green)' :
                         conf >= 0.65 ? 'var(--yellow)' : 'var(--text-dim)';

        return `<tr>
            <td><strong>${s.symbol}</strong></td>
            <td class="${actionClass}">${actionIcon} ${s.action}</td>
            <td>
                <div class="confidence-bar">
                    <div class="confidence-fill" style="width:${conf * 100}%; background:${confColor}"></div>
                </div>
                ${(conf * 100).toFixed(0)}%
            </td>
            <td>${s.entry_price ? '$' + formatNum(s.entry_price) : '—'}</td>
            <td style="color:var(--red)">${s.stop_loss ? '$' + formatNum(s.stop_loss) : '—'}</td>
            <td style="color:var(--green)">${s.take_profit ? '$' + formatNum(s.take_profit) : '—'}</td>
            <td class="reasoning" title="${escapeHtml(s.reasoning || '')}">${s.reasoning || '—'}</td>
        </tr>`;
    }).join('');
}

// ---- Positions Table ----
function updatePositions(positions) {
    const tbody = document.getElementById('positionsBody');
    if (!tbody) return;

    if (!positions.length) {
        tbody.innerHTML = '<tr><td colspan="8" class="empty-state">Aucune position ouverte</td></tr>';
        return;
    }

    tbody.innerHTML = positions.map(p => {
        const sideClass = p.side === 'LONG' ? 'signal-long' : 'signal-short';
        const sideIcon = p.side === 'LONG' ? '&#9650;' : '&#9660;';
        const pnlClass = p.pnl >= 0 ? 'positive' : 'negative';
        const pnlSign = p.pnl >= 0 ? '+' : '';

        return `<tr>
            <td><strong>${p.symbol}</strong></td>
            <td class="${sideClass}">${sideIcon} ${p.side}</td>
            <td>$${formatNum(p.entry_price)}</td>
            <td>$${formatNum(p.current_price)}</td>
            <td class="${pnlClass}">${pnlSign}$${formatNum(p.pnl)}</td>
            <td class="${pnlClass}">${pnlSign}${p.pnl_pct?.toFixed(1)}%</td>
            <td>${p.leverage}x</td>
            <td style="color:var(--text-dim)">${p.duration_min?.toFixed(0)}m</td>
        </tr>`;
    }).join('');
}

// ---- Trade History ----
function updateHistory(history) {
    const tbody = document.getElementById('historyBody');
    if (!tbody) return;

    if (!history.length) {
        tbody.innerHTML = '<tr><td colspan="7" class="empty-state">Aucun trade terminé</td></tr>';
        return;
    }

    tbody.innerHTML = history.slice().reverse().map(t => {
        const pnlClass = t.pnl >= 0 ? 'positive' : 'negative';
        const rowClass = t.pnl >= 0 ? 'trade-win' : 'trade-loss';
        const pnlSign = t.pnl >= 0 ? '+' : '';
        const reasonIcon = t.exit_reason === 'TAKE_PROFIT' ? '&#10003;' :
                          t.exit_reason === 'STOP_LOSS' ? '&#10007;' :
                          t.exit_reason === 'TRAILING_STOP' ? '&#8635;' : '&#9679;';
        const d = new Date(t.closed_at);

        return `<tr class="${rowClass}">
            <td><strong>${t.symbol}</strong></td>
            <td class="${t.side === 'LONG' ? 'signal-long' : 'signal-short'}">${t.side}</td>
            <td>$${formatNum(t.entry_price)} &rarr; $${formatNum(t.exit_price)}</td>
            <td class="${pnlClass}">${pnlSign}$${formatNum(t.pnl)}</td>
            <td class="${pnlClass}">${pnlSign}${t.pnl_pct?.toFixed(1)}%</td>
            <td>${reasonIcon} ${t.exit_reason.replace('_', ' ')}</td>
            <td style="color:var(--text-dim)">${d.toLocaleTimeString()}</td>
        </tr>`;
    }).join('');
}

// ---- Chart (TradingView Lightweight Charts) ----
function initChart() {
    const container = document.getElementById('chartContainer');
    if (!container || !window.LightweightCharts) return;

    chart = LightweightCharts.createChart(container, {
        layout: {
            background: { type: 'solid', color: 'transparent' },
            textColor: '#8b949e',
            fontSize: 11,
        },
        grid: {
            vertLines: { color: 'rgba(48, 54, 61, 0.4)' },
            horzLines: { color: 'rgba(48, 54, 61, 0.4)' },
        },
        crosshair: {
            mode: LightweightCharts.CrosshairMode.Normal,
        },
        rightPriceScale: {
            borderColor: '#30363d',
        },
        timeScale: {
            borderColor: '#30363d',
            timeVisible: true,
        },
        handleScroll: true,
        handleScale: true,
    });

    candleSeries = chart.addCandlestickSeries({
        upColor: '#3fb950',
        downColor: '#f85149',
        borderUpColor: '#3fb950',
        borderDownColor: '#f85149',
        wickUpColor: '#3fb950',
        wickDownColor: '#f85149',
    });

    volumeSeries = chart.addHistogramSeries({
        priceFormat: { type: 'volume' },
        priceScaleId: '',
    });

    volumeSeries.priceScale().applyOptions({
        scaleMargins: { top: 0.8, bottom: 0 },
    });

    // Resize observer
    const ro = new ResizeObserver(() => {
        chart.applyOptions({
            width: container.clientWidth,
            height: container.clientHeight,
        });
    });
    ro.observe(container);
}

function updateChart(chartData) {
    if (!candleSeries || !chartData[currentChartSymbol]) return;

    const data = chartData[currentChartSymbol];
    if (!data || !data.timestamps) return;

    const candles = data.timestamps.map((t, i) => ({
        time: Math.floor(new Date(t).getTime() / 1000),
        open: data.open[i],
        high: data.high[i],
        low: data.low[i],
        close: data.close[i],
    }));

    const volumes = data.timestamps.map((t, i) => ({
        time: Math.floor(new Date(t).getTime() / 1000),
        value: data.volume[i],
        color: data.close[i] >= data.open[i]
            ? 'rgba(63, 185, 80, 0.3)'
            : 'rgba(248, 81, 73, 0.3)',
    }));

    candleSeries.setData(candles);
    volumeSeries.setData(volumes);
}

function switchChart(symbol, btn) {
    currentChartSymbol = symbol;

    // Update active tab
    document.querySelectorAll('.chart-tab').forEach(t => t.classList.remove('active'));
    if (btn) btn.classList.add('active');

    // Update chart
    if (state.chart_data) {
        updateChart(state.chart_data);
        if (chart) chart.timeScale().fitContent();
    }
}

// ---- Utilities ----
function formatNum(n) {
    if (n === null || n === undefined) return '0.00';
    const num = parseFloat(n);
    if (isNaN(num)) return '0.00';
    if (Math.abs(num) >= 1000) return num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    if (Math.abs(num) >= 1) return num.toFixed(2);
    return num.toFixed(4);
}

function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

// ---- Init ----
document.addEventListener('DOMContentLoaded', () => {
    initChart();
    connectWebSocket();
});
