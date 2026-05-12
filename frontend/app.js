const API = 'http://127.0.0.1:8000';
let selectedTicker = 'AAPL';
let currentInterval = '15m';
let currentPeriod = '1mo';
let chart = null;
let candleSeries = null;
let volumeSeries = null;
let eurUsdRate = null;
let currentCandleData = [];

// ── État des indicateurs ──
const indicators = {
  vwap:   { active: false, series: null, color: '#ff9800' },
  sma20:  { active: false, series: null, color: '#26a69a' },
  sma200: { active: false, series: null, color: '#388bfd' }
};

// ── Init Chart ──
function initChart() {
  const container = document.getElementById('chartContainer');
  chart = LightweightCharts.createChart(container, {
    layout: {
      background: { type: 'solid', color: '#0d1117' },
      textColor: '#8b949e',
    },
    grid: {
      vertLines: { color: '#21262d' },
      horzLines: { color: '#21262d' },
    },
    crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
    rightPriceScale: { borderColor: '#30363d' },
    timeScale: {
      borderColor: '#30363d',
      timeVisible: true,
      secondsVisible: false,
    },
    width: container.clientWidth,
    height: container.clientHeight,
  });

  candleSeries = chart.addCandlestickSeries({
    upColor: '#26a69a',
    downColor: '#ef5350',
    borderUpColor: '#26a69a',
    borderDownColor: '#ef5350',
    wickUpColor: '#26a69a',
    wickDownColor: '#ef5350',
  });

  volumeSeries = chart.addHistogramSeries({
    priceFormat: { type: 'volume' },
    priceScaleId: 'volume',
  });

  chart.priceScale('volume').applyOptions({
    scaleMargins: { top: 0.85, bottom: 0 },
  });

  const resizeObserver = new ResizeObserver(() => {
    chart.resize(container.clientWidth, container.clientHeight);
  });
  resizeObserver.observe(container);
}

// ── Horloge ──
function startClock() {
  const el = document.getElementById('currentTime');
  function tick() {
    el.textContent = new Date().toLocaleTimeString('fr-FR');
  }
  tick();
  setInterval(tick, 1000);
}

// ── Marché ──
async function loadMarketStatus() {
  try {
    const res = await fetch(`${API}/api/market-status`);
    const data = await res.json();
    const label = document.getElementById('marketLabel');
    const dot = document.querySelector('.market-status .dot');
    label.textContent = data.status;
    dot.className = 'dot ' + (data.is_open ? 'open' : 'closed');
    const detailMarket = document.getElementById('detailMarket');
    detailMarket.innerHTML = `<span class="dot ${data.is_open ? 'open' : 'closed'}"></span> ${data.status}`;
  } catch (e) {
    console.error('Erreur market status:', e);
  }
}

// ── EUR/USD ──
async function loadEurUsd() {
  try {
    const res = await fetch(`${API}/api/fx/eurusd`);
    const data = await res.json();
    eurUsdRate = data.rate;
    console.log(`💱 Taux EUR/USD: ${eurUsdRate} (source: ${data.source})`);
    updateEurDisplay();
  } catch (e) {
    console.error('❌ Erreur EUR/USD:', e);
    eurUsdRate = 1.08;
  }
}

function updateEurDisplay() {
  const priceEl = document.getElementById('detailPrice');
  const currentPrice = parseFloat(priceEl.textContent.replace('$', ''));
  if (!isNaN(currentPrice) && eurUsdRate) {
    const eur = (currentPrice / eurUsdRate).toFixed(2);
    document.getElementById('eurPrice').textContent = `≈ €${eur}`;
    console.log(`💱 $${currentPrice} → €${eur} (taux: ${eurUsdRate})`);
  }
}

