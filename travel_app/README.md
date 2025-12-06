# Travel Knowledge Graph - Complete OSM to Neo4j Import

A comprehensive knowledge graph builder for travel applications, importing OpenStreetMap (OSM) data directly into Neo4j. This system processes **nodes, ways, and relations** to capture all travel-relevant attractions including parks, museums, restaurants, hotels, and scenic locations.

## Features

✅ **Complete OSM Coverage**: Processes nodes, ways, and relations  
✅ **Travel-Focused**: Filters for tourism, attractions, parks, museums, restaurants, hotels  
✅ **City Information**: Extracts and stores city names for all entities  
✅ **Rich Properties**: Includes opening hours, phone, website, addresses, accessibility info  
✅ **Semantic Labels**: Uses WorldKG ontology for proper entity classification  
✅ **Efficient**: Batch processing with configurable batch sizes  
✅ **Multi-City Support**: Works for any region/city in OSM data  

## What Gets Imported

### Entity Types
- **Parks & Gardens**: Boston Common, Public Garden, Esplanade, etc.
- **Museums**: MFA, Gardner Museum, Science Museum, etc.
- **Historical Sites**: Monuments, memorials, historic buildings
- **Restaurants & Cafes**: All dining establishments
- **Hotels & Accommodations**: Hotels, hostels, B&Bs
- **Scenic Locations**: Viewpoints, beaches, natural features
- **Entertainment**: Theatres, cinemas, galleries
- **Educational**: Universities, libraries
- **Transport**: Public transport stations

### Properties Stored
- Name, city, coordinates (lat/lon)
- Opening hours, phone, website, email
- Address (street, city, state, postal code)
- Accessibility (wheelchair access)
- Wikipedia/Wikidata links
- OSM links
- Entity type (osmType: node/way/relation)

## Prerequisites

1. **Python 3.8+** with virtual environment
2. **Neo4j** (local or remote instance)
3. **OSM PBF file** for your region (download from [Geofabrik](https://download.geofabrik.de/))

## Setup

1. **Activate virtual environment**:
   ```bash
   source ../venv/bin/activate  # or your venv path
   ```

2. **Install dependencies**:
   ```bash
   pip install -r ../requirements.txt
   ```

3. **Configure Neo4j** (optional):
   Edit `config/neo4j_config.py` or set environment variables:
   ```bash
   export NEO4J_URI="bolt://localhost:7687"
   export NEO4J_USER="neo4j"
   export NEO4J_PASSWORD="your_password"
   export NEO4J_DATABASE="neo4j"  # or your database name
   ```

## Usage

### Basic Import (All Cities)

```bash
cd travel_app
python3 scripts/osm_to_neo4j_complete.py ../massachusetts-251201.osm.pbf
```

### Import for Specific City

```bash
python3 scripts/osm_to_neo4j_complete.py ../massachusetts-251201.osm.pbf Boston
```

### With Custom PBF File Path

```bash
python3 scripts/osm_to_neo4j_complete.py /path/to/your-region.osm.pbf
```

## Scripts

### Main Import Scripts

- **`osm_to_neo4j_complete.py`**: **RECOMMENDED** - Handles nodes, ways, and relations
- **`osm_to_neo4j_travel.py`**: Legacy - Only handles nodes (faster but misses parks/areas)

### Utility Scripts

- **`check_boston_attractions.py`**: Check if famous attractions are in database
- **`check_boston_places.py`**: Check for historical/scenic places
- **`check_charles_river.py`**: Check for specific locations
- **`check_osm_pbf.py`**: Check OSM PBF file directly for entities

## Example Queries

### Find All Parks in Boston

```cypher
MATCH (n:Park)
WHERE n.city = 'Boston' AND n.name IS NOT NULL
RETURN n.name, n.latitude, n.longitude
ORDER BY n.name
```

### Find Museums with Websites

```cypher
MATCH (n:Museum)
WHERE n.website IS NOT NULL
RETURN n.name, n.city, n.website
ORDER BY n.city, n.name
```

### Find Restaurants Near a Location

```cypher
MATCH (n:Restaurant)
WHERE n.latitude IS NOT NULL AND n.longitude IS NOT NULL
  AND n.latitude BETWEEN 42.35 AND 42.37
  AND n.longitude BETWEEN -71.08 AND -71.06
RETURN n.name, n.openingHours, n.phone
ORDER BY n.name
```

### Find All Attractions in a City

```cypher
MATCH (n:Attraction)
WHERE n.city = 'Boston'
RETURN labels(n) as types, n.name, n.latitude, n.longitude
ORDER BY n.name
LIMIT 50
```

### Find Parks (Ways/Relations)

```cypher
MATCH (n:Park)
WHERE n.osmType IN ['way', 'relation']
RETURN n.name, n.city, n.osmType, n.osmLink
ORDER BY n.city, n.name
```

## Project Structure

```
travel_app/
├── scripts/
│   ├── osm_to_neo4j_complete.py    # Main import script (RECOMMENDED)
│   ├── osm_to_neo4j_travel.py      # Legacy (nodes only)
│   ├── check_boston_attractions.py  # Check attractions
│   └── ...
├── data/
│   ├── OSM_Ontology_map_features.csv  # OSM to WorldKG mapping
│   ├── Key_List.csv                   # Property keys
│   └── WorldKG_Ontolgy.ttl           # WorldKG ontology
├── config/
│   └── neo4j_config.py               # Neo4j configuration
├── output/                            # Output files (if any)
└── docs/                              # Documentation
```

## Data Quality

The script filters for travel-relevant entities using:
- OSM tags: `tourism`, `amenity`, `historic`, `leisure`, `attraction`
- WorldKG ontology mapping for semantic classification
- City extraction from `addr:city`, `city`, `place` tags

## Performance

- **Processing Speed**: ~5,000-10,000 entities/second (depends on hardware)
- **Memory Usage**: Moderate (caches node locations for ways)
- **Batch Size**: Default 1,000 (configurable)

## Troubleshooting

### "PBF file not found"
- Provide full path to your OSM PBF file
- File should be in `.osm.pbf` format

### "Neo4j password not set"
- Set `NEO4J_PASSWORD` environment variable
- Or edit `config/neo4j_config.py`
- Or enter when prompted

### "Missing CSV files"
- Ensure `data/OSM_Ontology_map_features.csv` and `data/Key_List.csv` exist
- These are generated from `WorldKG_Ontolgy.ttl` (should be included)

### Ways/Relations Missing Coordinates
- This is normal - ways/relations use centroid calculation
- Some may not have coordinates if node locations aren't cached
- The script processes nodes first to build location cache

## Next Steps

1. **Query the Knowledge Graph**: Use Cypher queries to explore
2. **Build Travel Recommendations**: Create recommendation algorithms
3. **Add Relationships**: Create relationships between nearby attractions
4. **Enhance with External Data**: Add ratings, reviews, photos

## License

See parent project license.
