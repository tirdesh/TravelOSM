#!/usr/bin/env python3
"""
Export Neo4j Graph to JSON

This script exports the entire Neo4j graph to JSON files including:
- All nodes with properties and labels
- All relationships with properties and types
- Metadata about the export

The exported format can be used to re-import into Neo4j or use elsewhere.
"""

import sys
import os
import json
import argparse
from datetime import datetime
from collections import defaultdict

# Add parent directory to path to import config
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(script_dir, '..'))

from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
from neo4j import GraphDatabase


def export_graph_to_json(output_dir=None, batch_size=10000):
    """Export entire Neo4j graph to JSON files"""
    
    # Create osm_data directory if it doesn't exist
    base_dir = os.path.join(script_dir, '..', 'osm_data')
    os.makedirs(base_dir, exist_ok=True)
    
    if output_dir is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = os.path.join(base_dir, f"graph_export_{timestamp}")
    else:
        output_dir = os.path.join(base_dir, output_dir)
    
    os.makedirs(output_dir, exist_ok=True)
    
    print("=" * 80)
    print("Neo4j Graph Export to JSON")
    print("=" * 80)
    print(f"Database: {NEO4J_DATABASE}")
    print(f"Output directory: {output_dir}")
    print()
    
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    try:
        with driver.session(database=NEO4J_DATABASE) as session:
            # Get statistics first
            print("Gathering statistics...")
            stats_query = """
            MATCH (n)
            RETURN count(n) as total_nodes
            """
            result = session.run(stats_query)
            stats = result.single()
            total_nodes = stats['total_nodes']
            
            rel_stats_query = """
            MATCH ()-[r]->()
            RETURN count(r) as total_rels,
                   count(DISTINCT type(r)) as rel_type_count
            """
            result = session.run(rel_stats_query)
            rel_stats = result.single()
            total_rels = rel_stats['total_rels']
            
            print(f"Total nodes: {total_nodes:,}")
            print(f"Total relationships: {total_rels:,}")
            print()
            
            # Export nodes
            print("Exporting nodes...")
            nodes = []
            node_id_map = {}  # Map Neo4j elementId to our node id
            node_counter = 0
            
            # Get all nodes with their properties
            nodes_query = """
            MATCH (n)
            RETURN elementId(n) as element_id, n, labels(n) as labels
            ORDER BY elementId(n)
            """
            result = session.run(nodes_query)
            
            for record in result:
                node = record['n']
                element_id = record['element_id']
                labels = record['labels']
                
                # Extract all properties
                properties = dict(node)
                
                # Use id property if exists, otherwise generate one
                node_id = properties.get('id', f'node_{element_id}')
                
                # Create node object
                node_obj = {
                    'id': str(node_id),
                    'element_id': element_id,  # Keep Neo4j elementId for reference
                    'labels': labels,
                    'properties': properties
                }
                
                nodes.append(node_obj)
                node_id_map[element_id] = node_id
                node_counter += 1
                
                if node_counter % batch_size == 0:
                    print(f"  Processed {node_counter:,} nodes...")
            
            print(f"  Exported {len(nodes):,} nodes")
            
            # Save nodes to JSON
            nodes_file = os.path.join(output_dir, 'nodes.json')
            print(f"\nWriting nodes to {nodes_file}...")
            with open(nodes_file, 'w', encoding='utf-8') as f:
                json.dump(nodes, f, indent=2, ensure_ascii=False, default=str)
            print(f"  ✓ Saved {len(nodes):,} nodes")
            
            # Save node ID mapping for relationships
            mapping_file = os.path.join(output_dir, 'node_id_mapping.json')
            with open(mapping_file, 'w', encoding='utf-8') as f:
                json.dump(node_id_map, f, indent=2, ensure_ascii=False)
            
            # Export relationships
            print("\nExporting relationships...")
            relationships = []
            rel_counter = 0
            
            # Get all relationships with their properties
            rels_query = """
            MATCH (a)-[r]->(b)
            RETURN elementId(a) as start_element_id, 
                   elementId(b) as end_element_id,
                   elementId(r) as rel_element_id,
                   type(r) as rel_type,
                   r
            ORDER BY elementId(r)
            """
            result = session.run(rels_query)
            
            for record in result:
                start_element_id = record['start_element_id']
                end_element_id = record['end_element_id']
                rel_element_id = record['rel_element_id']
                rel_type = record['rel_type']
                rel = record['r']
                
                # Get start and end node IDs
                start_node_id = node_id_map.get(start_element_id, f'node_{start_element_id}')
                end_node_id = node_id_map.get(end_element_id, f'node_{end_element_id}')
                
                # Extract relationship properties
                rel_properties = dict(rel)
                
                # Create relationship object
                rel_obj = {
                    'id': f'rel_{rel_element_id}',
                    'element_id': rel_element_id,
                    'type': rel_type,
                    'start_node_id': start_node_id,
                    'start_node_element_id': start_element_id,
                    'end_node_id': end_node_id,
                    'end_node_element_id': end_element_id,
                    'properties': rel_properties
                }
                
                relationships.append(rel_obj)
                rel_counter += 1
                
                if rel_counter % batch_size == 0:
                    print(f"  Processed {rel_counter:,} relationships...")
            
            print(f"  Exported {len(relationships):,} relationships")
            
            # Save relationships to JSON
            rels_file = os.path.join(output_dir, 'relationships.json')
            print(f"\nWriting relationships to {rels_file}...")
            with open(rels_file, 'w', encoding='utf-8') as f:
                json.dump(relationships, f, indent=2, ensure_ascii=False, default=str)
            print(f"  ✓ Saved {len(relationships):,} relationships")
            
            # Create metadata file
            print("\nCreating metadata file...")
            metadata = {
                'export_date': datetime.now().isoformat(),
                'database': NEO4J_DATABASE,
                'neo4j_uri': NEO4J_URI,
                'statistics': {
                    'total_nodes': len(nodes),
                    'total_relationships': len(relationships),
                    'node_labels': {},
                    'relationship_types': {}
                },
                'files': {
                    'nodes': 'nodes.json',
                    'relationships': 'relationships.json',
                    'node_id_mapping': 'node_id_mapping.json',
                    'metadata': 'metadata.json'
                },
                'format_version': '1.0',
                'notes': 'This export can be re-imported into Neo4j using import_graph_from_json.py'
            }
            
            # Count nodes by label
            label_counts = defaultdict(int)
            for node in nodes:
                for label in node['labels']:
                    label_counts[label] += 1
            metadata['statistics']['node_labels'] = dict(label_counts)
            
            # Count relationships by type
            rel_type_counts = defaultdict(int)
            for rel in relationships:
                rel_type_counts[rel['type']] += 1
            metadata['statistics']['relationship_types'] = dict(rel_type_counts)
            
            metadata_file = os.path.join(output_dir, 'metadata.json')
            with open(metadata_file, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False, default=str)
            print(f"  ✓ Saved metadata")
            
            # Create summary report
            print("\n" + "=" * 80)
            print("Export Summary")
            print("=" * 80)
            print(f"Output directory: {output_dir}")
            print(f"Nodes exported: {len(nodes):,}")
            print(f"Relationships exported: {len(relationships):,}")
            print(f"Node labels: {len(metadata['statistics']['node_labels'])}")
            print(f"Relationship types: {len(metadata['statistics']['relationship_types'])}")
            print()
            print("Top 10 Node Labels:")
            sorted_labels = sorted(metadata['statistics']['node_labels'].items(), 
                                 key=lambda x: x[1], reverse=True)[:10]
            for label, count in sorted_labels:
                print(f"  {label:<30} {count:>8,}")
            print()
            print("Top 10 Relationship Types:")
            sorted_rel_types = sorted(metadata['statistics']['relationship_types'].items(), 
                                    key=lambda x: x[1], reverse=True)[:10]
            for rel_type, count in sorted_rel_types:
                print(f"  {rel_type:<30} {count:>8,}")
            print()
            print("=" * 80)
            print("✓ Export completed successfully!")
            print("=" * 80)
            print(f"\nFiles created:")
            print(f"  - {nodes_file}")
            print(f"  - {rels_file}")
            print(f"  - {mapping_file}")
            print(f"  - {metadata_file}")
            print(f"\nYou can now:")
            print(f"  1. Re-import into Neo4j using: python3 import_graph_from_json.py")
            print(f"  2. Use the JSON files in other applications")
            print(f"  3. Share or backup the graph data")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()


def main():
    parser = argparse.ArgumentParser(description='Export Neo4j graph to JSON files')
    parser.add_argument('--output', type=str, default=None,
                       help='Output directory name (default: graph_export_TIMESTAMP)')
    parser.add_argument('--batch-size', type=int, default=10000,
                       help='Batch size for processing (default: 10000)')
    
    args = parser.parse_args()
    
    export_graph_to_json(output_dir=args.output, batch_size=args.batch_size)


if __name__ == '__main__':
    main()

