#!/usr/bin/env python3
"""
Verify Export Against Neo4j

This script compares the exported JSON files with the current Neo4j database
to ensure all nodes, relationships, properties, and labels match exactly.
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


def normalize_property_value(value):
    """Normalize property values for comparison"""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return tuple(sorted(normalize_property_value(v) for v in value))
    if isinstance(value, dict):
        return tuple(sorted((k, normalize_property_value(v)) for k, v in value.items()))
    return str(value)


def compare_properties(props1, props2):
    """Compare two property dictionaries"""
    keys1 = set(props1.keys())
    keys2 = set(props2.keys())
    
    if keys1 != keys2:
        return False, f"Property keys differ: {keys1 - keys2} vs {keys2 - keys1}"
    
    for key in keys1:
        val1 = normalize_property_value(props1[key])
        val2 = normalize_property_value(props2[key])
        if val1 != val2:
            return False, f"Property '{key}' differs: {val1} vs {val2}"
    
    return True, None


def verify_export_against_neo4j(export_dir):
    """Verify exported JSON files against Neo4j database"""
    
    # Check if export directory exists
    base_dir = os.path.join(script_dir, '..', 'osm_data')
    export_path = os.path.join(base_dir, export_dir) if not os.path.isabs(export_dir) else export_dir
    
    if not os.path.exists(export_path):
        print(f"Error: Export directory not found: {export_path}")
        return False
    
    # Load JSON files
    print("=" * 80)
    print("Verifying Export Against Neo4j Database")
    print("=" * 80)
    print(f"Export directory: {export_path}")
    print(f"Database: {NEO4J_DATABASE}")
    print()
    
    print("Loading exported JSON files...")
    nodes_file = os.path.join(export_path, 'nodes.json')
    rels_file = os.path.join(export_path, 'relationships.json')
    
    if not os.path.exists(nodes_file) or not os.path.exists(rels_file):
        print(f"Error: Required JSON files not found in {export_path}")
        return False
    
    with open(nodes_file, 'r', encoding='utf-8') as f:
        exported_nodes = json.load(f)
    print(f"  ✓ Loaded {len(exported_nodes):,} nodes from JSON")
    
    with open(rels_file, 'r', encoding='utf-8') as f:
        exported_rels = json.load(f)
    print(f"  ✓ Loaded {len(exported_rels):,} relationships from JSON")
    print()
    
    # Create lookup dictionaries
    exported_nodes_by_id = {node['id']: node for node in exported_nodes}
    exported_rels_by_id = {rel['id']: rel for rel in exported_rels}
    
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    verification_results = {
        'nodes': {
            'total_neo4j': 0,
            'total_exported': len(exported_nodes),
            'matched': 0,
            'missing_in_neo4j': [],
            'missing_in_export': [],
            'property_mismatches': [],
            'label_mismatches': []
        },
        'relationships': {
            'total_neo4j': 0,
            'total_exported': len(exported_rels),
            'matched': 0,
            'missing_in_neo4j': [],
            'missing_in_export': [],
            'property_mismatches': []
        },
        'verification_passed': False
    }
    
    try:
        with driver.session(database=NEO4J_DATABASE) as session:
            # 1. Verify Nodes
            print("1. VERIFYING NODES")
            print("-" * 80)
            
            # Get all nodes from Neo4j
            print("Loading nodes from Neo4j...")
            nodes_query = """
            MATCH (n)
            RETURN elementId(n) as element_id, n, labels(n) as labels
            ORDER BY elementId(n)
            """
            result = session.run(nodes_query)
            
            neo4j_nodes = {}
            neo4j_node_ids = set()
            
            for record in result:
                node = record['n']
                element_id = record['element_id']
                labels = record['labels']
                properties = dict(node)
                node_id = properties.get('id', f'node_{element_id}')
                
                neo4j_nodes[node_id] = {
                    'id': node_id,
                    'element_id': element_id,
                    'labels': sorted(labels),
                    'properties': properties
                }
                neo4j_node_ids.add(node_id)
            
            verification_results['nodes']['total_neo4j'] = len(neo4j_nodes)
            print(f"  ✓ Loaded {len(neo4j_nodes):,} nodes from Neo4j")
            print()
            
            # Compare nodes
            print("Comparing nodes...")
            exported_node_ids = set(exported_nodes_by_id.keys())
            
            # Check for nodes in export but not in Neo4j
            missing_in_neo4j = exported_node_ids - neo4j_node_ids
            if missing_in_neo4j:
                verification_results['nodes']['missing_in_neo4j'] = list(missing_in_neo4j)
                print(f"  ⚠️  {len(missing_in_neo4j)} nodes in export but not in Neo4j")
            
            # Check for nodes in Neo4j but not in export
            missing_in_export = neo4j_node_ids - exported_node_ids
            if missing_in_export:
                verification_results['nodes']['missing_in_export'] = list(missing_in_export)
                print(f"  ⚠️  {len(missing_in_export)} nodes in Neo4j but not in export")
            
            # Compare matching nodes
            matching_ids = exported_node_ids & neo4j_node_ids
            print(f"  Comparing {len(matching_ids):,} matching nodes...")
            
            property_mismatches = []
            label_mismatches = []
            
            for node_id in matching_ids:
                exported_node = exported_nodes_by_id[node_id]
                neo4j_node = neo4j_nodes[node_id]
                
                # Compare labels
                exported_labels = sorted(exported_node['labels'])
                neo4j_labels = neo4j_node['labels']
                
                if exported_labels != neo4j_labels:
                    label_mismatches.append({
                        'node_id': node_id,
                        'exported': exported_labels,
                        'neo4j': neo4j_labels
                    })
                
                # Compare properties
                exported_props = exported_node['properties']
                neo4j_props = neo4j_node['properties']
                
                match, error = compare_properties(exported_props, neo4j_props)
                if not match:
                    property_mismatches.append({
                        'node_id': node_id,
                        'error': error
                    })
                else:
                    verification_results['nodes']['matched'] += 1
            
            verification_results['nodes']['property_mismatches'] = property_mismatches
            verification_results['nodes']['label_mismatches'] = label_mismatches
            
            if property_mismatches:
                print(f"  ⚠️  {len(property_mismatches)} nodes have property mismatches")
            if label_mismatches:
                print(f"  ⚠️  {len(label_mismatches)} nodes have label mismatches")
            
            print(f"  ✓ {verification_results['nodes']['matched']:,} nodes match exactly")
            print()
            
            # 2. Verify Relationships
            print("2. VERIFYING RELATIONSHIPS")
            print("-" * 80)
            
            # Get all relationships from Neo4j
            print("Loading relationships from Neo4j...")
            rels_query = """
            MATCH (a)-[r]->(b)
            RETURN elementId(a) as start_element_id,
                   elementId(b) as end_element_id,
                   elementId(r) as rel_element_id,
                   type(r) as rel_type,
                   r,
                   a.id as start_node_id,
                   b.id as end_node_id
            ORDER BY elementId(r)
            """
            result = session.run(rels_query)
            
            neo4j_rels = {}
            neo4j_rel_ids = set()
            
            for record in result:
                rel_element_id = record['rel_element_id']
                rel_type = record['rel_type']
                rel = record['r']
                start_node_id = record['start_node_id']
                end_node_id = record['end_node_id']
                
                if not start_node_id or not end_node_id:
                    # Skip relationships where nodes don't have id property
                    continue
                
                rel_id = f'rel_{rel_element_id}'
                rel_properties = dict(rel)
                
                neo4j_rels[rel_id] = {
                    'id': rel_id,
                    'element_id': rel_element_id,
                    'type': rel_type,
                    'start_node_id': start_node_id,
                    'end_node_id': end_node_id,
                    'properties': rel_properties
                }
                neo4j_rel_ids.add(rel_id)
            
            verification_results['relationships']['total_neo4j'] = len(neo4j_rels)
            print(f"  ✓ Loaded {len(neo4j_rels):,} relationships from Neo4j")
            print()
            
            # Compare relationships
            print("Comparing relationships...")
            exported_rel_ids = set(exported_rels_by_id.keys())
            
            # Check for relationships in export but not in Neo4j
            missing_in_neo4j = exported_rel_ids - neo4j_rel_ids
            if missing_in_neo4j:
                verification_results['relationships']['missing_in_neo4j'] = list(missing_in_neo4j)
                print(f"  ⚠️  {len(missing_in_neo4j)} relationships in export but not in Neo4j")
            
            # Check for relationships in Neo4j but not in export
            missing_in_export = neo4j_rel_ids - exported_rel_ids
            if missing_in_export:
                verification_results['relationships']['missing_in_export'] = list(missing_in_export)
                print(f"  ⚠️  {len(missing_in_export)} relationships in Neo4j but not in export")
            
            # Compare matching relationships
            matching_rel_ids = exported_rel_ids & neo4j_rel_ids
            print(f"  Comparing {len(matching_rel_ids):,} matching relationships...")
            
            rel_property_mismatches = []
            
            for rel_id in matching_rel_ids:
                exported_rel = exported_rels_by_id[rel_id]
                neo4j_rel = neo4j_rels[rel_id]
                
                # Compare type
                if exported_rel['type'] != neo4j_rel['type']:
                    rel_property_mismatches.append({
                        'rel_id': rel_id,
                        'error': f"Type mismatch: {exported_rel['type']} vs {neo4j_rel['type']}"
                    })
                    continue
                
                # Compare start/end nodes
                if exported_rel['start_node_id'] != neo4j_rel['start_node_id']:
                    rel_property_mismatches.append({
                        'rel_id': rel_id,
                        'error': f"Start node mismatch: {exported_rel['start_node_id']} vs {neo4j_rel['start_node_id']}"
                    })
                    continue
                
                if exported_rel['end_node_id'] != neo4j_rel['end_node_id']:
                    rel_property_mismatches.append({
                        'rel_id': rel_id,
                        'error': f"End node mismatch: {exported_rel['end_node_id']} vs {neo4j_rel['end_node_id']}"
                    })
                    continue
                
                # Compare properties
                exported_props = exported_rel['properties']
                neo4j_props = neo4j_rel['properties']
                
                match, error = compare_properties(exported_props, neo4j_props)
                if not match:
                    rel_property_mismatches.append({
                        'rel_id': rel_id,
                        'error': error
                    })
                else:
                    verification_results['relationships']['matched'] += 1
            
            verification_results['relationships']['property_mismatches'] = rel_property_mismatches
            
            if rel_property_mismatches:
                print(f"  ⚠️  {len(rel_property_mismatches)} relationships have mismatches")
            
            print(f"  ✓ {verification_results['relationships']['matched']:,} relationships match exactly")
            print()
            
            # 3. Summary
            print("=" * 80)
            print("VERIFICATION SUMMARY")
            print("=" * 80)
            
            nodes_ok = (verification_results['nodes']['total_neo4j'] == 
                       verification_results['nodes']['total_exported'] and
                       len(verification_results['nodes']['missing_in_neo4j']) == 0 and
                       len(verification_results['nodes']['missing_in_export']) == 0 and
                       len(verification_results['nodes']['property_mismatches']) == 0 and
                       len(verification_results['nodes']['label_mismatches']) == 0)
            
            rels_ok = (verification_results['relationships']['total_neo4j'] == 
                      verification_results['relationships']['total_exported'] and
                      len(verification_results['relationships']['missing_in_neo4j']) == 0 and
                      len(verification_results['relationships']['missing_in_export']) == 0 and
                      len(verification_results['relationships']['property_mismatches']) == 0)
            
            print(f"\nNodes:")
            print(f"  Neo4j: {verification_results['nodes']['total_neo4j']:,}")
            print(f"  Exported: {verification_results['nodes']['total_exported']:,}")
            print(f"  Matched: {verification_results['nodes']['matched']:,}")
            if verification_results['nodes']['missing_in_neo4j']:
                print(f"  ⚠️  Missing in Neo4j: {len(verification_results['nodes']['missing_in_neo4j']):,}")
            if verification_results['nodes']['missing_in_export']:
                print(f"  ⚠️  Missing in export: {len(verification_results['nodes']['missing_in_export']):,}")
            if verification_results['nodes']['property_mismatches']:
                print(f"  ⚠️  Property mismatches: {len(verification_results['nodes']['property_mismatches']):,}")
            if verification_results['nodes']['label_mismatches']:
                print(f"  ⚠️  Label mismatches: {len(verification_results['nodes']['label_mismatches']):,}")
            print(f"  Status: {'✓ PASS' if nodes_ok else '✗ FAIL'}")
            
            print(f"\nRelationships:")
            print(f"  Neo4j: {verification_results['relationships']['total_neo4j']:,}")
            print(f"  Exported: {verification_results['relationships']['total_exported']:,}")
            print(f"  Matched: {verification_results['relationships']['matched']:,}")
            if verification_results['relationships']['missing_in_neo4j']:
                print(f"  ⚠️  Missing in Neo4j: {len(verification_results['relationships']['missing_in_neo4j']):,}")
            if verification_results['relationships']['missing_in_export']:
                print(f"  ⚠️  Missing in export: {len(verification_results['relationships']['missing_in_export']):,}")
            if verification_results['relationships']['property_mismatches']:
                print(f"  ⚠️  Property mismatches: {len(verification_results['relationships']['property_mismatches']):,}")
            print(f"  Status: {'✓ PASS' if rels_ok else '✗ FAIL'}")
            
            overall_pass = nodes_ok and rels_ok
            verification_results['verification_passed'] = overall_pass
            
            print("\n" + "=" * 80)
            if overall_pass:
                print("✓ VERIFICATION PASSED - All data matches!")
            else:
                print("✗ VERIFICATION FAILED - Differences found")
            print("=" * 80)
            
            # Save detailed report
            report_file = os.path.join(export_path, 'verification_report.json')
            with open(report_file, 'w', encoding='utf-8') as f:
                json.dump(verification_results, f, indent=2, ensure_ascii=False, default=str)
            print(f"\nDetailed report saved to: {report_file}")
            
            # Show sample mismatches if any
            if verification_results['nodes']['property_mismatches']:
                print(f"\nSample node property mismatches (first 5):")
                for mismatch in verification_results['nodes']['property_mismatches'][:5]:
                    print(f"  - {mismatch['node_id']}: {mismatch['error']}")
            
            if verification_results['relationships']['property_mismatches']:
                print(f"\nSample relationship mismatches (first 5):")
                for mismatch in verification_results['relationships']['property_mismatches'][:5]:
                    print(f"  - {mismatch['rel_id']}: {mismatch['error']}")
            
            return overall_pass
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        driver.close()


def main():
    parser = argparse.ArgumentParser(description='Verify exported JSON files against Neo4j database')
    parser.add_argument('export_dir', type=str,
                       help='Export directory name (from osm_data folder)')
    
    args = parser.parse_args()
    
    success = verify_export_against_neo4j(args.export_dir)
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()

