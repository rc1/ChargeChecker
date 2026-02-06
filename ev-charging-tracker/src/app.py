"""
Flask web application for EV Charging Tracker.
Provides a web UI to view charging point status and history.
"""

import os
import sys
import logging
from datetime import datetime, timedelta
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS

# Add src to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import FLASK_HOST, FLASK_PORT, FLASK_DEBUG, LOCATIONS, CHECK_INTERVAL_MINUTES
from chargeplace_client import get_client
from database import get_database
from scheduler import get_checker

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create Flask app
app = Flask(__name__, 
    template_folder='../templates',
    static_folder='../static'
)
CORS(app)

# Initialize components
client = get_client()
db = get_database()
checker = get_checker()


@app.route('/')
def index():
    """Main dashboard page."""
    return render_template('index.html', 
        locations=LOCATIONS,
        check_interval=CHECK_INTERVAL_MINUTES
    )


@app.route('/api/status')
def api_status():
    """Get current status of all chargers."""
    try:
        chargers_by_location = client.get_all_monitored_chargers()
        
        # Calculate summary
        summary = {
            'total_chargers': 0,
            'available': 0,
            'in_use': 0,
            'offline': 0,
            'unknown': 0,
        }
        
        for chargers in chargers_by_location.values():
            summary['total_chargers'] += len(chargers)
            for c in chargers:
                status = c.get('overall_status', 'UNKNOWN')
                if status == 'AVAILABLE':
                    summary['available'] += 1
                elif status in ['IN_USE', 'CHARGING', 'OCCUPIED']:
                    summary['in_use'] += 1
                elif status in ['OFFLINE', 'OUT_OF_SERVICE', 'UNAVAILABLE']:
                    summary['offline'] += 1
                else:
                    summary['unknown'] += 1
        
        return jsonify({
            'success': True,
            'timestamp': datetime.now().isoformat(),
            'summary': summary,
            'locations': {
                loc_key: {
                    'name': LOCATIONS[loc_key]['name'],
                    'description': LOCATIONS[loc_key].get('description', ''),
                    'chargers': [
                        {
                            'id': c['id'],
                            'site_name': c['site_name'],
                            'address': f"{c['street']}, {c['city']} {c['postcode']}",
                            'lat': c['lat'],
                            'lon': c['lon'],
                            'distance_km': c['distance_km'],
                            'overall_status': c['overall_status'],
                            'connectors': c['connectors'],
                            'connector_statuses': c['connector_statuses'],
                            'tariff': c.get('tariff', {}),
                        }
                        for c in chargers
                    ]
                }
                for loc_key, chargers in chargers_by_location.items()
            }
        })
    except Exception as e:
        logger.error(f"Error fetching status: {e}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/charger/<charger_id>')
def api_charger_detail(charger_id):
    """Get detailed info and history for a specific charger."""
    try:
        # Get charger info from database
        charger = db.get_charger(charger_id)
        
        if not charger:
            return jsonify({'success': False, 'error': 'Charger not found'}), 404
        
        # Get recent history
        days = int(request.args.get('days', 7))
        start_time = datetime.now() - timedelta(days=days)
        history = db.get_status_history(charger_id, start_time=start_time)
        
        # Get hourly availability pattern
        hourly_pattern = db.get_hourly_availability(charger_id=charger_id, days=days)
        
        # Get current status from API
        location = LOCATIONS.get(charger['location_key'])
        if location:
            current_chargers = client.get_chargers_near_coordinates(
                location['lat'], location['lon'], radius_km=20
            )
            current_status = next(
                (c for c in current_chargers if c['id'] == charger_id), 
                None
            )
        else:
            current_status = None
        
        return jsonify({
            'success': True,
            'charger': charger,
            'current_status': current_status,
            'history': history,
            'hourly_pattern': hourly_pattern,
        })
    except Exception as e:
        logger.error(f"Error fetching charger detail: {e}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/history/<location_key>')
def api_location_history(location_key):
    """Get historical data for a location."""
    try:
        if location_key not in LOCATIONS:
            return jsonify({'success': False, 'error': 'Location not found'}), 404
        
        days = int(request.args.get('days', 7))
        start_time = datetime.now() - timedelta(days=days)
        
        # Get availability stats
        stats = db.get_availability_stats(
            location_key=location_key, 
            start_time=start_time
        )
        
        # Get hourly pattern
        hourly_pattern = db.get_hourly_availability(
            location_key=location_key, 
            days=days
        )
        
        # Get chargers for this location
        chargers = db.get_chargers_by_location(location_key)
        
        return jsonify({
            'success': True,
            'location': LOCATIONS[location_key],
            'stats': stats,
            'hourly_pattern': hourly_pattern,
            'chargers': chargers,
        })
    except Exception as e:
        logger.error(f"Error fetching location history: {e}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/scheduler')
def api_scheduler_status():
    """Get scheduler status."""
    return jsonify(checker.get_status())


@app.route('/api/scheduler/check', methods=['POST'])
def api_force_check():
    """Force an immediate status check."""
    try:
        checker.force_check()
        return jsonify({
            'success': True, 
            'message': 'Check completed',
            'result': checker.last_check_result
        })
    except Exception as e:
        logger.error(f"Error forcing check: {e}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/stats')
def api_overall_stats():
    """Get overall statistics."""
    try:
        days = int(request.args.get('days', 7))
        start_time = datetime.now() - timedelta(days=days)
        
        stats = db.get_availability_stats(start_time=start_time)
        hourly = db.get_hourly_availability(days=days)
        
        # Get per-location stats
        location_stats = {}
        for loc_key in LOCATIONS:
            location_stats[loc_key] = {
                'name': LOCATIONS[loc_key]['name'],
                'stats': db.get_availability_stats(
                    location_key=loc_key, 
                    start_time=start_time
                )
            }
        
        return jsonify({
            'success': True,
            'overall': stats,
            'hourly_pattern': hourly,
            'by_location': location_stats,
        })
    except Exception as e:
        logger.error(f"Error fetching stats: {e}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500


def create_app():
    """Create and configure the Flask application."""
    # Ensure template and static directories exist
    template_dir = os.path.join(os.path.dirname(__file__), '..', 'templates')
    static_dir = os.path.join(os.path.dirname(__file__), '..', 'static')
    
    os.makedirs(template_dir, exist_ok=True)
    os.makedirs(static_dir, exist_ok=True)
    
    return app


def run_app():
    """Run the Flask application with the background scheduler."""
    # Start the background scheduler
    checker.start()
    
    logger.info(f"Starting EV Charging Tracker on {FLASK_HOST}:{FLASK_PORT}")
    
    try:
        app.run(
            host=FLASK_HOST, 
            port=FLASK_PORT, 
            debug=FLASK_DEBUG,
            use_reloader=False  # Disable reloader to prevent duplicate schedulers
        )
    finally:
        checker.stop()


if __name__ == '__main__':
    run_app()
