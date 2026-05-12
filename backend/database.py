import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "stock_data.db")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # Table des chandeliers (OHLCV)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS candles (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker      TEXT NOT NULL,
            timestamp   TEXT NOT NULL,
            open        REAL NOT NULL,
            high        REAL NOT NULL,
            low         REAL NOT NULL,
            close       REAL NOT NULL,
            volume      INTEGER NOT NULL,
            interval    TEXT NOT NULL,
            UNIQUE(ticker, timestamp, interval)
        )
    """)

    # Table des indicateurs fondamentaux
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS fundamentals (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker          TEXT NOT NULL UNIQUE,
            company_name    TEXT,
            market_cap      REAL,
            eps             REAL,
            net_income      REAL,
            pe_ratio        REAL,
            volume          INTEGER,
            avg_volume      INTEGER,
            week_52_high    REAL,
            week_52_low     REAL,
            dividend        REAL,
            dividend_yield  REAL,
            beta            REAL,
            next_earnings   TEXT,
            updated_at      TEXT
        )
    """)

    # Table de la watchlist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS watchlist (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker      TEXT NOT NULL UNIQUE,
            added_at    TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Watchlist par défaut
    default_tickers = ["AAPL", "TSLA", "MSFT", "GOOG", "META", "NVDA", "AMD", "TSMC", "BLK"]
    for ticker in default_tickers:
        cursor.execute("""
            INSERT OR IGNORE INTO watchlist (ticker) VALUES (?)
        """, (ticker,))

    conn.commit()
    conn.close()
    print("✅ Base de données initialisée")

if __name__ == "__main__":
    init_db()