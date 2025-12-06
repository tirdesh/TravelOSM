#!/usr/bin/env python3
"""
Import WorldKG TTL data directly into a local Neo4j instance
"""
from neo4j import GraphDatabase
from rdflib import Graph, RDF, RDFS, URIRef, Literal
import sys
from collections import defaultdict

class Neo4jImporter:
    def __init__(self, uri, user, password, database="neo4j"):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.database = database
        print(f"Connected to Neo4j at {uri}")
        print(f"Using database: {database}\n")
    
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
            # Try to get Neo4j version to determine syntax
            version_major = 4  # Default to 4.x syntax
            try:
                result = session.run("CALL dbms.components() YIELD name, versions RETURN versions[0] as version")
                version_str = result.single()['version']
                version_major = int(version_str.split('.')[0])
            except:
                pass
            
            # Create index on id property
            # Neo4j 4.x requires a label, Neo4j 5.x can use RANGE INDEX
            try:
                if version_major >= 5:
                    # Try RANGE INDEX syntax for Neo4j 5.x
                    try:
                        session.run("CREATE RANGE INDEX node_id_index IF NOT EXISTS FOR (n) ON (n.id)")
                        print("Created range index on n.id")
                    except:
                        session.run("CREATE RANGE INDEX node_id_index FOR (n) ON (n.id)")
                        print("Created range index on n.id")
                else:
                    # Neo4j 4.x - requires label
                    try:
                        session.run("CREATE INDEX node_id_index IF NOT EXISTS FOR (n:Entity) ON (n.id)")
                        print("Created index on n.id")
                    except:
                        # Check if index exists first
                        try:
                            session.run("CREATE INDEX node_id_index FOR (n:Entity) ON (n.id)")
                            print("Created index on n.id")
                        except Exception as e2:
                            if "already exists" in str(e2).lower() or "equivalent" in str(e2).lower():
                                print("Index on n.id already exists")
                            else:
                                print(f"Could not create index on n.id: {e2}")
            except Exception as e:
                print(f"Index creation (id): {e}")
            
            # Create index on name property
            try:
                if version_major >= 5:
                    try:
                        session.run("CREATE RANGE INDEX node_name_index IF NOT EXISTS FOR (n) ON (n.name)")
                        print("Created range index on n.name")
                    except:
                        session.run("CREATE RANGE INDEX node_name_index FOR (n) ON (n.name)")
                        print("Created range index on n.name")
                else:
                    try:
                        session.run("CREATE INDEX node_name_index IF NOT EXISTS FOR (n:Entity) ON (n.name)")
                        print("Created index on n.name")
                    except:
                        try:
                            session.run("CREATE INDEX node_name_index FOR (n:Entity) ON (n.name)")
                            print("Created index on n.name")
                        except Exception as e2:
                            if "already exists" in str(e2).lower() or "equivalent" in str(e2).lower():
                                print("Index on n.name already exists")
                            else:
                                print(f"Could not create index on n.name: {e2}")
            except Exception as e:
                print(f"Index creation (name): {e}")
            
            # Create spatial indexes
            try:
                if version_major >= 5:
                    try:
                        session.run("CREATE RANGE INDEX spatial_lat_index IF NOT EXISTS FOR (n) ON (n.latitude)")
                        session.run("CREATE RANGE INDEX spatial_lon_index IF NOT EXISTS FOR (n) ON (n.longitude)")
                        print("Created spatial range indexes")
                    except:
                        session.run("CREATE RANGE INDEX spatial_lat_index FOR (n) ON (n.latitude)")
                        session.run("CREATE RANGE INDEX spatial_lon_index FOR (n) ON (n.longitude)")
                        print("Created spatial range indexes")
                else:
                    try:
                        session.run("CREATE INDEX spatial_lat_index IF NOT EXISTS FOR (n:Entity) ON (n.latitude)")
                        session.run("CREATE INDEX spatial_lon_index IF NOT EXISTS FOR (n:Entity) ON (n.longitude)")
                        print("Created spatial indexes")
                    except:
                        try:
                            session.run("CREATE INDEX spatial_lat_index FOR (n:Entity) ON (n.latitude)")
                            session.run("CREATE INDEX spatial_lon_index FOR (n:Entity) ON (n.longitude)")
                            print("Created spatial indexes")
                        except Exception as e2:
                            if "already exists" in str(e2).lower() or "equivalent" in str(e2).lower():
                                print("Spatial indexes already exist")
                            else:
                                print(f"Could not create spatial indexes: {e2}")
            except Exception as e:
                print(f"Spatial index creation: {e}")
    
    def import_from_ttl(self, ttl_file, batch_size=5000, clear_first=False):
        """Import RDF triples directly into Neo4j"""
        if clear_first:
            self.clear_database(confirm=True)
        
        print(f"Loading RDF graph from {ttl_file}...")
        g = Graph()
        g.parse(ttl_file, format="turtle")
        print(f"Loaded {len(g):,} triples\n")
        
        # First pass: Collect all node information
        print("Processing nodes...")
        nodes_data = defaultdict(lambda: {'labels': set(), 'properties': {}})
        relationships_data = []
        
        triple_count = 0
        for s, p, o in g:
            triple_count += 1
            if triple_count % 100000 == 0:
                print(f"  Processed {triple_count:,} triples...")
            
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
                    import re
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
            
            # If object is a URI, might be a relationship
            if isinstance(o, URIRef):
                target_id = self._extract_id(o)
                # Check if target exists in our graph
                if any(str(obj) == str(o) for _, _, obj in g.triples((None, None, o))):
                    relationships_data.append({
                        'source': source_id,
                        'target': target_id,
                        'type': prop_name.upper()
                    })
                    # Ensure target node exists
                    if target_id not in nodes_data:
                        nodes_data[target_id]['properties']['id'] = target_id
                else:
                    nodes_data[source_id]['properties'][prop_name] = str(o)
            else:
                # Literal value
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
        
        print(f"\nFound {len(nodes_data):,} nodes and {len(relationships_data):,} relationships\n")
        
        # Create indexes
        print("Creating indexes...")
        self.create_indexes()
        print()
        
        # Import nodes
        print("Importing nodes...")
        nodes_imported = 0
        with self.driver.session(database=self.database) as session:
            batch = []
            for node_id, node_info in nodes_data.items():
                labels = list(node_info['labels']) if node_info['labels'] else ['Entity']
                # Always add Entity label for indexing compatibility
                if 'Entity' not in labels:
                    labels.append('Entity')
                props = node_info['properties']
                
                # Create node with labels and properties
                label_str = ':'.join(labels)
                query = f"CREATE (n:{label_str} $props)"
                
                batch.append({'query': query, 'props': props})
                
                if len(batch) >= batch_size:
                    self._execute_batch(session, batch, "nodes")
                    nodes_imported += len(batch)
                    print(f"  Imported {nodes_imported:,} nodes...")
                    batch = []
            
            if batch:
                self._execute_batch(session, batch, "nodes")
                nodes_imported += len(batch)
        
        print(f"Imported {nodes_imported:,} nodes\n")
        
        # Import relationships
        print("Importing relationships...")
        rels_imported = 0
        with self.driver.session(database=self.database) as session:
            batch = []
            for rel in relationships_data:
                query = """
                MATCH (source {id: $source_id})
                MATCH (target {id: $target_id})
                MERGE (source)-[r:%s]->(target)
                """ % rel['type']
                
                batch.append({
                    'query': query,
                    'source_id': rel['source'],
                    'target_id': rel['target']
                })
                
                if len(batch) >= batch_size:
                    self._execute_relationship_batch(session, batch)
                    rels_imported += len(batch)
                    print(f"  Imported {rels_imported:,} relationships...")
                    batch = []
            
            if batch:
                self._execute_relationship_batch(session, batch)
                rels_imported += len(batch)
        
        print(f"Imported {rels_imported:,} relationships\n")
        
        # Print summary
        with self.driver.session(database=self.database) as session:
            result = session.run("MATCH (n) RETURN count(n) as count")
            node_count = result.single()['count']
            
            result = session.run("MATCH ()-[r]->() RETURN count(r) as count")
            rel_count = result.single()['count']
            
            print("="*60)
            print("Import Summary:")
            print("="*60)
            print(f"Total nodes in database: {node_count:,}")
            print(f"Total relationships in database: {rel_count:,}")
    
    def _execute_batch(self, session, batch, entity_type):
        """Execute a batch of node creation queries"""
        for item in batch:
            try:
                session.run(item['query'], props=item['props'])
            except Exception as e:
                print(f"  Warning: Error creating {entity_type}: {e}")
    
    def _execute_relationship_batch(self, session, batch):
        """Execute a batch of relationship creation queries"""
        for item in batch:
            try:
                session.run(item['query'], 
                          source_id=item['source_id'], 
                          target_id=item['target_id'])
            except Exception as e:
                # Silently skip if nodes don't exist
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
    
    def test_connection(self):
        """Test the connection and show database info"""
        try:
            with self.driver.session(database=self.database) as session:
                result = session.run("RETURN 1 as test")
                test = result.single()['test']
                
                # Get node and relationship counts
                result = session.run("MATCH (n) RETURN count(n) as count")
                node_count = result.single()['count']
                
                result = session.run("MATCH ()-[r]->() RETURN count(r) as count")
                rel_count = result.single()['count']
                
                print("="*60)
                print("Neo4j Connection Test")
                print("="*60)
                print(f"✓ Connection successful!")
                print(f"✓ Database: {self.database}")
                print(f"✓ Current nodes: {node_count:,}")
                print(f"✓ Current relationships: {rel_count:,}")
                print("="*60)
                return True
        except Exception as e:
            print(f"✗ Connection failed: {e}")
            return False

