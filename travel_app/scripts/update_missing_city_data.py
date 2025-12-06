#!/usr/bin/env python3
"""
Update Missing City Data

This script updates entities without city property using provided data.
It matches entities by name and updates city, state, coordinates, and creates LOCATED_IN relationships.
"""

import sys
import os
import argparse
from datetime import datetime

# Add parent directory to path to import config
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(script_dir, '..'))

from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
from neo4j import GraphDatabase


# Data from the provided table
ENTITY_DATA = [
    {"name": "Adams National Historical Park", "type": "Museum", "state": "MA", "city": "Quincy", "latitude": 42.25639, "longitude": -71.01139},
    {"name": "Anchor In Hotel", "type": "TourismHotel", "state": "MA", "city": "Hyannis", "latitude": 41.6500, "longitude": -70.2833},
    {"name": "Bedford Motel", "type": "TourismHotel", "state": "MA", "city": "Bedford", "latitude": 42.5000, "longitude": -71.2667},
    {"name": "Chatham Tides", "type": "TourismHotel", "state": "MA", "city": "Chatham", "latitude": 41.6833, "longitude": -69.9667},
    {"name": "Comfort Inn & Suites", "type": "TourismHotel", "state": "MA", "city": "Sturbridge", "latitude": 42.1000, "longitude": -72.0667},
    {"name": "Connecticut River Byway (NH)", "type": "RouteRoad", "state": "NH", "city": "West Chesterfield", "latitude": 42.8833, "longitude": -72.5333},
    {"name": "Crosby Mansion", "type": "Museum", "state": "MA", "city": "Brewster", "latitude": 41.7667, "longitude": -70.0000},
    {"name": "Daniel Webster Estate", "type": "Museum", "state": "MA", "city": "Marshfield", "latitude": 42.1333, "longitude": -70.7000},
    {"name": "East Chinatown Restaurant", "type": "Restaurant", "state": "MA", "city": "Boston", "latitude": 42.3500, "longitude": -71.0667},
    {"name": "Gropius House", "type": "Museum", "state": "MA", "city": "Lincoln", "latitude": 42.4167, "longitude": -71.3167},
    {"name": "HYATT house", "type": "TourismHotel", "state": "MA", "city": "Waltham", "latitude": 42.3833, "longitude": -71.2333},
    {"name": "Hilton Boston/Dedham", "type": "TourismHotel", "state": "MA", "city": "Dedham", "latitude": 42.2333, "longitude": -71.1667},
    {"name": "Hotpot One", "type": "Restaurant", "state": "MA", "city": "Quincy", "latitude": 42.2727, "longitude": -71.0263},
    {"name": "La Bodega", "type": "Restaurant", "state": "MA", "city": "Watertown", "latitude": 42.3667, "longitude": -71.1333},
    {"name": "Lamb and Lion Inn", "type": "TourismHotel", "state": "MA", "city": "Barnstable", "latitude": 41.7000, "longitude": -70.3000},
    {"name": "Manton Research Center", "type": "Museum", "state": "MA", "city": "Williamstown", "latitude": 42.7167, "longitude": -73.2000},
    {"name": "Museum of Fine Arts", "type": "Museum", "state": "MA", "city": "Boston", "latitude": 42.3398, "longitude": -71.0942},
    {"name": "Old Sturbridge Village", "type": "Museum", "state": "MA", "city": "Sturbridge", "latitude": 42.0833, "longitude": -72.0500},
    {"name": "Publick House Historic Inn", "type": "TourismHotel", "state": "MA", "city": "Sturbridge", "latitude": 42.1000, "longitude": -72.0667},
    {"name": "Red Roof Inn", "type": "TourismHotel", "state": "MA", "city": "East Falmouth", "latitude": 41.5833, "longitude": -70.6000},
    {"name": "Residence Inn", "type": "TourismHotel", "state": "MA", "city": "Sturbridge", "latitude": 42.1000, "longitude": -72.0667},
    {"name": "SUPPA'S PIZZA & SUBS", "type": "Restaurant", "state": "MA", "city": "Lowell", "latitude": 42.6333, "longitude": -71.3167},
    {"name": "TKO Malley's Sports Cafe", "type": "Restaurant", "state": "MA", "city": "Scituate", "latitude": 42.2000, "longitude": -70.7667},
    {"name": "The Admiralty Inn & Suites", "type": "TourismHotel", "state": "MA", "city": "East Falmouth", "latitude": 41.5833, "longitude": -70.6000},
    {"name": "The Dan'l Webster Inn & Spa", "type": "TourismHotel", "state": "MA", "city": "Sandwich", "latitude": 41.7667, "longitude": -70.5000},
    {"name": "The David Ruggles Center for History and Education", "type": "Museum", "state": "MA", "city": "Florence", "latitude": 42.3333, "longitude": -72.6667},
    {"name": "The Inn at Crumpin Fox", "type": "TourismHotel", "state": "MA", "city": "Bernardston", "latitude": 42.6667, "longitude": -72.5333},
    {"name": "The Lagoon", "type": "NaturalWater", "state": "MA", "city": "Boston", "latitude": 42.3500, "longitude": -71.0700},
    {"name": "The Midtown Hotel", "type": "TourismHotel", "state": "MA", "city": "Boston", "latitude": 42.3464, "longitude": -71.0808},
    {"name": "The Orchards Hotel", "type": "TourismHotel", "state": "MA", "city": "South Hadley", "latitude": 42.2500, "longitude": -72.5833},
    {"name": "Westford Regency", "type": "TourismHotel", "state": "MA", "city": "Westford", "latitude": 42.5833, "longitude": -71.4333},
]


