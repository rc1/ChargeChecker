#!/usr/bin/env python3
"""
Test script to validate Zap-Map data availability.
Zap-Map is a comprehensive UK EV charging map with real-time status.
"""

import requests
import json
from datetime import datetime
from bs4 import BeautifulSoup
import re

# Zap-Map URLs
ZAPMAP_BASE_URL = "https://www.zap-map.com"
ZAPMAP_MAP_URL = "https://www.zap-map.com/live/"

# Target locations (latitude, longitude)
LOCATIONS = {
    "anstruther": {"lat": 56.2236, "lon": -2.6997, "name": "Anstruther"},
    "st_andrews": {"lat": 56.3398, "lon": -2.7967, "name": "St Andrews"},
    "fairmont": {"lat": 56.3539, "lon": -2.7387, "name": "Fairmont St Andrews"},
}

# Headers to mimic browser
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-GB,en;q=0.5",
}


def test_zapmap_website():
    """Test access to Zap-Map website."""
    print("\n" + "="*60)
    print("Testing Zap-Map Website Access")
    print("="*60)
    
    try:
        response = requests.get(ZAPMAP_BASE_URL, headers=HEADERS, timeout=30)
        print(f"Main site status: {response.status_code}")
        
        response_map = requests.get(ZAPMAP_MAP_URL, headers=HEADERS, timeout=30)
        print(f"Map page status: {response_map.status_code}")
        
        if response_map.status_code == 200:
            soup = BeautifulSoup(response_map.text, 'html.parser')
            
            # Look for map initialization
            scripts = soup.find_all('script')
            for script in scripts:
                if script.string and ('mapbox' in script.string.lower() or 'leaflet' in script.string.lower() or 'marker' in script.string.lower()):
                    print("   Found map library reference")
                    break
            
            # Look for API endpoints
            all_text = response_map.text
            api_patterns = re.findall(r'["\'](?:https?:)?//api[^"\']+["\']', all_text, re.IGNORECASE)
            if api_patterns:
                print("   Found API references:")
                for pattern in set(api_patterns[:5]):
                    print(f"      {pattern}")
        
        return {"success": response.status_code == 200}
    except Exception as e:
        print(f"❌ Error: {e}")
        return {"success": False, "error": str(e)}


def test_zapmap_api_search():
    """Test Zap-Map's search/location API."""
    print("\n" + "="*60)
    print("Testing Zap-Map API Endpoints")
    print("="*60)
    
    # Known/potential Zap-Map API endpoints
    api_endpoints = [
        "https://api.zap-map.com/v3/pois",
        "https://api.zap-map.com/v2/pois",
        "https://api.zap-map.com/pois",
        "https://www.zap-map.com/api/pois",
        "https://www.zap-map.com/api/v1/points",
        "https://www.zap-map.com/api/chargepoints",
    ]
    
    results = []
    for endpoint in api_endpoints:
        print(f"\nTrying: {endpoint}")
        try:
            # Try with various parameters
            params = {
                "lat": LOCATIONS["st_andrews"]["lat"],
                "lng": LOCATIONS["st_andrews"]["lon"],
                "radius": 10,
            }
            response = requests.get(endpoint, params=params, headers=HEADERS, timeout=15)
            print(f"   Status: {response.status_code}")
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    print(f"   ✅ Got JSON response")
                    if isinstance(data, list):
                        print(f"   Contains {len(data)} items")
                    elif isinstance(data, dict):
                        print(f"   Keys: {list(data.keys())[:5]}")
                    results.append({"url": endpoint, "success": True, "data": data})
                except json.JSONDecodeError:
                    print(f"   Not JSON response")
                    results.append({"url": endpoint, "success": False, "reason": "not_json"})
            elif response.status_code == 401:
                print(f"   ⚠️ Requires authentication")
                results.append({"url": endpoint, "success": False, "reason": "auth_required"})
            elif response.status_code == 403:
                print(f"   ⚠️ Forbidden - API access restricted")
                results.append({"url": endpoint, "success": False, "reason": "forbidden"})
            else:
                results.append({"url": endpoint, "success": False, "status": response.status_code})
        except Exception as e:
            print(f"   ❌ Error: {e}")
            results.append({"url": endpoint, "success": False, "error": str(e)})
    
    return results


