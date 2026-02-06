"""
Database module for storing EV charging historical data.
Uses SQLite for simplicity and portability.
"""

import sqlite3
import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from contextlib import contextmanager
import logging

from config import DATABASE_PATH, DATA_RETENTION_DAYS

logger = logging.getLogger(__name__)


class Database:
    """SQLite database for storing charging point history."""
    
    def __init__(self, db_path: str = None):
        self.db_path = db_path or DATABASE_PATH
        self._ensure_directory()
        self._init_db()
    
    def _ensure_directory(self):
        """Ensure the database directory exists."""
        db_dir = os.path.dirname(self.db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir)
            logger.info(f"Created database directory: {db_dir}")
    
    @contextmanager
    def _get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()
    
    def _init_db(self):
        """Initialize database tables."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Chargers table - stores static charger information
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS chargers (
                    id TEXT PRIMARY KEY,
                    name TEXT,
                    site_id TEXT,
                    site_name TEXT,
                    street TEXT,
                    city TEXT,
                    postcode TEXT,
                    lat REAL,
                    lon REAL,
                    connectors_json TEXT,
                    tariff_json TEXT,
                    location_key TEXT,
                    first_seen TIMESTAMP,
                    last_updated TIMESTAMP
                )
            ''')
            
            # Status history table - stores status snapshots
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS status_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    charger_id TEXT,
                    timestamp TIMESTAMP,
                    overall_status TEXT,
                    connector_statuses_json TEXT,
                    available_connectors INTEGER,
                    total_connectors INTEGER,
                    FOREIGN KEY (charger_id) REFERENCES chargers(id)
                )
            ''')
            
            # Create indexes for common queries
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_status_charger_time 
                ON status_history(charger_id, timestamp)
            ''')
            
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_status_time 
                ON status_history(timestamp)
            ''')
            
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_chargers_location 
                ON chargers(location_key)
            ''')
            
            conn.commit()
            logger.info("Database initialized")
    
    def upsert_charger(self, charger: Dict, location_key: str):
        """
        Insert or update a charger record.
        
        Args:
            charger: Charger data dict
            location_key: The location this charger is associated with
        """
        now = datetime.now()
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO chargers (
                    id, name, site_id, site_name, street, city, postcode,
                    lat, lon, connectors_json, tariff_json, location_key,
                    first_seen, last_updated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    site_name = excluded.site_name,
                    street = excluded.street,
                    city = excluded.city,
                    postcode = excluded.postcode,
                    lat = excluded.lat,
                    lon = excluded.lon,
                    connectors_json = excluded.connectors_json,
                    tariff_json = excluded.tariff_json,
                    last_updated = excluded.last_updated
            ''', (
                charger.get('id'),
                charger.get('name'),
                charger.get('site_id'),
                charger.get('site_name'),
                charger.get('street'),
                charger.get('city'),
                charger.get('postcode'),
                charger.get('lat'),
                charger.get('lon'),
                json.dumps(charger.get('connectors', [])),
                json.dumps(charger.get('tariff', {})),
                location_key,
                now,
                now,
            ))
            
            conn.commit()
    
    def record_status(self, charger_id: str, status_data: Dict):
        """
        Record a status snapshot for a charger.
        
        Args:
            charger_id: The charger ID
            status_data: Status data including overall_status and connector_statuses
        """
        now = datetime.now()
        
        connector_statuses = status_data.get('connector_statuses', [])
        available = sum(1 for cs in connector_statuses if cs.get('status') == 'AVAILABLE')
        total = len(connector_statuses)
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO status_history (
                    charger_id, timestamp, overall_status,
                    connector_statuses_json, available_connectors, total_connectors
                ) VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                charger_id,
                now,
                status_data.get('overall_status', 'UNKNOWN'),
                json.dumps(connector_statuses),
                available,
                total,
            ))
            
            conn.commit()
    
    def record_all_statuses(self, chargers_by_location: Dict[str, List[Dict]]):
        """
        Record status for all chargers in a single transaction.
        
        Args:
            chargers_by_location: Dict mapping location key to charger list
        """
        now = datetime.now()
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            for location_key, chargers in chargers_by_location.items():
                for charger in chargers:
                    # Upsert charger info
                    cursor.execute('''
                        INSERT INTO chargers (
                            id, name, site_id, site_name, street, city, postcode,
                            lat, lon, connectors_json, tariff_json, location_key,
                            first_seen, last_updated
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(id) DO UPDATE SET
                            name = excluded.name,
                            site_name = excluded.site_name,
                            last_updated = excluded.last_updated
                    ''', (
                        charger.get('id'),
                        charger.get('name'),
                        charger.get('site_id'),
                        charger.get('site_name'),
                        charger.get('street'),
                        charger.get('city'),
                        charger.get('postcode'),
                        charger.get('lat'),
                        charger.get('lon'),
                        json.dumps(charger.get('connectors', [])),
                        json.dumps(charger.get('tariff', {})),
                        location_key,
                        now,
                        now,
                    ))
                    
                    # Record status
                    connector_statuses = charger.get('connector_statuses', [])
                    available = sum(1 for cs in connector_statuses if cs.get('status') == 'AVAILABLE')
                    total = len(connector_statuses)
                    
                    cursor.execute('''
                        INSERT INTO status_history (
                            charger_id, timestamp, overall_status,
                            connector_statuses_json, available_connectors, total_connectors
                        ) VALUES (?, ?, ?, ?, ?, ?)
                    ''', (
                        charger.get('id'),
                        now,
                        charger.get('overall_status', 'UNKNOWN'),
                        json.dumps(connector_statuses),
                        available,
                        total,
                    ))
            
            conn.commit()
            logger.info(f"Recorded status for {sum(len(c) for c in chargers_by_location.values())} chargers")
    
    def get_charger(self, charger_id: str) -> Optional[Dict]:
        """Get a charger by ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM chargers WHERE id = ?', (charger_id,))
            row = cursor.fetchone()
            
            if row:
                return self._row_to_charger(row)
            return None
    
    def get_chargers_by_location(self, location_key: str) -> List[Dict]:
        """Get all chargers for a location."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT * FROM chargers WHERE location_key = ?',
                (location_key,)
            )
            return [self._row_to_charger(row) for row in cursor.fetchall()]
    
    def get_all_chargers(self) -> List[Dict]:
        """Get all chargers."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM chargers')
            return [self._row_to_charger(row) for row in cursor.fetchall()]
    
    def _row_to_charger(self, row: sqlite3.Row) -> Dict:
        """Convert a database row to a charger dict."""
        return {
            'id': row['id'],
            'name': row['name'],
            'site_id': row['site_id'],
            'site_name': row['site_name'],
            'street': row['street'],
            'city': row['city'],
            'postcode': row['postcode'],
            'lat': row['lat'],
            'lon': row['lon'],
            'connectors': json.loads(row['connectors_json'] or '[]'),
            'tariff': json.loads(row['tariff_json'] or '{}'),
            'location_key': row['location_key'],
            'first_seen': row['first_seen'],
            'last_updated': row['last_updated'],
        }
    
    def get_status_history(
        self, 
        charger_id: str, 
        start_time: datetime = None,
        end_time: datetime = None,
        limit: int = None
    ) -> List[Dict]:
        """
        Get status history for a charger.
        
        Args:
            charger_id: The charger ID
            start_time: Start of time range (default: 24 hours ago)
            end_time: End of time range (default: now)
            limit: Maximum number of records to return
            
        Returns:
            List of status records, newest first
        """
        if start_time is None:
            start_time = datetime.now() - timedelta(days=1)
        if end_time is None:
            end_time = datetime.now()
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            query = '''
                SELECT * FROM status_history 
                WHERE charger_id = ? AND timestamp BETWEEN ? AND ?
                ORDER BY timestamp DESC
            '''
            params = [charger_id, start_time, end_time]
            
            if limit:
                query += ' LIMIT ?'
                params.append(limit)
            
            cursor.execute(query, params)
            
            return [self._row_to_status(row) for row in cursor.fetchall()]
    
    def get_recent_status(self, charger_id: str) -> Optional[Dict]:
        """Get the most recent status for a charger."""
        history = self.get_status_history(charger_id, limit=1)
        return history[0] if history else None
    
    def get_all_recent_statuses(self) -> Dict[str, Dict]:
        """Get the most recent status for all chargers."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT sh.* FROM status_history sh
                INNER JOIN (
                    SELECT charger_id, MAX(timestamp) as max_time
                    FROM status_history
                    GROUP BY charger_id
                ) latest ON sh.charger_id = latest.charger_id 
                    AND sh.timestamp = latest.max_time
            ''')
            
            return {
                row['charger_id']: self._row_to_status(row)
                for row in cursor.fetchall()
            }
    
    def _row_to_status(self, row: sqlite3.Row) -> Dict:
        """Convert a database row to a status dict."""
        return {
            'id': row['id'],
            'charger_id': row['charger_id'],
            'timestamp': row['timestamp'],
            'overall_status': row['overall_status'],
            'connector_statuses': json.loads(row['connector_statuses_json'] or '[]'),
            'available_connectors': row['available_connectors'],
            'total_connectors': row['total_connectors'],
        }
    
    def get_availability_stats(
        self, 
        charger_id: str = None,
        location_key: str = None,
        start_time: datetime = None,
        end_time: datetime = None
    ) -> Dict:
        """
        Get availability statistics for a charger or location.
        
        Args:
            charger_id: Specific charger ID (optional)
            location_key: Location key to filter by (optional)
            start_time: Start of time range (default: 24 hours ago)
            end_time: End of time range (default: now)
            
        Returns:
            Dictionary with availability statistics
        """
        if start_time is None:
            start_time = datetime.now() - timedelta(days=1)
        if end_time is None:
            end_time = datetime.now()
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            if charger_id:
                cursor.execute('''
                    SELECT 
                        overall_status,
                        COUNT(*) as count
                    FROM status_history
                    WHERE charger_id = ? AND timestamp BETWEEN ? AND ?
                    GROUP BY overall_status
                ''', (charger_id, start_time, end_time))
            elif location_key:
                cursor.execute('''
                    SELECT 
                        sh.overall_status,
                        COUNT(*) as count
                    FROM status_history sh
                    JOIN chargers c ON sh.charger_id = c.id
                    WHERE c.location_key = ? AND sh.timestamp BETWEEN ? AND ?
                    GROUP BY sh.overall_status
                ''', (location_key, start_time, end_time))
            else:
                cursor.execute('''
                    SELECT 
                        overall_status,
                        COUNT(*) as count
                    FROM status_history
                    WHERE timestamp BETWEEN ? AND ?
                    GROUP BY overall_status
                ''', (start_time, end_time))
            
            status_counts = {row['overall_status']: row['count'] for row in cursor.fetchall()}
            total = sum(status_counts.values())
            
            return {
                'status_counts': status_counts,
                'total_records': total,
                'availability_rate': (
                    status_counts.get('AVAILABLE', 0) / total * 100 if total > 0 else 0
                ),
                'time_range': {
                    'start': start_time.isoformat(),
                    'end': end_time.isoformat(),
                }
            }
    
    def get_hourly_availability(
        self,
        charger_id: str = None,
        location_key: str = None,
        days: int = 7
    ) -> List[Dict]:
        """
        Get hourly availability patterns.
        
        Args:
            charger_id: Specific charger ID (optional)
            location_key: Location key to filter by (optional)
            days: Number of days to analyze
            
        Returns:
            List of hourly availability stats
        """
        start_time = datetime.now() - timedelta(days=days)
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            if charger_id:
                cursor.execute('''
                    SELECT 
                        strftime('%H', timestamp) as hour,
                        overall_status,
                        COUNT(*) as count
                    FROM status_history
                    WHERE charger_id = ? AND timestamp >= ?
                    GROUP BY hour, overall_status
                    ORDER BY hour
                ''', (charger_id, start_time))
            elif location_key:
                cursor.execute('''
                    SELECT 
                        strftime('%H', sh.timestamp) as hour,
                        sh.overall_status,
                        COUNT(*) as count
                    FROM status_history sh
                    JOIN chargers c ON sh.charger_id = c.id
                    WHERE c.location_key = ? AND sh.timestamp >= ?
                    GROUP BY hour, sh.overall_status
                    ORDER BY hour
                ''', (location_key, start_time))
            else:
                cursor.execute('''
                    SELECT 
                        strftime('%H', timestamp) as hour,
                        overall_status,
                        COUNT(*) as count
                    FROM status_history
                    WHERE timestamp >= ?
                    GROUP BY hour, overall_status
                    ORDER BY hour
                ''', (start_time,))
            
            # Process into hourly stats
            hourly_data = {}
            for row in cursor.fetchall():
                hour = row['hour']
                if hour not in hourly_data:
                    hourly_data[hour] = {'hour': int(hour), 'statuses': {}, 'total': 0}
                hourly_data[hour]['statuses'][row['overall_status']] = row['count']
                hourly_data[hour]['total'] += row['count']
            
            # Calculate availability rate per hour
            result = []
            for hour in sorted(hourly_data.keys()):
                data = hourly_data[hour]
                available = data['statuses'].get('AVAILABLE', 0)
                rate = available / data['total'] * 100 if data['total'] > 0 else 0
                result.append({
                    'hour': data['hour'],
                    'availability_rate': round(rate, 1),
                    'total_checks': data['total'],
                    'status_breakdown': data['statuses'],
                })
            
            return result
    
    def cleanup_old_data(self, days: int = None):
        """Remove status history older than specified days."""
        days = days or DATA_RETENTION_DAYS
        cutoff = datetime.now() - timedelta(days=days)
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'DELETE FROM status_history WHERE timestamp < ?',
                (cutoff,)
            )
            deleted = cursor.rowcount
            conn.commit()
            
            if deleted > 0:
                logger.info(f"Deleted {deleted} old status records (older than {days} days)")
            
            return deleted


# Singleton instance
_db = None

def get_database() -> Database:
    """Get the singleton database instance."""
    global _db
    if _db is None:
        _db = Database()
    return _db


if __name__ == "__main__":
    # Test the database
    logging.basicConfig(level=logging.INFO)
    
    db = get_database()
    
    # Test charger operations
    test_charger = {
        'id': 'test123',
        'name': 'Test Charger',
        'site_id': 'site1',
        'site_name': 'Test Location',
        'street': '123 Test St',
        'city': 'St Andrews',
        'postcode': 'KY16 9XW',
        'lat': 56.3398,
        'lon': -2.7967,
        'connectors': [{'connector_id': '1', 'type': 'AC', 'plug_type': 'Type 2'}],
        'tariff': {'amount': '0.40', 'currency': 'GBP'},
    }
    
    db.upsert_charger(test_charger, 'st_andrews')
    print("Charger inserted")
    
    # Test status recording
    db.record_status('test123', {
        'overall_status': 'AVAILABLE',
        'connector_statuses': [{'connector_id': '1', 'status': 'AVAILABLE'}]
    })
    print("Status recorded")
    
    # Test retrieval
    charger = db.get_charger('test123')
    print(f"Retrieved charger: {charger['site_name']}")
    
    history = db.get_status_history('test123')
    print(f"Status history: {len(history)} records")
