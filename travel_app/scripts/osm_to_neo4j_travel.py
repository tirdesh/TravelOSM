#!/usr/bin/env python3
"""
Direct OSM PBF to Neo4j import for travel app
Filters for tourism/attractions only, includes city info, travel-relevant properties
"""
import osmium
import pandas as pd
import sys
import urllib
import time
import re
from neo4j import GraphDatabase
import os
import getpass
from pathlib import Path

# Tourism-related OSM keys (expanded for travel app)
TOURISM_KEYS = {'tourism', 'amenity', 'historic', 'leisure', 'attraction', 'waterway', 'natural', 'place'}

# Specific tourism values we want
TOURISM_VALUES = {
    'tourism': {
        'attraction', 'museum', 'aquarium', 'gallery', 'artwork', 'viewpoint',
        'theme_park', 'zoo', 'hotel', 'hostel', 'motel', 'guest_house',
        'alpine_hut', 'apartment', 'camp_site', 'camp_pitch', 'caravan_site',
        'chalet', 'picnic_site', 'information', 'wilderness_hut'
    },
    'amenity': {
        'restaurant', 'cafe', 'bar', 'fast_food', 'food_court', 'ice_cream',
        'theatre', 'cinema', 'arts_centre', 'nightclub'
    },
    'historic': {
        'monument', 'memorial', 'castle', 'ruins', 'archaeological_site',
        'tomb', 'wayside_shrine', 'fort', 'tower'
    },
    'leisure': {
        'park', 'beach_resort', 'marina', 'stadium', 'water_park'
    },
    'waterway': {
        'river', 'riverbank', 'canal', 'waterfall', 'dock', 'marina'
    },
    'natural': {
        'water', 'bay', 'beach', 'cape', 'coastline', 'reef', 'spring'
    },
    'place': {
        'river', 'bay', 'cape', 'island', 'islet', 'archipelago'
    }
}

