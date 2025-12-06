#!/usr/bin/env python3
"""
Fix Multiple City Relationships

This script fixes entities that have multiple LOCATED_IN relationships by:
1. Finding entities with multiple LOCATED_IN relationships
2. If entity has a city property, find the matching City node
3. Keep only the relationship to the matching City node
4. Remove other LOCATED_IN relationships (but don't delete City nodes)
"""

import sys
import os
import argparse
import re
from collections import defaultdict
from difflib import SequenceMatcher

# Add parent directory to path to import config
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(script_dir, '..'))

from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
from neo4j import GraphDatabase


class MultipleCityRelationshipFixer:
    def __init__(self, neo4j_driver, database, dry_run=False):
        self.driver = neo4j_driver
        self.database = database
        self.dry_run = dry_run
        
        # Statistics
        self.processed = 0
        self.fixed = 0
        self.failed = 0
        self.relationships_removed = 0
        
        # City normalization cache
        self.city_name_cache = {}
    
    def _normalize_state_name(self, state_name):
        """Normalize state name to standard abbreviation"""
        if not state_name:
            return None
        
        state_lower = state_name.lower().strip()
        
        # Comprehensive US state mappings
        state_mappings = {
            'alabama': 'Al', 'alaska': 'Ak', 'arizona': 'Az', 'arkansas': 'Ar',
            'california': 'Ca', 'colorado': 'Co', 'connecticut': 'Ct', 'delaware': 'De',
            'florida': 'Fl', 'georgia': 'Ga', 'hawaii': 'Hi', 'idaho': 'Id',
            'illinois': 'Il', 'indiana': 'In', 'iowa': 'Ia', 'kansas': 'Ks',
            'kentucky': 'Ky', 'louisiana': 'La', 'maine': 'Me', 'maryland': 'Md',
            'massachusetts': 'Ma', 'michigan': 'Mi', 'minnesota': 'Mn', 'mississippi': 'Ms',
            'missouri': 'Mo', 'montana': 'Mt', 'nebraska': 'Ne', 'nevada': 'Nv',
            'new hampshire': 'Nh', 'new jersey': 'Nj', 'new mexico': 'Nm', 'new york': 'Ny',
            'north carolina': 'Nc', 'north dakota': 'Nd', 'ohio': 'Oh', 'oklahoma': 'Ok',
            'oregon': 'Or', 'pennsylvania': 'Pa', 'rhode island': 'Ri', 'south carolina': 'Sc',
            'south dakota': 'Sd', 'tennessee': 'Tn', 'texas': 'Tx', 'utah': 'Ut',
            'vermont': 'Vt', 'virginia': 'Va', 'washington': 'Wa', 'west virginia': 'Wv',
            'wisconsin': 'Wi', 'wyoming': 'Wy', 'district of columbia': 'Dc',
            # Abbreviations
            'al': 'Al', 'ak': 'Ak', 'az': 'Az', 'ar': 'Ar', 'ca': 'Ca', 'co': 'Co', 
            'ct': 'Ct', 'de': 'De', 'fl': 'Fl', 'ga': 'Ga', 'hi': 'Hi', 'id': 'Id',
            'il': 'Il', 'in': 'In', 'ia': 'Ia', 'ks': 'Ks', 'ky': 'Ky', 'la': 'La', 
            'me': 'Me', 'md': 'Md', 'ma': 'Ma', 'mi': 'Mi', 'mn': 'Mn', 'ms': 'Ms',
            'mo': 'Mo', 'mt': 'Mt', 'ne': 'Ne', 'nv': 'Nv', 'nh': 'Nh', 'nj': 'Nj', 
            'nm': 'Nm', 'ny': 'Ny', 'nc': 'Nc', 'nd': 'Nd', 'oh': 'Oh', 'ok': 'Ok',
            'or': 'Or', 'pa': 'Pa', 'ri': 'Ri', 'sc': 'Sc', 'sd': 'Sd', 'tn': 'Tn', 
            'tx': 'Tx', 'ut': 'Ut', 'vt': 'Vt', 'va': 'Va', 'wa': 'Wa', 'wv': 'Wv',
            'wi': 'Wi', 'wy': 'Wy', 'dc': 'Dc'
        }
        
        if state_lower in state_mappings:
            return state_mappings[state_lower]
        
        # Return capitalized version if not found
        return ' '.join(word.capitalize() for word in state_name.strip().split())
    
    def normalize_city_name(self, city_name, state_name=None):
        """Normalize city name by removing state suffixes"""
        if not city_name:
            return None
        
        # Check cache first
        cache_key = (city_name, state_name)
        if cache_key in self.city_name_cache:
            return self.city_name_cache[cache_key]
        
        # Start with title case normalization
        normalized = ' '.join(word.capitalize() for word in city_name.strip().split())
        
        # Remove state suffixes
        state_patterns = [
            r',\s*(MA|Massachusetts|Mass|MA\.|Mass\.|RI|Rhode Island|CT|Connecticut|NH|New Hampshire|VT|Vermont|ME|Maine)\s*$',
            r'\s+(MA|Massachusetts|Mass|MA\.|Mass\.|RI|Rhode Island|CT|Connecticut|NH|New Hampshire|VT|Vermont|ME|Maine)\s*$',
        ]
        
        for pattern in state_patterns:
            normalized = re.sub(pattern, '', normalized, flags=re.IGNORECASE)
        
        normalized = normalized.strip()
        
        # Cache the result
        self.city_name_cache[cache_key] = normalized
        return normalized
    
    def find_matching_city_node(self, city_name, state_name, country_name):
        """Find City node that matches the entity's city property"""
        if not city_name:
            return None
        
        normalized_city = self.normalize_city_name(city_name, state_name)
        normalized_state = self._normalize_state_name(state_name) if state_name else None
        normalized_country = country_name if country_name else 'Us'
        
        with self.driver.session(database=self.database) as session:
            # First try exact match with normalized values
            exact_query = """
            MATCH (city:City {name: $city_name, state: $state_name, country: $country_name})
            RETURN city.name as name, city.state as state, city.country as country
            LIMIT 1
            """
            result = session.run(exact_query,
                               city_name=normalized_city,
                               state_name=normalized_state,
                               country_name=normalized_country)
            record = result.single()
            if record:
                return {
                    'name': record['name'],
                    'state': record['state'],
                    'country': record['country']
                }
            
            # If state is provided, try matching just city name and state
            if normalized_state:
                state_query = """
                MATCH (city:City {name: $city_name, state: $state_name})
                RETURN city.name as name, city.state as state, city.country as country
                LIMIT 1
                """
                result = session.run(state_query,
                                   city_name=normalized_city,
                                   state_name=normalized_state)
                record = result.single()
                if record:
                    return {
                        'name': record['name'],
                        'state': record['state'],
                        'country': record.get('country', normalized_country)
                    }
            
            # Try case-insensitive match
            fuzzy_query = """
            MATCH (city:City)
            WHERE toLower(trim(city.name)) = toLower(trim($city_name))
            AND ($state_name IS NULL OR city.state = $state_name)
            RETURN city.name as name, city.state as state, city.country as country
            LIMIT 1
            """
            result = session.run(fuzzy_query,
                               city_name=normalized_city,
                               state_name=normalized_state)
            record = result.single()
            if record:
                return {
                    'name': record['name'],
                    'state': record['state'],
                    'country': record.get('country', normalized_country)
                }
        
        return None
    
    def get_entities_with_multiple_relationships(self):
        """Get all entities with multiple LOCATED_IN relationships"""
        with self.driver.session(database=self.database) as session:
            query = """
            MATCH (a:Attraction)-[r:LOCATED_IN]->(c:City)
            WITH a, count(r) as rel_count, collect({city: c.name, state: c.state, country: c.country}) as cities
            WHERE rel_count > 1
            RETURN a.id as id,
                   a.name as name,
                   a.city as city_property,
                   a.state as state_property,
                   a.country as country_property,
                   rel_count as relationship_count,
                   cities as city_nodes
            ORDER BY rel_count DESC, a.name
            """
            result = session.run(query)
            entities = []
            for record in result:
                entities.append({
                    'id': record['id'],
                    'name': record['name'],
                    'city_property': record.get('city_property'),
                    'state_property': record.get('state_property'),
                    'country_property': record.get('country_property'),
                    'relationship_count': record['relationship_count'],
                    'city_nodes': record['city_nodes']
                })
            return entities
    
    def fix_entity_relationships(self, entity_id, city_property, state_property, country_property, all_city_nodes):
        """Fix multiple relationships for a single entity"""
        if not city_property:
            # No city property to match against, can't fix automatically
            return False
        
        # Find the matching City node based on city property
        matching_city = self.find_matching_city_node(city_property, state_property, country_property)
        
        if not matching_city:
            # Couldn't find matching city node
            return False
        
        # Find which city node in the list matches
        target_city = None
        for city_node in all_city_nodes:
            if (city_node['city'] == matching_city['name'] and
                city_node['state'] == matching_city['state'] and
                city_node.get('country') == matching_city['country']):
                target_city = city_node
                break
        
        if not target_city:
            # Matching city not in the relationship list
            return False
        
        if self.dry_run:
            print(f"  [DRY RUN] Would keep relationship to: {target_city['city']}, {target_city['state']}, {target_city.get('country', 'N/A')}")
            print(f"  [DRY RUN] Would remove {len(all_city_nodes) - 1} other relationship(s)")
            return True
        
        with self.driver.session(database=self.database) as session:
            # Remove all relationships first
            remove_query = """
            MATCH (a:Entity {id: $entity_id})-[r:LOCATED_IN]->(c:City)
            DELETE r
            RETURN count(r) as removed
            """
            result = session.run(remove_query, entity_id=entity_id)
            removed_count = result.single()['removed']
            
            # Create the correct relationship
            create_query = """
            MATCH (a:Entity {id: $entity_id})
            MATCH (city:City {name: $city_name, state: $state_name, country: $country_name})
            MERGE (a)-[:LOCATED_IN]->(city)
            WITH city
            SET city.attractionCount = COALESCE(city.attractionCount, 0) + 1
            RETURN city
            """
            try:
                session.run(create_query,
                           entity_id=entity_id,
                           city_name=target_city['city'],
                           state_name=target_city['state'],
                           country_name=target_city.get('country', 'Us'))
                
                self.relationships_removed += (removed_count - 1)  # -1 because we kept one
                return True
            except Exception as e:
                print(f"  Error creating relationship for {entity_id}: {e}")
                return False
    
    def run(self):
        """Run the fixing process"""
        print("=" * 80)
        print("Fix Multiple City Relationships")
        print("=" * 80)
        print(f"Database: {self.database}")
        print(f"Dry run: {self.dry_run}")
        print()
        
        # Get entities with multiple relationships
        print("Finding entities with multiple LOCATED_IN relationships...")
        entities = self.get_entities_with_multiple_relationships()
        total = len(entities)
        print(f"Found {total:,} entities with multiple relationships")
        
        if total == 0:
            print("No entities need fixing. Exiting.")
            return
        
        # Show sample
        print("\nSample entities (first 10):")
        print("-" * 80)
        for i, entity in enumerate(entities[:10], 1):
            print(f"  {i}. {entity['name'] or 'N/A'} (ID: {entity['id']})")
            print(f"     City property: {entity['city_property'] or 'N/A'}")
            print(f"     Relationships: {entity['relationship_count']} cities")
            for city in entity['city_nodes']:
                print(f"       - {city['city']}, {city['state']}, {city.get('country', 'N/A')}")
        
        if total > 10:
            print(f"     ... and {total - 10} more")
        
        # Process entities
        print(f"\nProcessing {total:,} entities...")
        print("-" * 80)
        
        for i, entity in enumerate(entities, 1):
            self.processed += 1
            
            success = self.fix_entity_relationships(
                entity['id'],
                entity['city_property'],
                entity['state_property'],
                entity['country_property'],
                entity['city_nodes']
            )
            
            if success:
                self.fixed += 1
            else:
                self.failed += 1
            
            # Progress update
            if i % 10 == 0 or i == total:
                print(f"  Progress: {i}/{total} (fixed: {self.fixed}, failed: {self.failed})")
        
        # Print statistics
        print("\n" + "=" * 80)
        print("Fixing Complete!")
        print("=" * 80)
        print(f"Total processed: {self.processed:,}")
        print(f"Successfully fixed: {self.fixed:,}")
        print(f"Failed: {self.failed:,}")
        print(f"Relationships removed: {self.relationships_removed:,}")
        print(f"Success rate: {(self.fixed/self.processed*100):.1f}%" if self.processed > 0 else "N/A")


def main():
    parser = argparse.ArgumentParser(description='Fix entities with multiple LOCATED_IN relationships')
    parser.add_argument('--dry-run', action='store_true',
                       help='Dry run mode (no database updates)')
    
    args = parser.parse_args()
    
    # Connect to Neo4j
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    try:
        # Create fixer
        fixer = MultipleCityRelationshipFixer(
            driver,
            NEO4J_DATABASE,
            dry_run=args.dry_run
        )
        
        # Run fixing
        fixer.run()
        
    except KeyboardInterrupt:
        print("\n\nInterrupted by user.")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()


if __name__ == '__main__':
    main()

