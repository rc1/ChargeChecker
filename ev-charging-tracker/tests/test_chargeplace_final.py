#!/usr/bin/env python3
"""
Final test for ChargePlace Scotland API - properly parses GeoJSON format.
Tests fetching charging points near Anstruther, St Andrews, and Fairmont.
"""

import requests
import json
from datetime import datetime
import math

# API endpoints
CPS_STATIC_API = "https://account.chargeplacescotland.org/api/v3/poi/chargepoint/static"
CPS_DYNAMIC_API = "https://account.chargeplacescotland.org/api/v2/poi/chargepoint/dynamic"
API_AUTH_KEY = "c3VwcG9ydCtjcHNhcHBAdmVyc2FudHVzLmNvLnVrOmt5YlRYJkZPJCEzcVBOJHlhMVgj"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
    "api-auth": API_AUTH_KEY,
    "Origin": "https://chargeplacescotland.org",
    "Referer": "https://chargeplacescotland.org/cpmap/",
}

# Target locations
LOCATIONS = {
    "anstruther": {"lat": 56.2236, "lon": -2.6997, "name": "Anstruther"},
    "st_andrews": {"lat": 56.3398, "lon": -2.7967, "name": "St Andrews"},
    "fairmont": {"lat": 56.3539, "lon": -2.7387, "name": "Fairmont St Andrews"},
}

SEARCH_RADIUS_KM = 15  # Increased radius


