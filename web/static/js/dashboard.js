// ============================================================
// Trading Bot Dashboard - WebSocket Real-time Updates
// ============================================================

let ws = null;
let chart = null;
let currentChartSymbol = 'BTC';
let candleSeries = null;
let volumeSeries = null;
let state = {};

// History state
let historyMode = 'ws'; // 'ws' = WebSocket live, 'api' = paginated API
let currentHistoryPage = 1;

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

    // Trade history (only update if in WS mode)
    if (historyMode === 'ws') {
        updateHistory(data.history || []);
    }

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
            <td>${s.entry_price ? '$' + formatNum(s.entry_price) : '\u2014'}</td>
            <td style="color:var(--red)">${s.stop_loss ? '$' + formatNum(s.stop_loss) : '\u2014'}</td>
            <td style="color:var(--green)">${s.take_profit ? '$' + formatNum(s.take_profit) : '\u2014'}</td>
            <td class="reasoning" title="${escapeHtml(s.reasoning || '')}">${s.reasoning || '\u2014'}</td>
        </tr>`;
    }).join('');
}

// ---- Positions Table ----
function updatePositions(positions) {
    const tbody = document.getElementById('positionsBody');
    if (!tbody) return;

    if (!positions.length) {
        tbody.innerHTML = '<tr><td colspan="9" class="empty-state">Aucune position ouverte</td></tr>';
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
            <td><button class="btn-close-position" onclick="closePosition('${p.symbol}')">Close</button></td>
        </tr>`;
    }).join('');
}

// ---- Close Position ----
async function closePosition(symbol) {
    if (!confirm(`Close position ${symbol}?`)) return;

    try {
        const res = await fetch(`/api/positions/${symbol}/close`, { method: 'POST' });
        const data = await res.json();

        if (data.success) {
            showToast(`Position ${symbol} closed`, 'success');
        } else {
            showToast(data.error || 'Failed to close position', 'error');
        }
    } catch (e) {
        showToast('Network error', 'error');
    }
}

// ---- Trade History ----
function renderHistoryRow(t) {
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
        <td>${t.leverage || '-'}x</td>
        <td>${reasonIcon} ${t.exit_reason.replace('_', ' ')}</td>
        <td style="color:var(--text-dim)">${d.toLocaleTimeString()}</td>
    </tr>`;
}

function updateHistory(history) {
    const tbody = document.getElementById('historyBody');
    if (!tbody) return;

    if (!history.length) {
        tbody.innerHTML = '<tr><td colspan="8" class="empty-state">Aucun trade termine</td></tr>';
        return;
    }

    tbody.innerHTML = history.slice().reverse().map(t => renderHistoryRow(t)).join('');
}

// ---- History: API mode (paginated) ----
function toggleHistoryMode() {
    const btn = document.getElementById('historyToggle');
    const filters = document.getElementById('historyFilters');
    const pagination = document.getElementById('historyPagination');

    if (historyMode === 'ws') {
        historyMode = 'api';
        btn.textContent = 'Live View';
        filters.style.display = 'flex';
        pagination.style.display = 'flex';
        loadHistory(1);
    } else {
        historyMode = 'ws';
        btn.textContent = 'View All';
        filters.style.display = 'none';
        pagination.style.display = 'none';
        // Next WS update will refresh
    }
}

async function loadHistory(page) {
    if (page < 1) return;
    currentHistoryPage = page;

    const side = document.getElementById('filterSide')?.value || 'all';
    const symbol = document.getElementById('filterSymbol')?.value || 'all';

    try {
        const res = await fetch(`/api/history?page=${page}&per_page=50&side=${side}&symbol=${symbol}`);
        const data = await res.json();

        const tbody = document.getElementById('historyBody');
        if (!tbody) return;

        if (!data.trades || !data.trades.length) {
            tbody.innerHTML = '<tr><td colspan="8" class="empty-state">Aucun trade trouve</td></tr>';
        } else {
            tbody.innerHTML = data.trades.map(t => renderHistoryRow(t)).join('');
        }

        // Update pagination
        document.getElementById('pageInfo').textContent = `Page ${data.page} / ${data.total_pages} (${data.total} trades)`;
        document.getElementById('prevPage').disabled = data.page <= 1;
        document.getElementById('nextPage').disabled = data.page >= data.total_pages;

        // Update symbol filter dropdown
        const symbolSelect = document.getElementById('filterSymbol');
        const currentVal = symbolSelect.value;
        if (data.symbols && symbolSelect.options.length <= 1) {
            data.symbols.forEach(s => {
                const opt = document.createElement('option');
                opt.value = s;
                opt.textContent = s;
                symbolSelect.appendChild(opt);
            });
        }
        symbolSelect.value = currentVal;
    } catch (e) {
        console.error('Failed to load history:', e);
    }
}

function exportCSV() {
    window.location.href = '/api/history/export';
}

// ---- Settings Panel ----
function toggleSettings() {
    const panel = document.getElementById('settingsPanel');
    const overlay = document.getElementById('settingsOverlay');
    const isOpen = panel.classList.contains('open');

    if (isOpen) {
        panel.classList.remove('open');
        overlay.classList.remove('open');
    } else {
        panel.classList.add('open');
        overlay.classList.add('open');
        loadSettings();
    }
}

async function loadSettings() {
    try {
        const res = await fetch('/api/settings');
        const data = await res.json();

        for (const [key, value] of Object.entries(data)) {
            const el = document.getElementById('set_' + key);
            if (!el) continue;
            if (el.type === 'checkbox') {
                el.checked = value;
            } else {
                el.value = value;
            }
        }
    } catch (e) {
        showToast('Failed to load settings', 'error');
    }
}

async function saveSettings() {
    const fields = [
        'max_risk_per_trade_pct', 'max_total_exposure_pct', 'max_concurrent_positions',
        'max_drawdown_pct', 'default_leverage', 'min_risk_reward_ratio', 'min_confidence',
        'min_volume_24h_usdt', 'max_volume_24h_usdt',
        'sl_atr_multiplier', 'tp_atr_multiplier', 'trailing_stop_enabled',
        'trailing_stop_atr_multiplier', 'llm_temperature',
    ];

    const body = {};
    for (const key of fields) {
        const el = document.getElementById('set_' + key);
        if (!el) continue;
        if (el.type === 'checkbox') {
            body[key] = el.checked;
        } else {
            body[key] = parseFloat(el.value);
        }
    }

    try {
        const res = await fetch('/api/settings', {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
        });
        const data = await res.json();

        if (data.errors && Object.keys(data.errors).length > 0) {
            const msgs = Object.entries(data.errors).map(([k, v]) => `${k}: ${v}`).join(', ');
            showToast(`Errors: ${msgs}`, 'error');
        } else {
            showToast('Settings saved', 'success');
        }
    } catch (e) {
        showToast('Failed to save settings', 'error');
    }
}

// ---- Toast Notifications ----
function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    container.appendChild(toast);

    // Trigger animation
    requestAnimationFrame(() => toast.classList.add('show'));

    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 300);
    }, 3000);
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