// ── Toggle indicateur ──
function toggleIndicator(name) {
  const ind = indicators[name];
  ind.active = !ind.active;

  const badge = document.getElementById(`${name}Badge`);
  if (ind.active) {
    badge.classList.add('active');
    console.log(`📊 Indicateur ${name} activé`);
    if (currentCandleData.length > 0) {
      drawIndicator(name, currentCandleData, currentInterval);
    }
  } else {
    badge.classList.remove('active');
    if (ind.series) {
      chart.removeSeries(ind.series);
      ind.series = null;
    }
    console.log(`📊 Indicateur ${name} désactivé`);
  }
}

// ── Dessiner un indicateur ──
function drawIndicator(name, data, interval) {
  const ind = indicators[name];
  if (!ind.active) return;

  if (ind.series) {
    chart.removeSeries(ind.series);
    ind.series = null;
  }

  let lineData = [];

  if (name === 'vwap') {
    const isIntraday = ['1m', '5m', '15m', '1h'].includes(interval);
    if (!isIntraday) {
      console.warn('⚠️ VWAP uniquement disponible en intraday');
      document.getElementById('vwapBadge').classList.remove('active');
      indicators.vwap.active = false;
      return;
    }
    let cumulativeTPV = 0;
    let cumulativeVolume = 0;
    let lastDate = null;

    lineData = data.map(d => {
      const date = new Date(d.time).toDateString();
      if (date !== lastDate) {
        cumulativeTPV = 0;
        cumulativeVolume = 0;
        lastDate = date;
      }
      const typicalPrice = (d.high + d.low + d.close) / 3;
      cumulativeTPV += typicalPrice * d.volume;
      cumulativeVolume += d.volume;
      const vwap = cumulativeVolume > 0 ? cumulativeTPV / cumulativeVolume : d.close;
      return {
        time: Math.floor(new Date(d.time).getTime() / 1000),
        value: parseFloat(vwap.toFixed(4))
      };
    });

  } else if (name === 'sma20') {
    if (data.length < 20) {
      console.warn('⚠️ Pas assez de données pour SMA 20');
      return;
    }
    lineData = data.map((_, i) => {
      if (i < 19) return null;
      const slice = data.slice(i - 19, i + 1);
      const avg = slice.reduce((s, d) => s + d.close, 0) / 20;
      return {
        time: Math.floor(new Date(data[i].time).getTime() / 1000),
        value: parseFloat(avg.toFixed(4))
      };
    }).filter(Boolean);

  } else if (name === 'sma200') {
    const isDaily = ['1d', '1wk'].includes(interval);
    if (!isDaily) {
      console.warn('⚠️ SMA 200 uniquement disponible en vue 1J/1S');
      document.getElementById('sma200Badge').classList.remove('active');
      indicators.sma200.active = false;
      return;
    }
    if (data.length < 200) {
      console.warn('⚠️ Pas assez de données pour SMA 200');
      return;
    }
    lineData = data.map((_, i) => {
      if (i < 199) return null;
      const slice = data.slice(i - 199, i + 1);
      const avg = slice.reduce((s, d) => s + d.close, 0) / 200;
      return {
        time: Math.floor(new Date(data[i].time).getTime() / 1000),
        value: parseFloat(avg.toFixed(4))
      };
    }).filter(Boolean);
  }

  if (lineData.length === 0) {
    console.warn(`⚠️ Aucune donnée calculée pour ${name}`);
    return;
  }

  ind.series = chart.addLineSeries({
    color: ind.color,
    lineWidth: 2,
    priceLineVisible: false,
    lastValueVisible: true,
    crosshairMarkerVisible: false,
    title: name.toUpperCase(),
  });

  ind.series.setData(lineData);
  console.log(`📊 ${name.toUpperCase()} tracé (${lineData.length} points)`);
}

// ── Recalculer tous les indicateurs actifs ──
function redrawActiveIndicators(data, interval) {
  currentCandleData = data;
  Object.keys(indicators).forEach(name => {
    if (indicators[name].active) {
      drawIndicator(name, data, interval);
    }
  });
}