class TravelOSM2Neo4jHandler(osmium.SimpleHandler):
    def __init__(self, neo4j_driver, database, city_filter=None, batch_size=1000):
        osmium.SimpleHandler.__init__(self)
        self.driver = neo4j_driver
        self.database = database
        self.city_filter = city_filter
        self.batch_size = batch_size
        
        # Load ontology mappings
        script_dir = os.path.dirname(os.path.abspath(__file__))
        data_dir = os.path.join(script_dir, '..', 'data')
        self.supersub = pd.read_csv(os.path.join(data_dir, 'OSM_Ontology_map_features.csv'), sep='\t', encoding='utf-8')
        self.key_list = pd.read_csv(os.path.join(data_dir, 'Key_List.csv'), sep='\t', encoding='utf-8')
        self.key_list = list(self.key_list['key'])
        self.supersub = self.supersub.drop_duplicates()
        self.dict_class = self.supersub.groupby('key')['value'].apply(list).reset_index(name='subclasses').set_index('key').to_dict()['subclasses']
        
        # Batch collections
        self.nodes_batch = []
        self.processed_count = 0
        self.skipped_count = 0
        self.imported_count = 0
    
    def is_tourism_node(self, tags):
        """Check if node has tourism-related tags"""
        # Handle both dict and iterable formats
        if isinstance(tags, dict):
            items = tags.items()
        else:
            items = tags
        
        for key, value in items:
            key = str(key)
            value = str(value)
            
            if key in TOURISM_KEYS:
                if key in TOURISM_VALUES and value in TOURISM_VALUES[key]:
                    return True
                if key == 'tourism' and value in self.dict_class.get('tourism', []):
                    return True
        return False
    
    def get_city_name(self, tags):
        """Extract city name from tags"""
        # Handle both dict and iterable formats
        if isinstance(tags, dict):
            for key in ['addr:city', 'city', 'place']:
                if key in tags:
                    return str(tags[key])
        else:
            # Handle iterable format (from OSM tags)
            for key, value in tags:
                if key in ['addr:city', 'city', 'place']:
                    return str(value)
        return None
    
    def to_camel_case_classAppend(self, key, val):
        try:
            return self.supersub.loc[(self.supersub['value'] == val) & (self.supersub['key'] == key)]['appendedClass'].values[0]
        except:
            return None
    
    def to_camel_case_key(self, input_str):
        input_str = input_str.replace(':', '_')
        words = input_str.split('_')
        return words[0] + "".join(x.title() for x in words[1:])
    
    def flush_batch(self):
        """Flush nodes batch to Neo4j"""
        if not self.nodes_batch:
            return
        
        with self.driver.session(database=self.database) as session:
            for node_data in self.nodes_batch:
                try:
                    labels = list(node_data['labels'])
                    if 'Entity' not in labels:
                        labels.append('Entity')
                    # Add Attraction label for easier querying if it's a tourism entity
                    if any('Tourism' in l or l in ['Museum', 'Hotel', 'Restaurant', 'Viewpoint', 'Attraction', 
                                                    'Aquarium', 'Gallery', 'Artwork', 'ThemePark', 'Zoo'] for l in labels):
                        if 'Attraction' not in labels:
                            labels.append('Attraction')
                    
                    label_str = ':'.join(labels)
                    query = f"CREATE (n:{label_str} $props)"
                    session.run(query, props=node_data['properties'])
                    self.imported_count += 1
                except Exception as e:
                    pass
        
        if self.imported_count % 1000 == 0:
            print(f"  Imported {self.imported_count:,} nodes...", end='\r')
        
        self.nodes_batch = []
    
    def process_node(self, node_id, tags, lat, lon):
        """Process a single OSM node and prepare for Neo4j"""
        labels = set(['Entity'])
        properties = {'id': str(node_id)}
        
        # Add coordinates
        if lat is not None and lon is not None:
            properties['latitude'] = float(lat)
            properties['longitude'] = float(lon)
            properties['wkt'] = f'Point({lon} {lat})'
        
        # Add OSM link
        properties['osmLink'] = f'https://www.openstreetmap.org/node/{node_id}'
        
        # Get city
        city_name = self.get_city_name(tags)
        if city_name:
            properties['city'] = city_name
        
        # Process tags
        for k, v in tags.items():
            key = str(k).replace(" ", "")
            val = str(v).replace("\\", "\\\\").replace('"', '\\"').replace('\n', " ")
            
            # Check if maps to a class
            if key in self.dict_class:
                if val in self.dict_class[key]:
                    class_name = self.to_camel_case_classAppend(key, val)
                    if class_name:
                        labels.add(class_name)
                elif val == 'Yes':
                    class_name = key.title().replace('_', '')
                    labels.add(class_name)
            
            # Add name
            if key == 'name':
                properties['name'] = val
            
            # Add travel-relevant properties
            elif key in ['opening_hours', 'phone', 'website', 'email', 'addr:street',
                        'addr:postcode', 'wheelchair', 'fee', 'wikipedia', 'wikidata',
                        'addr:housenumber', 'addr:state', 'addr:country', 'addr:city']:
                prop_name = self.to_camel_case_key(key)
                properties[prop_name] = val
            
            # Add other properties from key_list
            elif key in self.key_list:
                prop_name = self.to_camel_case_key(key)
                properties[prop_name] = val
        
        # Add to batch
        self.nodes_batch.append({
            'labels': labels,
            'properties': properties
        })
        
        # Flush if batch is full
        if len(self.nodes_batch) >= self.batch_size:
            self.flush_batch()
    
    def node(self, n):
        """Handle OSM node - ONLY process tourism nodes"""
        if len(n.tags) <= 1:
            return
        
        # Check if tourism node
        if not self.is_tourism_node(n.tags):
            self.skipped_count += 1
            return
        
        # Optional city filter
        city_name = self.get_city_name(n.tags)
        if self.city_filter and city_name:
            if self.city_filter.lower() not in city_name.lower():
                self.skipped_count += 1
                return
        
        self.processed_count += 1
        if self.processed_count % 5000 == 0:
            print(f"  Processed {self.processed_count:,} tourism nodes, skipped {self.skipped_count:,}...")
        
        lat = n.location.lat if n.location.valid() else None
        lon = n.location.lon if n.location.valid() else None
        
        # Convert tags to dict
        tags_dict = {}
        for k, v in n.tags:
            tags_dict[str(k)] = str(v)
        
        self.process_node(n.id, tags_dict, lat, lon)
    
    def finish(self):
        """Called when processing is complete"""
        # Flush remaining batch
        self.flush_batch()
        print(f"\n\nImport complete!")
        print(f"Processed {self.processed_count:,} tourism nodes")
        print(f"Skipped {self.skipped_count:,} non-tourism nodes")
        print(f"Imported {self.imported_count:,} nodes to Neo4j")

