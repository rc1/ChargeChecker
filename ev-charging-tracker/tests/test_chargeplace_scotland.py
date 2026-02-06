#!/usr/bin/env python3
"""
Test script to validate ChargePlace Scotland data availability.
Tests scraping/API access for charging points near Anstruther, St Andrews, and Fairmont.
"""

import requests
import json
from datetime import datetime
from bs4 import BeautifulSoup
import re

# ChargePlace Scotland endpoints to test
CPS_MAIN_URL = "https://chargeplacescotland.org"
CPS_MAP_URL = "https://chargeplacescotland.org/cpmap/"

# Known ChargePlace Scotland API endpoints (discovered through network analysis)
# They use a backend that provides JSON data
CPS_API_URLS = [
    "https://chargeplacescotland.org/api/v1/chargepoints",
    "https://chargeplacescotland.org/api/chargepoints",
    "https://chargeplacescotland.org/wp-json/cps/v1/chargepoints",
]

# Target locations (latitude, longitude)
LOCATIONS = {
    "anstruther": {"lat": 56.2236, "lon": -2.6997, "name": "Anstruther"},
    "st_andrews": {"lat": 56.3398, "lon": -2.7967, "name": "St Andrews"},
    "fairmont": {"lat": 56.3539, "lon": -2.7387, "name": "Fairmont St Andrews"},
}

# Common headers to mimic browser request
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-GB,en;q=0.5",
}


def test_main_website():
    """Test access to ChargePlace Scotland main website."""
    print("\n" + "="*60)
    print("Testing ChargePlace Scotland Main Website")
    print("="*60)
    
    try:
        response = requests.get(CPS_MAIN_URL, headers=HEADERS, timeout=30)
        response.raise_for_status()
        print(f"✅ Website accessible (Status: {response.status_code})")
        
        soup = BeautifulSoup(response.text, 'html.parser')
        title = soup.find('title')
        print(f"   Page title: {title.text if title else 'Not found'}")
        
        # Look for map-related scripts or data
        scripts = soup.find_all('script')
        map_scripts = [s for s in scripts if s.get('src') and ('map' in s.get('src', '').lower() or 'charge' in s.get('src', '').lower())]
        print(f"   Found {len(map_scripts)} potential map-related scripts")
        
        return {"success": True, "status_code": response.status_code}
    except requests.exceptions.RequestException as e:
        print(f"❌ Failed: {e}")
        return {"success": False, "error": str(e)}


def test_map_page():
    """Test access to ChargePlace Scotland map page."""
    print("\n" + "="*60)
    print("Testing ChargePlace Scotland Map Page")
    print("="*60)
    
    try:
        response = requests.get(CPS_MAP_URL, headers=HEADERS, timeout=30)
        response.raise_for_status()
        print(f"✅ Map page accessible (Status: {response.status_code})")
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Look for embedded JSON data
        scripts = soup.find_all('script')
        for i, script in enumerate(scripts):
            if script.string:
                # Look for JSON data or API endpoints
                if 'chargepoint' in script.string.lower() or 'api' in script.string.lower():
                    print(f"   Found potential data in script {i}")
                    # Try to extract API endpoint patterns
                    urls = re.findall(r'https?://[^\s\'"]+', script.string)
                    for url in urls[:5]:  # Limit output
                        if 'charge' in url.lower() or 'api' in url.lower():
                            print(f"   Potential API: {url[:100]}...")
        
        # Look for iframe (map might be embedded)
        iframes = soup.find_all('iframe')
        for iframe in iframes:
            src = iframe.get('src', '')
            if 'map' in src.lower() or 'charge' in src.lower():
                print(f"   Found map iframe: {src[:100]}...")
        
        return {"success": True, "status_code": response.status_code, "content_length": len(response.text)}
    except requests.exceptions.RequestException as e:
        print(f"❌ Failed: {e}")
        return {"success": False, "error": str(e)}


def test_api_endpoints():
    """Test potential API endpoints."""
    print("\n" + "="*60)
    print("Testing Potential API Endpoints")
    print("="*60)
    
    results = []
    for api_url in CPS_API_URLS:
        print(f"\nTrying: {api_url}")
        try:
            response = requests.get(api_url, headers=HEADERS, timeout=15)
            print(f"   Status: {response.status_code}")
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    print(f"   ✅ Valid JSON response")
                    if isinstance(data, list):
                        print(f"   Data: List with {len(data)} items")
                    elif isinstance(data, dict):
                        print(f"   Data: Dict with keys: {list(data.keys())[:5]}")
                    results.append({"url": api_url, "success": True, "data_type": type(data).__name__})
                except json.JSONDecodeError:
                    print(f"   Response is not JSON")
                    results.append({"url": api_url, "success": False, "error": "Not JSON"})
            else:
                results.append({"url": api_url, "success": False, "status_code": response.status_code})
                
        except requests.exceptions.RequestException as e:
            print(f"   ❌ Failed: {e}")
            results.append({"url": api_url, "success": False, "error": str(e)})
    
    return results


