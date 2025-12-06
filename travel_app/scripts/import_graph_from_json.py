#!/usr/bin/env python3
"""
Import Neo4j Graph from JSON

This script imports a Neo4j graph from JSON files exported by export_graph_to_json.py.
It recreates all nodes, relationships, properties, and labels exactly as they were.
"""

import sys
import os
import json
import argparse
from datetime import datetime

# Add parent directory to path to import config
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(script_dir, '..'))

from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
from neo4j import GraphDatabase


def import_graph_from_json(import_dir, clear_database=False, batch_size=1000):
    """Import Neo4j graph from JSON files"""
    
    # Check if import directory exists
    base_dir = os.path.join(script_dir, '..', 'osm_data')
    import_path = os.path.join(base_dir, import_dir) if not os.path.isabs(import_dir) else import_dir
    
    if not os.path.exists(import_path):
        print(f"Error: Import directory not found: {import_path}")
        return
    
    # Check for required files
    nodes_file = os.path.join(import_path, 'nodes.json')
    rels_file = os.path.join(import_path, 'relationships.json')
    metadata_file = os.path.join(import_path, 'metadata.json')
    
    if not os.path.exists(nodes_file):
        print(f"Error: nodes.json not found in {import_path}")
        return
    
    if not os.path.exists(rels_file):
        print(f"Error: relationships.json not found in {import_path}")
        return
    
    print("=" * 80)
    print("Neo4j Graph Import from JSON")
    print("=" * 80)
    print(f"Database: {NEO4J_DATABASE}")
    print(f"Import directory: {import_path}")
    print(f"Clear database first: {clear_database}")
    print()
    
    # Load metadata if available
    if os.path.exists(metadata_file):
        with open(metadata_file, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
            print(f"Import metadata:")
            print(f"  Export date: {metadata.get('export_date', 'Unknown')}")
            print(f"  Original database: {metadata.get('database', 'Unknown')}")
            print(f"  Nodes: {metadata.get('statistics', {}).get('total_nodes', 0):,}")
            print(f"  Relationships: {metadata.get('statistics', {}).get('total_relationships', 0):,}")
            print()
    
    # Load JSON files
    print("Loading JSON files...")
    with open(nodes_file, 'r', encoding='utf-8') as f:
        nodes = json.load(f)
    print(f"  ✓ Loaded {len(nodes):,} nodes")
    
    with open(rels_file, 'r', encoding='utf-8') as f:
        relationships = json.load(f)
    print(f"  ✓ Loaded {len(relationships):,} relationships")
    print()
    
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    try:
        with driver.session(database=NEO4J_DATABASE) as session:
            # Clear database if requested
            if clear_database:
                print("Clearing existing database...")
                session.run("MATCH (n) DETACH DELETE n")
                print("  ✓ Database cleared")
                print()
            
            # Import nodes
            print("Importing nodes...")
            node_id_to_element_map = {}  # Map our node IDs to Neo4j elementIds after creation
            
            for i, node in enumerate(nodes, 1):
                node_id = node['id']
                labels = node['labels']
                properties = node['properties']
                
                # Create label string
                label_str = ':'.join(labels) if labels else ''
                
                # Build CREATE query
                if label_str:
                    query = f"CREATE (n:{label_str})"
                else:
                    query = "CREATE (n)"
                
                query += " SET n = $properties"
                
                # Add id property if not already in properties
                if 'id' not in properties:
                    properties['id'] = node_id
                
                try:
                    result = session.run(query, properties=properties)
                    # Get the created node's elementId
                    get_id_query = f"MATCH (n {{id: $node_id}}) RETURN elementId(n) as element_id"
                    id_result = session.run(get_id_query, node_id=node_id)
                    record = id_result.single()
                    if record:
                        node_id_to_element_map[node_id] = record['element_id']
                except Exception as e:
                    print(f"  Error importing node {node_id}: {e}")
                    continue
                
                if i % batch_size == 0:
                    print(f"  Imported {i:,} / {len(nodes):,} nodes...")
            
            print(f"  ✓ Imported {len(nodes):,} nodes")
            
            # Create indexes on id property for faster relationship creation
            print("\nCreating indexes...")
            try:
                session.run("CREATE INDEX node_id_index IF NOT EXISTS FOR (n) ON (n.id)")
                print("  ✓ Created index on node.id")
            except Exception as e:
                print(f"  Note: Index creation: {e}")
            
            # Import relationships
            print("\nImporting relationships...")
            imported_rels = 0
            failed_rels = 0
            
            for i, rel in enumerate(relationships, 1):
                rel_type = rel['type']
                start_node_id = rel['start_node_id']
                end_node_id = rel['end_node_id']
                properties = rel['properties']
                
                # Build MERGE query
                query = f"""
                MATCH (a {{id: $start_id}})
                MATCH (b {{id: $end_id}})
                MERGE (a)-[r:{rel_type}]->(b)
                SET r = $properties
                """
                
                try:
                    session.run(query, 
                               start_id=start_node_id,
                               end_id=end_node_id,
                               properties=properties)
                    imported_rels += 1
                except Exception as e:
                    failed_rels += 1
                    if failed_rels <= 5:  # Only show first 5 errors
                        print(f"  Error importing relationship {i}: {e}")
                    continue
                
                if i % batch_size == 0:
                    print(f"  Imported {i:,} / {len(relationships):,} relationships...")
            
            print(f"  ✓ Imported {imported_rels:,} relationships")
            if failed_rels > 0:
                print(f"  ⚠️  Failed to import {failed_rels:,} relationships")
            
            # Verify import
            print("\nVerifying import...")
            result = session.run("MATCH (n) RETURN count(n) as count")
            imported_node_count = result.single()['count']
            
            result = session.run("MATCH ()-[r]->() RETURN count(r) as count")
            imported_rel_count = result.single()['count']
            
            print(f"  Nodes in database: {imported_node_count:,}")
            print(f"  Relationships in database: {imported_rel_count:,}")
            
            # Summary
            print("\n" + "=" * 80)
            print("Import Summary")
            print("=" * 80)
            print(f"Nodes imported: {imported_node_count:,} / {len(nodes):,}")
            print(f"Relationships imported: {imported_rel_count:,} / {len(relationships):,}")
            
            if imported_node_count == len(nodes) and imported_rel_count >= imported_rels:
                print("\n✓ Import completed successfully!")
            else:
                print("\n⚠️  Import completed with some discrepancies")
                print("   (This may be normal if some relationships reference duplicate nodes)")
            
            print("=" * 80)
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()


def list_available_exports():
    """List available export directories"""
    base_dir = os.path.join(script_dir, '..', 'osm_data')
    if not os.path.exists(base_dir):
        print("No osm_data directory found.")
        return
    
    exports = [d for d in os.listdir(base_dir) 
               if os.path.isdir(os.path.join(base_dir, d)) and 
               os.path.exists(os.path.join(base_dir, d, 'nodes.json'))]
    
    if exports:
        print("Available exports:")
        for export_dir in sorted(exports, reverse=True):
            metadata_file = os.path.join(base_dir, export_dir, 'metadata.json')
            if os.path.exists(metadata_file):
                with open(metadata_file, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)
                    export_date = metadata.get('export_date', 'Unknown')
                    node_count = metadata.get('statistics', {}).get('total_nodes', 0)
                    print(f"  {export_dir:<50} ({export_date[:10]}, {node_count:,} nodes)")
            else:
                print(f"  {export_dir}")
    else:
        print("No export directories found in osm_data/")


def main():
    parser = argparse.ArgumentParser(description='Import Neo4j graph from JSON files')
    parser.add_argument('--import-dir', type=str, default=None,
                       help='Import directory name (from osm_data folder)')
    parser.add_argument('--list', action='store_true',
                       help='List available export directories')
    parser.add_argument('--clear', action='store_true',
                       help='Clear database before importing')
    parser.add_argument('--batch-size', type=int, default=1000,
                       help='Batch size for processing (default: 1000)')
    
    args = parser.parse_args()
    
    if args.list:
        list_available_exports()
    elif args.import_dir:
        import_graph_from_json(args.import_dir, clear_database=args.clear, batch_size=args.batch_size)
    else:
        print("Error: Please specify --import-dir or use --list to see available exports")
        print("\nUsage:")
        print("  python3 import_graph_from_json.py --list")
        print("  python3 import_graph_from_json.py --import-dir graph_export_20231203_120000")
        print("  python3 import_graph_from_json.py --import-dir graph_export_20231203_120000 --clear")


if __name__ == '__main__':
    main()

