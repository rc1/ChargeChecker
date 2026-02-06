"""
Background scheduler for periodic charger status checks.
Runs at 15-minute intervals to capture charging point availability.
"""

import logging
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from config import CHECK_INTERVAL_MINUTES, LOCATIONS
from chargeplace_client import get_client
from database import get_database

logger = logging.getLogger(__name__)


class StatusChecker:
    """Handles periodic status checking of charging points."""
    
    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self.client = get_client()
        self.db = get_database()
        self.is_running = False
        self.last_check_time = None
        self.last_check_result = None
    
    def check_and_record_status(self):
        """
        Fetch current status and record to database.
        This is called by the scheduler at regular intervals.
        """
        logger.info(f"Starting scheduled status check at {datetime.now()}")
        
        try:
            # Fetch all chargers for monitored locations
            chargers_by_location = self.client.get_all_monitored_chargers()
            
            # Record to database
            self.db.record_all_statuses(chargers_by_location)
            
            # Update last check info
            self.last_check_time = datetime.now()
            
            # Calculate summary
            total_chargers = sum(len(c) for c in chargers_by_location.values())
            total_available = sum(
                sum(1 for c in chargers if c.get('overall_status') == 'AVAILABLE')
                for chargers in chargers_by_location.values()
            )
            total_in_use = sum(
                sum(1 for c in chargers if c.get('overall_status') in ['IN_USE', 'CHARGING'])
                for chargers in chargers_by_location.values()
            )
            
            self.last_check_result = {
                'success': True,
                'timestamp': self.last_check_time.isoformat(),
                'total_chargers': total_chargers,
                'available': total_available,
                'in_use': total_in_use,
                'by_location': {
                    loc: {
                        'count': len(chargers),
                        'available': sum(1 for c in chargers if c.get('overall_status') == 'AVAILABLE'),
                        'in_use': sum(1 for c in chargers if c.get('overall_status') in ['IN_USE', 'CHARGING']),
                    }
                    for loc, chargers in chargers_by_location.items()
                }
            }
            
            logger.info(
                f"Status check complete: {total_chargers} chargers, "
                f"{total_available} available, {total_in_use} in use"
            )
            
            # Run periodic cleanup (once per day approximately)
            if datetime.now().hour == 3 and datetime.now().minute < CHECK_INTERVAL_MINUTES:
                self.db.cleanup_old_data()
            
        except Exception as e:
            logger.error(f"Error during status check: {e}", exc_info=True)
            self.last_check_result = {
                'success': False,
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
    
    def start(self):
        """Start the background scheduler."""
        if self.is_running:
            logger.warning("Scheduler is already running")
            return
        
        # Run initial check immediately
        logger.info("Running initial status check...")
        self.check_and_record_status()
        
        # Schedule periodic checks
        self.scheduler.add_job(
            self.check_and_record_status,
            trigger=IntervalTrigger(minutes=CHECK_INTERVAL_MINUTES),
            id='status_check',
            name='Check charger status',
            replace_existing=True
        )
        
        self.scheduler.start()
        self.is_running = True
        
        logger.info(f"Scheduler started - checking every {CHECK_INTERVAL_MINUTES} minutes")
    
    def stop(self):
        """Stop the background scheduler."""
        if not self.is_running:
            logger.warning("Scheduler is not running")
            return
        
        self.scheduler.shutdown(wait=True)
        self.is_running = False
        logger.info("Scheduler stopped")
    
    def get_status(self) -> dict:
        """Get scheduler status information."""
        return {
            'is_running': self.is_running,
            'check_interval_minutes': CHECK_INTERVAL_MINUTES,
            'last_check_time': self.last_check_time.isoformat() if self.last_check_time else None,
            'last_check_result': self.last_check_result,
            'next_run_time': self._get_next_run_time(),
        }
    
    def _get_next_run_time(self) -> str:
        """Get the next scheduled run time."""
        if not self.is_running:
            return None
        
        job = self.scheduler.get_job('status_check')
        if job and job.next_run_time:
            return job.next_run_time.isoformat()
        return None
    
    def force_check(self):
        """Force an immediate status check."""
        logger.info("Forcing immediate status check...")
        self.check_and_record_status()


# Singleton instance
_checker = None

def get_checker() -> StatusChecker:
    """Get the singleton status checker instance."""
    global _checker
    if _checker is None:
        _checker = StatusChecker()
    return _checker


if __name__ == "__main__":
    # Test the scheduler
    import time
    
    logging.basicConfig(level=logging.INFO)
    
    checker = get_checker()
    checker.start()
    
    print("Scheduler running. Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(60)
            print(f"Status: {checker.get_status()}")
    except KeyboardInterrupt:
        checker.stop()
        print("Stopped.")
