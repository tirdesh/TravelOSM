# Useful Queries Discovered - Database Deep Exploration

## Overview
Comprehensive exploration revealed several useful query patterns that could enhance the web app functionality.

---

## 🔍 New Useful Queries

### 1. **Wikipedia/Wikidata Integration** ✅ HIGH VALUE
**Discovery**: 202 attractions have Wikipedia links, 350 have Wikidata links

```cypher
// Find attractions with Wikipedia links
MATCH (a:Attraction)
WHERE a.wikipediaLink IS NOT NULL OR a.wikipedia IS NOT NULL
RETURN a.name, a.wikipediaLink, a.city
LIMIT 50
```

**Use Case**: Add "Learn More" links to attraction details, enhance information richness

---

### 2. **Opening Hours** ✅ HIGH VALUE  
**Discovery**: 1,530 attractions have opening hours data

```cypher
// Find attractions open on specific days
MATCH (a:Attraction)
WHERE a.openingHours IS NOT NULL
AND (a.openingHours CONTAINS 'Mo' OR a.openingHours CONTAINS 'Monday')
RETURN a.name, a.openingHours, a.city
LIMIT 50
```

**Use Case**: 
- Filter attractions by open/closed status
- Show opening hours in attraction details
- "What's open now?" feature

---

### 3. **Brand Analysis (by Property)** ✅ HIGH VALUE
**Discovery**: 430 restaurants have brand property, can query without relationship

```cypher
// Top restaurant brands (using brand property)
MATCH (a:Restaurant)
WHERE a.brand IS NOT NULL
RETURN a.brand as brand, 
       count(*) as locations,
       collect(DISTINCT a.city)[0..10] as cities
ORDER BY locations DESC
LIMIT 20
```

**Use Case**: 
- Alternative brand exploration (more brands than BRANDED_AS relationship)
- Brand coverage analysis
- "Find all [Brand] locations"

---

### 4. **Cities with Most Museums** ✅ MEDIUM VALUE
**Discovery**: Boston (17), Salem (13), Nantucket (9), Plymouth (8)

```cypher
MATCH (a:Museum)
WHERE a.city IS NOT NULL
RETURN a.city as city, count(*) as museum_count
ORDER BY museum_count DESC
LIMIT 20
```

**Use Case**: 
- Museum tourism destinations
- City comparison feature
- "Best cities for museums"

---

### 5. **Restaurants with Full Contact Info** ✅ HIGH VALUE
**Discovery**: 1,552 restaurants have both website AND phone

```cypher
MATCH (a:Restaurant)
WHERE a.website IS NOT NULL AND a.phone IS NOT NULL
RETURN a.name, a.city, a.phone, a.website
LIMIT 100
```

**Use Case**: 
- Filter for "complete" restaurant listings
- High-quality data indicator
- Phone reservation features

---

### 6. **Address Data** ✅ HIGH VALUE
**Discovery**: 4,289 attractions have street addresses

```cypher
MATCH (a:Attraction)
WHERE a.addrStreet IS NOT NULL OR a.addrHousenumber IS NOT NULL
RETURN a.name, 
       a.addrHousenumber,
       a.addrStreet,
       a.addrCity,
       a.addrState,
       a.addrPostcode
LIMIT 100
```

**Use Case**: 
- Full address display
- Directions integration
- Address-based search
- Export to mapping apps

---

### 7. **Data Richness Indicator** ✅ MEDIUM VALUE
**Discovery**: Some attractions have 30+ properties (very rich data)

```cypher
MATCH (a:Attraction)
WHERE a.name IS NOT NULL
RETURN a.name as name, 
       size(keys(a)) as property_count,
       a.website, 
       a.phone, 
       a.city
ORDER BY property_count DESC
LIMIT 20
```

**Top Examples**:
- Swan Boats (Boston) - 31 properties
- The Fairmont Copley Plaza Hotel - 31 properties  
- Rose Art Museum (Waltham) - 29 properties

**Use Case**: 
- Data quality indicator
- Prioritize rich listings
- "Featured attractions" with complete info

---

### 8. **Network Analysis - Multiple Relationships** ✅ MEDIUM VALUE
**Discovery**: Some attractions have operator, brand, AND city relationships

```cypher
MATCH (a:Attraction)
WHERE a.name IS NOT NULL
OPTIONAL MATCH (a)-[:OPERATED_BY]->(o:Operator)
OPTIONAL MATCH (a)-[:BRANDED_AS]->(b:Brand)
OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:City)
WITH a, 
     count(DISTINCT o) as operators,
     count(DISTINCT b) as brands,
     count(DISTINCT c) as cities
WHERE operators > 0 OR brands > 0 OR cities > 0
RETURN a.name as name,
       operators + brands + cities as total_relationships,
       operators, brands, cities
ORDER BY total_relationships DESC
LIMIT 20
```

**Use Case**: 
- Network visualization
- Find "well-connected" attractions
- Relationship exploration

---

### 9. **Geographic Distribution** ✅ MEDIUM VALUE
**Discovery**: Spatial patterns in data

