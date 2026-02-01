"""
ChargePlace Scotland API Client
Fetches static charger data and real-time availability status.
"""

import requests
import math
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging

from config import (
    CPS_STATIC_API, 
    CPS_DYNAMIC_API, 
    API_HEADERS, 
    LOCATIONS, 
    SEARCH_RADIUS_KM
)

logger = logging.getLogger(__name__)


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great-circle distance between two points on Earth.
    
    Args:
        lat1, lon1: First point coordinates
        lat2, lon2: Second point coordinates
        
    Returns:
        Distance in kilometers
    """
    R = 6371  # Earth's radius in km
    
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    a = (math.sin(delta_lat/2)**2 + 
         math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    return R * c


class ChargePlaceClient:
    """Client for interacting with ChargePlace Scotland API."""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(API_HEADERS)
        self._static_cache = None
        self._static_cache_time = None
        self._cache_ttl_minutes = 60  # Cache static data for 1 hour
        
    def fetch_static_data(self, use_cache: bool = True) -> List[Dict]:
        """
        Fetch static chargepoint data (locations, connectors, tariffs).
        
        Args:
            use_cache: Whether to use cached data if available
            
        Returns:
            List of chargepoint features
        """
        # Check cache
        if use_cache and self._static_cache is not None:
            cache_age = (datetime.now() - self._static_cache_time).total_seconds() / 60
            if cache_age < self._cache_ttl_minutes:
                logger.debug(f"Using cached static data ({cache_age:.1f} min old)")
                return self._static_cache
        
        try:
            logger.info("Fetching static chargepoint data from ChargePlace Scotland...")
            response = self.session.get(CPS_STATIC_API, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            features = data.get('features', [])
            
            logger.info(f"Fetched {len(features)} chargepoints")
            
            # Update cache
            self._static_cache = features
            self._static_cache_time = datetime.now()
            
            return features
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch static data: {e}")
            # Return cached data if available, even if stale
            if self._static_cache is not None:
                logger.warning("Using stale cached data")
                return self._static_cache
            return []
    
    def fetch_dynamic_data(self) -> Dict[str, Dict]:
        """
        Fetch real-time status data for all chargepoints.
        
        Returns:
            Dictionary mapping chargepoint ID to status info
        """
        try:
            logger.info("Fetching dynamic status data...")
            response = self.session.get(CPS_DYNAMIC_API, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            chargepoints = data.get('chargePoints', [])
            
            logger.info(f"Fetched status for {len(chargepoints)} chargepoints")
            
            # Create lookup dictionary by ID
            status_lookup = {}
            for cp in chargepoints:
                cp_data = cp.get('chargePoint', {})
                cp_id = cp_data.get('id')
                if cp_id:
                    status_lookup[str(cp_id)] = self._parse_dynamic_status(cp_data)
            
            return status_lookup
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch dynamic data: {e}")
            return {}
    
    def _parse_static_feature(self, feature: Dict) -> Optional[Dict]:
        """Parse a GeoJSON feature into a charger dict."""
        geometry = feature.get('geometry', {})
        properties = feature.get('properties', {})
        
        # Get coordinates - format is [lat, lon] as strings
        coords = geometry.get('coordinates', [])
        if len(coords) < 2:
            return None
            
        try:
            lat = float(coords[0])
            lon = float(coords[1])
        except (ValueError, TypeError):
            return None
        
        # Parse address
        address_info = properties.get('address', {})
        
        # Parse connectors
        connector_groups = properties.get('connectorGroups', [])
        connectors = []
        for group in connector_groups:
            group_id = group.get('connectorGroupID')
            for conn in group.get('connectors', []):
                connectors.append({
                    'connector_id': conn.get('connectorID'),
                    'group_id': group_id,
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
    
    def _parse_dynamic_status(self, cp_data: Dict) -> Dict:
        """Parse dynamic status data for a chargepoint."""
        connector_groups = cp_data.get('connectorGroups', [])
        
        connector_statuses = []
        for group in connector_groups:
            for conn in group.get('connectors', []):
                connector_statuses.append({
                    'connector_id': conn.get('connectorID'),
                    'status': conn.get('connectorStatus', 'UNKNOWN'),
                })
        
        # Determine overall status
        statuses = [cs['status'] for cs in connector_statuses]
        
        if 'AVAILABLE' in statuses:
            overall_status = 'AVAILABLE'
        elif all(s in ['IN_USE', 'CHARGING', 'OCCUPIED'] for s in statuses if s != 'UNKNOWN'):
            overall_status = 'IN_USE'
        elif all(s in ['OFFLINE', 'OUT_OF_SERVICE', 'UNAVAILABLE'] for s in statuses):
            overall_status = 'OFFLINE'
        elif all(s == 'UNKNOWN' for s in statuses):
            overall_status = 'UNKNOWN'
        else:
            overall_status = 'PARTIAL'  # Some available, some not
        
        return {
            'id': cp_data.get('id'),
            'name': cp_data.get('name'),
            'connector_statuses': connector_statuses,
            'overall_status': overall_status,
        }
    
    def get_chargers_near_location(
        self, 
        location_key: str, 
        radius_km: float = None
    ) -> List[Dict]:
        """
        Get chargers near a specific monitored location.
        
        Args:
            location_key: Key from LOCATIONS config
            radius_km: Search radius (uses config default if not specified)
            
        Returns:
            List of chargers with location and status data
        """
        if location_key not in LOCATIONS:
            logger.error(f"Unknown location: {location_key}")
            return []
        
        location = LOCATIONS[location_key]
        radius = radius_km or SEARCH_RADIUS_KM
        
        return self.get_chargers_near_coordinates(
            location['lat'], 
            location['lon'], 
            radius
        )
    
    def get_chargers_near_coordinates(
        self, 
        lat: float, 
        lon: float, 
        radius_km: float = SEARCH_RADIUS_KM
    ) -> List[Dict]:
        """
        Get chargers near specified coordinates.
        
        Args:
            lat: Latitude
            lon: Longitude
            radius_km: Search radius in kilometers
            
        Returns:
            List of chargers with location and status data
        """
        # Fetch data
        static_features = self.fetch_static_data()
        dynamic_lookup = self.fetch_dynamic_data()
        
        # Parse and filter
        nearby_chargers = []
        
        for feature in static_features:
            charger = self._parse_static_feature(feature)
            if charger is None:
                continue
            
            # Calculate distance
            distance = haversine_distance(lat, lon, charger['lat'], charger['lon'])
            
            if distance <= radius_km:
                charger['distance_km'] = round(distance, 2)
                
                # Add dynamic status
                if charger['id'] in dynamic_lookup:
                    status_info = dynamic_lookup[charger['id']]
                    charger['connector_statuses'] = status_info['connector_statuses']
                    charger['overall_status'] = status_info['overall_status']
                else:
                    charger['connector_statuses'] = []
                    charger['overall_status'] = 'UNKNOWN'
                
                nearby_chargers.append(charger)
        
        # Sort by distance
        nearby_chargers.sort(key=lambda x: x['distance_km'])
        
        return nearby_chargers
    
    def get_all_monitored_chargers(self) -> Dict[str, List[Dict]]:
        """
        Get chargers for all monitored locations.
        
        Returns:
            Dictionary mapping location key to list of chargers
        """
        # Fetch data once
        static_features = self.fetch_static_data()
        dynamic_lookup = self.fetch_dynamic_data()
        
        results = {}
        seen_ids = set()
        
        for location_key, location in LOCATIONS.items():
            nearby = []
            
            for feature in static_features:
                charger = self._parse_static_feature(feature)
                if charger is None:
                    continue
                
                distance = haversine_distance(
                    location['lat'], location['lon'],
                    charger['lat'], charger['lon']
                )
                
                if distance <= SEARCH_RADIUS_KM:
                    charger['distance_km'] = round(distance, 2)
                    charger['location_key'] = location_key
                    
                    # Add dynamic status
                    if charger['id'] in dynamic_lookup:
                        status_info = dynamic_lookup[charger['id']]
                        charger['connector_statuses'] = status_info['connector_statuses']
                        charger['overall_status'] = status_info['overall_status']
                    else:
                        charger['connector_statuses'] = []
                        charger['overall_status'] = 'UNKNOWN'
                    
                    nearby.append(charger)
                    seen_ids.add(charger['id'])
            
            nearby.sort(key=lambda x: x['distance_km'])
            results[location_key] = nearby
        
        logger.info(f"Found {len(seen_ids)} unique chargers across all locations")
        
        return results


# Singleton instance
_client = None

def get_client() -> ChargePlaceClient:
    """Get the singleton ChargePlace client instance."""
    global _client
    if _client is None:
        _client = ChargePlaceClient()
    return _client


if __name__ == "__main__":
    # Test the client
    logging.basicConfig(level=logging.INFO)
    
    client = get_client()
    chargers = client.get_all_monitored_chargers()
    
    for location_key, location_chargers in chargers.items():
        location = LOCATIONS[location_key]
        print(f"\n{location['name']}: {len(location_chargers)} chargers")
        
        for c in location_chargers[:3]:
            print(f"  - {c['site_name']} ({c['distance_km']}km) - {c['overall_status']}")
