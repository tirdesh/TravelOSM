#!/usr/bin/env python3
"""
Import only tourism/attraction entities from WorldKG TTL to Neo4j
Filters to only include attractions, museums, viewpoints, etc.
"""
from neo4j import GraphDatabase
from rdflib import Graph, RDF, RDFS, URIRef, Literal
import sys
from collections import defaultdict
import os
import getpass
import re

# Define tourism/attraction-related classes
TOURISM_CLASSES = {
    'Attraction', 'Museum', 'Aquarium', 'Gallery', 'Artwork', 'Viewpoint',
    'ThemePark', 'Hotel', 'TourismHotel', 'Zoo', 'AlpineHut', 'Apartment',
    'CampPitch', 'CampSite', 'CaravanSite', 'Chalet', 'GuestHouse', 'Hostel',
    'Information', 'Motel', 'PicnicSite', 'WildernessHut', 'Tourism'
}

class Neo4jAttractionImporter:
    def __init__(self, uri, user, password, database="neo4j"):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.database = database
        print(f"Connected to Neo4j at {uri}")
        print(f"Using database: {database}\n")
        print(f"Filtering for tourism/attraction entities only...\n")
    
    def close(self):
        self.driver.close()
    
    def clear_database(self, confirm=False):
        """Clear all nodes and relationships"""
        if not confirm:
            response = input("This will delete ALL data. Are you sure? (yes/no): ")
            if response.lower() != 'yes':
                print("Cancelled.")
                return
        
        with self.driver.session(database=self.database) as session:
            result = session.run("MATCH (n) DETACH DELETE n RETURN count(n) as deleted")
            count = result.single()['deleted']
            print(f"Deleted {count:,} nodes and relationships")
    
    def create_indexes(self):
        """Create indexes for better performance"""
        with self.driver.session(database=self.database) as session:
            version_major = 4
            try:
                result = session.run("CALL dbms.components() YIELD name, versions RETURN versions[0] as version")
                version_str = result.single()['version']
                version_major = int(version_str.split('.')[0])
            except:
                pass
            
            # Create indexes on Entity label (all nodes will have this)
            try:
                if version_major >= 5:
                    try:
                        session.run("CREATE RANGE INDEX attraction_id_index IF NOT EXISTS FOR (n:Entity) ON (n.id)")
                        session.run("CREATE RANGE INDEX attraction_name_index IF NOT EXISTS FOR (n:Entity) ON (n.name)")
                        session.run("CREATE RANGE INDEX attraction_lat_index IF NOT EXISTS FOR (n:Entity) ON (n.latitude)")
                        session.run("CREATE RANGE INDEX attraction_lon_index IF NOT EXISTS FOR (n:Entity) ON (n.longitude)")
                        print("Created indexes")
                    except:
                        session.run("CREATE RANGE INDEX attraction_id_index FOR (n:Entity) ON (n.id)")
                        session.run("CREATE RANGE INDEX attraction_name_index FOR (n:Entity) ON (n.name)")
                        session.run("CREATE RANGE INDEX attraction_lat_index FOR (n:Entity) ON (n.latitude)")
                        session.run("CREATE RANGE INDEX attraction_lon_index FOR (n:Entity) ON (n.longitude)")
                        print("Created indexes")
                else:
                    try:
                        session.run("CREATE INDEX attraction_id_index IF NOT EXISTS FOR (n:Entity) ON (n.id)")
                        session.run("CREATE INDEX attraction_name_index IF NOT EXISTS FOR (n:Entity) ON (n.name)")
                        session.run("CREATE INDEX attraction_lat_index IF NOT EXISTS FOR (n:Entity) ON (n.latitude)")
                        session.run("CREATE INDEX attraction_lon_index IF NOT EXISTS FOR (n:Entity) ON (n.longitude)")
                        print("Created indexes")
                    except:
                        pass
            except Exception as e:
                print(f"Index creation: {e}")
    
    def is_tourism_entity(self, labels):
        """Check if entity has any tourism-related labels"""
        return any(label in TOURISM_CLASSES for label in labels)
    
    def import_from_ttl(self, ttl_file, batch_size=5000, clear_first=False):
        """Import only tourism/attraction entities from RDF triples"""
        if clear_first:
            self.clear_database(confirm=True)
        
        print(f"Loading RDF graph from {ttl_file}...")
        g = Graph()
        g.parse(ttl_file, format="turtle")
        print(f"Loaded {len(g):,} triples\n")
        
        # First pass: Collect node information
        print("Processing nodes (filtering for attractions only)...")
        nodes_data = defaultdict(lambda: {'labels': set(), 'properties': {}})
        relationships_data = []
        
        triple_count = 0
        filtered_count = 0
        
        for s, p, o in g:
            triple_count += 1
            if triple_count % 100000 == 0:
                print(f"  Processed {triple_count:,} triples, found {filtered_count:,} attraction entities...")
            
            source_id = self._extract_id(s)
            nodes_data[source_id]['properties']['id'] = source_id
            
            # Handle rdf:type - becomes Neo4j label
            if p == RDF.type:
                if isinstance(o, URIRef) and 'worldkg.org/schema/' in str(o):
                    label = str(o).split('/')[-1]
                    nodes_data[source_id]['labels'].add(label)
                continue
            
            # Handle rdfs:label - becomes node property
            if p == RDFS.label:
                if isinstance(o, Literal):
                    nodes_data[source_id]['properties']['name'] = str(o)
                continue
            
            # Handle spatial objects
            if str(p) == "http://www.worldkg.org/schema/spatialObject":
                target_id = self._extract_id(o)
                relationships_data.append({
                    'source': source_id,
                    'target': target_id,
                    'type': 'HAS_SPATIAL_OBJECT'
                })
                nodes_data[target_id]['labels'].add('SpatialObject')
                nodes_data[target_id]['properties']['id'] = target_id
                continue
            
            # Handle GeoSPARQL WKT
            if str(p) == "http://www.opengis.net/ont/geosparql#asWKT":
                if isinstance(o, Literal):
                    wkt_value = str(o)
                    match = re.search(r'Point\(([-\d.]+)\s+([-\d.]+)\)', wkt_value)
                    if match:
                        nodes_data[source_id]['properties']['longitude'] = float(match.group(1))
                        nodes_data[source_id]['properties']['latitude'] = float(match.group(2))
                        nodes_data[source_id]['properties']['wkt'] = wkt_value
                continue
            
            # Handle OSM links
            if str(p) == "http://www.worldkg.org/schema/osmLink":
                if isinstance(o, URIRef):
                    nodes_data[source_id]['properties']['osm_link'] = str(o)
                continue
            
            # Handle Wikidata
            if str(p) == "http://www.worldkg.org/schema/wikidata":
                if isinstance(o, URIRef):
                    nodes_data[source_id]['properties']['wikidata'] = str(o)
                continue
            
            # Handle Wikipedia
            if str(p) == "http://www.worldkg.org/schema/wikipedia":
                if isinstance(o, URIRef):
                    nodes_data[source_id]['properties']['wikipedia'] = str(o)
                continue
            
            # Handle other properties
            prop_name = self._clean_prop_name(p)
            
            if isinstance(o, URIRef):
                target_id = self._extract_id(o)
                if any(str(obj) == str(o) for _, _, obj in g.triples((None, None, o))):
                    relationships_data.append({
                        'source': source_id,
                        'target': target_id,
                        'type': prop_name.upper()
                    })
                    if target_id not in nodes_data:
                        nodes_data[target_id]['properties']['id'] = target_id
                else:
                    nodes_data[source_id]['properties'][prop_name] = str(o)
            else:
                if isinstance(o, Literal):
                    value = str(o)
                    try:
                        if '.' in value:
                            nodes_data[source_id]['properties'][prop_name] = float(value)
                        else:
                            nodes_data[source_id]['properties'][prop_name] = int(value)
                    except ValueError:
                        nodes_data[source_id]['properties'][prop_name] = value
                else:
                    nodes_data[source_id]['properties'][prop_name] = str(o)
        
        # Filter to only tourism entities
        print("\nFiltering nodes to attractions only...")
        filtered_nodes = {}
        for node_id, node_info in nodes_data.items():
            labels = list(node_info['labels'])
            if labels and self.is_tourism_entity(labels):
                filtered_nodes[node_id] = node_info
                filtered_count += 1
        
        # Also include spatial objects that are linked to tourism entities
        tourism_spatial_objects = set()
        for rel in relationships_data:
            if rel['type'] == 'HAS_SPATIAL_OBJECT' and rel['source'] in filtered_nodes:
                tourism_spatial_objects.add(rel['target'])
        
        # Add spatial objects
        for spatial_id in tourism_spatial_objects:
            if spatial_id in nodes_data:
                filtered_nodes[spatial_id] = nodes_data[spatial_id]
        
        # Filter relationships to only include tourism entities
        filtered_relationships = []
        for rel in relationships_data:
            if rel['source'] in filtered_nodes and rel['target'] in filtered_nodes:
                filtered_relationships.append(rel)
        
        print(f"Found {filtered_count:,} tourism/attraction entities\n")
        print(f"Total nodes to import: {len(filtered_nodes):,}")
        print(f"Total relationships to import: {len(filtered_relationships):,}\n")
        
        # Create indexes
        print("Creating indexes...")
        self.create_indexes()
        print()
        
        # Import nodes
        print("Importing attraction nodes...")
        nodes_imported = 0
        with self.driver.session(database=self.database) as session:
            batch = []
            for node_id, node_info in filtered_nodes.items():
                labels = list(node_info['labels']) if node_info['labels'] else ['Entity']
                if 'Entity' not in labels:
                    labels.append('Entity')
                props = node_info['properties']
                
                label_str = ':'.join(labels)
                query = f"CREATE (n:{label_str} $props)"
                
                batch.append({'query': query, 'props': props})
                
                if len(batch) >= batch_size:
                    self._execute_batch(session, batch, "nodes")
                    nodes_imported += len(batch)
                    print(f"  Imported {nodes_imported:,} nodes...", end='\r')
                    batch = []
            
            if batch:
                self._execute_batch(session, batch, "nodes")
                nodes_imported += len(batch)
        
        print(f"\nImported {nodes_imported:,} nodes\n")
        
        # Import relationships
        print("Importing relationships...")
        rels_imported = 0
        with self.driver.session(database=self.database) as session:
            batch = []
            for rel in filtered_relationships:
                query = f"""
                MATCH (source {{id: $source_id}})
                MATCH (target {{id: $target_id}})
                MERGE (source)-[r:{rel['type']}]->(target)
                """
                
                batch.append({
                    'query': query,
                    'source_id': rel['source'],
                    'target_id': rel['target']
                })
                
                if len(batch) >= batch_size:
                    self._execute_relationship_batch(session, batch)
                    rels_imported += len(batch)
                    print(f"  Imported {rels_imported:,} relationships...", end='\r')
                    batch = []
            
            if batch:
                self._execute_relationship_batch(session, batch)
                rels_imported += len(batch)
        
        print(f"\nImported {rels_imported:,} relationships\n")
        
        # Print summary
        with self.driver.session(database=self.database) as session:
            result = session.run("MATCH (n) RETURN count(n) as count")
            node_count = result.single()['count']
            
            result = session.run("MATCH ()-[r]->() RETURN count(r) as count")
            rel_count = result.single()['count']
            
            # Count by type
            result = session.run("""
                MATCH (n)
                RETURN labels(n)[0] as type, count(n) as count
                ORDER BY count DESC
            """)
            
            print("="*60)
            print("Import Summary:")
            print("="*60)
            print(f"Total nodes in database: {node_count:,}")
            print(f"Total relationships in database: {rel_count:,}")
            print("\nBreakdown by type:")
            for record in result:
                if record['type'] and record['type'] != 'Entity':
                    print(f"  {record['type']}: {record['count']:,}")
    
    def _execute_batch(self, session, batch, entity_type):
        """Execute a batch of node creation queries"""
        for item in batch:
            try:
                session.run(item['query'], props=item['props'])
            except Exception as e:
                pass
    
    def _execute_relationship_batch(self, session, batch):
        """Execute a batch of relationship creation queries"""
        for item in batch:
            try:
                session.run(item['query'], 
                          source_id=item['source_id'], 
                          target_id=item['target_id'])
            except:
                pass
    
    def _extract_id(self, uri):
        """Extract node ID from URI"""
        if isinstance(uri, URIRef):
            uri_str = str(uri)
            if 'worldkg.org/resource/' in uri_str:
                return uri_str.split('/')[-1]
            return uri_str
        return str(uri)
    
    def _clean_prop_name(self, prop):
        """Clean property name for Neo4j"""
        if isinstance(prop, URIRef):
            prop_str = str(prop)
            if '#' in prop_str:
                return prop_str.split('#')[-1]
            elif '/' in prop_str:
                return prop_str.split('/')[-1]
        return str(prop).replace(':', '_').replace('-', '_')

