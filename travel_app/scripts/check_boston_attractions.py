#!/usr/bin/env python3
"""
Check if famous Boston attractions are in the database
"""
from neo4j import GraphDatabase
import os
import importlib.util

# List of famous Boston attractions to check
BOSTON_ATTRACTIONS = {
    # Historical & Cultural Sites
    "Freedom Trail": ["freedom trail", "freedom"],
    "Faneuil Hall": ["faneuil", "quincy market"],
    "Quincy Market": ["quincy market", "faneuil"],
    "Boston Common": ["boston common"],
    "Boston Public Garden": ["public garden", "boston public garden"],
    "Paul Revere House": ["paul revere", "revere house"],
    "Old North Church": ["old north church", "north church"],
    "Bunker Hill Monument": ["bunker hill", "bunker hill monument"],
    "USS Constitution": ["uss constitution", "constitution", "old ironsides"],
    "Boston Tea Party Ships": ["tea party", "tea party ships"],
    "Old State House": ["old state house", "state house"],
    
    # Museums
    "Museum of Fine Arts": ["museum of fine arts", "mfa", "fine arts"],
    "Isabella Stewart Gardner Museum": ["gardner museum", "isabella gardner"],
    "Museum of Science": ["museum of science", "science museum"],
    "New England Aquarium": ["new england aquarium", "aquarium"],
    "JFK Library": ["jfk library", "kennedy library", "jfk"],
    "Boston Children's Museum": ["children's museum", "childrens museum"],
    
    # Educational & Institutions
    "Harvard University": ["harvard", "harvard university"],
    "MIT": ["mit", "massachusetts institute"],
    "Fenway Park": ["fenway", "fenway park"],
    "Boston Public Library": ["boston public library", "public library"],
    
    # Neighborhoods & Areas
    "Beacon Hill": ["beacon hill"],
    "North End": ["north end"],
    "Back Bay": ["back bay"],
    "Seaport District": ["seaport", "seaport district"],
    "Charlestown": ["charlestown"],
    
    # Scenic & Outdoor
    "Charles River Esplanade": ["esplanade", "charles river esplanade"],
    "Boston Harbor": ["boston harbor", "harbor"],
    "Rose Kennedy Greenway": ["greenway", "rose kennedy"],
    "Arnold Arboretum": ["arnold arboretum", "arboretum"],
    "Castle Island": ["castle island"],
    
    # Food & Entertainment
    "Legal Sea Foods": ["legal sea", "legal seafood"],
    "Boston Symphony Orchestra": ["symphony", "bso", "boston symphony"],
}

def check_attractions():
    # Load config
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, '..', 'config', 'neo4j_config.py')
    
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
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
    
    if not password:
        print("Error: Neo4j password not set")
        return False
    
    driver = GraphDatabase.driver(uri, auth=(user, password))
    
    try:
        with driver.session(database=database) as session:
            print("=" * 80)
            print("Checking Famous Boston Attractions in Database")
            print("=" * 80)
            
            found_count = 0
            not_found = []
            
            for attraction_name, search_terms in BOSTON_ATTRACTIONS.items():
                print(f"\n{'='*80}")
                print(f"🔍 {attraction_name}")
                print(f"{'='*80}")
                
                # Build query with multiple search terms using parameterized query
                # Use a simpler approach: check if any search term is in the name
                query = """
                    MATCH (n)
                    WHERE n.name IS NOT NULL
                    RETURN n.name as name, labels(n) as labels, n.city as city,
                           n.latitude as lat, n.longitude as lon,
                           n.openingHours as hours, n.website as website
                    ORDER BY n.name
                """
                
                result = session.run(query)
                
                # Filter results in Python to avoid Cypher escaping issues
                matching_records = []
                for record in result:
                    name_lower = record['name'].lower() if record['name'] else ""
                    for term in search_terms:
                        if term.lower() in name_lower:
                            matching_records.append(record)
                            break
                    if len(matching_records) >= 5:
                        break
                
                result = matching_records
                
                found = False
                for record in result:
                    found = True
                    found_count += 1
                    labels_str = ', '.join([l for l in record['labels'] if l not in ['Entity', 'Attraction']])
                    city_str = f" | City: {record['city']}" if record['city'] else ""
                    loc_str = f" | Location: {record['lat']}, {record['lon']}" if record['lat'] else ""
                    hours_str = f" | Hours: {record['hours']}" if record['hours'] else ""
                    website_str = f" | Website: {record['website']}" if record['website'] else ""
                    
                    print(f"  ✓ {record['name']}")
                    print(f"    Type: {labels_str}{city_str}{loc_str}{hours_str}{website_str}")
                
                if not found:
                    not_found.append(attraction_name)
                    print(f"  ✗ Not found in database")
            
            # Summary
            print(f"\n\n{'='*80}")
            print("SUMMARY")
            print(f"{'='*80}")
            print(f"✓ Found: {found_count} attractions")
            print(f"✗ Not found: {len(not_found)} attractions")
            
            if not_found:
                print(f"\nMissing attractions:")
                for name in not_found:
                    print(f"  - {name}")
            
            # Check total database stats
            result = session.run("MATCH (n) RETURN count(n) as count")
            total = result.single()['count']
            print(f"\nTotal nodes in database: {total:,}")
            
            # Check by category
            print(f"\n{'='*80}")
            print("Database by Category:")
            print(f"{'='*80}")
            
            categories = {
                "Museums": "Museum",
                "Parks": "Park",
                "Monuments": "Monument",
                "Memorials": "Memorial",
                "Viewpoints": "Viewpoint",
                "Artworks": "Artwork",
                "Restaurants": "Restaurant",
                "Hotels": "Hotel",
                "Theatres": "Theatre",
                "Galleries": "Gallery"
            }
            
            for cat_name, label in categories.items():
                result = session.run(f"""
                    MATCH (n:{label})
                    WHERE n.name IS NOT NULL
                    RETURN count(n) as count
                """)
                count = result.single()['count']
                if count > 0:
                    print(f"  {cat_name}: {count:,}")
            
            return True
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        driver.close()

if __name__ == '__main__':
    check_attractions()