// ── SMA helper ──
function computeSMA(data, period) {
  return data.map((_, i) => {
    if (i < period - 1) return null;
    const slice = data.slice(i - period + 1, i + 1);
    const avg = slice.reduce((sum, d) => sum + d.close, 0) / period;
    return {
      time: Math.floor(new Date(data[i].time).getTime() / 1000),
      value: parseFloat(avg.toFixed(2))
    };
  }).filter(Boolean);
}

// ── Badges indicateurs ──
function computeAndDisplayIndicators(data, interval) {
  const isIntraday = ['1m', '5m', '15m', '1h'].includes(interval);
  const isDaily = ['1d', '1wk'].includes(interval);

  // VWAP
  if (isIntraday) {
    const lastDate = new Date(data[data.length - 1].time).toDateString();
    const lastSessionData = data.filter(d => new Date(d.time).toDateString() === lastDate);
    if (lastSessionData.length > 0) {
      const totalVolume = lastSessionData.reduce((s, d) => s + d.volume, 0);
      const vwap = lastSessionData.reduce((s, d) => s + d.close * d.volume, 0) / totalVolume;
      document.getElementById('vwapBadge').textContent = `VWAP · $${vwap.toFixed(2)}`;
    }
    document.getElementById('vwapBadge').style.opacity = '1';
    document.getElementById('vwapBadge').style.cursor = 'pointer';
  } else {
    document.getElementById('vwapBadge').textContent = `VWAP · intraday only`;
    document.getElementById('vwapBadge').style.opacity = '0.4';
    document.getElementById('vwapBadge').style.cursor = 'not-allowed';
    if (indicators.vwap.active) toggleIndicator('vwap');
  }

  // SMA 20
  if (data.length >= 20) {
    const sma20 = computeSMA(data, 20);
    if (sma20.length > 0) {
      document.getElementById('sma20Badge').textContent = `SMA 20 · $${sma20[sma20.length - 1].value}`;
    }
    document.getElementById('sma20Badge').style.opacity = '1';
    document.getElementById('sma20Badge').style.cursor = 'pointer';
  } else {
    document.getElementById('sma20Badge').textContent = `SMA 20 · N/A`;
    document.getElementById('sma20Badge').style.opacity = '0.4';
  }

  // SMA 200
  if (isDaily && data.length >= 200) {
    const sma200 = computeSMA(data, 200);
    if (sma200.length > 0) {
      document.getElementById('sma200Badge').textContent = `SMA 200 · $${sma200[sma200.length - 1].value}`;
    }
    document.getElementById('sma200Badge').style.opacity = '1';
    document.getElementById('sma200Badge').style.cursor = 'pointer';
  } else if (!isDaily) {
    document.getElementById('sma200Badge').textContent = `SMA 200 · vue 1J only`;
    document.getElementById('sma200Badge').style.opacity = '0.4';
    document.getElementById('sma200Badge').style.cursor = 'not-allowed';
    if (indicators.sma200.active) toggleIndicator('sma200');
  } else {
    document.getElementById('sma200Badge').textContent = `SMA 200 · données insuffisantes`;
    document.getElementById('sma200Badge').style.opacity = '0.4';
  }

  redrawActiveIndicators(data, interval);
}

// ── Candles ──
async function loadCandles(ticker, interval, period) {
  try {
    const res = await fetch(`${API}/api/candles/${ticker}?interval=${interval}&period=${period}`);
    if (!res.ok) throw new Error('Ticker introuvable');
    const data = await res.json();

    if (data.length === 0) {
      console.warn(`⚠️ Aucune donnée pour ${ticker} (${interval})`);
      return;
    }

    console.log(`📈 [${ticker}] ${data.length} bougies | interval: ${interval} | période: ${period}`);
    console.log(`   Première: ${data[0].time} | Dernière: ${data[data.length-1].time}`);
    console.log(`   Prix actuel: $${data[data.length-1].close}`);

    const candles = data.map(d => ({
      time: Math.floor(new Date(d.time).getTime() / 1000),
      open: d.open,
      high: d.high,
      low: d.low,
      close: d.close,
    }));

    const volumes = data.map(d => ({
      time: Math.floor(new Date(d.time).getTime() / 1000),
      value: d.volume,
      color: d.close >= d.open ? 'rgba(38,166,154,0.4)' : 'rgba(239,83,80,0.4)',
    }));

    candleSeries.setData(candles);
    volumeSeries.setData(volumes);
    chart.timeScale().fitContent();

    computeAndDisplayIndicators(data, interval);
    updatePriceDisplay(data, interval);

  } catch (e) {
    console.error('❌ Erreur loadCandles:', e);
  }
}