def normalize_state_name(state_name):
    """Normalize state name to standard abbreviation"""
    if not state_name:
        return None
    
    state_lower = state_name.lower().strip()
    state_mappings = {
        'ma': 'Ma', 'massachusetts': 'Ma', 'mass': 'Ma',
        'nh': 'Nh', 'new hampshire': 'Nh',
        'ri': 'Ri', 'rhode island': 'Ri',
        'ct': 'Ct', 'connecticut': 'Ct',
        'vt': 'Vt', 'vermont': 'Vt',
        'me': 'Me', 'maine': 'Me'
    }
    
    return state_mappings.get(state_lower, state_name)


def create_or_update_city_node(session, city_name, state_name, country_name='Us'):
    """Create or update City node and maintain geography hierarchy"""
    normalized_state = normalize_state_name(state_name)
    
    # Create/update Country node
    country_query = """
    MERGE (country:Country {name: $country_name})
    ON CREATE SET country.id = $country_id, country.createdAt = datetime()
    ON MATCH SET country.updatedAt = datetime()
    RETURN country
    """
    country_id = f"country_{country_name}"
    session.run(country_query, country_name=country_name, country_id=country_id)
    
    # Create/update State node
    state_query = """
    MERGE (state:State {name: $state_name, country: $country_name})
    ON CREATE SET state.id = $state_id, state.createdAt = datetime()
    ON MATCH SET state.updatedAt = datetime()
    WITH state
    MATCH (country:Country {name: $country_name})
    MERGE (state)-[:IN_COUNTRY]->(country)
    RETURN state
    """
    state_id = f"state_{normalized_state}_{country_name}"
    session.run(state_query, 
               state_name=normalized_state, 
               country_name=country_name,
               state_id=state_id)
    
    # Create/update City node
    city_query = """
    MERGE (city:City {name: $city_name, state: $state_name, country: $country_name})
    ON CREATE SET city.id = $city_id, 
                  city.createdAt = datetime(),
                  city.attractionCount = 0
    ON MATCH SET city.updatedAt = datetime()
    WITH city
    MATCH (state:State {name: $state_name, country: $country_name})
    MERGE (city)-[:IN_STATE]->(state)
    RETURN city
    """
    city_id = f"city_{city_name}_{normalized_state}_{country_name}"
    session.run(city_query,
               city_name=city_name,
               state_name=normalized_state,
               country_name=country_name,
               city_id=city_id)