def main():
    import os
    import getpass
    
    # Configuration - can be set via environment variables or here
    URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")  # Default Neo4j bolt port
    USER = os.getenv("NEO4J_USER", "neo4j")  # Default username
    PASSWORD = os.getenv("NEO4J_PASSWORD", "")  # Can be set via env var
    DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")  # Database name
    
    # Try to load from config file
    try:
        import neo4j_config
        URI = getattr(neo4j_config, 'NEO4J_URI', URI)
        USER = getattr(neo4j_config, 'NEO4J_USER', USER)
        PASSWORD = getattr(neo4j_config, 'NEO4J_PASSWORD', PASSWORD) or PASSWORD
        DATABASE = getattr(neo4j_config, 'NEO4J_DATABASE', DATABASE)
    except ImportError:
        pass  # Config file doesn't exist, use defaults
    
    # Get password if not set
    if not PASSWORD:
        PASSWORD = getpass.getpass("Enter Neo4j password: ")
    
    # Get TTL file
    ttl_file = sys.argv[1] if len(sys.argv) > 1 else "massachusettsTriples.ttl"
    
    # Create importer
    importer = Neo4jImporter(URI, USER, PASSWORD, DATABASE)
    
    try:
        # Test connection
        if not importer.test_connection():
            print("\nPlease check your connection settings and try again.")
            return
        
        # Ask what to do
        print("\nOptions:")
        print("1. Import data (will add to existing data)")
        print("2. Clear database and import fresh")
        print("3. Just test connection (already done)")
        
        choice = input("\nEnter choice (1-3): ").strip()
        
        if choice == "1":
            importer.import_from_ttl(ttl_file, clear_first=False)
        elif choice == "2":
            importer.import_from_ttl(ttl_file, clear_first=True)
        else:
            print("Connection test complete.")
        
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

