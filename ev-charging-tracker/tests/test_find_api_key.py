#!/usr/bin/env python3
"""
Search for API keys in ChargePlace Scotland's website.
"""

import requests
import re
from bs4 import BeautifulSoup

CPS_MAP_URL = "https://chargeplacescotland.org/cpmap/"
CPS_BASE_URL = "https://chargeplacescotland.org"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def find_api_keys():
    """Search for API keys in the map page and related scripts."""
    print("Fetching map page...")
    response = requests.get(CPS_MAP_URL, headers=HEADERS, timeout=30)
    print(f"Status: {response.status_code}")
    
    soup = BeautifulSoup(response.text, 'html.parser')
    
    # Search in inline scripts
    print("\n=== Searching inline scripts ===")
    for i, script in enumerate(soup.find_all('script')):
        if script.string:
            # Look for API key patterns
            patterns = [
                r'api[-_]?auth[-_]?key["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                r'apiKey["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                r'api[-_]?key["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                r'x-api-key["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                r'Authorization["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                r'Bearer\s+([a-zA-Z0-9\-_\.]+)',
                r'["\']([a-f0-9]{32,64})["\']',  # Hex strings that could be keys
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, script.string, re.IGNORECASE)
                if matches:
                    print(f"\nScript {i} - Found potential key(s) with pattern '{pattern[:30]}...':")
                    for match in matches[:3]:
                        print(f"  {match[:50]}...")
            
            # Also look for the specific API URL with auth
            if 'account.chargeplacescotland.org' in script.string:
                print(f"\nScript {i} contains ChargePlace API reference:")
                # Extract surrounding context
                idx = script.string.find('account.chargeplacescotland.org')
                context = script.string[max(0, idx-100):min(len(script.string), idx+200)]
                print(f"  Context: {context[:300]}...")
    
    # Search external JavaScript files
    print("\n=== Searching external scripts ===")
    for script in soup.find_all('script', src=True):
        src = script.get('src', '')
        if src.startswith('//'):
            src = 'https:' + src
        elif src.startswith('/'):
            src = CPS_BASE_URL + src
        
        # Focus on app/main/chargeplace scripts
        if any(term in src.lower() for term in ['app', 'main', 'map', 'charge', 'bundle', 'cpmap']):
            print(f"\nFetching: {src[:80]}...")
            try:
                js_response = requests.get(src, headers=HEADERS, timeout=15)
                if js_response.status_code == 200:
                    content = js_response.text
                    
                    # Search for API key patterns
                    for pattern in [
                        r'api[-_]?auth[-_]?key["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                        r'apiKey["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                        r'x-api-key["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                    ]:
                        matches = re.findall(pattern, content, re.IGNORECASE)
                        if matches:
                            print(f"  Found: {matches[:3]}")
                    
                    # Look for the API endpoints
                    if 'account.chargeplacescotland' in content:
                        print("  Contains ChargePlace API reference!")
                        # Find context around API URLs
                        for match in re.finditer(r'.{0,100}account\.chargeplacescotland[^\s"\']{0,100}', content):
                            print(f"    {match.group()[:150]}...")
                    
                    # Look for header configurations
                    header_patterns = re.findall(r'headers\s*[:=]\s*\{[^}]{0,500}\}', content, re.IGNORECASE)
                    for hp in header_patterns[:5]:
                        if 'api' in hp.lower() or 'auth' in hp.lower():
                            print(f"  Headers config: {hp[:200]}...")
                            
            except Exception as e:
                print(f"  Error: {e}")
    
    # Look for any window/global config
    print("\n=== Searching for window/global config ===")
    config_patterns = [
        r'window\.config\s*=\s*\{([^}]+)\}',
        r'window\.cps\s*=\s*\{([^}]+)\}',
        r'window\.chargeplace\s*=\s*\{([^}]+)\}',
        r'var\s+config\s*=\s*\{([^}]+)\}',
    ]
    
    for pattern in config_patterns:
        matches = re.findall(pattern, response.text, re.IGNORECASE)
        if matches:
            print(f"Found config with pattern '{pattern[:30]}...':")
            for match in matches:
                print(f"  {match[:200]}...")


if __name__ == "__main__":
    find_api_keys()
