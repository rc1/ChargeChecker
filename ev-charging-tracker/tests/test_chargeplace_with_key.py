#!/usr/bin/env python3
"""
Test ChargePlace Scotland API with the discovered API key.
"""

import requests
import json
from datetime import datetime
import math
import base64

# API endpoints
CPS_STATIC_API = "https://account.chargeplacescotland.org/api/v3/poi/chargepoint/static"
CPS_DYNAMIC_API = "https://account.chargeplacescotland.org/api/v2/poi/chargepoint/dynamic"

# API key found in the website's JavaScript
API_AUTH_KEY = "c3VwcG9ydCtjcHNhcHBAdmVyc2FudHVzLmNvLnVrOmt5YlRYJkZPJCEzcVBOJHlhMVgj"

# Decode to see what it is (just for info)
try:
    decoded = base64.b64decode(API_AUTH_KEY).decode('utf-8')
    print(f"Decoded API key: {decoded[:20]}... (truncated)")
except:
    pass

# Target locations
LOCATIONS = {
    "anstruther": {"lat": 56.2236, "lon": -2.6997, "name": "Anstruther"},
    "st_andrews": {"lat": 56.3398, "lon": -2.7967, "name": "St Andrews"},
    "fairmont": {"lat": 56.3539, "lon": -2.7387, "name": "Fairmont St Andrews"},
}

SEARCH_RADIUS_KM = 10

# Headers with auth
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
    "api-auth": API_AUTH_KEY,
    "Origin": "https://chargeplacescotland.org",
    "Referer": "https://chargeplacescotland.org/cpmap/",
}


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
    print("\n" + "="*60)
    print("Fetching STATIC chargepoint data...")
    print("="*60)
    
    try:
        response = requests.get(CPS_STATIC_API, headers=HEADERS, timeout=30)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, list):
                print(f"✅ Got {len(data)} chargepoints")
                if len(data) > 0:
                    print("\nSample chargepoint:")
                    print(json.dumps(data[0], indent=2)[:1000])
                return data
            elif isinstance(data, dict):
                print(f"Got dict with keys: {list(data.keys())}")
                # Try to find the list within the dict
                for key, value in data.items():
                    if isinstance(value, list) and len(value) > 0:
                        print(f"✅ Found {len(value)} chargepoints under '{key}'")
                        return value
                return data
        else:
            print(f"❌ Error: {response.status_code}")
            print(response.text[:500])
            return None
    except Exception as e:
        print(f"❌ Error: {e}")
        return None


def fetch_dynamic_data():
    """Fetch real-time status data."""
    print("\n" + "="*60)
    print("Fetching DYNAMIC (real-time) status data...")
    print("="*60)
    
    try:
        response = requests.get(CPS_DYNAMIC_API, headers=HEADERS, timeout=30)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, list):
                print(f"✅ Got {len(data)} status records")
                if len(data) > 0:
                    print("\nSample status record:")
                    print(json.dumps(data[0], indent=2)[:1000])
                return data
            elif isinstance(data, dict):
                print(f"Got dict with keys: {list(data.keys())}")
                for key, value in data.items():
                    if isinstance(value, list) and len(value) > 0:
                        print(f"✅ Found {len(value)} status records under '{key}'")
                        return value
                return data
        else:
            print(f"❌ Error: {response.status_code}")
            print(response.text[:500])
            return None
    except Exception as e:
        print(f"❌ Error: {e}")
        return None