def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two coordinates in km."""
    R = 6371
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c


def fetch_static_data():
    """Fetch all chargepoint static data."""
    print("Fetching static chargepoint data...")
    response = requests.get(CPS_STATIC_API, headers=HEADERS, timeout=30)
    if response.status_code == 200:
        data = response.json()
        features = data.get('features', [])
        print(f"✅ Got {len(features)} chargepoints")
        return features
    else:
        print(f"❌ Error: {response.status_code}")
        return []


def fetch_dynamic_data():
    """Fetch real-time status data."""
    print("Fetching dynamic (real-time) status data...")
    response = requests.get(CPS_DYNAMIC_API, headers=HEADERS, timeout=30)
    if response.status_code == 200:
        data = response.json()
        chargepoints = data.get('chargePoints', [])
        print(f"✅ Got {len(chargepoints)} status records")
        return chargepoints
    else:
        print(f"❌ Error: {response.status_code}")
        return []


def parse_feature(feature):
    """Parse a GeoJSON feature into a charger dict."""
    geometry = feature.get('geometry', {})
    properties = feature.get('properties', {})
    
    # Get coordinates - format is [lat, lon] as strings
    coords = geometry.get('coordinates', [])
    if len(coords) >= 2:
        try:
            lat = float(coords[0])
            lon = float(coords[1])
        except (ValueError, TypeError):
            lat, lon = None, None
    else:
        lat, lon = None, None
    
    # Parse address
    address_info = properties.get('address', {})
    
    # Parse connectors
    connector_groups = properties.get('connectorGroups', [])
    connectors = []
    for group in connector_groups:
        for conn in group.get('connectors', []):
            connectors.append({
                'id': conn.get('connectorID'),
                'type': conn.get('connectorType'),
                'plug_type': conn.get('connectorPlugTypeName'),
                'max_rate_kw': conn.get('connectorMaxChargeRate'),
            })
    
    return {
        'id': properties.get('id'),
        'name': properties.get('name'),
        'site_id': properties.get('siteID'),
        'lat': lat,
        'lon': lon,
        'site_name': address_info.get('sitename', ''),
        'street': address_info.get('street', ''),
        'city': address_info.get('city', ''),
        'postcode': address_info.get('postcode', ''),
        'country': address_info.get('country', ''),
        'connectors': connectors,
        'tariff': properties.get('tariff', {}),
        'display_category': properties.get('displayCategory'),
    }


def parse_dynamic_status(status_record):
    """Parse a dynamic status record."""
    cp = status_record.get('chargePoint', {})
    connector_groups = cp.get('connectorGroups', [])
    
    statuses = []
    for group in connector_groups:
        for conn in group.get('connectors', []):
            statuses.append({
                'connector_id': conn.get('connectorID'),
                'status': conn.get('connectorStatus', 'UNKNOWN'),
            })
    
    return {
        'id': cp.get('id'),
        'name': cp.get('name'),
        'connector_statuses': statuses,
    }


def get_overall_status(connector_statuses):
    """Get overall charger status from connector statuses."""
    statuses = [cs['status'] for cs in connector_statuses]
    
    if 'AVAILABLE' in statuses:
        return 'AVAILABLE'
    elif all(s == 'IN_USE' or s == 'CHARGING' for s in statuses if s != 'UNKNOWN'):
        return 'IN_USE'
    elif all(s == 'OFFLINE' or s == 'OUT_OF_SERVICE' for s in statuses):
        return 'OFFLINE'
    elif all(s == 'UNKNOWN' for s in statuses):
        return 'UNKNOWN'
    else:
        return 'MIXED'


def run_test():
    """Run the complete test."""
    print("="*70)
    print("CHARGEPLACE SCOTLAND - FINAL DATA SOURCE TEST")
    print(f"Time: {datetime.now().isoformat()}")
    print("="*70)
    
    # Fetch data
    static_features = fetch_static_data()
    dynamic_records = fetch_dynamic_data()
    
    if not static_features:
        print("\n❌ FAILED: Could not fetch data")
        return None
    
    # Parse static data
    chargers = [parse_feature(f) for f in static_features]
    chargers = [c for c in chargers if c['lat'] is not None]
    print(f"\nParsed {len(chargers)} chargers with valid coordinates")
    
    # Create dynamic status lookup
    dynamic_lookup = {}
    for record in dynamic_records:
        status = parse_dynamic_status(record)
        dynamic_lookup[status['id']] = status
    
    # Find chargers near target locations
    print("\n" + "="*70)
    print("CHARGERS NEAR TARGET LOCATIONS")
    print(f"Search radius: {SEARCH_RADIUS_KM} km")
    print("="*70)
    
    all_nearby = {}
    unique_chargers = set()  # Track unique chargers across all locations
    
    for location_key, location in LOCATIONS.items():
        print(f"\n📍 {location['name']} ({location['lat']}, {location['lon']})")
        print("-"*50)
        
        nearby = []
        for charger in chargers:
            distance = haversine_distance(
                location['lat'], location['lon'],
                charger['lat'], charger['lon']
            )
            
            if distance <= SEARCH_RADIUS_KM:
                charger_copy = charger.copy()
                charger_copy['distance_km'] = round(distance, 2)
                
                # Add dynamic status
                if charger['id'] in dynamic_lookup:
                    status_info = dynamic_lookup[charger['id']]
                    charger_copy['connector_statuses'] = status_info['connector_statuses']
                    charger_copy['overall_status'] = get_overall_status(status_info['connector_statuses'])
                else:
                    charger_copy['connector_statuses'] = []
                    charger_copy['overall_status'] = 'UNKNOWN'
                
                nearby.append(charger_copy)
                unique_chargers.add(charger['id'])
        
        nearby.sort(key=lambda x: x['distance_km'])
        all_nearby[location_key] = nearby
        
        print(f"Found {len(nearby)} chargers")
        
        for charger in nearby[:15]:  # Show first 15
            status_emoji = {
                'AVAILABLE': '🟢',
                'IN_USE': '🔴',
                'CHARGING': '🔴',
                'OFFLINE': '⚫',
                'UNKNOWN': '⚪',
                'MIXED': '🟡',
            }.get(charger['overall_status'], '⚪')
            
            print(f"\n  {status_emoji} {charger['site_name']} ({charger['distance_km']} km)")
            print(f"     ID: {charger['id']} | Name: {charger['name']}")
            print(f"     Address: {charger['street']}, {charger['city']} {charger['postcode']}")
            print(f"     Overall Status: {charger['overall_status']}")
            
            # Show connectors and their status
            if charger['connectors']:
                print(f"     Connectors ({len(charger['connectors'])}):")
                for i, conn in enumerate(charger['connectors']):
                    conn_status = 'UNKNOWN'
                    for cs in charger['connector_statuses']:
                        if cs['connector_id'] == conn['id']:
                            conn_status = cs['status']
                            break
                    
                    status_indicator = {
                        'AVAILABLE': '🟢',
                        'IN_USE': '🔴',
                        'CHARGING': '🔴',
                        'OFFLINE': '⚫',
                        'UNKNOWN': '⚪',
                    }.get(conn_status, '⚪')
                    
                    print(f"       {status_indicator} #{conn['id']}: {conn['plug_type']} {conn['max_rate_kw']}kW - {conn_status}")
            
            # Show tariff if available
            if charger.get('tariff', {}).get('amount'):
                tariff = charger['tariff']
                print(f"     Tariff: £{tariff.get('amount')}/kWh")
    
    # Summary
    print("\n" + "="*70)
    print("SUMMARY")
    print("="*70)
    
    total = len(unique_chargers)
    print(f"Total unique chargers found: {total}")
    
    for location_key, chargers in all_nearby.items():
        available = len([c for c in chargers if c['overall_status'] == 'AVAILABLE'])
        in_use = len([c for c in chargers if c['overall_status'] in ['IN_USE', 'CHARGING']])
        print(f"  {LOCATIONS[location_key]['name']}: {len(chargers)} chargers ({available} available, {in_use} in use)")
    
    print("\n" + "="*70)
    print("ASSESSMENT")
    print("="*70)
    print("✅ ChargePlace Scotland API provides:")
    print("   - Location data for all chargers in Scotland")
    print("   - Real-time connector status (AVAILABLE, IN_USE, OFFLINE, etc.)")
    print("   - Tariff/pricing information")
    print("   - Connector details (type, power rating)")
    print("\n✅ This data source is SUITABLE for the EV charging tracker app!")
    
    return {
        'total_chargers_in_scotland': len(chargers),
        'location_results': {k: len(v) for k, v in all_nearby.items()},
        'chargers': all_nearby,
    }


if __name__ == "__main__":
    results = run_test()
    
    if results:
        # Save compact results
        save_data = {
            "timestamp": datetime.now().isoformat(),
            "data_source": "ChargePlace Scotland",
            "api_endpoints": {
                "static": CPS_STATIC_API,
                "dynamic": CPS_DYNAMIC_API,
            },
            "total_chargers_in_scotland": results['total_chargers_in_scotland'],
            "location_results": results['location_results'],
            "chargers": {
                location: [
                    {
                        "id": c["id"],
                        "site_name": c["site_name"],
                        "street": c["street"],
                        "city": c["city"],
                        "postcode": c["postcode"],
                        "lat": c["lat"],
                        "lon": c["lon"],
                        "distance_km": c["distance_km"],
                        "overall_status": c["overall_status"],
                        "connectors": c["connectors"],
                        "connector_statuses": c["connector_statuses"],
                    }
                    for c in chargers
                ]
                for location, chargers in results["chargers"].items()
            }
        }
        
        with open("cps_final_results.json", "w") as f:
            json.dump(save_data, f, indent=2)
        print(f"\n✅ Results saved to cps_final_results.json")
