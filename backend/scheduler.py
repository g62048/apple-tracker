from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timezone
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def is_market_open():
    """Vérifie si le marché NYSE est ouvert."""
    now = datetime.now(timezone.utc)
    weekday = now.weekday()  # 0=lundi, 6=dimanche
    if weekday >= 5:
        return False
    current_minutes = now.hour * 60 + now.minute
    open_minutes = 14 * 60 + 30   # 14h30 UTC
    close_minutes = 21 * 60        # 21h00 UTC
    return open_minutes <= current_minutes < close_minutes

def refresh_job(fetch_all_watchlist):
    """Job exécuté toutes les 5 minutes."""
    if is_market_open():
        logger.info(f"🔄 [{datetime.now().strftime('%H:%M:%S')}] Marché ouvert — refresh des données...")
        fetch_all_watchlist(interval="5m", period="5d")
        logger.info(f"✅ [{datetime.now().strftime('%H:%M:%S')}] Refresh terminé")
    else:
        logger.info(f"💤 [{datetime.now().strftime('%H:%M:%S')}] Marché fermé — pas de refresh")

def start_scheduler(fetch_all_watchlist):
    """Démarre le scheduler en arrière-plan."""
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        func=lambda: refresh_job(fetch_all_watchlist),
        trigger=IntervalTrigger(minutes=5),
        id="refresh_watchlist",
        name="Refresh watchlist toutes les 5 min",
        replace_existing=True
    )
    scheduler.start()
    logger.info("⏰ Scheduler démarré — refresh toutes les 5 min (marché ouvert uniquement)")
    return scheduler