def test_zapmap_location_search():
    """Test Zap-Map's location search page (scrapable)."""
    print("\n" + "="*60)
    print("Testing Zap-Map Location Search Pages")
    print("="*60)
    
    # Test searching for specific locations via web
    search_urls = [
        f"{ZAPMAP_BASE_URL}/live/?location=st+andrews",
        f"{ZAPMAP_BASE_URL}/live/?location=anstruther",
    ]
    
    results = []
    for url in search_urls:
        print(f"\nTrying: {url}")
        try:
            response = requests.get(url, headers=HEADERS, timeout=30)
            print(f"   Status: {response.status_code}")
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Look for charger data in the page
                # Zap-Map often embeds initial data in script tags
                scripts = soup.find_all('script')
                for script in scripts:
                    if script.string:
                        # Look for JSON data structures
                        if '"points"' in script.string or '"chargepoints"' in script.string or '"pois"' in script.string:
                            print("   ✅ Found potential chargepoint data in page")
                            # Try to extract
                            json_match = re.search(r'window\.__INITIAL_STATE__\s*=\s*({.*?});', script.string, re.DOTALL)
                            if json_match:
                                print("   ✅ Found __INITIAL_STATE__ data")
                            results.append({"url": url, "has_embedded_data": True})
                            break
                else:
                    print("   ⚠️ No embedded chargepoint data found")
                    results.append({"url": url, "has_embedded_data": False})
            else:
                results.append({"url": url, "success": False, "status": response.status_code})
        except Exception as e:
            print(f"   ❌ Error: {e}")
            results.append({"url": url, "success": False, "error": str(e)})
    
    return results


def analyze_zapmap_javascript():
    """Analyze Zap-Map JavaScript for API discovery."""
    print("\n" + "="*60)
    print("Analyzing Zap-Map JavaScript for API Endpoints")
    print("="*60)
    
    try:
        response = requests.get(ZAPMAP_MAP_URL, headers=HEADERS, timeout=30)
        if response.status_code != 200:
            print(f"Cannot access map page: {response.status_code}")
            return []
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Find JavaScript files
        script_srcs = []
        for script in soup.find_all('script', src=True):
            src = script.get('src')
            if src:
                if src.startswith('//'):
                    src = 'https:' + src
                elif src.startswith('/'):
                    src = ZAPMAP_BASE_URL + src
                script_srcs.append(src)
        
        print(f"Found {len(script_srcs)} JavaScript files")
        
        discovered_apis = []
        for src in script_srcs[:10]:  # Limit to first 10
            if 'chunk' in src.lower() or 'main' in src.lower() or 'app' in src.lower():
                try:
                    js_response = requests.get(src, headers=HEADERS, timeout=15)
                    if js_response.status_code == 200:
                        content = js_response.text
                        
                        # Search for API patterns
                        api_matches = re.findall(r'["\']((?:https?:)?//[^"\']*(?:api|pois?|charge|station|connector)[^"\']*)["\']', content, re.IGNORECASE)
                        for match in api_matches[:10]:
                            if match not in discovered_apis:
                                discovered_apis.append(match)
                                print(f"   Found: {match[:80]}...")
                except Exception as e:
                    pass
        
        return discovered_apis
    except Exception as e:
        print(f"❌ Error: {e}")
        return []


def run_all_tests():
    """Run all Zap-Map tests."""
    print("\n" + "="*60)
    print("ZAP-MAP DATA SOURCE TEST")
    print(f"Time: {datetime.now().isoformat()}")
    print("="*60)
    
    results = {
        "website_access": test_zapmap_website(),
        "api_search": test_zapmap_api_search(),
        "location_pages": test_zapmap_location_search(),
        "discovered_apis": analyze_zapmap_javascript(),
    }
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    if results["website_access"].get("success"):
        print("✅ Zap-Map website is accessible")
    else:
        print("❌ Cannot access Zap-Map website")
    
    working_apis = [r for r in results.get("api_search", []) if r.get("success")]
    if working_apis:
        print(f"✅ Found {len(working_apis)} accessible API endpoint(s)")
    else:
        print("⚠️ No publicly accessible API endpoints found")
        print("   Zap-Map likely requires authentication or browser-based access")
    
    print("\n" + "="*60)
    print("ASSESSMENT")
    print("="*60)
    print("Zap-Map has comprehensive UK data but may require:")
    print("- Browser automation (Selenium/Playwright) for scraping")
    print("- API authentication (not publicly available)")
    print("Consider Open Charge Map as primary data source instead.")
    
    return results


if __name__ == "__main__":
    results = run_all_tests()
    
    # Save results
    with open("zapmap_test_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved to zapmap_test_results.json")
