# EV Charging Tracker - Fife, Scotland

A web application that tracks public electric vehicle charging points in Anstruther, St Andrews, and the Fairmont Hotel area outside St Andrews. The app captures and displays charging point availability over time, with automatic status checks every 15 minutes.

## Features

- **Real-time Status**: View current availability of all charging points
- **Background Monitoring**: Automatic status checks every 15 minutes
- **Historical Data**: Track when chargers are in use vs. available over time
- **Interactive Dashboard**: Modern web UI with charts and filtering
- **Location-based View**: Filter chargers by Anstruther, St Andrews, or Fairmont areas
- **Detailed Statistics**: Hourly availability patterns and usage trends

## Data Source

The app uses the **ChargePlace Scotland** API, which provides:
- Location data for all public chargers in Scotland
- Real-time connector status (Available, In Use, Offline, etc.)
- Connector details (Type 2, CHAdeMO, CCS, power ratings)
- Tariff/pricing information

## Monitored Locations

1. **Anstruther** - Fishing village in Fife (20 chargers within 15km)
2. **St Andrews** - University town in Fife (33 chargers within 15km)
3. **Fairmont St Andrews** - Luxury hotel area (28 chargers within 15km)

Total: 38 unique charging points being monitored

## Installation

### Prerequisites
- Python 3.8+
- pip

### Setup

1. Clone or download the repository:
```bash
cd ev-charging-tracker
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Run the application:
```bash
python run.py
```

4. Open your browser to `http://localhost:5000`

## Project Structure

```
ev-charging-tracker/
├── src/
│   ├── app.py              # Flask web application
│   ├── config.py           # Configuration settings
│   ├── chargeplace_client.py # ChargePlace Scotland API client
│   ├── database.py         # SQLite database for historical data
│   └── scheduler.py        # Background scheduler for status checks
├── templates/
│   └── index.html          # Main dashboard template
├── static/
│   ├── css/
│   │   └── style.css       # Stylesheet
│   └── js/
│       └── app.js          # Frontend JavaScript
├── tests/
│   ├── test_chargeplace_final.py    # Validated data source test
│   ├── test_open_charge_map.py      # Open Charge Map test
│   └── ...                          # Other test scripts
├── data/
│   └── ev_charging.db      # SQLite database (created on first run)
├── requirements.txt
├── run.py                  # Entry point
├── RESEARCH.md            # Data source research notes
└── README.md
```

## Configuration

Edit `src/config.py` to modify:

- `CHECK_INTERVAL_MINUTES`: How often to check status (default: 15)
- `SEARCH_RADIUS_KM`: Radius around each location (default: 15km)
- `FLASK_PORT`: Web server port (default: 5000)
- `DATA_RETENTION_DAYS`: How long to keep historical data (default: 90)

## API Endpoints

- `GET /` - Main dashboard
- `GET /api/status` - Current status of all chargers
- `GET /api/charger/<id>` - Detailed info and history for a charger
- `GET /api/history/<location>` - Historical data for a location
- `GET /api/stats` - Overall statistics
- `GET /api/scheduler` - Background scheduler status
- `POST /api/scheduler/check` - Force immediate status check

## Technology Stack

- **Backend**: Python, Flask
- **Database**: SQLite
- **Scheduler**: APScheduler
- **Frontend**: Vanilla JavaScript, Chart.js
- **Data Source**: ChargePlace Scotland API

## Screenshots

The dashboard shows:
- Summary cards (total chargers, available, in use, offline)
- Location filter tabs
- Charger cards with real-time status
- Connector-level status indicators
- Availability charts over time
- Hourly usage patterns

## Development

### Running Tests

```bash
# Test data source connectivity
cd tests
python test_chargeplace_final.py
```

### Adding New Locations

Edit `src/config.py` to add locations to the `LOCATIONS` dictionary:

```python
LOCATIONS = {
    "new_location": {
        "name": "Location Name",
        "lat": 56.1234,
        "lon": -2.5678,
        "description": "Description"
    },
    ...
}
```

## License

MIT License

## Acknowledgments

- Data provided by [ChargePlace Scotland](https://chargeplacescotland.org)
- Icons from [Heroicons](https://heroicons.com)
