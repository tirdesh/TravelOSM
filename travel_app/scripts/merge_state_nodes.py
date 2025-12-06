#!/usr/bin/env python3
"""
Merge duplicate state nodes - merge "Massachusetts" into "Ma"
This script consolidates state nodes that have different name formats but represent the same state.
"""
from neo4j import GraphDatabase
import sys
import os
import getpass
from pathlib import Path

# Load config
script_dir = os.path.dirname(os.path.abspath(__file__))
config_path = os.path.join(script_dir, '..', 'config', 'neo4j_config.py')

uri = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
user = os.getenv("NEO4J_USER", "neo4j")
password = os.getenv("NEO4J_PASSWORD", "")
database = os.getenv("NEO4J_DATABASE", "neo4j")

if os.path.exists(config_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("neo4j_config", config_path)
    neo4j_config = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(neo4j_config)
    uri = getattr(neo4j_config, 'NEO4J_URI', uri)
    user = getattr(neo4j_config, 'NEO4J_USER', user)
    password = getattr(neo4j_config, 'NEO4J_PASSWORD', password) or password
    database = getattr(neo4j_config, 'NEO4J_DATABASE', database)

def merge_states(source_state_name, target_state_name, country="Us", pwd=None):
    """
    Merge source state nodes into target state nodes
    
    Args:
        source_state_name: State name to merge from (e.g., "Massachusetts")
        target_state_name: State name to merge into (e.g., "Ma")
        country: Country name (default: "Us")
        pwd: Neo4j password (if None, will prompt)
    """
    pwd = pwd or password
    if not pwd:
        pwd = getpass.getpass("Enter Neo4j password: ")
    
    driver = GraphDatabase.driver(uri, auth=(user, pwd))
    
    try:
        with driver.session(database=database) as session:
            # Check if source state exists
            result = session.run("""
                MATCH (s:State {name: $source_name, country: $country})
                RETURN count(s) as count
            """, source_name=source_state_name, country=country)
            source_count = result.single()['count']
            
            if source_count == 0:
                print(f"No state nodes found with name '{source_state_name}' and country '{country}'")
                return
            
            print(f"Found {source_count} state node(s) with name '{source_state_name}'")
            
            # Check if target state exists, create if not
            result = session.run("""
                MATCH (s:State {name: $target_name, country: $country})
                RETURN s, count(s) as count
            """, target_name=target_state_name, country=country)
            record = result.single()
            
            if record and record['count'] > 0:
                print(f"Target state '{target_state_name}' already exists")
            else:
                # Create target state if it doesn't exist
                print(f"Creating target state '{target_state_name}'...")
                session.run("""
                    MERGE (c:Country:Entity {name: $country})
                    ON CREATE SET c.id = 'country_' + elementId(c), c.createdAt = datetime()
                    WITH c
                    MERGE (s:State:Entity {name: $target_name, country: $country})
                    ON CREATE SET s.id = 'state_' + elementId(s), s.createdAt = datetime()
                    MERGE (s)-[:IN_COUNTRY]->(c)
                """, target_name=target_state_name, country=country)
                print(f"Created target state '{target_state_name}'")
            
            # Count cities that reference source state
            result = session.run("""
                MATCH (city:City {state: $source_name, country: $country})
                RETURN count(city) as count
            """, source_name=source_state_name, country=country)
            city_count = result.single()['count']
            print(f"Found {city_count} city nodes referencing '{source_state_name}'")
            
            # Update all City nodes to reference target state
            if city_count > 0:
                print(f"Updating {city_count} city nodes to reference '{target_state_name}'...")
                result = session.run("""
                    MATCH (city:City {state: $source_name, country: $country})
                    SET city.state = $target_name
                    RETURN count(city) as updated
                """, source_name=source_state_name, target_name=target_state_name, country=country)
                updated = result.single()['updated']
                print(f"Updated {updated} city nodes")
            
            # Update IN_STATE relationships from cities to point to target state
            print("Updating IN_STATE relationships...")
            # First, create relationships to target state for cities that had relationships to source state
            result = session.run("""
                MATCH (city:City)-[r:IN_STATE]->(source_state:State {name: $source_name, country: $country})
                MATCH (target_state:State {name: $target_name, country: $country})
                MERGE (city)-[:IN_STATE]->(target_state)
                DELETE r
                RETURN count(DISTINCT city) as updated
            """, source_name=source_state_name, target_name=target_state_name, country=country)
            updated = result.single()['updated']
            print(f"Updated {updated} IN_STATE relationships")
            
            # Also ensure all cities with the target state name have IN_STATE relationships
            result = session.run("""
                MATCH (city:City {state: $target_name, country: $country})
                MATCH (target_state:State {name: $target_name, country: $country})
                WHERE NOT (city)-[:IN_STATE]->(target_state)
                MERGE (city)-[:IN_STATE]->(target_state)
                RETURN count(DISTINCT city) as created
            """, target_name=target_state_name, country=country)
            created = result.single()['created']
            if created > 0:
                print(f"Created {created} missing IN_STATE relationships")
            
            # Update any entities that reference source state in their properties
            print("Updating entity state properties...")
            result = session.run("""
                MATCH (e:Entity)
                WHERE e.state = $source_name AND e.country = $country
                SET e.state = $target_name
                RETURN count(e) as updated
            """, source_name=source_state_name, target_name=target_state_name, country=country)
            updated = result.single()['updated']
            print(f"Updated {updated} entity state properties")
            
            # Delete source state nodes
            print(f"Deleting '{source_state_name}' state nodes...")
            result = session.run("""
                MATCH (s:State {name: $source_name, country: $country})
                DETACH DELETE s
                RETURN count(s) as deleted
            """, source_name=source_state_name, country=country)
            deleted = result.single()['deleted']
            print(f"Deleted {deleted} state node(s)")
            
            print(f"\n✅ Successfully merged '{source_state_name}' into '{target_state_name}'")
            
            # Show final state
            result = session.run("""
                MATCH (s:State {name: $target_name, country: $country})
                OPTIONAL MATCH (city:City)-[:IN_STATE]->(s)
                RETURN s.name as name, count(DISTINCT city) as city_count
            """, target_name=target_state_name, country=country)
            record = result.single()
            if record:
                print(f"\nFinal state: '{record['name']}' has {record['city_count']} cities")
    
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()

def main():
    """Main function"""
    # Default: merge Massachusetts into Ma
    source_state = "Massachusetts"
    target_state = "Ma"
    country = "Us"
    
    # Allow command line arguments
    if len(sys.argv) > 1:
        source_state = sys.argv[1]
    if len(sys.argv) > 2:
        target_state = sys.argv[2]
    if len(sys.argv) > 3:
        country = sys.argv[3]
    
    print(f"Merging state nodes: '{source_state}' -> '{target_state}' (country: {country})")
    print("=" * 60)
    
    merge_states(source_state, target_state, country)
    
    print("\n" + "=" * 60)
    print("Merge complete!")

if __name__ == '__main__':
    main()

