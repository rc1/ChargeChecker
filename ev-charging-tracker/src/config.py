"""
Configuration for EV Charging Tracker
"""

import os
from datetime import timedelta

# ChargePlace Scotland API Configuration
CPS_STATIC_API = "https://account.chargeplacescotland.org/api/v3/poi/chargepoint/static"
CPS_DYNAMIC_API = "https://account.chargeplacescotland.org/api/v2/poi/chargepoint/dynamic"
CPS_API_AUTH_KEY = "c3VwcG9ydCtjcHNhcHBAdmVyc2FudHVzLmNvLnVrOmt5YlRYJkZPJCEzcVBOJHlhMVgj"

# HTTP Request Headers
API_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
    "api-auth": CPS_API_AUTH_KEY,
    "Origin": "https://chargeplacescotland.org",
    "Referer": "https://chargeplacescotland.org/cpmap/",
}

# Target locations to monitor
LOCATIONS = {
    "anstruther": {
        "name": "Anstruther",
        "lat": 56.2236,
        "lon": -2.6997,
        "description": "Anstruther fishing village, Fife"
    },
    "st_andrews": {
        "name": "St Andrews",
        "lat": 56.3398,
        "lon": -2.7967,
        "description": "University town, Fife"
    },
    "fairmont": {
        "name": "Fairmont St Andrews",
        "lat": 56.3539,
        "lon": -2.7387,
        "description": "Fairmont Hotel area, outside St Andrews"
    },
}

# Search radius for chargers around each location (in km)
SEARCH_RADIUS_KM = 15

# Scheduler configuration
CHECK_INTERVAL_MINUTES = 15

# Database configuration
DATABASE_PATH = os.environ.get('EV_TRACKER_DB', 'data/ev_charging.db')

# Flask configuration
FLASK_HOST = os.environ.get('FLASK_HOST', '0.0.0.0')
FLASK_PORT = int(os.environ.get('FLASK_PORT', 5000))
FLASK_DEBUG = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'

# Data retention (how long to keep historical data)
DATA_RETENTION_DAYS = 90
