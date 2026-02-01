#!/usr/bin/env python3
"""
Examine the ChargePlace Scotland data structure to understand the GeoJSON format.
"""

import requests
import json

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


def examine_static():
    """Examine static data structure."""
    print("="*60)
    print("EXAMINING STATIC DATA STRUCTURE")
    print("="*60)
    
    response = requests.get(CPS_STATIC_API, headers=HEADERS, timeout=30)
    data = response.json()
    
    print(f"\nTop-level type: {type(data)}")
    print(f"Top-level keys: {list(data.keys())}")
    print(f"Type field: {data.get('type')}")
    
    features = data.get('features', [])
    print(f"\nNumber of features: {len(features)}")
    
    if features:
        print("\n--- First feature structure ---")
        feature = features[0]
        print(f"Feature keys: {list(feature.keys())}")
        print(f"Feature type: {feature.get('type')}")
        
        # Geometry
        geometry = feature.get('geometry', {})
        print(f"\nGeometry: {geometry}")
        
        # Properties
        properties = feature.get('properties', {})
        print(f"\nProperties keys: {list(properties.keys())}")
        print(f"\nFull first feature:")
        print(json.dumps(feature, indent=2))
        
        # Look for any features in Fife/St Andrews area
        print("\n\n--- Searching for chargers in Fife area ---")
        fife_chargers = []
        for f in features:
            props = f.get('properties', {})
            address = str(props.get('address', '')).lower()
            town = str(props.get('town', '')).lower()
            
            if any(term in address or term in town for term in ['st andrews', 'anstruther', 'fife', 'cupar', 'leven', 'kirkcaldy', 'glenrothes']):
                fife_chargers.append(f)
        
        print(f"Found {len(fife_chargers)} chargers in/near Fife by text search")
        
        for fc in fife_chargers[:10]:
            props = fc.get('properties', {})
            geom = fc.get('geometry', {})
            coords = geom.get('coordinates', [])
            print(f"\n  {props.get('name', 'Unknown')}")
            print(f"    Town: {props.get('town')}")
            print(f"    Address: {props.get('address')}")
            print(f"    Coordinates: {coords}")
    
    return data


def examine_dynamic():
    """Examine dynamic data structure."""
    print("\n\n" + "="*60)
    print("EXAMINING DYNAMIC DATA STRUCTURE")
    print("="*60)
    
    response = requests.get(CPS_DYNAMIC_API, headers=HEADERS, timeout=30)
    data = response.json()
    
    print(f"\nTop-level type: {type(data)}")
    print(f"Top-level keys: {list(data.keys())}")
    
    chargepoints = data.get('chargePoints', [])
    print(f"\nNumber of chargePoints: {len(chargepoints)}")
    
    if chargepoints:
        print("\n--- First chargepoint structure ---")
        cp = chargepoints[0]
        print(json.dumps(cp, indent=2))
        
        # Analyze status values
        print("\n--- Analyzing connector statuses ---")
        status_counts = {}
        for cp in chargepoints:
            connectors = cp.get('connectors', [])
            for conn in connectors:
                status = conn.get('status', 'unknown')
                status_counts[status] = status_counts.get(status, 0) + 1
        
        print("Connector status distribution:")
        for status, count in sorted(status_counts.items(), key=lambda x: -x[1]):
            print(f"  {status}: {count}")
    
    return data


if __name__ == "__main__":
    static_data = examine_static()
    dynamic_data = examine_dynamic()
