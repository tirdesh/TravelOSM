#!/usr/bin/env python3
"""
Deep Database Exploration
Find useful queries and patterns
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from utils.neo4j_utils import Neo4jConnection, execute_cypher

def explore_node_types():
    """Find all node types and their counts"""
    print("=" * 80)
    print("NODE TYPES EXPLORATION")
    print("=" * 80)
    
    query = """
    CALL db.labels()
    YIELD label
    CALL apoc.cypher.run('MATCH (n:' + label + ') RETURN count(n) as count', {})
    YIELD value
    RETURN label, value.count as count
    ORDER BY count DESC
    """
    
    # Alternative without APOC
    query2 = """
    MATCH (n)
    RETURN labels(n) as labels, count(*) as count
    ORDER BY count DESC
    LIMIT 50
    """
    
    try:
        results = execute_cypher(query2)
        print("\nTop node types by count:")
        for r in results[:20]:
            labels = r['labels']
            label_str = ', '.join([l for l in labels if l not in ['Entity']])
            print(f"  {label_str:50} {r['count']:>8,}")
    except Exception as e:
        print(f"Error: {e}")

def explore_relationship_types():
    """Find all relationship types"""
    print("\n" + "=" * 80)
    print("RELATIONSHIP TYPES EXPLORATION")
    print("=" * 80)
    
    query = """
    MATCH ()-[r]->()
    RETURN type(r) as rel_type, count(*) as count
    ORDER BY count DESC
    """
    
    results = execute_cypher(query)
    print("\nAll relationship types:")
    for r in results:
        print(f"  {r['rel_type']:30} {r['count']:>8,}")

def explore_properties():
    """Find useful properties across different node types"""
    print("\n" + "=" * 80)
    print("PROPERTY EXPLORATION")
    print("=" * 80)
    
    queries = [
        ("Restaurant properties", """
            MATCH (a:Restaurant)
            RETURN keys(a) as props
            LIMIT 100
        """),
        ("Museum properties", """
            MATCH (a:Museum)
            RETURN keys(a) as props
            LIMIT 100
        """),
        ("Hotel properties", """
            MATCH (a:TourismHotel)
            RETURN keys(a) as props
            LIMIT 100
        """)
    ]
    
    for name, query in queries:
        print(f"\n{name}:")
        try:
            results = execute_cypher(query)
            all_props = set()
            for r in results:
                all_props.update(r['props'])
            print(f"  Properties found: {sorted(list(all_props))[:20]}")
        except Exception as e:
            print(f"  Error: {e}")

def find_interesting_patterns():
    """Find interesting data patterns"""
    print("\n" + "=" * 80)
    print("INTERESTING PATTERNS")
    print("=" * 80)
    
    patterns = [
        ("Attractions with Wikipedia links", """
            MATCH (a:Attraction)
            WHERE a.wikipediaLink IS NOT NULL OR a.wikipedia IS NOT NULL
            RETURN count(*) as count
        """),
        ("Attractions with Wikidata links", """
            MATCH (a:Attraction)
            WHERE a.wikidataLink IS NOT NULL OR a.wikidata IS NOT NULL
            RETURN count(*) as count
        """),
        ("Attractions with opening hours", """
            MATCH (a:Attraction)
            WHERE a.openingHours IS NOT NULL
            RETURN count(*) as count
        """),
        ("Restaurants with brands (by property)", """
            MATCH (a:Restaurant)
            WHERE a.brand IS NOT NULL
            RETURN count(*) as count
        """),
        ("Attractions with addresses", """
            MATCH (a:Attraction)
            WHERE a.addrStreet IS NOT NULL OR a.addrHousenumber IS NOT NULL
            RETURN count(*) as count
        """),
        ("Hotels with ratings/reviews", """
            MATCH (a:TourismHotel)
            WHERE a.stars IS NOT NULL OR a.rating IS NOT NULL
            RETURN count(*) as count
        """)
    ]
    
    for name, query in patterns:
        try:
            results = execute_cypher(query)
            if results:
                print(f"\n{name}: {results[0].get('count', 0):,}")
        except Exception as e:
            print(f"\n{name}: Error - {e}")

def find_useful_aggregations():
    """Find useful aggregation queries"""
    print("\n" + "=" * 80)
    print("USEFUL AGGREGATION QUERIES")
    print("=" * 80)
    
    aggregations = [
        ("Top brands by location count", """
            MATCH (a:Attraction)
            WHERE a.brand IS NOT NULL
            RETURN a.brand as brand, count(*) as locations,
                   collect(DISTINCT a.city)[0..5] as cities
            ORDER BY locations DESC
            LIMIT 10
        """),
        ("Cities with most museums", """
            MATCH (a:Museum)
            WHERE a.city IS NOT NULL
            RETURN a.city as city, count(*) as museum_count
            ORDER BY museum_count DESC
            LIMIT 10
        """),
        ("Attractions by state", """
            MATCH (a:Attraction)
            WHERE a.state IS NOT NULL
            RETURN a.state as state, count(*) as count
            ORDER BY count DESC
            LIMIT 10
        """),
        ("Restaurants by city (property)", """
            MATCH (a:Restaurant)
            WHERE a.city IS NOT NULL
            RETURN a.city as city, count(*) as restaurant_count
            ORDER BY restaurant_count DESC
            LIMIT 10
        """),
        ("Top operators by location count", """
            MATCH (a:Attraction)-[:OPERATED_BY]->(o:Operator)
            RETURN o.name as operator, count(a) as locations
            ORDER BY locations DESC
            LIMIT 10
        """),
        ("Attractions with most properties (data richness)", """
            MATCH (a:Attraction)
            WHERE a.name IS NOT NULL
            RETURN a.name as name, size(keys(a)) as prop_count,
                   a.website, a.phone, a.city
            ORDER BY prop_count DESC
            LIMIT 10
        """)
    ]
    
    for name, query in aggregations:
        print(f"\n{name}:")
        try:
            results = execute_cypher(query)
            for r in results[:5]:
                print(f"  {r}")
        except Exception as e:
            print(f"  Error: {e}")

def explore_spatial_data():
    """Explore spatial/geographic patterns"""
    print("\n" + "=" * 80)
    print("SPATIAL DATA EXPLORATION")
    print("=" * 80)
    
    queries = [
        ("Attractions by latitude range (north-south)", """
            MATCH (a:Attraction)
            WHERE a.latitude IS NOT NULL
            RETURN 
                floor(a.latitude) as lat_range,
                count(*) as count
            ORDER BY lat_range DESC
            LIMIT 10
        """),
        ("Attractions by longitude range (east-west)", """
            MATCH (a:Attraction)
            WHERE a.longitude IS NOT NULL
            RETURN 
                floor(a.longitude) as lon_range,
                count(*) as count
            ORDER BY lon_range DESC
            LIMIT 10
        """),
        ("Cities with coordinates", """
            MATCH (c:City)
            WHERE c.latitude IS NOT NULL AND c.longitude IS NOT NULL
            RETURN count(*) as count
        """)
    ]
    
    for name, query in queries:
        print(f"\n{name}:")
        try:
            results = execute_cypher(query)
            for r in results[:5]:
                print(f"  {r}")
        except Exception as e:
            print(f"  Error: {e}")

def explore_network_patterns():
    """Explore network/relationship patterns"""
    print("\n" + "=" * 80)
    print("NETWORK PATTERNS")
    print("=" * 80)
    
    queries = [
        ("Attractions with multiple relationships", """
            MATCH (a:Attraction)
            WHERE a.name IS NOT NULL
            OPTIONAL MATCH (a)-[:OPERATED_BY]->(o:Operator)
            OPTIONAL MATCH (a)-[:BRANDED_AS]->(b:Brand)
            OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:City)
            WITH a, 
                 count(DISTINCT o) as operators,
                 count(DISTINCT b) as brands,
                 count(DISTINCT c) as cities
            WHERE operators > 0 OR brands > 0 OR cities > 0
            RETURN a.name as name,
                   operators + brands + cities as total_relationships,
                   operators, brands, cities
            ORDER BY total_relationships DESC
            LIMIT 10
        """),
        ("Cities with most brand locations", """
            MATCH (a:Attraction)-[:BRANDED_AS]->(b:Brand)
            OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:City)
            WITH COALESCE(a.city, c.name) as city, b.name as brand
            WHERE city IS NOT NULL
            RETURN city, count(DISTINCT brand) as unique_brands,
                   count(*) as total_locations
            ORDER BY unique_brands DESC
            LIMIT 10
        """)
    ]
    
    for name, query in queries:
        print(f"\n{name}:")
        try:
            results = execute_cypher(query)
            for r in results[:5]:
                print(f"  {r}")
        except Exception as e:
            print(f"  Error: {e}")

def find_unique_queries():
    """Find unique/useful query patterns"""
    print("\n" + "=" * 80)
    print("UNIQUE USEFUL QUERIES")
    print("=" * 80)
    
    queries = [
        ("Attractions near popular cities (within 50km)", """
            MATCH (city:City {name: 'Boston'})
            WHERE city.latitude IS NOT NULL AND city.longitude IS NOT NULL
            MATCH (a:Attraction)
            WHERE a.latitude IS NOT NULL AND a.longitude IS NOT NULL
            WITH city, a,
                 6371 * 2 * asin(sqrt(
                     sin(radians(city.latitude - a.latitude) / 2) ^ 2 +
                     cos(radians(a.latitude)) *
                     cos(radians(city.latitude)) *
                     sin(radians(city.longitude - a.longitude) / 2) ^ 2
                 )) AS distance
            WHERE distance <= 50
            RETURN a.name as name, a.city as city_name, distance
            ORDER BY distance ASC
            LIMIT 10
        """),
        ("Restaurants with websites and phone numbers", """
            MATCH (a:Restaurant)
            WHERE a.website IS NOT NULL AND a.phone IS NOT NULL
            RETURN count(*) as count
        """),
        ("Museums open on specific days", """
            MATCH (a:Museum)
            WHERE a.openingHours IS NOT NULL
            AND (a.openingHours CONTAINS 'Mo' OR a.openingHours CONTAINS 'Monday')
            RETURN count(*) as count
        """),
        ("Attractions with email and website", """
            MATCH (a:Attraction)
            WHERE a.email IS NOT NULL AND a.website IS NOT NULL
            RETURN count(*) as count, 
                   collect(DISTINCT labels(a))[0..3] as sample_types
        """)
    ]
    
    for name, query in queries:
        print(f"\n{name}:")
        try:
            results = execute_cypher(query)
            for r in results:
                print(f"  {r}")
        except Exception as e:
            print(f"  Error: {e}")

def main():
    """Run all explorations"""
    print("\n🔍 DEEP DATABASE EXPLORATION\n")
    
    explore_node_types()
    explore_relationship_types()
    explore_properties()
    find_interesting_patterns()
    find_useful_aggregations()
    explore_spatial_data()
    explore_network_patterns()
    find_unique_queries()
    
    print("\n" + "=" * 80)
    print("✅ EXPLORATION COMPLETE")
    print("=" * 80)
    
    Neo4jConnection.close()

if __name__ == '__main__':
    main()

