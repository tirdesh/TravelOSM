#!/usr/bin/env python3
"""
Check if Charles River is in the Neo4j database
"""
from neo4j import GraphDatabase
import os
import importlib.util

def check_charles_river():
    # Load config
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, '..', 'config', 'neo4j_config.py')
    
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "")
    database = os.getenv("NEO4J_DATABASE", "neo4j")
    
    if os.path.exists(config_path):
        spec = importlib.util.spec_from_file_location("neo4j_config", config_path)
        neo4j_config = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(neo4j_config)
        uri = getattr(neo4j_config, 'NEO4J_URI', uri)
        user = getattr(neo4j_config, 'NEO4J_USER', user)
        password = getattr(neo4j_config, 'NEO4J_PASSWORD', password) or password
        database = getattr(neo4j_config, 'NEO4J_DATABASE', database)
    
    if not password:
        print("Error: Neo4j password not set in config or environment")
        print("Please set NEO4J_PASSWORD environment variable or update config/neo4j_config.py")
        return False
    
    driver = GraphDatabase.driver(uri, auth=(user, password))
    
    try:
        with driver.session(database=database) as session:
            # Search for Charles River
            result = session.run("""
                MATCH (n)
                WHERE n.name CONTAINS 'Charles' OR n.name CONTAINS 'charles'
                RETURN n.name as name, labels(n) as labels, n.city as city, 
                       n.latitude as lat, n.longitude as lon
                LIMIT 20
            """)
            
            print("=" * 60)
            print("Searching for 'Charles River' in database:")
            print("=" * 60)
            
            found = False
            for record in result:
                found = True
                print(f"\nName: {record['name']}")
                print(f"Labels: {', '.join(record['labels'])}")
                print(f"City: {record['city']}")
                if record['lat'] and record['lon']:
                    print(f"Location: {record['lat']}, {record['lon']}")
            
            if not found:
                print("\n✗ 'Charles River' not found in database")
                print("\nPossible reasons:")
                print("1. Rivers are tagged as 'waterway=river' in OSM, not as tourism")
                print("2. Current filter only includes: tourism, amenity, historic, leisure")
                print("3. Rivers might be OSM ways/relations, not nodes")
                print("4. Data might not have been imported yet")
            
            # Check total nodes
            result = session.run("MATCH (n) RETURN count(n) as count")
            total = result.single()['count']
            print(f"\nTotal nodes in database: {total:,}")
            
            # Check what types we have
            result = session.run("""
                MATCH (n)
                WHERE n.name IS NOT NULL
                RETURN labels(n)[0] as type, count(n) as count
                ORDER BY count DESC
                LIMIT 10
            """)
            
            print("\nTop entity types with names:")
            for record in result:
                if record['type']:
                    print(f"  {record['type']}: {record['count']:,}")
            
            return found
        
    except Exception as e:
        print(f"Error: {e}")
        return False
    finally:
        driver.close()

if __name__ == '__main__':
    check_charles_river()

