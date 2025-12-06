#!/usr/bin/env python3
"""
Link Missing City Relationships

This script finds entities that have the city property but are missing
the LOCATED_IN relationship to a City node, then automatically creates
those relationships.

Usage:
    python3 link_missing_city_relationships.py [--dry-run] [--limit N]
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


class CityLinker:
    def __init__(self, neo4j_driver, database, dry_run=False):
        self.driver = neo4j_driver
        self.database = database
        self.dry_run = dry_run
        
        # Statistics
        self.found_count = 0
        self.relationships_created = 0
        self.cities_created = 0
        self.failed = 0
        
        # City normalization cache
        self.city_name_cache = {}
        self.known_cities = {}
        self.city_names_by_state = defaultdict(set)
        
        # Load existing city names from database
        if not dry_run:
            self._load_existing_cities()
    
    def _load_existing_cities(self):
        """Load existing city names from database for fuzzy matching"""
        with self.driver.session(database=self.database) as session:
            result = session.run("""
                MATCH (c:City)
                RETURN c.name as name, c.state as state, c.country as country
            """)
            
            for record in result:
                city_name = record['name']
                state_name = record['state']
                country_name = record.get('country', 'Us')
                
                if city_name and state_name:
                    normalized = self.normalize_city_name(city_name, state_name)
                    cache_key = (normalized, state_name, country_name)
                    self.known_cities[cache_key] = normalized
                    self.city_names_by_state[state_name].add(normalized)
    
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
        
        # Return capitalized version if not found (for non-US states)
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
        
        # Remove state suffixes (comma-separated or space-separated)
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
    
    def find_similar_city(self, city_name, state_name, country_name, similarity_threshold=0.85):
        """Find similar city name using fuzzy matching (for typo correction)"""
        if not city_name or not state_name:
            return city_name
        
        normalized = self.normalize_city_name(city_name, state_name)
        
        # Check if we already have this exact city
        cache_key = (normalized, state_name, country_name)
        if cache_key in self.known_cities:
            return self.known_cities[cache_key]
        
        # Get all known cities for this state
        known_cities = self.city_names_by_state.get(state_name, set())
        
        if not known_cities:
            # First time seeing a city in this state, add it
            self.known_cities[cache_key] = normalized
            self.city_names_by_state[state_name].add(normalized)
            return normalized
        
        # Find the most similar city name
        best_match = None
        best_similarity = 0
        
        for known_city in known_cities:
            # Calculate similarity
            similarity = SequenceMatcher(None, normalized.lower(), known_city.lower()).ratio()
            
            # Check if one is a substring of the other
            if normalized.lower() in known_city.lower() or known_city.lower() in normalized.lower():
                similarity = max(similarity, 0.9)
            
            # Check for single character differences (typos)
            if len(normalized) > 3 and len(known_city) > 3:
                if abs(len(normalized) - len(known_city)) <= 1:
                    diff_count = sum(1 for a, b in zip(normalized.lower(), known_city.lower()) if a != b)
                    if diff_count <= 1:
                        similarity = max(similarity, 0.95)
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_match = known_city
        
        # If we found a similar city above threshold, use it
        if best_match and best_similarity >= similarity_threshold:
            canonical_key = (best_match, state_name, country_name)
            if canonical_key in self.known_cities:
                canonical_name = self.known_cities[canonical_key]
            else:
                canonical_name = best_match
            
            # Cache this mapping
            self.city_name_cache[(city_name, state_name)] = canonical_name
            self.known_cities[cache_key] = canonical_name
            return canonical_name
        
        # New city, add it
        self.known_cities[cache_key] = normalized
        self.city_names_by_state[state_name].add(normalized)
        return normalized
    
    def create_or_update_city_node(self, city_name, state_name, country_name):
        """Create or update City node and maintain geography hierarchy"""
        if not city_name or not state_name:
            return None
        
        # Normalize city name
        normalized_city = self.find_similar_city(city_name, state_name, country_name)
        
        # Normalize state
        normalized_state = self._normalize_state_name(state_name)
        
        # Normalize country
        normalized_country = country_name if country_name else 'Us'
        
        with self.driver.session(database=self.database) as session:
            # Create/update Country node
            country_query = """
            MERGE (country:Country {name: $country_name})
            ON CREATE SET country.id = $country_id, country.createdAt = datetime()
            ON MATCH SET country.updatedAt = datetime()
            RETURN country
            """
            country_id = f"country_{normalized_country}"
            session.run(country_query, country_name=normalized_country, country_id=country_id)
            
            # Create/update State node
            state_query = """
            MERGE (state:State {name: $state_name, country: $country_name})
            ON CREATE SET state.id = $state_id, state.createdAt = datetime()
            ON MATCH SET state.updatedAt = datetime()
            WITH state
            MATCH (country:Country {name: $country_name})
            MERGE (state)-[:IN_COUNTRY]->(country)
            RETURN state
            """
            state_id = f"state_{normalized_state}_{normalized_country}"
            session.run(state_query, 
                       state_name=normalized_state, 
                       country_name=normalized_country,
                       state_id=state_id)
            
            # Create/update City node
            city_query = """
            MERGE (city:City {name: $city_name, state: $state_name, country: $country_name})
            ON CREATE SET city.id = $city_id, 
                          city.createdAt = datetime(),
                          city.attractionCount = 0
            ON MATCH SET city.updatedAt = datetime()
            WITH city
            MATCH (state:State {name: $state_name, country: $country_name})
            MERGE (city)-[:IN_STATE]->(state)
            RETURN city
            """
            city_id = f"city_{normalized_city}_{normalized_state}_{normalized_country}"
            result = session.run(city_query,
                               city_name=normalized_city,
                               state_name=normalized_state,
                               country_name=normalized_country,
                               city_id=city_id)
            
            # Check if city was created (by checking if it's new)
            record = result.single()
            if record:
                # We'll track creation separately by checking counters
                return normalized_city
        
        return normalized_city
    
    def get_entities_missing_relationship(self, limit=None):
        """Query Neo4j for entities with city property but missing LOCATED_IN relationship"""
        with self.driver.session(database=self.database) as session:
            # Use Entity label since all attractions have it, and it's more reliable
            query = """
            MATCH (a:Entity)
            WHERE a.city IS NOT NULL
            AND 'Attraction' IN labels(a)
            AND NOT (a)-[:LOCATED_IN]->()
            RETURN a.id as id,
                   a.name as name,
                   a.city as city,
                   a.state as state,
                   a.country as country,
                   a.latitude as latitude,
                   a.longitude as longitude,
                   labels(a) as types
            ORDER BY a.name
            """
            
            if limit:
                query += f" LIMIT {limit}"
            
            result = session.run(query)
            entities = []
            for record in result:
                entities.append({
                    'id': record['id'],
                    'name': record['name'],
                    'city': record['city'],
                    'state': record.get('state'),
                    'country': record.get('country'),
                    'latitude': record.get('latitude'),
                    'longitude': record.get('longitude'),
                    'types': record['types']
                })
            return entities
    
    def verify_relationship_missing(self, entity_id):
        """Verify that the entity has NO LOCATED_IN relationship at all"""
        with self.driver.session(database=self.database) as session:
            check_query = """
            MATCH (a:Entity {id: $entity_id})
            OPTIONAL MATCH (a)-[r:LOCATED_IN]->(c:City)
            RETURN count(r) as relationship_count
            """
            result = session.run(check_query, entity_id=entity_id)
            record = result.single()
            return record and record['relationship_count'] == 0
    
    def find_matching_city_node(self, city_name, state_name, country_name):
        """Find an existing City node that matches the entity's city property"""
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
            
            # If state is provided, try matching just city name and state (ignore country)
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
        
        # No matching city found
        return None
    
    def create_relationship(self, entity_id, city_name, state_name, country_name):
        """Create LOCATED_IN relationship for an entity"""
        if not city_name:
            return False
        
        # First try to find an existing City node that matches the entity's city property
        matching_city = self.find_matching_city_node(city_name, state_name, country_name)
        
        if matching_city:
            # Use the existing City node
            target_city = matching_city['name']
            target_state = matching_city['state']
            target_country = matching_city['country']
        else:
            # No matching city found, normalize and create new one
            if not state_name:
                # Can't create city without state
                return False
            
            normalized_city = self.find_similar_city(city_name, state_name, country_name)
            normalized_state = self._normalize_state_name(state_name)
            normalized_country = country_name if country_name else 'Us'
            
            # Create/update city node
            self.create_or_update_city_node(normalized_city, normalized_state, normalized_country)
            target_city = normalized_city
            target_state = normalized_state
            target_country = normalized_country
        
        # First verify the relationship is still missing (double-check for ANY relationship)
        if not self.verify_relationship_missing(entity_id):
            # Relationship already exists, skip
            return True
        
        if self.dry_run:
            print(f"  [DRY RUN] Would create LOCATED_IN: {entity_id} -> City({target_city}, {target_state}, {target_country})")
            return True
        
        with self.driver.session(database=self.database) as session:
            # Double-check relationship doesn't exist (in case it was created between verification and now)
            check_query = """
            MATCH (a:Entity {id: $entity_id})-[r:LOCATED_IN]->(city:City {name: $city_name, state: $state_name, country: $country_name})
            RETURN count(r) as exists
            """
            check_result = session.run(check_query,
                                     entity_id=entity_id,
                                     city_name=target_city,
                                     state_name=target_state,
                                     country_name=target_country)
            exists = check_result.single()['exists'] > 0
            
            if exists:
                return True  # Already exists (was created by another process)
            
            # Create relationship and increment count
            # First ensure city node exists
            city_exists_query = """
            MATCH (city:City {name: $city_name, state: $state_name, country: $country_name})
            RETURN city
            LIMIT 1
            """
            city_check = session.run(city_exists_query,
                                   city_name=target_city,
                                   state_name=target_state,
                                   country_name=target_country)
            if not city_check.single():
                print(f"  Warning: City node not found for {entity_id}: {target_city}, {target_state}, {target_country}")
                # City node should have been created by create_or_update_city_node, but let's try again
                self.create_or_update_city_node(target_city, target_state, target_country)
            
            rel_query = """
            MATCH (a:Entity {id: $entity_id})
            MATCH (city:City {name: $city_name, state: $state_name, country: $country_name})
            MERGE (a)-[:LOCATED_IN]->(city)
            WITH city
            SET city.attractionCount = COALESCE(city.attractionCount, 0) + 1
            RETURN city
            """
            try:
                result = session.run(rel_query,
                                   entity_id=entity_id,
                                   city_name=target_city,
                                   state_name=target_state,
                                   country_name=target_country)
                summary = result.consume()
                if summary.counters.relationships_created > 0:
                    self.relationships_created += 1
                    return True
                elif summary.counters.relationships_created == 0:
                    # Relationship already existed (MERGE didn't create it)
                    return True
            except Exception as e:
                print(f"  Error creating relationship for {entity_id}: {e}")
                import traceback
                traceback.print_exc()
                return False
        return False
    
    def run(self, limit=None):
        """Run the linking process"""
        print("=" * 80)
        print("Link Missing City Relationships")
        print("=" * 80)
        print(f"Database: {self.database}")
        print(f"Dry run: {self.dry_run}")
        print()
        
        # Get entities missing relationships
        print("Querying entities with city property but missing LOCATED_IN relationship...")
        entities = self.get_entities_missing_relationship(limit=limit)
        self.found_count = len(entities)
        print(f"Found {self.found_count:,} entities needing relationships")
        
        if self.found_count == 0:
            print("No entities need linking. Exiting.")
            return
        
        # Show sample
        print("\nSample entities (first 10):")
        print("-" * 80)
        for i, entity in enumerate(entities[:10], 1):
            types = [t for t in entity['types'] if t not in ['Entity', 'Attraction']]
            entity_type = types[0] if types else 'Attraction'
            print(f"  {i}. {entity['name'] or 'N/A'} ({entity_type})")
            print(f"     ID: {entity['id']}")
            print(f"     City: {entity['city']}, State: {entity.get('state', 'N/A')}, Country: {entity.get('country', 'N/A')}")
        
        if self.found_count > 10:
            print(f"     ... and {self.found_count - 10} more")
        
        # Process entities
        print(f"\nProcessing {self.found_count:,} entities...")
        print("-" * 80)
        
        skipped = 0
        for i, entity in enumerate(entities, 1):
            # Verify it's still missing before processing (check for ANY relationship)
            if not self.verify_relationship_missing(entity['id']):
                skipped += 1
                if i % 100 == 0 or i == self.found_count:
                    print(f"  Progress: {i}/{self.found_count} (created: {self.relationships_created}, skipped: {skipped}, failed: {self.failed})")
                continue
            
            success = self.create_relationship(
                entity['id'],
                entity['city'],
                entity.get('state'),
                entity.get('country')
            )
            
            if not success:
                self.failed += 1
            
            # Progress update
            if i % 100 == 0 or i == self.found_count:
                print(f"  Progress: {i}/{self.found_count} (created: {self.relationships_created}, skipped: {skipped}, failed: {self.failed})")
        
        # Print statistics
        print("\n" + "=" * 80)
        print("Linking Complete!")
        print("=" * 80)
        print(f"Total entities found: {self.found_count:,}")
        print(f"Relationships created: {self.relationships_created:,}")
        print(f"Skipped (already have relationship): {skipped:,}")
        print(f"Failed: {self.failed:,}")
        processed = self.found_count - skipped
        if processed > 0:
            print(f"Success rate: {(self.relationships_created/processed*100):.1f}%")
        else:
            print("All entities already had relationships!")


def main():
    parser = argparse.ArgumentParser(description='Link entities with city property to City nodes')
    parser.add_argument('--limit', type=int, default=None,
                       help='Limit number of entities to process (for testing)')
    parser.add_argument('--dry-run', action='store_true',
                       help='Dry run mode (no database updates)')
    
    args = parser.parse_args()
    
    # Connect to Neo4j
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    try:
        # Create linker
        linker = CityLinker(
            driver,
            NEO4J_DATABASE,
            dry_run=args.dry_run
        )
        
        # Run linking
        linker.run(limit=args.limit)
        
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

