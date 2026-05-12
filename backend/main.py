from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from datetime import datetime, timezone
import os
import yfinance as yf
from database import get_connection, init_db
from fetcher import fetch_candles, fetch_fundamentals, fetch_all_watchlist
from scheduler import start_scheduler

app = FastAPI(title="Stock Tracker API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
frontend_path = os.path.join(BASE_DIR, "frontend")
app.mount("/app", StaticFiles(directory=frontend_path, html=True), name="frontend")

scheduler = None

@app.on_event("startup")
def startup():
    global scheduler
    init_db()
    scheduler = start_scheduler(fetch_all_watchlist)

@app.on_event("shutdown")
def shutdown():
    global scheduler
    if scheduler:
        scheduler.shutdown()
        print("⏰ Scheduler arrêté")

# ------------------------------------------------------------------
# Taux EUR/USD
# ------------------------------------------------------------------

@app.get("/api/fx/eurusd")
def get_eurusd():
    """Retourne le taux EUR/USD en temps réel."""
    try:
        ticker = yf.Ticker("EURUSD=X")
        info = ticker.info
        rate = info.get("regularMarketPrice") or info.get("bid") or info.get("ask")

        if not rate:
            hist = ticker.history(period="1d", interval="1m")
            if not hist.empty:
                rate = float(hist["Close"].iloc[-1])

        if not rate:
            rate = 1.08  # fallback

        print(f"💱 EUR/USD: {rate}")
        return {
            "rate": round(rate, 4),
            "source": "Yahoo Finance",
            "updated_at": datetime.now().strftime("%H:%M:%S")
        }
    except Exception as e:
        print(f"❌ Erreur EUR/USD: {e}")
        return {"rate": 1.08, "source": "fallback", "updated_at": "—"}

# ------------------------------------------------------------------
# Watchlist
# ------------------------------------------------------------------

@app.get("/api/watchlist")
def get_watchlist():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT ticker FROM watchlist ORDER BY ticker")
    tickers = [row["ticker"] for row in cursor.fetchall()]
    conn.close()

    result = []
    for ticker in tickers:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT close FROM candles
            WHERE ticker = ? AND interval = '5m'
            ORDER BY timestamp DESC LIMIT 1
        """, (ticker,))
        last = cursor.fetchone()

        cursor.execute("""
            SELECT open FROM candles
            WHERE ticker = ? AND interval = '5m'
            AND DATE(timestamp) = DATE('now')
            ORDER BY timestamp ASC LIMIT 1
        """, (ticker,))
        today_open = cursor.fetchone()

        if not today_open:
            cursor.execute("""
                SELECT close FROM candles
                WHERE ticker = ? AND interval = '1d'
                ORDER BY timestamp DESC LIMIT 2
            """, (ticker,))
            rows = cursor.fetchall()
            today_open = rows[1] if len(rows) >= 2 else None

        cursor.execute("SELECT company_name FROM fundamentals WHERE ticker = ?", (ticker,))
        fund = cursor.fetchone()
        conn.close()

        if last and today_open:
            close = last["close"]
            open_price = today_open[0]
            change = close - open_price
            change_pct = (change / open_price) * 100 if open_price else 0
            result.append({
                "ticker": ticker,
                "company_name": fund["company_name"] if fund else ticker,
                "price": round(close, 2),
                "change": round(change, 2),
                "change_pct": round(change_pct, 2)
            })
        else:
            result.append({
                "ticker": ticker,
                "company_name": fund["company_name"] if fund else ticker,
                "price": round(last["close"], 2) if last else None,
                "change": None,
                "change_pct": None
            })

    return result

# ------------------------------------------------------------------
# Candles
# ------------------------------------------------------------------

@app.get("/api/candles/{ticker}")
def get_candles(ticker: str, interval: str = "5m", period: str = "5d"):
    ticker = ticker.upper()
    fetch_candles(ticker, interval=interval, period=period)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT timestamp, open, high, low, close, volume
        FROM candles
        WHERE ticker = ? AND interval = ?
        ORDER BY timestamp ASC
    """, (ticker, interval))
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        raise HTTPException(status_code=404, detail=f"Aucune donnée pour {ticker}")

    return [
        {
            "time": row["timestamp"],
            "open": row["open"],
            "high": row["high"],
            "low": row["low"],
            "close": row["close"],
            "volume": row["volume"]
        }
        for row in rows
    ]

