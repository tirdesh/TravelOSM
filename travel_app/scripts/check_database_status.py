#!/usr/bin/env python3
"""
Quick diagnostic script to check database status and Boston attractions
"""
from neo4j import GraphDatabase
import os
import importlib.util

def check_database():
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
        return
    
    driver = GraphDatabase.driver(uri, auth=(user, password))
    
    try:
        with driver.session(database=database) as session:
            print("=" * 80)
            print("DATABASE STATUS CHECK")
            print("=" * 80)
            
            # Total nodes
            result = session.run("MATCH (n) RETURN count(n) as count")
            total = result.single()['count']
            print(f"\nTotal nodes in database: {total:,}")
            
            if total == 0:
                print("\n⚠️  Database is empty! No data imported.")
                return
            
            # Entity types
            print("\nEntity Types:")
            result = session.run("""
                MATCH (n:Entity)
                WHERE n.osmType IS NOT NULL
                RETURN n.osmType as type, count(n) as count
                ORDER BY count DESC
            """)
            for record in result:
                print(f"  {record['type']}: {record['count']:,}")
            
            # Geography hierarchy
            print("\nGeography Hierarchy:")
            result = session.run("MATCH (c:Country) RETURN count(c) as count")
            countries = result.single()['count']
            print(f"  Countries: {countries}")
            
            result = session.run("MATCH (s:State) RETURN count(s) as count")
            states = result.single()['count']
            print(f"  States: {states}")
            
            result = session.run("MATCH (city:City) RETURN count(city) as count")
            cities = result.single()['count']
            print(f"  Cities: {cities}")
            
            # Cities with attractions
            print("\nTop Cities (by attraction count):")
            result = session.run("""
                MATCH (city:City)
                RETURN city.name as name, city.state as state, 
                       COALESCE(city.attractionCount, 0) as count
                ORDER BY count DESC
                LIMIT 10
            """)
            for record in result:
                location = f"{record['name']}"
                if record['state']:
                    location += f", {record['state']}"
                print(f"  {location}: {record['count']} attractions")
            
            # Check for Boston specifically
            print("\n" + "=" * 80)
            print("BOSTON CHECK")
            print("=" * 80)
            
            # Check for Boston city node
            result = session.run("""
                MATCH (city:City)
                WHERE city.name CONTAINS 'Boston' OR city.name = 'Boston'
                RETURN city.name as name, city.state as state, city.country as country,
                       COALESCE(city.attractionCount, 0) as count
            """)
            boston_cities = list(result)
            if boston_cities:
                print("\nBoston city nodes found:")
                for record in boston_cities:
                    print(f"  {record['name']}, {record['state']}, {record['country']}: {record['count']} attractions")
            else:
                print("\n⚠️  No Boston city node found!")
            
            # Check for attractions with Boston in city property
            result = session.run("""
                MATCH (a:Attraction)
                WHERE a.city CONTAINS 'Boston' OR a.city = 'Boston'
                RETURN count(a) as count
            """)
            boston_attractions = result.single()['count']
            print(f"\nAttractions with city='Boston': {boston_attractions:,}")
            
            # Check for attractions with Boston in name
            result = session.run("""
                MATCH (a:Attraction)
                WHERE a.name CONTAINS 'Boston'
                RETURN count(a) as count
            """)
            boston_named = result.single()['count']
            print(f"Attractions with 'Boston' in name: {boston_named:,}")
            
            # Sample Boston attractions
            print("\nSample attractions (any with 'Boston' in name or city):")
            result = session.run("""
                MATCH (a:Attraction)
                WHERE (a.name CONTAINS 'Boston' OR a.city CONTAINS 'Boston')
                  AND a.name IS NOT NULL
                RETURN a.name as name, a.city as city, labels(a) as labels
                LIMIT 10
            """)
            for record in result:
                labels_str = ', '.join([l for l in record['labels'] if l not in ['Entity', 'Attraction']])
                print(f"  {record['name']} ({labels_str}) - City: {record['city']}")
            
            # Check for common Boston attractions
            print("\n" + "=" * 80)
            print("FAMOUS BOSTON ATTRACTIONS CHECK")
            print("=" * 80)
            
            famous_attractions = [
                "Boston Common", "Public Garden", "Faneuil Hall", "Quincy Market",
                "Museum of Fine Arts", "MFA", "Gardner Museum", "Museum of Science",
                "Fenway Park", "Harvard", "MIT", "Aquarium"
            ]
            
            for attraction in famous_attractions:
                result = session.run("""
                    MATCH (a)
                    WHERE a.name IS NOT NULL 
                      AND toLower(a.name) CONTAINS toLower($term)
                    RETURN count(a) as count
                """, term=attraction)
                count = result.single()['count']
                if count > 0:
                    print(f"  ✓ {attraction}: {count} found")
                else:
                    print(f"  ✗ {attraction}: NOT FOUND")
            
            # Check state distribution
            print("\n" + "=" * 80)
            print("STATE DISTRIBUTION")
            print("=" * 80)
            result = session.run("""
                MATCH (a:Attraction)
                WHERE a.state IS NOT NULL
                RETURN a.state as state, count(a) as count
                ORDER BY count DESC
                LIMIT 10
            """)
            for record in result:
                print(f"  {record['state']}: {record['count']:,} attractions")
            
            # Check if attractions have LOCATED_IN relationships
            print("\n" + "=" * 80)
            print("RELATIONSHIPS CHECK")
            print("=" * 80)
            result = session.run("""
                MATCH (a:Attraction)-[r:LOCATED_IN]->(city:City)
                RETURN count(r) as count
            """)
            located_in_count = result.single()['count']
            print(f"LOCATED_IN relationships: {located_in_count:,}")
            
            result = session.run("""
                MATCH (a:Attraction)
                WHERE NOT (a)-[:LOCATED_IN]->()
                RETURN count(a) as count
            """)
            no_rel_count = result.single()['count']
            print(f"Attractions without LOCATED_IN: {no_rel_count:,}")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()

if __name__ == '__main__':
    check_database()

