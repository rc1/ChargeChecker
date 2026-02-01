#!/usr/bin/env python3
"""
Test script to validate Open Charge Map API for EV charging data.
Tests fetching charging points near Anstruther, St Andrews, and Fairmont.
"""

import requests
import json
from datetime import datetime

# Open Charge Map API endpoint
OCM_API_URL = "https://api.openchargemap.io/v3/poi"

# Target locations (latitude, longitude)
LOCATIONS = {
    "anstruther": {"lat": 56.2236, "lon": -2.6997, "name": "Anstruther"},
    "st_andrews": {"lat": 56.3398, "lon": -2.7967, "name": "St Andrews"},
    "fairmont": {"lat": 56.3539, "lon": -2.7387, "name": "Fairmont St Andrews"},
}

# Search radius in km
SEARCH_RADIUS_KM = 5


def fetch_charging_points(lat: float, lon: float, radius_km: float = 5) -> dict:
    """
    Fetch charging points from Open Charge Map API.
    
    Args:
        lat: Latitude of search center
        lon: Longitude of search center  
        radius_km: Search radius in kilometers
        
    Returns:
        API response as dict
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "distance": radius_km,
        "distanceunit": "km",
        "maxresults": 50,
        "compact": False,
        "verbose": True,
        "output": "json",
    }
    
    try:
        response = requests.get(OCM_API_URL, params=params, timeout=30)
        response.raise_for_status()
        return {"success": True, "data": response.json(), "status_code": response.status_code}
    except requests.exceptions.RequestException as e:
        return {"success": False, "error": str(e), "status_code": getattr(e.response, "status_code", None)}


def extract_charger_info(charger: dict) -> dict:
    """Extract relevant information from a charging point."""
    address = charger.get("AddressInfo", {})
    status_type = charger.get("StatusType", {})
    connections = charger.get("Connections", [])
    operator = charger.get("OperatorInfo", {})
    
    # Check for real-time status
    has_realtime = charger.get("DateLastStatusUpdate") is not None
    
    return {
        "id": charger.get("ID"),
        "name": address.get("Title", "Unknown"),
        "address": address.get("AddressLine1", ""),
        "town": address.get("Town", ""),
        "postcode": address.get("Postcode", ""),
        "lat": address.get("Latitude"),
        "lon": address.get("Longitude"),
        "operator": operator.get("Title", "Unknown") if operator else "Unknown",
        "status": status_type.get("Title", "Unknown") if status_type else "Unknown",
        "is_operational": status_type.get("IsOperational", None) if status_type else None,
        "num_connections": len(connections),
        "connections": [
            {
                "type": conn.get("ConnectionType", {}).get("Title", "Unknown") if conn.get("ConnectionType") else "Unknown",
                "power_kw": conn.get("PowerKW"),
                "status": conn.get("StatusType", {}).get("Title", "Unknown") if conn.get("StatusType") else "Unknown",
            }
            for conn in connections
        ],
        "has_realtime_status": has_realtime,
        "last_status_update": charger.get("DateLastStatusUpdate"),
        "last_verified": charger.get("DateLastVerified"),
        "usage_type": charger.get("UsageType", {}).get("Title", "Unknown") if charger.get("UsageType") else "Unknown",
    }


def test_location(location_key: str) -> dict:
    """Test fetching charging points for a specific location."""
    location = LOCATIONS[location_key]
    print(f"\n{'='*60}")
    print(f"Testing: {location['name']}")
    print(f"Coordinates: {location['lat']}, {location['lon']}")
    print(f"Search radius: {SEARCH_RADIUS_KM} km")
    print('='*60)
    
    result = fetch_charging_points(location["lat"], location["lon"], SEARCH_RADIUS_KM)
    
    if not result["success"]:
        print(f"❌ FAILED: {result['error']}")
        return {"location": location_key, "success": False, "error": result["error"]}
    
    chargers = result["data"]
    print(f"✅ SUCCESS: Found {len(chargers)} charging points")
    
    if len(chargers) == 0:
        print("⚠️ No charging points found in this area")
        return {"location": location_key, "success": True, "count": 0, "chargers": []}
    
    charger_details = []
    for charger in chargers:
        info = extract_charger_info(charger)
        charger_details.append(info)
        
        print(f"\n📍 {info['name']}")
        print(f"   Address: {info['address']}, {info['town']} {info['postcode']}")
        print(f"   Operator: {info['operator']}")
        print(f"   Status: {info['status']} (Operational: {info['is_operational']})")
        print(f"   Connections: {info['num_connections']}")
        for conn in info['connections']:
            print(f"      - {conn['type']}: {conn['power_kw']} kW ({conn['status']})")
        print(f"   Real-time data: {'Yes' if info['has_realtime_status'] else 'No'}")
        if info['last_status_update']:
            print(f"   Last status update: {info['last_status_update']}")
        print(f"   Usage type: {info['usage_type']}")
    
    return {
        "location": location_key,
        "success": True,
        "count": len(chargers),
        "chargers": charger_details,
    }


def run_all_tests():
    """Run tests for all target locations."""
    print("\n" + "="*60)
    print("OPEN CHARGE MAP API TEST")
    print(f"Time: {datetime.now().isoformat()}")
    print("="*60)
    
    results = {}
    total_chargers = 0
    chargers_with_realtime = 0
    
    for location_key in LOCATIONS:
        result = test_location(location_key)
        results[location_key] = result
        if result["success"]:
            total_chargers += result["count"]
            for charger in result.get("chargers", []):
                if charger.get("has_realtime_status"):
                    chargers_with_realtime += 1
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    print(f"Total charging points found: {total_chargers}")
    print(f"Charging points with real-time status: {chargers_with_realtime}")
    
    for location_key, result in results.items():
        status = "✅" if result["success"] else "❌"
        count = result.get("count", 0) if result["success"] else "N/A"
        print(f"{status} {LOCATIONS[location_key]['name']}: {count} chargers")
    
    # Assessment
    print("\n" + "="*60)
    print("ASSESSMENT")
    print("="*60)
    if total_chargers > 0:
        print("✅ Open Charge Map has charging point data for this region")
        if chargers_with_realtime > 0:
            print(f"✅ Some chargers ({chargers_with_realtime}) have real-time status updates")
        else:
            print("⚠️ No chargers have real-time status - may need alternative source")
    else:
        print("❌ No charging points found - need alternative data source")
    
    return results


if __name__ == "__main__":
    results = run_all_tests()
    
    # Save results to file
    with open("ocm_test_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved to ocm_test_results.json")
