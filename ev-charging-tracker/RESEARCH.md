# EV Charging Data Sources Research

## Target Locations
1. **Anstruther** - Small fishing town in Fife, Scotland (approx. 56.2236°N, -2.6997°W)
2. **St Andrews** - University town in Fife, Scotland (approx. 56.3398°N, -2.7967°W)
3. **Fairmont St Andrews** - Luxury hotel outside St Andrews (approx. 56.3539°N, -2.7387°W)

## Potential Data Sources

### 1. Open Charge Map (OCM)
- **URL**: https://openchargemap.org
- **API**: https://api.openchargemap.io/v3/poi
- **Free**: Yes (with optional API key for higher rate limits)
- **Real-time availability**: Sometimes (depends on operator data feeds)
- **Coverage**: Global, good UK coverage
- **Pros**: Free, well-documented API, includes many networks
- **Cons**: Real-time availability not guaranteed for all stations

### 2. ChargePlace Scotland
- **URL**: https://chargeplacescotland.org
- **Operator**: Scottish Government's EV charging network
- **Coverage**: Scotland-wide network
- **Data**: May have real-time availability via their app/website
- **Pros**: Primary Scottish network, likely good coverage in target areas
- **Cons**: May require scraping

### 3. Zap-Map
- **URL**: https://www.zap-map.com
- **Coverage**: UK-wide
- **Data**: Aggregates from multiple networks
- **Pros**: Comprehensive UK coverage, shows real-time status
- **Cons**: No public API, would require scraping

### 4. National Chargepoint Registry (NCR)
- **URL**: https://www.gov.uk/guidance/national-chargepoint-registry
- **Data**: Static location data only
- **Pros**: Official UK government data
- **Cons**: No real-time availability data

## Testing Strategy
1. Test Open Charge Map API for location and real-time data
2. Test ChargePlace Scotland website for scrapable data
3. Test Zap-Map for scrapable real-time status
4. Evaluate which source(s) provide the best data for our target locations