// ── Prix affiché ──
function updatePriceDisplay(data, interval) {
  const last = data[data.length - 1];
  const currentPrice = last.close;
  const lastDate = new Date(last.time).toDateString();
  const lastSessionCandles = data.filter(d => new Date(d.time).toDateString() === lastDate);

  let change, changeLabel;

  if (lastSessionCandles.length > 0) {
    const dayOpen = lastSessionCandles[0].open;
    change = currentPrice - dayOpen;
    const isToday = lastDate === new Date().toDateString();
    changeLabel = isToday ? "aujourd'hui" : "dernière séance";
    console.log(`💰 Prix: $${currentPrice} | Open ${changeLabel}: $${dayOpen} | Change: ${change >= 0 ? '+' : ''}${change.toFixed(2)}`);
  } else {
    change = currentPrice - data[0].close;
    changeLabel = 'période';
  }

  const pct = ((change / (currentPrice - change)) * 100).toFixed(2);
  const sign = change >= 0 ? '+' : '';
  const label = `${sign}${change.toFixed(2)} (${sign}${pct}%) [${changeLabel}]`;

  document.getElementById('selectedPrice').textContent = `$${currentPrice.toFixed(2)}`;
  const changeEl = document.getElementById('selectedChange');
  changeEl.textContent = label;
  changeEl.className = 'price-change ' + (change >= 0 ? 'up' : 'down');

  document.getElementById('detailPrice').textContent = `$${currentPrice.toFixed(2)}`;
  const detailChange = document.getElementById('detailChange');
  detailChange.textContent = label;
  detailChange.className = 'detail-change ' + (change >= 0 ? 'up' : 'down');

  updateEurDisplay();
}

// ── Watchlist ──
async function loadWatchlist() {
  try {
    const res = await fetch(`${API}/api/watchlist`);
    const data = await res.json();
    const container = document.getElementById('watchlistItems');
    document.getElementById('watchlistCount').textContent = data.length;

    container.innerHTML = data.map(item => `
      <div class="watchlist-item ${item.ticker === selectedTicker ? 'active' : ''}"
           onclick="selectTicker('${item.ticker}', '${item.company_name}')">
        <div>
          <div class="wl-ticker">${item.ticker}</div>
          <div class="wl-company">${item.company_name || ''}</div>
        </div>
        <div>
          <div class="wl-price">${item.price !== null ? '$' + item.price.toFixed(2) : '—'}</div>
          <div class="wl-eur">${item.price && eurUsdRate ? '€' + (item.price / eurUsdRate).toFixed(2) : ''}</div>
        </div>
        <div class="wl-chg ${item.change_pct >= 0 ? 'up' : 'down'}">
          ${item.change_pct !== null ? (item.change_pct >= 0 ? '+' : '') + item.change_pct.toFixed(2) + '%' : '—'}
        </div>
      </div>
    `).join('');

  } catch (e) {
    document.getElementById('watchlistItems').innerHTML = '<div class="error">Erreur chargement</div>';
  }
}

// ── Sélection d'une action ──
function selectTicker(ticker, companyName) {
  selectedTicker = ticker;
  document.getElementById('selectedTicker').textContent = ticker;
  document.getElementById('selectedCompany').textContent = companyName || ticker;
  document.getElementById('detailTicker').textContent = ticker;

  document.querySelectorAll('.watchlist-item').forEach(el => el.classList.remove('active'));
  event.currentTarget.classList.add('active');

  loadCandles(ticker, currentInterval, currentPeriod);
  loadFundamentals(ticker);
}

