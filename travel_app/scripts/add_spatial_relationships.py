#!/usr/bin/env python3
"""
Add Spatial Relationships Script
Creates NEARBY relationships between attractions within a specified distance threshold
"""
from neo4j import GraphDatabase
import os
import importlib.util
import math
from tqdm import tqdm

def load_config():
    """Load Neo4j configuration"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, '..', 'config', 'neo4j_config.py')
    
    uri = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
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
    
    return uri, user, password, database

def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calculate the great circle distance between two points on Earth (in kilometers)
    using the Haversine formula
    """
    # Radius of Earth in kilometers
    R = 6371.0
    
    # Convert latitude and longitude from degrees to radians
    lat1_rad = math.radians(lat1)
    lon1_rad = math.radians(lon1)
    lat2_rad = math.radians(lat2)
    lon2_rad = math.radians(lon2)
    
    # Haversine formula
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    
    a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2)**2
    c = 2 * math.asin(math.sqrt(a))
    
    distance = R * c
    return distance

def add_spatial_relationships(radius_km=5.0, batch_size=100):
    """
    Add NEARBY relationships between attractions within radius_km
    
    Args:
        radius_km: Maximum distance in kilometers for NEARBY relationship (default: 5km)
        batch_size: Number of attractions to process at a time
    """
    uri, user, password, database = load_config()
    
    if not password:
        print("❌ Error: Neo4j password not set")
        return
    
    driver = GraphDatabase.driver(uri, auth=(user, password))
    
    try:
        with driver.session(database=database) as session:
            print("=" * 80)
            print("ADDING SPATIAL RELATIONSHIPS (NEARBY)")
            print("=" * 80)
            print(f"Radius threshold: {radius_km} km")
            print(f"Batch size: {batch_size}\n")
            
            # Check if relationships already exist
            result = session.run("MATCH ()-[r:NEARBY]->() RETURN count(r) as count")
            existing_count = result.single()['count']
            
            if existing_count > 0:
                response = input(f"⚠️  Found {existing_count:,} existing NEARBY relationships. Delete and recreate? (yes/no): ")
                if response.lower() == 'yes':
                    session.run("MATCH ()-[r:NEARBY]->() DELETE r")
                    print(f"✓ Deleted {existing_count:,} existing relationships\n")
                else:
                    print("Keeping existing relationships. Adding new ones...\n")
            
            # Get all attractions with coordinates
            print("📍 Loading attractions with coordinates...")
            result = session.run("""
                MATCH (a:Attraction)
                WHERE a.latitude IS NOT NULL 
                  AND a.longitude IS NOT NULL
                  AND a.name IS NOT NULL
                RETURN a.id as id, a.latitude as lat, a.longitude as lon, a.name as name
                ORDER BY a.id
            """)
            
            attractions = []
            for record in result:
                attractions.append({
                    'id': record['id'],
                    'lat': record['lat'],
                    'lon': record['lon'],
                    'name': record['name']
                })
            
            total_attractions = len(attractions)
            print(f"✓ Found {total_attractions:,} attractions with coordinates\n")
            
            if total_attractions == 0:
                print("⚠️  No attractions with coordinates found. Exiting.")
                return
            
            # Process in batches
            relationships_created = 0
            relationships_skipped = 0
            
            print(f"🔗 Creating NEARBY relationships...")
            
            # Use Neo4j spatial queries for efficiency
            # Create index for spatial queries if it doesn't exist
            try:
                session.run("""
                    CREATE INDEX IF NOT EXISTS FOR (a:Attraction) ON (a.latitude, a.longitude)
                """)
            except:
                pass  # Index might already exist or syntax might be different
            
            # Process each attraction and find nearby ones
            for i, att1 in enumerate(tqdm(attractions, desc="Processing")):
                # Find nearby attractions using spatial query
                # We'll use a bounding box approximation first, then calculate exact distance
                
                # Approximate degree offsets for the radius
                lat_delta = radius_km / 111.0  # ~111 km per degree latitude
                lon_delta = radius_km / (111.0 * abs(math.cos(math.radians(att1['lat']))))
                
                # Find attractions in bounding box
                nearby_query = """
                    MATCH (a1:Attraction {id: $id1})
                    MATCH (a2:Attraction)
                    WHERE a2.id <> a1.id
                      AND a2.latitude IS NOT NULL
                      AND a2.longitude IS NOT NULL
                      AND a2.latitude >= $min_lat AND a2.latitude <= $max_lat
                      AND a2.longitude >= $min_lon AND a2.longitude <= $max_lon
                      AND NOT (a1)-[:NEARBY]->(a2)
                    RETURN a2.id as id, a2.latitude as lat, a2.longitude as lon
                    LIMIT 50
                """
                
                result = session.run(nearby_query,
                                   id1=att1['id'],
                                   min_lat=att1['lat'] - lat_delta,
                                   max_lat=att1['lat'] + lat_delta,
                                   min_lon=att1['lon'] - lon_delta,
                                   max_lon=att1['lon'] + lon_delta)
                
                nearby_attractions = list(result)
                
                # Calculate exact distance and create relationships
                for record in nearby_attractions:
                    att2_lat = record['lat']
                    att2_lon = record['lon']
                    att2_id = record['id']
                    
                    # Calculate exact distance
                    distance = haversine_distance(
                        att1['lat'], att1['lon'],
                        att2_lat, att2_lon
                    )
                    
                    if distance <= radius_km:
                        # Create bidirectional NEARBY relationship
                        create_query = """
                            MATCH (a1:Attraction {id: $id1})
                            MATCH (a2:Attraction {id: $id2})
                            MERGE (a1)-[r:NEARBY {distance: $distance}]->(a2)
                            SET r.distanceKm = $distance
                        """
                        
                        try:
                            session.run(create_query,
                                      id1=att1['id'],
                                      id2=att2_id,
                                      distance=round(distance, 2))
                            relationships_created += 1
                        except:
                            relationships_skipped += 1
                
                # Progress update
                if (i + 1) % 100 == 0:
                    print(f"  Processed {i + 1:,}/{total_attractions:,} attractions, created {relationships_created:,} relationships...")
            
            print("\n" + "=" * 80)
            print("SUMMARY")
            print("=" * 80)
            print(f"Attractions processed: {total_attractions:,}")
            print(f"NEARBY relationships created: {relationships_created:,}")
            print(f"Relationships skipped: {relationships_skipped:,}")
            
            # Verify relationships
            result = session.run("MATCH ()-[r:NEARBY]->() RETURN count(r) as count")
            total_relationships = result.single()['count']
            print(f"Total NEARBY relationships in database: {total_relationships:,}")
            
            print("\n✓ Spatial relationships added successfully!")
            
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()

def main():
    """Main function"""
    import sys
    
    # Get radius from command line or use default
    radius_km = 5.0
    if len(sys.argv) > 1:
        try:
            radius_km = float(sys.argv[1])
        except ValueError:
            print(f"⚠️  Invalid radius: {sys.argv[1]}. Using default: {radius_km} km")
    
    print(f"Starting spatial relationship creation with {radius_km} km radius...\n")
    add_spatial_relationships(radius_km=radius_km)

if __name__ == '__main__':
    main()