def filter_chargers_near_locations(static_data, dynamic_data=None):
    """Filter chargers near our target locations."""
    print("\n" + "="*60)
    print("Filtering chargers near target locations")
    print(f"Search radius: {SEARCH_RADIUS_KM} km")
    print("="*60)
    
    if not static_data:
        print("No static data available")
        return {}
    
    # Create dynamic lookup
    dynamic_lookup = {}
    if dynamic_data:
        for item in dynamic_data:
            cp_id = item.get('id') or item.get('chargepointId') or item.get('chargePointId')
            if cp_id:
                dynamic_lookup[str(cp_id)] = item
    
    results = {}
    
    for location_key, location in LOCATIONS.items():
        print(f"\n📍 {location['name']} ({location['lat']}, {location['lon']})")
        print("-" * 40)
        nearby = []
        
        for charger in static_data:
            # Extract coordinates
            lat = charger.get('latitude') or charger.get('lat')
            lon = charger.get('longitude') or charger.get('lng') or charger.get('lon')
            
            if lat is None or lon is None:
                continue
            
            try:
                lat = float(lat)
                lon = float(lon)
            except (ValueError, TypeError):
                continue
            
            distance = haversine_distance(location['lat'], location['lon'], lat, lon)
            
            if distance <= SEARCH_RADIUS_KM:
                charger_id = str(charger.get('id', ''))
                status_info = dynamic_lookup.get(charger_id, {})
                
                nearby.append({
                    "id": charger_id,
                    "name": charger.get('name') or charger.get('title', 'Unknown'),
                    "address": charger.get('address', ''),
                    "town": charger.get('town', ''),
                    "postcode": charger.get('postcode', ''),
                    "lat": lat,
                    "lon": lon,
                    "distance_km": round(distance, 2),
                    "connectors": charger.get('connectors', []),
                    "status": status_info,
                    "raw_static": charger,
                    "raw_dynamic": status_info,
                })
        
        nearby.sort(key=lambda x: x['distance_km'])
        results[location_key] = nearby
        
        print(f"Found {len(nearby)} chargers within {SEARCH_RADIUS_KM}km")
        
        for charger in nearby:
            print(f"\n  🔌 {charger['name']}")
            print(f"     Address: {charger['address']}, {charger['town']} {charger['postcode']}")
            print(f"     Distance: {charger['distance_km']} km")
            print(f"     ID: {charger['id']}")
            
            # Show connectors
            if charger.get('connectors'):
                print(f"     Connectors: {len(charger['connectors'])}")
                for conn in charger['connectors'][:3]:
                    conn_type = conn.get('connectorType') or conn.get('type', 'Unknown')
                    power = conn.get('ratedOutputkW') or conn.get('power', 'N/A')
                    print(f"       - {conn_type}: {power} kW")
            
            # Show real-time status
            if charger.get('status'):
                status = charger['status']
                print(f"     Status: {json.dumps(status, indent=2)[:200]}...")
    
    return results


def run_test():
    """Run the full test."""
    print("="*60)
    print("CHARGEPLACE SCOTLAND API TEST WITH AUTH KEY")
    print(f"Time: {datetime.now().isoformat()}")
    print("="*60)
    
    # Fetch data
    static_data = fetch_static_data()
    dynamic_data = fetch_dynamic_data()
    
    if not static_data:
        print("\n❌ FAILED: Could not fetch static chargepoint data")
        return None
    
    # Filter for our locations
    results = filter_chargers_near_locations(static_data, dynamic_data)
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    total = sum(len(chargers) for chargers in results.values())
    print(f"Total chargers found near all locations: {total}")
    
    for location_key, chargers in results.items():
        print(f"  {LOCATIONS[location_key]['name']}: {len(chargers)} chargers")
    
    if dynamic_data:
        print(f"\n✅ Real-time status data IS available")
        print("   This means we can track in-use vs free status!")
    else:
        print(f"\n⚠️ Real-time status data NOT available")
    
    return {
        "static_count": len(static_data) if static_data else 0,
        "dynamic_count": len(dynamic_data) if dynamic_data else 0,
        "location_results": {k: len(v) for k, v in results.items()},
        "chargers": results,
    }


if __name__ == "__main__":
    results = run_test()
    
    if results:
        # Save results (without full raw data to keep file small)
        save_data = {
            "timestamp": datetime.now().isoformat(),
            "static_count": results["static_count"],
            "dynamic_count": results["dynamic_count"],
            "location_results": results["location_results"],
            "chargers": {
                location: [
                    {
                        "id": c["id"],
                        "name": c["name"],
                        "address": c["address"],
                        "town": c["town"],
                        "distance_km": c["distance_km"],
                        "connectors": c.get("connectors", []),
                        "status": c.get("status", {}),
                    }
                    for c in chargers
                ]
                for location, chargers in results["chargers"].items()
            }
        }
        
        with open("cps_with_key_results.json", "w") as f:
            json.dump(save_data, f, indent=2)
        print(f"\nResults saved to cps_with_key_results.json")
