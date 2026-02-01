#!/usr/bin/env python3
"""
Test ChargePlace Scotland's discovered API endpoints directly.
Found endpoints:
- https://account.chargeplacescotland.org/api/v3/poi/chargepoint/static
- https://account.chargeplacescotland.org/api/v2/poi/chargepoint/dynamic
"""

import requests
import json
from datetime import datetime
import math

# Discovered API endpoints
CPS_STATIC_API = "https://account.chargeplacescotland.org/api/v3/poi/chargepoint/static"
CPS_DYNAMIC_API = "https://account.chargeplacescotland.org/api/v2/poi/chargepoint/dynamic"

# Target locations
LOCATIONS = {
    "anstruther": {"lat": 56.2236, "lon": -2.6997, "name": "Anstruther"},
    "st_andrews": {"lat": 56.3398, "lon": -2.7967, "name": "St Andrews"},
    "fairmont": {"lat": 56.3539, "lon": -2.7387, "name": "Fairmont St Andrews"},
}

# Search radius in km
SEARCH_RADIUS_KM = 10

# Headers
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
    "Accept-Language": "en-GB,en;q=0.5",
    "Origin": "https://chargeplacescotland.org",
    "Referer": "https://chargeplacescotland.org/",
}


def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two coordinates in km."""
    R = 6371  # Earth's radius in km
    
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    return R * c


def test_static_api():
    """Test the static chargepoint data API."""
    print("\n" + "="*60)
    print("Testing ChargePlace Scotland STATIC API")
    print(f"URL: {CPS_STATIC_API}")
    print("="*60)
    
    try:
        response = requests.get(CPS_STATIC_API, headers=HEADERS, timeout=30)
        print(f"Status: {response.status_code}")
        print(f"Content-Type: {response.headers.get('Content-Type', 'unknown')}")
        
        if response.status_code == 200:
            try:
                data = response.json()
                
                if isinstance(data, list):
                    print(f"✅ Got list of {len(data)} chargepoints")
                    if len(data) > 0:
                        print(f"\nSample chargepoint structure:")
                        sample = data[0]
                        print(json.dumps(sample, indent=2, default=str)[:2000])
                    return {"success": True, "data": data}
                elif isinstance(data, dict):
                    print(f"✅ Got dict with keys: {list(data.keys())}")
                    # Check if data is nested
                    for key in data.keys():
                        if isinstance(data[key], list):
                            print(f"   {key}: list with {len(data[key])} items")
                        elif isinstance(data[key], dict):
                            print(f"   {key}: dict with keys {list(data[key].keys())[:5]}")
                    print(f"\nSample data:")
                    print(json.dumps(data, indent=2, default=str)[:2000])
                    return {"success": True, "data": data}
                else:
                    print(f"Unexpected data type: {type(data)}")
                    return {"success": True, "data": data}
                    
            except json.JSONDecodeError as e:
                print(f"❌ JSON decode error: {e}")
                print(f"Response text preview: {response.text[:500]}")
                return {"success": False, "error": "invalid_json"}
        else:
            print(f"❌ HTTP Error: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            return {"success": False, "status_code": response.status_code}
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Request error: {e}")
        return {"success": False, "error": str(e)}


def test_dynamic_api():
    """Test the dynamic (real-time status) API."""
    print("\n" + "="*60)
    print("Testing ChargePlace Scotland DYNAMIC API")
    print(f"URL: {CPS_DYNAMIC_API}")
    print("="*60)
    
    try:
        response = requests.get(CPS_DYNAMIC_API, headers=HEADERS, timeout=30)
        print(f"Status: {response.status_code}")
        print(f"Content-Type: {response.headers.get('Content-Type', 'unknown')}")
        
        if response.status_code == 200:
            try:
                data = response.json()
                
                if isinstance(data, list):
                    print(f"✅ Got list of {len(data)} items")
                    if len(data) > 0:
                        print(f"\nSample item structure:")
                        print(json.dumps(data[0], indent=2, default=str)[:1500])
                    return {"success": True, "data": data}
                elif isinstance(data, dict):
                    print(f"✅ Got dict with keys: {list(data.keys())}")
                    print(f"\nSample data:")
                    print(json.dumps(data, indent=2, default=str)[:1500])
                    return {"success": True, "data": data}
                    
            except json.JSONDecodeError as e:
                print(f"❌ JSON decode error: {e}")
                print(f"Response text preview: {response.text[:500]}")
                return {"success": False, "error": "invalid_json"}
        else:
            print(f"❌ HTTP Error: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            return {"success": False, "status_code": response.status_code}
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Request error: {e}")
        return {"success": False, "error": str(e)}


def filter_chargers_near_locations(static_data, dynamic_data=None):
    """Filter chargers that are near our target locations."""
    print("\n" + "="*60)
    print("Filtering Chargers Near Target Locations")
    print("="*60)
    
    if not static_data or not isinstance(static_data, list):
        print("No static data to filter")
        return {}
    
    # Create dynamic data lookup if available
    dynamic_lookup = {}
    if dynamic_data and isinstance(dynamic_data, list):
        for item in dynamic_data:
            # Try different possible ID fields
            cp_id = item.get('id') or item.get('chargePointId') or item.get('chargepointId')
            if cp_id:
                dynamic_lookup[str(cp_id)] = item
    
    results = {}
    
    for location_key, location in LOCATIONS.items():
        print(f"\n📍 {location['name']} ({location['lat']}, {location['lon']}):")
        nearby = []
        
        for charger in static_data:
            # Try to extract coordinates from different possible structures
            lat = None
            lon = None
            
            if 'latitude' in charger and 'longitude' in charger:
                lat = charger['latitude']
                lon = charger['longitude']
            elif 'lat' in charger and 'lng' in charger:
                lat = charger['lat']
                lon = charger['lng']
            elif 'lat' in charger and 'lon' in charger:
                lat = charger['lat']
                lon = charger['lon']
            elif 'location' in charger:
                loc = charger['location']
                lat = loc.get('latitude') or loc.get('lat')
                lon = loc.get('longitude') or loc.get('lng') or loc.get('lon')
            elif 'coordinates' in charger:
                coords = charger['coordinates']
                if isinstance(coords, list) and len(coords) >= 2:
                    lat, lon = coords[0], coords[1]
                elif isinstance(coords, dict):
                    lat = coords.get('latitude') or coords.get('lat')
                    lon = coords.get('longitude') or coords.get('lng')
            
            if lat is None or lon is None:
                continue
            
            try:
                lat = float(lat)
                lon = float(lon)
            except (ValueError, TypeError):
                continue
            
            # Calculate distance
            distance = haversine_distance(location['lat'], location['lon'], lat, lon)
            
            if distance <= SEARCH_RADIUS_KM:
                charger_info = {
                    "raw_data": charger,
                    "distance_km": round(distance, 2),
                    "coordinates": {"lat": lat, "lon": lon}
                }
                
                # Add dynamic status if available
                cp_id = str(charger.get('id') or charger.get('chargePointId') or charger.get('chargepointId', ''))
                if cp_id in dynamic_lookup:
                    charger_info["dynamic_status"] = dynamic_lookup[cp_id]
                
                nearby.append(charger_info)
        
        # Sort by distance
        nearby.sort(key=lambda x: x['distance_km'])
        results[location_key] = nearby
        
        print(f"   Found {len(nearby)} chargers within {SEARCH_RADIUS_KM}km")
        
        for charger in nearby[:5]:  # Show first 5
            raw = charger['raw_data']
            name = raw.get('name') or raw.get('title') or raw.get('address') or 'Unknown'
            print(f"   - {name} ({charger['distance_km']}km)")
            
            # Show status if available
            if 'dynamic_status' in charger:
                status = charger['dynamic_status']
                print(f"     Status: {status}")
    
    return results


def run_all_tests():
    """Run all ChargePlace Scotland API tests."""
    print("\n" + "="*60)
    print("CHARGEPLACE SCOTLAND API DIRECT TEST")
    print(f"Time: {datetime.now().isoformat()}")
    print("="*60)
    
    # Test static API
    static_result = test_static_api()
    
    # Test dynamic API  
    dynamic_result = test_dynamic_api()
    
    # If we got data, filter for our locations
    if static_result.get("success"):
        static_data = static_result.get("data", [])
        dynamic_data = dynamic_result.get("data", []) if dynamic_result.get("success") else []
        filtered = filter_chargers_near_locations(static_data, dynamic_data)
    else:
        filtered = {}
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    if static_result.get("success"):
        data_len = len(static_result.get("data", []))
        print(f"✅ Static API works - {data_len} total chargepoints")
    else:
        print(f"❌ Static API failed: {static_result.get('error', static_result.get('status_code'))}")
    
    if dynamic_result.get("success"):
        data_len = len(dynamic_result.get("data", []))
        print(f"✅ Dynamic API works - {data_len} status records")
    else:
        print(f"❌ Dynamic API failed: {dynamic_result.get('error', dynamic_result.get('status_code'))}")
    
    if filtered:
        print("\nChargers found near target locations:")
        for location_key, chargers in filtered.items():
            print(f"   {LOCATIONS[location_key]['name']}: {len(chargers)} chargers")
    
    results = {
        "static_api": static_result,
        "dynamic_api": dynamic_result,
        "filtered_chargers": filtered,
    }
    
    return results


if __name__ == "__main__":
    results = run_all_tests()
    
    # Save results
    with open("cps_api_direct_results.json", "w") as f:
        # Don't save full data, just metadata
        save_results = {
            "static_api_success": results["static_api"].get("success"),
            "dynamic_api_success": results["dynamic_api"].get("success"),
            "static_count": len(results["static_api"].get("data", [])) if results["static_api"].get("success") else 0,
            "dynamic_count": len(results["dynamic_api"].get("data", [])) if results["dynamic_api"].get("success") else 0,
            "filtered_counts": {k: len(v) for k, v in results.get("filtered_chargers", {}).items()},
        }
        json.dump(save_results, f, indent=2)
    print(f"\nResults summary saved to cps_api_direct_results.json")