def update_entity(session, entity_data, dry_run=False):
    """Update an entity with city data and create LOCATED_IN relationship"""
    name = entity_data['name']
    city = entity_data['city']
    state = entity_data['state']
    latitude = entity_data.get('latitude')
    longitude = entity_data.get('longitude')
    
    normalized_state = normalize_state_name(state)
    country = 'Us'
    
    if dry_run:
        print(f"  [DRY RUN] Would update: {name}")
        print(f"    City: {city}, State: {normalized_state}, Country: {country}")
        if latitude and longitude:
            print(f"    Coordinates: {latitude}, {longitude}")
        return True
    
    # Find entity by name
    find_query = """
    MATCH (a:Attraction)
    WHERE a.name = $name
    RETURN a.id as id, a.name as name
    LIMIT 1
    """
    result = session.run(find_query, name=name)
    record = result.single()
    
    if not record:
        print(f"  ⚠ Entity not found: {name}")
        return False
    
    entity_id = record['id']
    
    # Create/update city node
    create_or_update_city_node(session, city, normalized_state, country)
    
    # Update entity properties
    update_query = """
    MATCH (a:Entity {id: $entity_id})
    SET a.city = $city,
        a.state = $state,
        a.country = $country
    """
    if latitude is not None:
        update_query += ", a.latitude = $latitude"
    if longitude is not None:
        update_query += ", a.longitude = $longitude"
    if latitude is not None and longitude is not None:
        update_query += ", a.wkt = 'Point(' + toString($longitude) + ' ' + toString($latitude) + ')'"
    
    update_params = {
        'entity_id': entity_id,
        'city': city,
        'state': normalized_state,
        'country': country
    }
    if latitude is not None:
        update_params['latitude'] = float(latitude)
    if longitude is not None:
        update_params['longitude'] = float(longitude)
    
    session.run(update_query, **update_params)
    
    # Create LOCATED_IN relationship
    rel_query = """
    MATCH (a:Entity {id: $entity_id})
    MATCH (city:City {name: $city_name, state: $state_name, country: $country_name})
    MERGE (a)-[:LOCATED_IN]->(city)
    WITH city
    SET city.attractionCount = COALESCE(city.attractionCount, 0) + 1
    RETURN city
    """
    try:
        result = session.run(rel_query,
                           entity_id=entity_id,
                           city_name=city,
                           state_name=normalized_state,
                           country_name=country)
        summary = result.consume()
        if summary.counters.relationships_created > 0:
            return True
        else:
            # Relationship already existed
            return True
    except Exception as e:
        print(f"  Error creating relationship for {name}: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description='Update entities with missing city data')
    parser.add_argument('--dry-run', action='store_true',
                       help='Dry run mode (no database updates)')
    
    args = parser.parse_args()
    
    # Connect to Neo4j
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    try:
        print("=" * 80)
        print("Update Missing City Data")
        print("=" * 80)
        print(f"Database: {NEO4J_DATABASE}")
        print(f"Dry run: {args.dry_run}")
        print(f"Entities to update: {len(ENTITY_DATA)}")
        print()
        
        with driver.session(database=NEO4J_DATABASE) as session:
            updated = 0
            failed = 0
            
            for i, entity_data in enumerate(ENTITY_DATA, 1):
                print(f"Processing {i}/{len(ENTITY_DATA)}: {entity_data['name']}")
                success = update_entity(session, entity_data, dry_run=args.dry_run)
                if success:
                    updated += 1
                    if not args.dry_run:
                        print(f"  ✓ Updated successfully")
                else:
                    failed += 1
                    print(f"  ✗ Failed to update")
            
            print("\n" + "=" * 80)
            print("Update Complete!")
            print("=" * 80)
            print(f"Total entities: {len(ENTITY_DATA)}")
            print(f"Successfully updated: {updated}")
            print(f"Failed: {failed}")
            
    except KeyboardInterrupt:
        print("\n\nInterrupted by user.")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()


if __name__ == '__main__':
    main()