```cypher
// Attractions by latitude (north-south distribution)
MATCH (a:Attraction)
WHERE a.latitude IS NOT NULL
RETURN floor(a.latitude) as lat_range, count(*) as count
ORDER BY lat_range

// Attractions by longitude (east-west distribution)  
MATCH (a:Attraction)
WHERE a.longitude IS NOT NULL
RETURN floor(a.longitude) as lon_range, count(*) as count
ORDER BY lon_range
```

**Findings**: 
- Most attractions between 41-42° latitude
- Concentration in -71° to -72° longitude (Eastern MA)

**Use Case**: 
- Geographic heatmaps
- Regional analysis
- Data distribution visualization

---

### 10. **City Brand Diversity** ✅ MEDIUM VALUE
**Discovery**: Boston has 53 unique brands, 76 total brand locations

```cypher
MATCH (a:Attraction)-[:BRANDED_AS]->(b:Brand)
OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:City)
WITH COALESCE(a.city, c.name) as city, b.name as brand
WHERE city IS NOT NULL
RETURN city, 
       count(DISTINCT brand) as unique_brands,
       count(*) as total_locations
ORDER BY unique_brands DESC
LIMIT 20
```

**Use Case**: 
- Brand diversity metric
- "Most diverse cities for brands"
- Brand availability by city

---

## 📊 Additional Relationship Types Found

### MEMBER_OF (3,454 relationships)
**Potential Use**: Group memberships, organizations, associations

```cypher
MATCH (a:Attraction)-[:MEMBER_OF]->(org)
RETURN org, count(a) as members
ORDER BY members DESC
LIMIT 20
```

### IN_NETWORK (12 relationships)  
**Potential Use**: Network connections, partnerships

### IN_STATE (294 relationships)
**Current Use**: Already in city hierarchy queries

### IN_COUNTRY (1 relationship)
**Current Use**: Already in city hierarchy queries

---

## 🎯 Recommended New Features

### High Priority
1. **Opening Hours Display & Filtering**
   - Show opening hours in attraction cards
   - Filter by "Open Now" / "Open on Weekends"
   - Parse opening hours format

2. **Wikipedia/Wikidata Links**
   - Add "Learn More" buttons
   - Show Wikipedia summary/excerpt
   - Link to Wikidata for structured data

3. **Address Display & Integration**
   - Full formatted addresses
   - "Get Directions" button (Google Maps integration)
   - Address-based search

4. **Restaurant Quality Filter**
   - Filter restaurants with website + phone
   - "Complete listings only" toggle

### Medium Priority
5. **Museum Cities Discovery**
   - "Best Cities for Museums" page
   - Museum density visualization

6. **Brand Analysis Page**
   - Compare brands by property vs relationship
   - Brand coverage maps
   - Brand diversity by city

7. **Data Richness Indicators**
   - Quality badges ("Complete Listing", "Rich Data")
   - Sort by data completeness

8. **Network Visualization**
   - Show operator/brand/city relationships
   - Interactive relationship explorer

### Low Priority
9. **Geographic Heatmaps**
   - Attraction density by region
   - Type distribution maps

10. **MEMBER_OF Exploration**
    - Organization memberships
    - Association networks

---

## 📈 Statistics Summary

### Data Coverage
- **Wikipedia links**: 202 attractions (2.7%)
- **Wikidata links**: 350 attractions (4.6%)
- **Opening hours**: 1,530 attractions (20.2%)
- **Addresses**: 4,289 attractions (56.5%)
- **Restaurant brands**: 430 restaurants (9.0% of restaurants)
- **Full contact info**: 1,552 restaurants (32.3% of restaurants with website+phone)
- **Email + Website**: 319 attractions (4.2%)

### Top Findings
- **Richest data**: Swan Boats (31 properties)
- **Most museums**: Boston (17), Salem (13)
- **Most brand diversity**: Boston (53 unique brands)
- **Best restaurant coverage**: Boston (336 restaurants)

---

## 🔧 Implementation Notes

### Query Performance
- All discovered queries perform well
- Use LIMIT clauses for large result sets
- Index on `city`, `brand`, `openingHours` would help

### Data Quality
- Address data is well-populated (56.5%)
- Opening hours format varies (needs parsing)
- Wikipedia/Wikidata links reliable

### Recommended Indexes
```cypher
CREATE INDEX city_index IF NOT EXISTS FOR (a:Attraction) ON (a.city);
CREATE INDEX brand_index IF NOT EXISTS FOR (a:Attraction) ON (a.brand);
CREATE INDEX openingHours_index IF NOT EXISTS FOR (a:Attraction) ON (a.openingHours);
```

---

## ✅ Conclusion

The database contains rich, queryable data beyond current app features. Key opportunities:
- **Opening hours** (20% coverage) - high value for users
- **Addresses** (56% coverage) - essential for navigation
- **Wikipedia links** - enhances information richness
- **Brand property** - alternative to relationship queries
- **Network patterns** - interesting visualization opportunities

Most of these can be integrated into existing pages or added as new features.

