#!/usr/bin/env python3
"""
Convert WorldKG RDF TTL file to Neo4j format
Exports nodes and relationships as CSV files for Neo4j import
"""
from rdflib import Graph, Namespace, RDF, RDFS, Literal, URIRef
from collections import defaultdict
import csv
import re

# Define namespaces
WKGS = Namespace("http://www.worldkg.org/schema/")
WKG = Namespace("http://www.worldkg.org/resource/")
GEO = Namespace("http://www.opengis.net/ont/geosparql#")
SF = Namespace("http://www.opengis.net/ont/sf#")

def clean_label(label):
    """Clean label for Neo4j property names"""
    # Remove namespace and clean up
    if isinstance(label, URIRef):
        label = str(label)
        if '#' in label:
            label = label.split('#')[-1]
        elif '/' in label:
            label = label.split('/')[-1]
    return str(label).replace(':', '_').replace('-', '_')

def extract_node_id(uri):
    """Extract node ID from URI"""
    if isinstance(uri, URIRef):
        uri_str = str(uri)
        if 'worldkg.org/resource/' in uri_str:
            return uri_str.split('/')[-1]
        return uri_str
    return str(uri)

def convert_ttl_to_neo4j(ttl_file, output_dir="neo4j_import"):
    """Convert TTL file to Neo4j CSV format"""
    import os
    os.makedirs(output_dir, exist_ok=True)
    
    print("Loading RDF graph...")
    g = Graph()
    g.parse(ttl_file, format="turtle")
    print(f"Loaded {len(g)} triples\n")
    
    # Collect nodes and their properties
    nodes = defaultdict(dict)  # node_id -> {properties}
    node_labels = defaultdict(set)  # node_id -> {labels}
    relationships = []  # [(source, rel_type, target, properties)]
    
    print("Processing triples...")
    triple_count = 0
    for s, p, o in g:
        triple_count += 1
        if triple_count % 100000 == 0:
            print(f"  Processed {triple_count:,} triples...")
        
        source_id = extract_node_id(s)
        
        # Handle rdf:type - becomes Neo4j label
        if p == RDF.type:
            if isinstance(o, URIRef) and str(o).startswith("http://www.worldkg.org/schema/"):
                label = clean_label(o)
                node_labels[source_id].add(label)
                if source_id not in nodes:
                    nodes[source_id]['id'] = source_id
            continue
        
        # Handle rdfs:label - becomes node property
        if p == RDFS.label:
            if isinstance(o, Literal):
                nodes[source_id]['name'] = str(o)
            continue
        
        # Handle spatial objects - special handling
        if str(p) == "http://www.worldkg.org/schema/spatialObject":
            target_id = extract_node_id(o)
            relationships.append({
                'source': source_id,
                'target': target_id,
                'type': 'HAS_SPATIAL_OBJECT',
                'properties': {}
            })
            # Mark spatial object as a node
            nodes[target_id]['id'] = target_id
            node_labels[target_id].add('SpatialObject')
            continue
        
        # Handle GeoSPARQL WKT - becomes property
        if str(p) == "http://www.opengis.net/ont/geosparql#asWKT":
            if isinstance(o, Literal):
                wkt_value = str(o)
                # Extract coordinates from Point(lon lat)
                match = re.search(r'Point\(([-\d.]+)\s+([-\d.]+)\)', wkt_value)
                if match:
                    nodes[source_id]['longitude'] = float(match.group(1))
                    nodes[source_id]['latitude'] = float(match.group(2))
                    nodes[source_id]['wkt'] = wkt_value
            continue
        
        # Handle OSM links - becomes property
        if str(p) == "http://www.worldkg.org/schema/osmLink":
            if isinstance(o, URIRef):
                nodes[source_id]['osm_link'] = str(o)
            continue
        
        # Handle Wikidata links - becomes property or relationship
        if str(p) == "http://www.worldkg.org/schema/wikidata":
            if isinstance(o, URIRef):
                nodes[source_id]['wikidata'] = str(o)
            continue
        
        # Handle Wikipedia links - becomes property
        if str(p) == "http://www.worldkg.org/schema/wikipedia":
            if isinstance(o, URIRef):
                nodes[source_id]['wikipedia'] = str(o)
            continue
        
        # Handle other properties
        prop_name = clean_label(p)
        
        # If object is a URI pointing to another resource, create relationship
        if isinstance(o, URIRef):
            target_id = extract_node_id(o)
            # Only create relationship if target is in our graph
            if target_id in nodes or any(str(obj) == str(o) for _, _, obj in g.triples((None, None, o))):
                relationships.append({
                    'source': source_id,
                    'target': target_id,
                    'type': prop_name.upper(),
                    'properties': {}
                })
                # Ensure target node exists
                if target_id not in nodes:
                    nodes[target_id]['id'] = target_id
            else:
                # Store as property
                nodes[source_id][prop_name] = str(o)
        else:
            # Literal value - becomes node property
            if isinstance(o, Literal):
                value = str(o)
                # Try to convert to appropriate type
                try:
                    if '.' in value:
                        nodes[source_id][prop_name] = float(value)
                    else:
                        nodes[source_id][prop_name] = int(value)
                except ValueError:
                    nodes[source_id][prop_name] = value
            else:
                nodes[source_id][prop_name] = str(o)
    
    print(f"\nFound {len(nodes):,} nodes and {len(relationships):,} relationships\n")
    
    # Write nodes CSV
    print("Writing nodes CSV...")
    if nodes:
        # Collect all property keys
        all_props = set()
        for node_props in nodes.values():
            all_props.update(node_props.keys())
        all_props.discard('id')  # id is separate
        all_props = sorted(all_props)
        
        # Write nodes with labels
        nodes_file = os.path.join(output_dir, "nodes.csv")
        with open(nodes_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Header: id:ID, labels:LABEL, prop1, prop2, ...
            header = ['id:ID'] + ['labels:LABEL'] + all_props
            writer.writerow(header)
            
            for node_id, props in nodes.items():
                labels = ':'.join(sorted(node_labels.get(node_id, ['Entity'])))
                row = [node_id, labels]
                for prop in all_props:
                    row.append(props.get(prop, ''))
                writer.writerow(row)
        
        print(f"  Written {len(nodes):,} nodes to {nodes_file}")
    
    # Write relationships CSV
    print("Writing relationships CSV...")
    if relationships:
        rels_file = os.path.join(output_dir, "relationships.csv")
        with open(rels_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Header: :START_ID, :END_ID, :TYPE, prop1, prop2, ...
            writer.writerow([':START_ID', ':END_ID', ':TYPE'])
            
            for rel in relationships:
                writer.writerow([
                    rel['source'],
                    rel['target'],
                    rel['type']
                ])
        
        print(f"  Written {len(relationships):,} relationships to {rels_file}")
    
    # Create Neo4j import script
    import_script = os.path.join(output_dir, "import_to_neo4j.cypher")
    with open(import_script, 'w') as f:
        f.write("""// Neo4j Import Script
// Run this in Neo4j Browser or Cypher Shell

// First, ensure you have APOC installed
// CALL apoc.help('apoc')

// Import nodes
LOAD CSV WITH HEADERS FROM 'file:///nodes.csv' AS row
CALL apoc.create.node(
  split(row.`labels:LABEL`, ':'),
  {id: row.`id:ID`} + apoc.map.clean(row, ['id:ID', 'labels:LABEL'], [''])
) YIELD node
RETURN count(node) as nodes_created;

// Import relationships
LOAD CSV WITH HEADERS FROM 'file:///relationships.csv' AS row
MATCH (source {id: row.`:START_ID`})
MATCH (target {id: row.`:END_ID`})
CALL apoc.create.relationship(source, row.`:TYPE`, {}, target) YIELD rel
RETURN count(rel) as relationships_created;

// Alternative: Using Neo4j's built-in import (if files are in import directory)
// :USE system;
// CREATE DATABASE worldkg IF NOT EXISTS;
// :USE worldkg;
// 
// Then use Neo4j Admin import tool:
// neo4j-admin import --nodes=import/nodes.csv --relationships=import/relationships.csv
""")
    
    print(f"\nImport script created: {import_script}")
    print("\n" + "="*60)
    print("Next Steps:")
    print("="*60)
    print("1. Copy the CSV files to Neo4j's import directory:")
    print("   cp neo4j_import/*.csv /path/to/neo4j/import/")
    print("\n2. Option A - Use Neo4j Admin (recommended for large datasets):")
    print("   neo4j-admin database import full worldkg --nodes=import/nodes.csv --relationships=import/relationships.csv")
    print("\n3. Option B - Use Cypher with APOC:")
    print("   - Open Neo4j Browser")
    print("   - Run the commands from import_to_neo4j.cypher")
    print("\n4. Option C - Use Python driver (see neo4j_driver_example.py)")

if __name__ == '__main__':
    import sys
    ttl_file = sys.argv[1] if len(sys.argv) > 1 else "massachusettsTriples.ttl"
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "neo4j_import"
    
    convert_ttl_to_neo4j(ttl_file, output_dir)

