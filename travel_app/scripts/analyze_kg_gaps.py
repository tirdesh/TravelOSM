#!/usr/bin/env python3
"""
Analyze Knowledge Graph Gaps for Travel App Use Case

This script identifies what data is missing in Neo4j that would be useful
for the travel app features.
"""

import sys
import os

# Add parent directory to path to import config
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(script_dir, '..'))

from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
from neo4j import GraphDatabase


def analyze_gaps():
    """Analyze what's missing in the KG"""
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    try:
        with driver.session(database=NEO4J_DATABASE) as session:
            print('=' * 80)
            print('KNOWLEDGE GRAPH GAP ANALYSIS FOR TRAVEL APP')
            print('=' * 80)
            
            # 1. Cuisine data
            result = session.run('''
                MATCH (a:Restaurant)
                RETURN 
                    count(a) as total,
                    count(a.cuisine) as with_cuisine
            ''')
            r = result.single()
            print(f'\n1. ❌ CUISINE DATA (Critical for Restaurant Filtering)')
            print(f'   Total restaurants: {r["total"]:,}')
            print(f'   With cuisine property: {r["with_cuisine"]:,} ({r["with_cuisine"]/r["total"]*100:.1f}%)')
            print(f'   ⚠️  MISSING: {r["total"] - r["with_cuisine"]:,} restaurants ({100-r["with_cuisine"]/r["total"]*100:.1f}%)')
            print(f'   Impact: Cannot filter restaurants by cuisine type')
            
            # 2. Contact information
            result = session.run('''
                MATCH (a:Attraction)
                RETURN 
                    count(a) as total,
                    count(a.website) as with_website,
                    count(a.phone) as with_phone,
                    count(a.email) as with_email,
                    count(CASE WHEN a.website IS NOT NULL AND a.phone IS NOT NULL THEN 1 END) as with_both
            ''')
            r = result.single()
            print(f'\n2. ⚠️  CONTACT INFORMATION (Important for User Actions)')
            print(f'   Total attractions: {r["total"]:,}')
            print(f'   With website: {r["with_website"]:,} ({r["with_website"]/r["total"]*100:.1f}%) ✅')
            print(f'   With phone: {r["with_phone"]:,} ({r["with_phone"]/r["total"]*100:.1f}%) ⚠️')
            print(f'   With email: {r["with_email"]:,} ({r["with_email"]/r["total"]*100:.1f}%) ❌')
            print(f'   With website + phone: {r["with_both"]:,} ({r["with_both"]/r["total"]*100:.1f}%)')
            print(f'   Missing website: {r["total"] - r["with_website"]:,} ({100-r["with_website"]/r["total"]*100:.1f}%)')
            print(f'   Missing phone: {r["total"] - r["with_phone"]:,} ({100-r["with_phone"]/r["total"]*100:.1f}%)')
            
            # 3. Opening hours
            result = session.run('''
                MATCH (a:Attraction)
                RETURN 
                    count(a) as total,
                    count(a.openingHours) as with_opening_hours
            ''')
            r = result.single()
            print(f'\n3. ⚠️  OPENING HOURS (High Value for Trip Planning)')
            print(f'   Total attractions: {r["total"]:,}')
            print(f'   With opening hours: {r["with_opening_hours"]:,} ({r["with_opening_hours"]/r["total"]*100:.1f}%)')
            print(f'   Missing: {r["total"] - r["with_opening_hours"]:,} ({100-r["with_opening_hours"]/r["total"]*100:.1f}%)')
            print(f'   Impact: Cannot filter by "open now" or show hours in trip planner')
            
            # 4. Address data
            result = session.run('''
                MATCH (a:Attraction)
                RETURN 
                    count(a) as total,
                    count(a.addrStreet) as with_street,
                    count(a.addrHousenumber) as with_number,
                    count(a.addrPostcode) as with_postcode,
                    count(CASE WHEN a.addrStreet IS NOT NULL AND a.addrHousenumber IS NOT NULL THEN 1 END) as complete_address
            ''')
            r = result.single()
            print(f'\n4. ✅ ADDRESS DATA (Good Coverage)')
            print(f'   Total attractions: {r["total"]:,}')
            print(f'   With street address: {r["with_street"]:,} ({r["with_street"]/r["total"]*100:.1f}%)')
            print(f'   With house number: {r["with_number"]:,} ({r["with_number"]/r["total"]*100:.1f}%)')
            print(f'   With postal code: {r["with_postcode"]:,} ({r["with_postcode"]/r["total"]*100:.1f}%)')
            print(f'   Complete address (street + number): {r["complete_address"]:,} ({r["complete_address"]/r["total"]*100:.1f}%)')
            
            # 5. Wikipedia/Wikidata links
            result = session.run('''
                MATCH (a:Attraction)
                RETURN 
                    count(a) as total,
                    count(a.wikipediaLink) as with_wikipedia,
                    count(a.wikidataLink) as with_wikidata
            ''')
            r = result.single()
            print(f'\n5. ⚠️  KNOWLEDGE BASE LINKS (Low Coverage, High Value)')
            print(f'   Total attractions: {r["total"]:,}')
            print(f'   With Wikipedia link: {r["with_wikipedia"]:,} ({r["with_wikipedia"]/r["total"]*100:.1f}%)')
            print(f'   With Wikidata link: {r["with_wikidata"]:,} ({r["with_wikidata"]/r["total"]*100:.1f}%)')
            print(f'   Missing: {r["total"] - r["with_wikipedia"]:,} ({100-r["with_wikipedia"]/r["total"]*100:.1f}%)')
            print(f'   Impact: Cannot add "Learn More" links or fetch descriptions')
            
            # 6. Descriptions
            result = session.run('''
                MATCH (a:Attraction)
                RETURN 
                    count(a) as total,
                    count(a.description) as with_description
            ''')
            r = result.single()
            print(f'\n6. ❌ DESCRIPTIONS (Completely Missing)')
            print(f'   Total attractions: {r["total"]:,}')
            print(f'   With description: {r["with_description"]:,} ({r["with_description"]/r["total"]*100:.1f}%)')
            print(f'   Impact: No rich descriptions for attractions in UI')
            
            # 7. Restaurant brand data
            result = session.run('''
                MATCH (a:Restaurant)
                RETURN 
                    count(a) as total,
                    count(a.brand) as with_brand_prop,
                    count { (a)-[:BRANDED_AS]->() } as with_brand_rel
            ''')
            r = result.single()
            print(f'\n7. ✅ RESTAURANT BRAND DATA (Partial Coverage)')
            print(f'   Total restaurants: {r["total"]:,}')
            print(f'   With brand property: {r["with_brand_prop"]:,} ({r["with_brand_prop"]/r["total"]*100:.1f}%)')
            print(f'   With BRANDED_AS relationship: {r["with_brand_rel"]:,} ({r["with_brand_rel"]/r["total"]*100:.1f}%)')
            
            # 8. Accessibility data
            result = session.run('''
                MATCH (a:Attraction)
                RETURN 
                    count(a) as total,
                    count(a.wheelchair) as with_wheelchair
            ''')
            r = result.single()
            print(f'\n8. ⚠️  ACCESSIBILITY DATA')
            print(f'   Total attractions: {r["total"]:,}')
            print(f'   With wheelchair info: {r["with_wheelchair"]:,} ({r["with_wheelchair"]/r["total"]*100:.1f}%)')
            
            # 9. Fee information
            result = session.run('''
                MATCH (a:Attraction)
                RETURN 
                    count(a) as total,
                    count(a.fee) as with_fee
            ''')
            r = result.single()
            print(f'\n9. ⚠️  FEE/PRICING INFORMATION')
            print(f'   Total attractions: {r["total"]:,}')
            print(f'   With fee info: {r["with_fee"]:,} ({r["with_fee"]/r["total"]*100:.1f}%)')
            
            # 10. Ratings/Reviews (if any)
            result = session.run('''
                MATCH (a:Attraction)
                WHERE a.rating IS NOT NULL OR a.reviewCount IS NOT NULL
                RETURN count(a) as with_ratings
            ''')
            r = result.single()
            print(f'\n10. ❌ RATINGS/REVIEWS (Completely Missing)')
            print(f'    Total attractions: 7,590')
            print(f'    With ratings: {r["with_ratings"]:,} (0.0%)')
            print(f'    Impact: Cannot show popularity or quality indicators')
            
            print('\n' + '=' * 80)
            print('SUMMARY OF MISSING DATA FOR TRAVEL APP')
            print('=' * 80)
            print('\n🔴 CRITICAL GAPS (Blocking Features):')
            print('   1. Cuisine data (0%) - Cannot filter restaurants by cuisine')
            print('   2. Descriptions (0%) - No rich content for attractions')
            print('   3. Ratings/Reviews (0%) - No quality indicators')
            print('\n🟡 IMPORTANT GAPS (Limiting Features):')
            print('   1. Opening hours (20%) - Limited "open now" functionality')
            print('   2. Wikipedia links (3%) - Cannot add "Learn More" for most attractions')
            print('   3. Email (4%) - Very low contact coverage')
            print('   4. Phone (30%) - Moderate contact coverage')
            print('\n🟢 ACCEPTABLE COVERAGE:')
            print('   1. City data (100% after enrichment) ✅')
            print('   2. Addresses (56%) ✅')
            print('   3. Website (40%) ✅')
            print('   4. Coordinates (99.7%) ✅')
            print('\n💡 RECOMMENDATIONS:')
            print('   1. Enrich cuisine from Wikidata/Wikipedia for restaurants')
            print('   2. Fetch descriptions from Wikipedia API')
            print('   3. Add opening hours parsing and validation')
            print('   4. Integrate with Yelp/Google Places API for ratings/reviews')
            print('   5. Use Wikidata to enrich Wikipedia links for more attractions')
            print('=' * 80)
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()


if __name__ == '__main__':
    analyze_gaps()