// ── Fondamentaux ──
async function loadFundamentals(ticker) {
  try {
    const res = await fetch(`${API}/api/fundamentals/${ticker}`);
    const d = await res.json();
    const grid = document.getElementById('fundamentalsGrid');
    const rows = [
      ['Market Cap',       d.market_cap      ?? '—'],
      ['EPS',              d.eps !== null ? `$${d.eps}` : '—'],
      ['Revenu net',       d.net_income      ?? '—'],
      ['P/E Ratio',        d.pe_ratio        ?? '—'],
      ['Volume',           d.volume          ?? '—'],
      ['Vol. moyen',       d.avg_volume      ?? '—'],
      ['52S Haut',         d.week_52_high !== null ? `$${d.week_52_high}` : '—'],
      ['52S Bas',          d.week_52_low  !== null ? `$${d.week_52_low}`  : '—'],
      ['Dividende',        d.dividend !== null ? `$${d.dividend}` : '—'],
      ['Div. Yield',       d.dividend_yield  ?? '—'],
      ['Beta',             d.beta            ?? '—'],
      ['Proch. résultats', d.next_earnings   ?? '—'],
    ];
    grid.innerHTML = rows.map(([label, value]) => `
      <div class="fund-row">
        <span class="fund-label">${label}</span>
        <span class="fund-value">${value}</span>
      </div>
    `).join('');
  } catch (e) {
    document.getElementById('fundamentalsGrid').innerHTML = '<div class="error">Erreur</div>';
  }
}

// ── Recherche ──
async function searchTicker() {
  const input = document.getElementById('searchInput');
  const ticker = input.value.trim().toUpperCase();
  if (!ticker) return;

  try {
    const res = await fetch(`${API}/api/search/${ticker}`);
    const data = await res.json();

    if (!res.ok) {
      console.warn(`⚠️ Ticker ${ticker} non trouvé: ${data.detail}`);
      return;
    }

    console.log(`✅ Ticker trouvé: ${data.ticker} — ${data.company_name}`);
    input.value = '';

    selectedTicker = data.ticker;
    document.getElementById('selectedTicker').textContent = data.ticker;
    document.getElementById('selectedCompany').textContent = data.company_name || data.ticker;
    document.getElementById('detailTicker').textContent = data.ticker;

    await loadCandles(data.ticker, currentInterval, currentPeriod);
    await loadFundamentals(data.ticker);
    await loadWatchlist();

  } catch (e) {
    console.error(`❌ Erreur recherche ${ticker}:`, e);
  }
}

// ── Périodes ──
document.querySelectorAll('.period-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.period-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    currentInterval = btn.dataset.interval;
    currentPeriod = btn.dataset.period;
    loadCandles(selectedTicker, currentInterval, currentPeriod);
  });
});

// ── Listeners indicateurs ──
document.getElementById('vwapBadge').addEventListener('click', () => toggleIndicator('vwap'));
document.getElementById('sma20Badge').addEventListener('click', () => toggleIndicator('sma20'));
document.getElementById('sma200Badge').addEventListener('click', () => toggleIndicator('sma200'));

// ── Recherche ──
document.getElementById('searchBtn').addEventListener('click', searchTicker);
document.getElementById('searchInput').addEventListener('keydown', e => {
  if (e.key === 'Enter') searchTicker();
});

// ── Init ──
document.addEventListener('DOMContentLoaded', () => {
  initChart();
  loadMarketStatus();
  loadEurUsd();
  loadWatchlist();
  loadCandles(selectedTicker, currentInterval, currentPeriod);
  loadFundamentals(selectedTicker);
  startClock();
  setInterval(loadMarketStatus, 60000);
  setInterval(loadEurUsd, 300000);
  setInterval(() => {
    loadWatchlist();
    loadCandles(selectedTicker, currentInterval, currentPeriod);
    loadFundamentals(selectedTicker);
  }, 300000);
});