def search_for_chargeplace_data_endpoints():
    """Search for data endpoints in the map page JavaScript."""
    print("\n" + "="*60)
    print("Searching for Data Endpoints in JavaScript")
    print("="*60)
    
    try:
        response = requests.get(CPS_MAP_URL, headers=HEADERS, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Find all script tags with src
        script_srcs = []
        for script in soup.find_all('script', src=True):
            src = script.get('src')
            if src:
                if not src.startswith('http'):
                    if src.startswith('//'):
                        src = 'https:' + src
                    elif src.startswith('/'):
                        src = CPS_MAIN_URL + src
                    else:
                        src = CPS_MAIN_URL + '/' + src
                script_srcs.append(src)
        
        print(f"Found {len(script_srcs)} external scripts")
        
        # Download and search JavaScript files for API endpoints
        found_endpoints = []
        for src in script_srcs:
            if 'map' in src.lower() or 'main' in src.lower() or 'app' in src.lower() or 'charge' in src.lower():
                try:
                    js_response = requests.get(src, headers=HEADERS, timeout=15)
                    if js_response.status_code == 200:
                        content = js_response.text
                        # Search for API patterns
                        api_patterns = re.findall(r'["\'](?:https?:)?//[^"\']*(?:api|chargepoint|status|poi)[^"\']*["\']', content, re.IGNORECASE)
                        if api_patterns:
                            print(f"\n   In {src}:")
                            for pattern in api_patterns[:10]:
                                print(f"      Found: {pattern}")
                                found_endpoints.append(pattern.strip('"\''))
                except Exception as e:
                    pass
        
        return found_endpoints
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Failed: {e}")
        return []


def test_scotland_gov_chargeplace_api():
    """Test if there's a government API for ChargePlace Scotland."""
    print("\n" + "="*60)
    print("Testing Scotland Government Chargeplace APIs")
    print("="*60)
    
    # ChargePlace Scotland is managed by Transport Scotland
    # Try common government data endpoints
    gov_endpoints = [
        "https://www.transport.gov.scot/media/chargepoints.json",
        "https://statistics.gov.scot/resource?uri=http://statistics.gov.scot/data/ev-chargepoints",
    ]
    
    results = []
    for endpoint in gov_endpoints:
        print(f"\nTrying: {endpoint}")
        try:
            response = requests.get(endpoint, headers=HEADERS, timeout=15)
            print(f"   Status: {response.status_code}")
            if response.status_code == 200:
                try:
                    data = response.json()
                    print(f"   ✅ Valid JSON")
                    results.append({"url": endpoint, "success": True})
                except:
                    print(f"   Not JSON")
                    results.append({"url": endpoint, "success": False})
            else:
                results.append({"url": endpoint, "success": False, "status_code": response.status_code})
        except Exception as e:
            print(f"   ❌ Error: {e}")
            results.append({"url": endpoint, "success": False, "error": str(e)})
    
    return results


def run_all_tests():
    """Run all ChargePlace Scotland tests."""
    print("\n" + "="*60)
    print("CHARGEPLACE SCOTLAND DATA SOURCE TEST")
    print(f"Time: {datetime.now().isoformat()}")
    print("="*60)
    
    results = {
        "main_website": test_main_website(),
        "map_page": test_map_page(),
        "api_endpoints": test_api_endpoints(),
        "discovered_endpoints": search_for_chargeplace_data_endpoints(),
        "gov_endpoints": test_scotland_gov_chargeplace_api(),
    }
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    if results["main_website"]["success"]:
        print("✅ ChargePlace Scotland website is accessible")
    else:
        print("❌ Cannot access ChargePlace Scotland website")
    
    working_apis = [r for r in results["api_endpoints"] if r.get("success")]
    if working_apis:
        print(f"✅ Found {len(working_apis)} working API endpoint(s)")
        for api in working_apis:
            print(f"   - {api['url']}")
    else:
        print("⚠️ No direct API endpoints found")
    
    if results["discovered_endpoints"]:
        print(f"ℹ️ Discovered {len(results['discovered_endpoints'])} potential endpoints in JavaScript")
    
    print("\n" + "="*60)
    print("ASSESSMENT")
    print("="*60)
    print("ChargePlace Scotland may require browser-based scraping")
    print("(Selenium/Playwright) as the map loads data dynamically.")
    print("Consider using Open Charge Map which includes ChargePlace Scotland data.")
    
    return results


if __name__ == "__main__":
    results = run_all_tests()
    
    # Save results
    with open("cps_test_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved to cps_test_results.json")
