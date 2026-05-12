import time
import yfinance as yf
from datetime import datetime, timezone, date
from database import get_connection, init_db

# ------------------------------------------------------------------
# Candles (OHLCV)
# ------------------------------------------------------------------

def fetch_candles(ticker: str, interval: str = "5m", period: str = "5d"):
    """
    Récupère les chandeliers depuis Yahoo Finance et les stocke en DB.
    interval : 1m, 5m, 15m, 1h, 1d
    period   : 1d, 5d, 1mo, 3mo, 6mo, 1y
    """
    try:
        data = yf.Ticker(ticker)
        hist = data.history(interval=interval, period=period)

        if hist.empty:
            print(f"⚠️  Aucune donnée pour {ticker} ({interval})")
            return 0

        conn = get_connection()
        cursor = conn.cursor()
        inserted = 0

        for ts, row in hist.iterrows():
            timestamp = ts.strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute("""
                INSERT OR IGNORE INTO candles
                    (ticker, timestamp, open, high, low, close, volume, interval)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                ticker,
                timestamp,
                round(float(row["Open"]), 4),
                round(float(row["High"]), 4),
                round(float(row["Low"]), 4),
                round(float(row["Close"]), 4),
                int(row["Volume"]),
                interval
            ))
            if cursor.rowcount > 0:
                inserted += 1

        conn.commit()
        conn.close()
        print(f"✅ {ticker} ({interval}) — {inserted} nouvelles bougies stockées")
        return inserted

    except Exception as e:
        print(f"❌ Erreur fetch_candles {ticker} : {e}")
        return 0


# ------------------------------------------------------------------
# Fondamentaux
# ------------------------------------------------------------------

def fetch_fundamentals(ticker: str):
    """
    Récupère les indicateurs fondamentaux et les stocke en DB.
    """
    try:
        data = yf.Ticker(ticker)
        info = data.info

        market_cap     = info.get("marketCap")
        eps            = info.get("trailingEps")
        net_income     = info.get("netIncomeToCommon")
        pe_ratio       = info.get("trailingPE")
        volume         = info.get("regularMarketVolume")
        avg_volume     = info.get("averageVolume")
        week_52_high   = info.get("fiftyTwoWeekHigh")
        week_52_low    = info.get("fiftyTwoWeekLow")
        dividend       = info.get("dividendRate")
        dividend_yield = info.get("dividendYield")
        beta           = info.get("beta")
        company_name   = info.get("longName") or info.get("shortName")

        # ── Next Earnings — fix yfinance qui retourne parfois la date passée ──
        next_earnings = None
        candidates = [
            info.get("earningsTimestampStart"),
            info.get("earningsTimestampEnd"),
            info.get("earningsCallTimestampStart"),
            info.get("earningsTimestamp"),
        ]

        for ts in candidates:
            if ts is None:
                continue
            try:
                earnings_date = datetime.fromtimestamp(ts, tz=timezone.utc)
                # On veut une date future ou aujourd'hui
                if earnings_date.date() >= date.today():
                    next_earnings = earnings_date.strftime("%Y-%m-%d")
                    print(f"📅 Next earnings [{ticker}]: {next_earnings} (source timestamp: {ts})")
                    break
            except Exception:
                continue

        # Si aucune date future trouvée, prendre la plus récente disponible
        if next_earnings is None:
            for ts in candidates:
                if ts is None:
                    continue
                try:
                    earnings_date = datetime.fromtimestamp(ts, tz=timezone.utc)
                    next_earnings = earnings_date.strftime("%Y-%m-%d")
                    print(f"📅 Next earnings [{ticker}] (fallback): {next_earnings}")
                    break
                except Exception:
                    continue

        updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO fundamentals (
                ticker, company_name, market_cap, eps, net_income,
                pe_ratio, volume, avg_volume, week_52_high, week_52_low,
                dividend, dividend_yield, beta, next_earnings, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(ticker) DO UPDATE SET
                company_name    = excluded.company_name,
                market_cap      = excluded.market_cap,
                eps             = excluded.eps,
                net_income      = excluded.net_income,
                pe_ratio        = excluded.pe_ratio,
                volume          = excluded.volume,
                avg_volume      = excluded.avg_volume,
                week_52_high    = excluded.week_52_high,
                week_52_low     = excluded.week_52_low,
                dividend        = excluded.dividend,
                dividend_yield  = excluded.dividend_yield,
                beta            = excluded.beta,
                next_earnings   = excluded.next_earnings,
                updated_at      = excluded.updated_at
        """, (
            ticker, company_name, market_cap, eps, net_income,
            pe_ratio, volume, avg_volume, week_52_high, week_52_low,
            dividend, dividend_yield, beta, next_earnings, updated_at
        ))

        conn.commit()
        conn.close()
        print(f"✅ {ticker} — fondamentaux mis à jour")

    except Exception as e:
        print(f"❌ Erreur fetch_fundamentals {ticker} : {e}")


# ------------------------------------------------------------------
# Watchlist complète
# ------------------------------------------------------------------

def fetch_all_watchlist(interval: str = "5m", period: str = "5d"):
    """
    Récupère candles + fondamentaux pour tous les tickers de la watchlist.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT ticker FROM watchlist")
    tickers = [row["ticker"] for row in cursor.fetchall()]
    conn.close()

    print(f"\n🔄 Fetch de {len(tickers)} actions...")
    for ticker in tickers:
        fetch_candles(ticker, interval=interval, period=period)
        fetch_fundamentals(ticker)
        time.sleep(2)
    print("✅ Fetch complet\n")


# ------------------------------------------------------------------
# Test direct
# ------------------------------------------------------------------

if __name__ == "__main__":
    init_db()
    fetch_all_watchlist()