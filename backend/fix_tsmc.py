from database import get_connection
conn = get_connection()
conn.execute("DELETE FROM watchlist WHERE ticker = 'TSMC'")
conn.execute("DELETE FROM fundamentals WHERE ticker = 'TSMC'")
conn.commit()
conn.close()
print("✅ TSMC supprimé")