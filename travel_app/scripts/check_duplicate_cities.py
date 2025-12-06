#!/usr/bin/env python3
"""
Enhanced check for duplicate city names in Neo4j
Finds case variations, whitespace issues, state suffixes, and similar names
"""
from neo4j import GraphDatabase
import sys
import os
import re
from pathlib import Path
from collections import defaultdict
from difflib import SequenceMatcher

# Load config
script_dir = os.path.dirname(os.path.abspath(__file__))
config_path = os.path.join(script_dir, '..', 'config', 'neo4j_config.py')

uri = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
user = os.getenv("NEO4J_USER", "neo4j")
password = os.getenv("NEO4J_PASSWORD", "")
database = os.getenv("NEO4J_DATABASE", "neo4j")

if os.path.exists(config_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("neo4j_config", config_path)
    neo4j_config = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(neo4j_config)
    uri = getattr(neo4j_config, 'NEO4J_URI', uri)
    user = getattr(neo4j_config, 'NEO4J_USER', user)
    password = getattr(neo4j_config, 'NEO4J_PASSWORD', password) or password
    database = getattr(neo4j_config, 'NEO4J_DATABASE', database)

def similarity(a, b):
    """Calculate similarity ratio between two strings"""
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()

def normalize_city_name(city):
    """Normalize city name for comparison"""
    if not city:
        return ""
    # Remove common suffixes/prefixes
    city = city.strip()
    # Remove state abbreviations and common suffixes
    city = re.sub(r',\s*(MA|Massachusetts|Mass|MA\.|Mass\.)', '', city, flags=re.IGNORECASE)
    city = re.sub(r'\s+(MA|Massachusetts|Mass)$', '', city, flags=re.IGNORECASE)
    city = city.strip()
    return city.lower()

def check_duplicates():
    """Comprehensive check for duplicate city names"""
    if not password:
        print("Error: Neo4j password not set. Please set NEO4J_PASSWORD or configure in config/neo4j_config.py")
        return
    
    driver = GraphDatabase.driver(uri, auth=(user, password))
    
    print("="*80)
    print("COMPREHENSIVE CITY DUPLICATE ANALYSIS")
    print("="*80)
    
    try:
        with driver.session(database=database) as session:
            # Test connection
            session.run("RETURN 1")
            print("✓ Connected to Neo4j\n")
            
            # 1. Check for case/whitespace variations
            print("1. Checking for case/whitespace variations...")
            print("-"*80)
            result = session.run("""
                MATCH (n)
                WHERE n.city IS NOT NULL
                WITH toLower(trim(n.city)) as normalized, 
                     collect(DISTINCT n.city) as variants, 
                     count(*) as count
                WHERE size(variants) > 1
                RETURN normalized, variants, count
                ORDER BY count DESC
            """)
            
            case_duplicates = list(result)
            
            if case_duplicates:
                print(f"Found {len(case_duplicates)} city names with case/whitespace variations:\n")
                for i, record in enumerate(case_duplicates[:20], 1):  # Show top 20
                    print(f"  {i}. Normalized: '{record['normalized']}'")
                    print(f"     Variants: {record['variants']}")
                    print(f"     Total entities: {record['count']:,}")
                    print()
                if len(case_duplicates) > 20:
                    print(f"     ... and {len(case_duplicates) - 20} more\n")
            else:
                print("✓ No case/whitespace variations found\n")
            
            # 2. Get all cities with counts
            print("2. Analyzing all city names...")
            print("-"*80)
            result = session.run("""
                MATCH (n)
                WHERE n.city IS NOT NULL
                RETURN DISTINCT n.city as city, count(*) as count
                ORDER BY count DESC
            """)
            
            all_cities = [(record['city'], record['count']) for record in result]
            
            # 3. Find cities with state suffixes or similar patterns
            print("\n3. Checking for cities with state/region suffixes...")
            print("-"*80)
            state_suffix_pattern = re.compile(r',\s*(MA|Massachusetts|Mass|MA\.|Mass\.|MA\s*$)', re.IGNORECASE)
            
            state_duplicates = defaultdict(list)
            for city, count in all_cities:
                normalized = normalize_city_name(city)
                if normalized:
                    state_duplicates[normalized].append((city, count))
            
            state_duplicates = {k: v for k, v in state_duplicates.items() if len(v) > 1}
            
            if state_duplicates:
                print(f"Found {len(state_duplicates)} city names with state suffix variations:\n")
                for i, (normalized, variants) in enumerate(sorted(state_duplicates.items(), 
                                                                   key=lambda x: sum(c[1] for c in x[1]), 
                                                                   reverse=True)[:20], 1):
                    total = sum(c[1] for c in variants)
                    print(f"  {i}. Base name: '{normalized}'")
                    print(f"     Variants: {[v[0] for v in variants]}")
                    print(f"     Total entities: {total:,}")
                    print()
                if len(state_duplicates) > 20:
                    print(f"     ... and {len(state_duplicates) - 20} more\n")
            else:
                print("✓ No state suffix variations found\n")
            
            # 4. Find similar city names (fuzzy matching)
            print("4. Checking for similar city names (fuzzy matching)...")
            print("-"*80)
            print("   (This may take a moment for large datasets)\n")
            
            # Normalize all cities
            normalized_map = defaultdict(list)
            for city, count in all_cities:
                normalized = normalize_city_name(city)
                if normalized and len(normalized) > 2:  # Skip very short names
                    normalized_map[normalized].append((city, count))
            
            # Find similar names
            similar_groups = []
            normalized_list = list(normalized_map.keys())
            
            for i, norm1 in enumerate(normalized_list):
                for norm2 in normalized_list[i+1:]:
                    # Skip if already grouped
                    if any(norm1 in group or norm2 in group for group in similar_groups):
                        continue
                    
                    # Check similarity
                    if similarity(norm1, norm2) > 0.85 and norm1 != norm2:
                        # Check if they're actually similar (not just short strings)
                        if len(norm1) > 3 and len(norm2) > 3:
                            # Group them
                            found_group = False
                            for group in similar_groups:
                                if norm1 in group or norm2 in group:
                                    group.add(norm1)
                                    group.add(norm2)
                                    found_group = True
                                    break
                            if not found_group:
                                similar_groups.append({norm1, norm2})
            
            if similar_groups:
                print(f"Found {len(similar_groups)} groups of similar city names:\n")
                for i, group in enumerate(similar_groups[:15], 1):  # Show top 15
                    all_variants = []
                    total_count = 0
                    for norm in group:
                        for city, count in normalized_map[norm]:
                            all_variants.append((city, count))
                            total_count += count
                    
                    print(f"  {i}. Similar names:")
                    for city, count in sorted(all_variants, key=lambda x: x[1], reverse=True):
                        print(f"       - '{city}' ({count:,} entities)")
                    print(f"     Total: {total_count:,} entities\n")
                if len(similar_groups) > 15:
                    print(f"     ... and {len(similar_groups) - 15} more groups\n")
            else:
                print("✓ No similar city names found\n")
            
            # 5. Overall statistics
            print("5. Overall Statistics:")
            print("-"*80)
            
            result = session.run("""
                MATCH (n)
                WHERE n.city IS NOT NULL
                RETURN count(DISTINCT n.city) as unique_cities,
                       count(DISTINCT toLower(trim(n.city))) as normalized_cities,
                       count(*) as total_entities
            """)
            stats = result.single()
            
            print(f"Total entities with city data: {stats['total_entities']:,}")
            print(f"Unique city names (exact match): {stats['unique_cities']:,}")
            print(f"Unique city names (normalized): {stats['normalized_cities']:,}")
            print(f"Case/whitespace duplicates: {stats['unique_cities'] - stats['normalized_cities']}")
            
            # Calculate potential duplicates
            potential_duplicates = len(case_duplicates) + len(state_duplicates)
            print(f"\nTotal duplicate groups found: {potential_duplicates}")
            
            # 6. Top cities
            print("\n6. Top 30 Cities by Entity Count:")
            print("-"*80)
            for i, (city, count) in enumerate(all_cities[:30], 1):
                print(f"  {i:2}. {city:<40} {count:>8,} entities")
            
            # Summary
            print("\n" + "="*80)
            print("SUMMARY")
            print("="*80)
            
            total_duplicate_entities = 0
            if case_duplicates:
                total_duplicate_entities += sum(r['count'] for r in case_duplicates)
            if state_duplicates:
                for variants in state_duplicates.values():
                    total_duplicate_entities += sum(c[1] for c in variants)
            
            print(f"Case/whitespace variations: {len(case_duplicates)} groups")
            print(f"State suffix variations: {len(state_duplicates)} groups")
            print(f"Similar name groups: {len(similar_groups)} groups")
            print(f"Estimated entities affected: {total_duplicate_entities:,}")
            
            if case_duplicates or state_duplicates or similar_groups:
                print("\n⚠️  Duplicates found! Consider normalizing city names.")
                print("\nRecommendations:")
                print("  1. Normalize case/whitespace variations")
                print("  2. Remove state suffixes (keep base city name)")
                print("  3. Review similar names manually")
            else:
                print("\n✓ No significant duplicates found - city names are clean!")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()

if __name__ == "__main__":
    check_duplicates()