def main():
    # Get Neo4j connection details
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "")
    database = os.getenv("NEO4J_DATABASE", "neo4j")
    
    # Try config file
    try:
        import neo4j_config
        uri = getattr(neo4j_config, 'NEO4J_URI', uri)
        user = getattr(neo4j_config, 'NEO4J_USER', user)
        password = getattr(neo4j_config, 'NEO4J_PASSWORD', password) or password
        database = getattr(neo4j_config, 'NEO4J_DATABASE', database)
    except ImportError:
        pass
    
    if not password:
        password = getpass.getpass("Enter Neo4j password: ")
    
    # Get TTL file
    ttl_file = sys.argv[1] if len(sys.argv) > 1 else "massachusettsTriples.ttl"
    
    # Create importer
    importer = Neo4jAttractionImporter(uri, user, password, database)
    
    try:
        # Test connection
        with importer.driver.session(database=database) as session:
            session.run("RETURN 1")
        print("Connection successful!\n")
        
        # Ask what to do
        print("Options:")
        print("1. Import attractions only (will add to existing data)")
        print("2. Clear database and import fresh")
        
        choice = input("\nEnter choice (1-2): ").strip()
        
        if choice == "1":
            importer.import_from_ttl(ttl_file, clear_first=False)
        elif choice == "2":
            importer.import_from_ttl(ttl_file, clear_first=True)
        else:
            print("Invalid choice.")
        
    except KeyboardInterrupt:
        print("\n\nImport cancelled by user.")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
    finally:
        importer.close()
        print("\nConnection closed.")

if __name__ == '__main__':
    main()

