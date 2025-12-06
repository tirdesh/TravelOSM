#!/usr/bin/env python3
"""
Check for Boston Common and other historical/scenic places in Neo4j
"""
from neo4j import GraphDatabase
import os
import importlib.util

def check_boston_places():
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
        print("Error: Neo4j password not set")
        return False
    
    driver = GraphDatabase.driver(uri, auth=(user, password))
    
    try:
        with driver.session(database=database) as session:
            print("=" * 70)
            print("Checking for Boston Common and Historical/Scenic Places")
            print("=" * 70)
            
            # Check for Boston Common
            print("\n1. Searching for 'Boston Common':")
            print("-" * 70)
            result = session.run("""
                MATCH (n)
                WHERE n.name CONTAINS 'Boston Common' OR n.name CONTAINS 'boston common'
                RETURN n.name as name, labels(n) as labels, n.city as city,
                       n.latitude as lat, n.longitude as lon
                ORDER BY n.name
            """)
            
            found_common = False
            for record in result:
                found_common = True
                print(f"  ✓ {record['name']}")
                print(f"    Type: {', '.join([l for l in record['labels'] if l != 'Entity'])}")
                print(f"    City: {record['city']}")
                if record['lat'] and record['lon']:
                    print(f"    Location: {record['lat']}, {record['lon']}")
                print()
            
            if not found_common:
                print("  ✗ Boston Common not found")
            
            # Check for historical places
            print("\n2. Historical Places (Monuments, Memorials, Historic Sites):")
            print("-" * 70)
            result = session.run("""
                MATCH (n)
                WHERE (n:Memorial OR n:Monument OR n:Historic OR 'Historic' IN labels(n))
                  AND n.name IS NOT NULL
                RETURN n.name as name, labels(n) as labels, n.city as city,
                       n.latitude as lat, n.longitude as lon
                ORDER BY n.name
                LIMIT 30
            """)
            
            historic_count = 0
            for record in result:
                historic_count += 1
                labels_str = ', '.join([l for l in record['labels'] if l not in ['Entity', 'Attraction']])
                city_str = f" ({record['city']})" if record['city'] else ""
                print(f"  • {record['name']}{city_str} - {labels_str}")
            
            print(f"\n  Total historical places found: {historic_count}")
            
            # Check for scenic places (viewpoints, parks)
            print("\n3. Scenic Places (Viewpoints, Parks, Artworks):")
            print("-" * 70)
            result = session.run("""
                MATCH (n)
                WHERE (n:Viewpoint OR n:Park OR n:Artwork OR n:Gallery)
                  AND n.name IS NOT NULL
                RETURN n.name as name, labels(n) as labels, n.city as city,
                       n.latitude as lat, n.longitude as lon
                ORDER BY n.name
                LIMIT 30
            """)
            
            scenic_count = 0
            for record in result:
                scenic_count += 1
                labels_str = ', '.join([l for l in record['labels'] if l not in ['Entity', 'Attraction']])
                city_str = f" ({record['city']})" if record['city'] else ""
                print(f"  • {record['name']}{city_str} - {labels_str}")
            
            print(f"\n  Total scenic places found: {scenic_count}")
            
            # Check for museums
            print("\n4. Museums:")
            print("-" * 70)
            result = session.run("""
                MATCH (n:Museum)
                WHERE n.name IS NOT NULL
                RETURN n.name as name, n.city as city, n.latitude as lat, n.longitude as lon
                ORDER BY n.name
                LIMIT 20
            """)
            
            museum_count = 0
            for record in result:
                museum_count += 1
                city_str = f" ({record['city']})" if record['city'] else ""
                print(f"  • {record['name']}{city_str}")
            
            print(f"\n  Total museums found: {museum_count}")
            
            # Summary by type
            print("\n5. Summary by Entity Type:")
            print("-" * 70)
            result = session.run("""
                MATCH (n)
                WHERE n.name IS NOT NULL
                RETURN labels(n)[0] as type, count(n) as count
                ORDER BY count DESC
                LIMIT 15
            """)
            
            for record in result:
                if record['type'] and record['type'] != 'Entity':
                    print(f"  {record['type']}: {record['count']:,}")
            
            # Check Boston-specific places
            print("\n6. Places in Boston (city filter):")
            print("-" * 70)
            result = session.run("""
                MATCH (n)
                WHERE n.city = 'Boston' AND n.name IS NOT NULL
                RETURN labels(n)[0] as type, count(n) as count
                ORDER BY count DESC
            """)
            
            boston_total = 0
            for record in result:
                if record['type']:
                    count = record['count']
                    boston_total += count
                    print(f"  {record['type']}: {count:,}")
            
            print(f"\n  Total places in Boston: {boston_total:,}")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        driver.close()
    
    return True

if __name__ == '__main__':
    check_boston_places()