def main():
    # Get Neo4j connection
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
    
    # Get PBF file
    pbf_file = sys.argv[1] if len(sys.argv) > 1 else "massachusetts-251201.osm.pbf"
    city_filter = sys.argv[2] if len(sys.argv) > 2 else None
    
    # If file doesn't exist, try looking in parent directory (common case)
    if not os.path.exists(pbf_file):
        # Try parent directory
        script_dir = os.path.dirname(os.path.abspath(__file__))
        parent_dir = os.path.join(script_dir, '..', '..')
        parent_pbf = os.path.join(parent_dir, pbf_file)
        if os.path.exists(parent_pbf):
            pbf_file = parent_pbf
        else:
            print(f"Error: PBF file not found: {pbf_file}")
            print(f"Also tried: {parent_pbf}")
            print("\nPlease provide the full path to your OSM PBF file.")
            print("Example: python3 scripts/osm_to_neo4j_travel.py ../massachusetts-251201.osm.pbf")
            return
    
    # Connect to Neo4j
    print(f"Connecting to Neo4j at {uri}...")
    driver = GraphDatabase.driver(uri, auth=(user, password))
    
    try:
        # Test connection
        with driver.session(database=database) as session:
            session.run("RETURN 1")
        print(f"Connected to database: {database}\n")
        
        # Ask about clearing
        response = input("Clear existing data first? (yes/no): ")
        if response.lower() == 'yes':
            with driver.session(database=database) as session:
                result = session.run("MATCH (n) DETACH DELETE n RETURN count(n) as deleted")
                count = result.single()['deleted']
                print(f"Cleared {count:,} existing nodes\n")
        
        # Create indexes
        print("Creating indexes...")
        with driver.session(database=database) as session:
            try:
                # Try Neo4j 5.x syntax first
                try:
                    session.run("CREATE RANGE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.id)")
                    session.run("CREATE RANGE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.name)")
                    session.run("CREATE RANGE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.city)")
                    session.run("CREATE RANGE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.latitude)")
                    session.run("CREATE RANGE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.longitude)")
                except:
                    # Fall back to Neo4j 4.x syntax
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.id)")
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.name)")
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.city)")
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.latitude)")
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.longitude)")
                print("Indexes created\n")
            except Exception as e:
                print(f"Index creation: {e}\n")
        
        # Create handler
        print(f"Processing OSM file: {pbf_file}")
        if city_filter:
            print(f"Filtering for city: {city_filter}")
        print("Only processing tourism/attraction nodes...\n")
        
        handler = TravelOSM2Neo4jHandler(driver, database, city_filter=city_filter, batch_size=1000)
        
        start_time = time.time()
        handler.apply_file(pbf_file)
        handler.finish()
        
        elapsed = time.time() - start_time
        print(f"\nTotal time: {elapsed:.2f} seconds ({elapsed/60:.2f} minutes)")
        
        # Show summary
        with driver.session(database=database) as session:
            result = session.run("MATCH (n) RETURN count(n) as count")
            node_count = result.single()['count']
            
            result = session.run("""
                MATCH (n)
                RETURN labels(n)[0] as type, count(n) as count
                ORDER BY count DESC
                LIMIT 20
            """)
            
            print("\n" + "="*60)
            print("Database Summary:")
            print("="*60)
            print(f"Total nodes: {node_count:,}")
            print("\nBreakdown by type:")
            for record in result:
                if record['type'] and record['type'] != 'Entity':
                    print(f"  {record['type']}: {record['count']:,}")
            
            # Show cities
            result = session.run("""
                MATCH (n)
                WHERE n.city IS NOT NULL
                RETURN n.city as city, count(n) as count
                ORDER BY count DESC
                LIMIT 10
            """)
            
            print("\nTop cities:")
            for record in result:
                print(f"  {record['city']}: {record['count']:,} attractions")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()

if __name__ == '__main__':
    main()