# ------------------------------------------------------------------
# Fondamentaux
# ------------------------------------------------------------------

@app.get("/api/fundamentals/{ticker}")
def get_fundamentals(ticker: str):
    ticker = ticker.upper()
    fetch_fundamentals(ticker)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM fundamentals WHERE ticker = ?", (ticker,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail=f"Aucun fondamental pour {ticker}")

    def fmt_large(val):
        if val is None:
            return None
        if val >= 1_000_000_000_000:
            return f"{val / 1_000_000_000_000:.2f}T"
        if val >= 1_000_000_000:
            return f"{val / 1_000_000_000:.2f}B"
        if val >= 1_000_000:
            return f"{val / 1_000_000:.2f}M"
        return str(round(val, 2))

    div_yield = row["dividend_yield"]
    if div_yield is not None:
        div_yield_str = f"{round(div_yield * 100, 2)}%" if div_yield < 0.2 else f"{round(div_yield, 2)}%"
    else:
        div_yield_str = None

    print(f"📊 [{ticker}] Market Cap: {fmt_large(row['market_cap'])} | EPS: {row['eps']} | P/E: {row['pe_ratio']} | Div Yield raw: {row['dividend_yield']} → {div_yield_str}")

    return {
        "ticker": row["ticker"],
        "company_name": row["company_name"],
        "market_cap": fmt_large(row["market_cap"]),
        "eps": round(row["eps"], 2) if row["eps"] else None,
        "net_income": fmt_large(row["net_income"]),
        "pe_ratio": round(row["pe_ratio"], 2) if row["pe_ratio"] else None,
        "volume": fmt_large(row["volume"]),
        "avg_volume": fmt_large(row["avg_volume"]),
        "week_52_high": round(row["week_52_high"], 2) if row["week_52_high"] else None,
        "week_52_low": round(row["week_52_low"], 2) if row["week_52_low"] else None,
        "dividend": round(row["dividend"], 2) if row["dividend"] else None,
        "dividend_yield": div_yield_str,
        "beta": round(row["beta"], 2) if row["beta"] else None,
        "next_earnings": row["next_earnings"],
        "updated_at": row["updated_at"]
    }

# ------------------------------------------------------------------
# Recherche
# ------------------------------------------------------------------

@app.get("/api/search/{ticker}")
def search_ticker(ticker: str):
    ticker = ticker.upper()
    try:
        data = yf.Ticker(ticker)
        info = data.info

        # Yahoo retourne parfois shortName au lieu de longName pour les actions EU
        company_name = (
            info.get("longName") or
            info.get("shortName") or
            info.get("displayName")
        )

        # Vérification supplémentaire — essayer d'avoir un prix
        price = (
            info.get("regularMarketPrice") or
            info.get("currentPrice") or
            info.get("bid")
        )

        print(f"🔍 Search {ticker}: name={company_name} | price={price} | exchange={info.get('exchange')}")

        if not company_name and not price:
            raise HTTPException(status_code=404, detail=f"Ticker {ticker} introuvable")

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO watchlist (ticker) VALUES (?)", (ticker,))
        conn.commit()
        conn.close()

        fetch_candles(ticker)
        fetch_fundamentals(ticker)

        return {
            "ticker": ticker,
            "company_name": company_name or ticker,
            "added": True
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Search error {ticker}: {e}")
        raise HTTPException(status_code=400, detail=str(e))

# ------------------------------------------------------------------
# Statut du marché
# ------------------------------------------------------------------

@app.get("/api/market-status")
def market_status():
    now = datetime.now(timezone.utc)
    weekday = now.weekday()
    is_weekend = weekday >= 5
    current_minutes = now.hour * 60 + now.minute
    open_minutes = 14 * 60 + 30
    close_minutes = 21 * 60
    is_open = not is_weekend and open_minutes <= current_minutes < close_minutes

    return {
        "is_open": is_open,
        "status": "Marché ouvert" if is_open else "Marché fermé",
        "timezone": "NYSE (UTC-4)",
        "opens_at": "09:30 ET",
        "closes_at": "16:00 ET"
    }

# ------------------------------------------------------------------
# Health check
# ------------------------------------------------------------------

@app.get("/")
def root():
    return {"status": "ok", "message": "Stock Tracker API is running"}