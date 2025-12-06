#!/usr/bin/env python3
"""
Quick script to test Neo4j connection
"""
from neo4j import GraphDatabase
import os
import getpass
import sys

def test_connection():
    # Get connection details
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "")
    database = os.getenv("NEO4J_DATABASE", "neo4j")
    
    # Try to load config from config directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, '..', 'config', 'neo4j_config.py')
    if os.path.exists(config_path):
        import importlib.util
        spec = importlib.util.spec_from_file_location("neo4j_config", config_path)
        neo4j_config = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(neo4j_config)
        uri = getattr(neo4j_config, 'NEO4J_URI', uri)
        user = getattr(neo4j_config, 'NEO4J_USER', user)
        password = getattr(neo4j_config, 'NEO4J_PASSWORD', password) or password
        database = getattr(neo4j_config, 'NEO4J_DATABASE', database)
    
    if not password:
        password = getpass.getpass("Enter Neo4j password: ")
    
    print(f"Testing connection to {uri}...")
    print(f"Database: {database}")
    print(f"User: {user}\n")
    
    try:
        driver = GraphDatabase.driver(uri, auth=(user, password))
        
        with driver.session(database=database) as session:
            # Test basic query
            result = session.run("RETURN 1 as test")
            test = result.single()['test']
            
            # Get database info
            result = session.run("MATCH (n) RETURN count(n) as count")
            node_count = result.single()['count']
            
            result = session.run("MATCH ()-[r]->() RETURN count(r) as count")
            rel_count = result.single()['count']
            
            print("="*60)
            print("✓ Connection successful!")
            print("="*60)
            print(f"Database: {database}")
            print(f"Current nodes: {node_count:,}")
            print(f"Current relationships: {rel_count:,}")
            print("="*60)
            
            # Show some node types
            result = session.run("""
                MATCH (n)
                RETURN labels(n)[0] as type, count(n) as count
                ORDER BY count DESC
                LIMIT 10
            """)
            
            print("\nTop 10 node types:")
            for record in result:
                print(f"  {record['type'] or 'Entity'}: {record['count']:,}")
        
        driver.close()
        return True
        
    except Exception as e:
        print(f"\n✗ Connection failed: {e}")
        print("\nTroubleshooting:")
        print("1. Make sure Neo4j is running")
        print("2. Check URI (default: bolt://localhost:7687)")
        print("3. Verify username and password")
        print("4. Check database name")
        return False

if __name__ == '__main__':
    success = test_connection()
    sys.exit(0 if success else 1)

