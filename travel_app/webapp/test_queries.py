#!/usr/bin/env python3
"""
Test Neo4j Queries - Validate Data and Query Functionality
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from utils.neo4j_utils import (
    Neo4jConnection, get_total_stats, get_cities, 
    get_attraction_types, search_attractions, 
    get_city_statistics, execute_cypher
)

def test_basic_queries():
    """Test basic database connectivity and queries"""
    print("=" * 80)
    print("TESTING BASIC DATABASE QUERIES")
    print("=" * 80)
    
    # Test 1: Total stats
    print("\n1. Testing get_total_stats()...")
    try:
        stats = get_total_stats()
        print(f"   ✅ Total nodes: {stats['total_nodes']:,}")
        print(f"   ✅ Total attractions: {stats['total_attractions']:,}")
        print(f"   ✅ Total cities: {stats['total_cities']:,}")
        print(f"   ✅ Total relationships: {stats['total_relationships']:,}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False
    
    # Test 2: Get cities
    print("\n2. Testing get_cities()...")
    try:
        cities = get_cities()
        print(f"   ✅ Found {len(cities)} cities")
        if cities:
            print(f"   Sample cities: {[c['name'] for c in cities[:5]]}")
            print(f"   Top city: {cities[0]['name']} ({cities[0]['attraction_count']} attractions)")
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False
    
    # Test 3: Get attraction types
    print("\n3. Testing get_attraction_types()...")
    try:
        types = get_attraction_types()
        print(f"   ✅ Found {len(types)} attraction types")
        if types:
            print(f"   Sample types: {types[:10]}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False
    
    # Test 4: Search without filters
    print("\n4. Testing search_attractions() - No filters...")
    try:
        results = search_attractions(limit=5)
        print(f"   ✅ Found {len(results)} attractions")
        if results:
            print(f"   Sample results:")
            for i, r in enumerate(results[:3], 1):
                print(f"      {i}. {r.get('name', 'Unknown')} ({r.get('type', 'N/A')}) in {r.get('city', 'Unknown')}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False
    
    # Test 5: Search with city filter
    print("\n5. Testing search_attractions() - City filter (Boston)...")
    try:
        results = search_attractions(city="Boston", limit=5)
        print(f"   ✅ Found {len(results)} attractions in Boston")
        if results:
            print(f"   Sample results:")
            for i, r in enumerate(results[:3], 1):
                print(f"      {i}. {r.get('name', 'Unknown')} ({r.get('type', 'N/A')})")
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False
    
    # Test 6: Search with type filter
    print("\n6. Testing search_attractions() - Type filter (Restaurant)...")
    try:
        results = search_attractions(attraction_type="Restaurant", limit=5)
        print(f"   ✅ Found {len(results)} restaurants")
        if results:
            print(f"   Sample results:")
            for i, r in enumerate(results[:3], 1):
                print(f"      {i}. {r.get('name', 'Unknown')} in {r.get('city', 'Unknown')}")
                if r.get('cuisine'):
                    print(f"         Cuisine: {r['cuisine']}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False
    
    # Test 7: Search with city + type
    print("\n7. Testing search_attractions() - City + Type (Boston, Museum)...")
    try:
        results = search_attractions(city="Boston", attraction_type="Museum", limit=5)
        print(f"   ✅ Found {len(results)} museums in Boston")
        if results:
            print(f"   Sample results:")
            for i, r in enumerate(results[:3], 1):
                print(f"      {i}. {r.get('name', 'Unknown')}")
                if r.get('website'):
                    print(f"         Website: {r['website']}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False
    
    # Test 8: City statistics
    print("\n8. Testing get_city_statistics() - Boston...")
    try:
        stats = get_city_statistics("Boston")
        print(f"   ✅ Boston statistics:")
        print(f"      Total attractions: {stats['total_attractions']}")
        print(f"      Types: {len(stats['type_breakdown'])}")
        print(f"      Top types: {list(stats['type_breakdown'].items())[:5]}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False
    
    return True

def test_raw_cypher_queries():
    """Test raw Cypher queries to see actual data structure"""
    print("\n" + "=" * 80)
    print("TESTING RAW CYPHER QUERIES")
    print("=" * 80)
    
    queries = [
        {
            "name": "Sample Attractions with all properties",
            "query": """
                MATCH (a:Attraction)
                WHERE a.name IS NOT NULL
                RETURN a.name as name, labels(a) as types, a.city as city,
                       a.latitude as lat, a.longitude as lon,
                       a.cuisine as cuisine, a.phone as phone, a.website as website
                LIMIT 5
            """
        },
        {
            "name": "Attractions with LOCATED_IN relationship",
            "query": """
                MATCH (a:Attraction)-[:LOCATED_IN]->(c:City)
                RETURN a.name as name, c.name as city, labels(a) as types
                LIMIT 5
            """
        },
        {
            "name": "Attractions using city property",
            "query": """
                MATCH (a:Attraction)
                WHERE a.city = 'Boston' AND a.name IS NOT NULL
                RETURN a.name as name, labels(a) as types, a.city as city
                LIMIT 5
            """
        },
        {
            "name": "Restaurants with cuisine",
            "query": """
                MATCH (a:Restaurant)
                WHERE a.cuisine IS NOT NULL AND a.city = 'Boston'
                RETURN a.name as name, a.cuisine as cuisine, a.city as city
                LIMIT 5
            """
        },
        {
            "name": "Museums with contact info",
            "query": """
                MATCH (a:Museum)
                WHERE a.name IS NOT NULL
                RETURN a.name as name, a.website as website, 
                       a.phone as phone, a.email as email, a.city as city
                LIMIT 5
            """
        },
        {
            "name": "Top cities by actual attraction count",
            "query": """
                MATCH (a:Attraction)
                WHERE a.city IS NOT NULL
                RETURN a.city as city, count(*) as count
                ORDER BY count DESC
                LIMIT 10
            """
        }
    ]
    
    for i, test in enumerate(queries, 1):
        print(f"\n{i}. {test['name']}...")
        try:
            results = execute_cypher(test['query'])
            print(f"   ✅ Found {len(results)} results")
            if results:
                print(f"   Sample:")
                for r in results[:2]:
                    # Print first few key-value pairs
                    items = list(r.items())[:5]
                    print(f"      {dict(items)}")
        except Exception as e:
            print(f"   ❌ Error: {e}")
            import traceback
            traceback.print_exc()

def test_relationship_queries():
    """Test relationship queries"""
    print("\n" + "=" * 80)
    print("TESTING RELATIONSHIP QUERIES")
    print("=" * 80)
    
    queries = [
        {
            "name": "OPERATED_BY relationships",
            "query": """
                MATCH (a:Attraction)-[:OPERATED_BY]->(o:Operator)
                RETURN o.name as operator, count(a) as locations, 
                       collect(DISTINCT a.city)[0..3] as cities
                ORDER BY locations DESC
                LIMIT 5
            """
        },
        {
            "name": "BRANDED_AS relationships",
            "query": """
                MATCH (a:Attraction)-[:BRANDED_AS]->(b:Brand)
                RETURN b.name as brand, count(a) as locations,
                       collect(DISTINCT a.city)[0..3] as cities
                ORDER BY locations DESC
                LIMIT 5
            """
        },
        {
            "name": "City hierarchy (LOCATED_IN -> IN_STATE -> IN_COUNTRY)",
            "query": """
                MATCH (a:Attraction)-[:LOCATED_IN]->(c:City)-[:IN_STATE]->(s:State)-[:IN_COUNTRY]->(co:Country)
                RETURN c.name as city, s.name as state, co.name as country, count(a) as attractions
                ORDER BY attractions DESC
                LIMIT 5
            """
        }
    ]
    
    for i, test in enumerate(queries, 1):
        print(f"\n{i}. {test['name']}...")
        try:
            results = execute_cypher(test['query'])
            print(f"   ✅ Found {len(results)} results")
            if results:
                for r in results:
                    print(f"      {r}")
        except Exception as e:
            print(f"   ❌ Error: {e}")

def analyze_data_quality():
    """Analyze data quality and completeness"""
    print("\n" + "=" * 80)
    print("DATA QUALITY ANALYSIS")
    print("=" * 80)
    
    queries = [
        {
            "name": "Attractions with coordinates",
            "query": """
                MATCH (a:Attraction)
                RETURN 
                    count(a) as total,
                    count(a.latitude) as with_lat,
                    count(a.longitude) as with_lon,
                    count(a.city) as with_city,
                    count(a.name) as with_name
            """
        },
        {
            "name": "Attractions with contact info",
            "query": """
                MATCH (a:Attraction)
                RETURN 
                    count(a) as total,
                    count(a.phone) as with_phone,
                    count(a.email) as with_email,
                    count(a.website) as with_website
            """
        },
        {
            "name": "LOCATED_IN vs city property comparison",
            "query": """
                MATCH (a:Attraction)
                OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:City)
                RETURN 
                    count(a) as total,
                    count(c) as with_relationship,
                    count(CASE WHEN a.city IS NOT NULL THEN 1 END) as with_property
            """
        },
        {
            "name": "Most common attraction types",
            "query": """
                MATCH (a:Attraction)
                UNWIND labels(a) as label
                WITH label
                WHERE label <> 'Entity' AND label <> 'Attraction'
                RETURN label, count(*) as count
                ORDER BY count DESC
                LIMIT 10
            """
        }
    ]
    
    for i, test in enumerate(queries, 1):
        print(f"\n{i}. {test['name']}...")
        try:
            results = execute_cypher(test['query'])
            if results:
                for r in results:
                    print(f"   {r}")
        except Exception as e:
            print(f"   ❌ Error: {e}")

def main():
    """Run all tests"""
    print("\n🔍 Starting Neo4j Query Validation Tests\n")
    
    # Test basic queries
    basic_ok = test_basic_queries()
    
    if basic_ok:
        # Test raw Cypher
        test_raw_cypher_queries()
        
        # Test relationships
        test_relationship_queries()
        
        # Analyze data quality
        analyze_data_quality()
        
        print("\n" + "=" * 80)
        print("✅ TESTING COMPLETE")
        print("=" * 80)
    else:
        print("\n❌ Basic tests failed. Fix database connection first.")
    
    # Cleanup
    Neo4jConnection.close()

if __name__ == '__main__':
    main()

