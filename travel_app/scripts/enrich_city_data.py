#!/usr/bin/env python3
"""
Enrich Knowledge Graph with City Data using Offline Reverse Geocoding

This script enriches attractions in Neo4j by adding missing city data using
reverse geocoding. It uses the reverse-geocoder package which works completely
offline with a built-in local database.

Usage:
    python3 enrich_city_data.py [--batch-size 1000] [--resume] [--dry-run]
"""

import sys
import os
import json
import argparse
import time
from pathlib import Path
from collections import defaultdict
from difflib import SequenceMatcher
import re

# Add parent directory to path to import config
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(script_dir, '..'))

from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
from neo4j import GraphDatabase

try:
    import reverse_geocoder as rg
except ImportError:
    print("ERROR: reverse-geocoder package not found!")
    print("Please install it with: pip install reverse-geocoder")
    sys.exit(1)


class CityEnricher:
    def __init__(self, neo4j_driver, database, cache_file=None, dry_run=False):
        self.driver = neo4j_driver
        self.database = database
        self.dry_run = dry_run
        
        # Cache file for geocoding results
        if cache_file is None:
            cache_file = os.path.join(script_dir, 'city_geocoding_cache.json')
        self.cache_file = cache_file
        self.cache = self._load_cache()
        
        # Initialize reverse-geocoder once (loads database file)
        print("Initializing reverse-geocoder (this may take a moment on first run)...")
        self.geocoder_initialized = False
        try:
            # Test initialization by doing one lookup
            _ = rg.search((42.3601, -71.0589))  # Boston coordinates
            self.geocoder_initialized = True
            print("Reverse-geocoder initialized successfully!")
        except Exception as e:
            print(f"Warning: Could not initialize reverse-geocoder: {e}")
        
        # Statistics
        self.processed = 0
        self.enriched = 0
        self.failed = 0
        self.cached_hits = 0
        self.cities_created = 0
        self.relationships_created = 0
        
        # City normalization cache (reuse logic from import script)
        self.city_name_cache = {}
        self.known_cities = {}
        self.city_names_by_state = defaultdict(set)
        
        # Load existing city names from database for fuzzy matching
        if not dry_run:
            self._load_existing_cities()
    
    def _load_cache(self):
        """Load geocoding cache from file"""
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Warning: Could not load cache file: {e}")
                return {}
        return {}
    
    def _save_cache(self):
        """Save geocoding cache to file"""
        try:
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(self.cache, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Warning: Could not save cache file: {e}")
    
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
        """Normalize state name to standard abbreviation (reused from import script)"""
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
        """Normalize city name by removing state suffixes (reused from import script)"""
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
    
    def reverse_geocode(self, lat, lon):
        """Reverse geocode coordinates to get city/state/country using reverse-geocoder"""
        # Check cache first
        cache_key = f"{lat:.6f},{lon:.6f}"
        if cache_key in self.cache:
            self.cached_hits += 1
            return self.cache[cache_key]
        
        try:
            # Use reverse-geocoder (offline)
            # rg.search() can take a single tuple or list of tuples
            # Returns a list of results, so we take the first one
            results = rg.search((lat, lon))
            if not results:
                return None
            result = results[0]
            
            # Extract city, state, country from result
            city = result.get('name', '')
            admin1 = result.get('admin1', '')  # State/province
            admin2 = result.get('admin2', '')  # County
            country_code = result.get('cc', '')  # Country code (e.g., 'US')
            
            # Map country code to full name
            country_map = {
                'US': 'Us',
                'CA': 'Canada',
                'MX': 'Mexico',
                # Add more as needed
            }
            country = country_map.get(country_code, country_code)
            
            # Normalize state
            state = self._normalize_state_name(admin1) if admin1 else None
            
            # Normalize city name
            normalized_city = self.normalize_city_name(city, state) if city else None
            
            # Use admin2 (county) if city is missing
            if not normalized_city and admin2:
                normalized_city = self.normalize_city_name(admin2, state)
            
            geocode_result = {
                'city': normalized_city,
                'state': state,
                'country': country,
                'original_city': city,
                'admin1': admin1,
                'admin2': admin2
            }
            
            # Cache the result
            self.cache[cache_key] = geocode_result
            
            return geocode_result
            
        except Exception as e:
            print(f"Error reverse geocoding ({lat}, {lon}): {e}")
            return None
    
    def get_attractions_missing_city(self, limit=None):
        """Query Neo4j for attractions missing city data but having coordinates"""
        with self.driver.session(database=self.database) as session:
            # Query for attractions that have coordinates but are missing city property or LOCATED_IN relationship
            query = """
            MATCH (a:Attraction)
            WHERE a.latitude IS NOT NULL 
              AND a.longitude IS NOT NULL
            OPTIONAL MATCH (a)-[r:LOCATED_IN]->(c:City)
            WITH a, r, c
            WHERE a.city IS NULL OR r IS NULL
            RETURN a.id as id, 
                   a.name as name,
                   a.latitude as latitude,
                   a.longitude as longitude,
                   a.city as existing_city,
                   a.state as existing_state,
                   a.country as existing_country
            """
            if limit:
                query += f" LIMIT {limit}"
            
            result = session.run(query)
            attractions = []
            for record in result:
                attractions.append({
                    'id': record['id'],
                    'name': record['name'],
                    'latitude': record['latitude'],
                    'longitude': record['longitude'],
                    'existing_city': record.get('existing_city'),
                    'existing_state': record.get('existing_state'),
                    'existing_country': record.get('existing_country')
                })
            return attractions
    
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
            
            # Check if city was created
            record = result.single()
            if record:
                # Check if this is a new city (would need to check counters, but simpler: check if count is 0)
                # We'll track this separately
                return normalized_city
        
        return normalized_city
    
    def update_attraction_city(self, attraction_id, city_name, state_name, country_name):
        """Update attraction with city data and create LOCATED_IN relationship"""
        if not city_name or not state_name:
            return False
        
        # Normalize city name
        normalized_city = self.find_similar_city(city_name, state_name, country_name)
        normalized_state = self._normalize_state_name(state_name)
        normalized_country = country_name if country_name else 'Us'
        
        # Create/update city node first
        self.create_or_update_city_node(normalized_city, normalized_state, normalized_country)
        
        if self.dry_run:
            print(f"  [DRY RUN] Would update {attraction_id}: city={normalized_city}, state={normalized_state}, country={normalized_country}")
            return True
        
        with self.driver.session(database=self.database) as session:
            # Update attraction properties
            update_query = """
            MATCH (a:Entity {id: $attraction_id})
            SET a.city = $city_name,
                a.state = $state_name,
                a.country = $country_name
            """
            session.run(update_query,
                       attraction_id=attraction_id,
                       city_name=normalized_city,
                       state_name=normalized_state,
                       country_name=normalized_country)
            
            # Create LOCATED_IN relationship (only increment count if relationship was created)
            # First check if relationship already exists
            check_query = """
            MATCH (a:Entity {id: $attraction_id})-[r:LOCATED_IN]->(city:City {name: $city_name, state: $state_name, country: $country_name})
            RETURN count(r) as exists
            """
            check_result = session.run(check_query,
                                     attraction_id=attraction_id,
                                     city_name=normalized_city,
                                     state_name=normalized_state,
                                     country_name=normalized_country)
            exists = check_result.single()['exists'] > 0
            
            if not exists:
                # Create relationship and increment count
                rel_query = """
                MATCH (a:Entity {id: $attraction_id})
                MATCH (city:City {name: $city_name, state: $state_name, country: $country_name})
                MERGE (a)-[:LOCATED_IN]->(city)
                WITH city
                SET city.attractionCount = COALESCE(city.attractionCount, 0) + 1
                """
                try:
                    result = session.run(rel_query,
                                       attraction_id=attraction_id,
                                       city_name=normalized_city,
                                       state_name=normalized_state,
                                       country_name=normalized_country)
                    summary = result.consume()
                    if summary.counters.relationships_created > 0:
                        self.relationships_created += 1
                except Exception as e:
                    print(f"  Error creating relationship for {attraction_id}: {e}")
                    return False
            return True
    
    def process_batch(self, attractions, batch_num, total_batches):
        """Process a batch of attractions using batch geocoding for better performance"""
        print(f"\nProcessing batch {batch_num}/{total_batches} ({len(attractions)} attractions)...")
        
        # Separate cached and uncached coordinates for batch processing
        uncached_coords = []
        uncached_indices = []
        cached_results = {}
        
        for i, att in enumerate(attractions):
            lat = att['latitude']
            lon = att['longitude']
            cache_key = f"{lat:.6f},{lon:.6f}"
            
            if cache_key in self.cache:
                cached_results[i] = self.cache[cache_key]
                self.cached_hits += 1
            else:
                uncached_coords.append((lat, lon))
                uncached_indices.append(i)
        
        # Batch geocode all uncached coordinates at once (much faster!)
        if uncached_coords:
            print(f"  Geocoding {len(uncached_coords)} uncached coordinates (batch mode)...")
            try:
                batch_results = rg.search(uncached_coords)
                for coord_idx, (idx, result) in enumerate(zip(uncached_indices, batch_results)):
                    # Process result
                    city = result.get('name', '')
                    admin1 = result.get('admin1', '')
                    admin2 = result.get('admin2', '')
                    country_code = result.get('cc', '')
                    
                    country_map = {
                        'US': 'Us',
                        'CA': 'Canada',
                        'MX': 'Mexico',
                    }
                    country = country_map.get(country_code, country_code)
                    
                    state = self._normalize_state_name(admin1) if admin1 else None
                    normalized_city = self.normalize_city_name(city, state) if city else None
                    
                    if not normalized_city and admin2:
                        normalized_city = self.normalize_city_name(admin2, state)
                    
                    lat, lon = uncached_coords[coord_idx]
                    cache_key = f"{lat:.6f},{lon:.6f}"
                    
                    geocode_result = {
                        'city': normalized_city,
                        'state': state,
                        'country': country,
                        'original_city': city,
                        'admin1': admin1,
                        'admin2': admin2
                    }
                    
                    # Cache the result
                    self.cache[cache_key] = geocode_result
                    cached_results[idx] = geocode_result
            except Exception as e:
                print(f"  Error in batch geocoding: {e}")
                # Fall back to individual geocoding
                for idx in uncached_indices:
                    att = attractions[idx]
                    geocode_result = self.reverse_geocode(att['latitude'], att['longitude'])
                    if geocode_result:
                        cached_results[idx] = geocode_result
        
        # Now process all attractions with their geocoded results
        for i, att in enumerate(attractions):
            self.processed += 1
            
            geocode_result = cached_results.get(i)
            
            if not geocode_result or not geocode_result.get('city'):
                self.failed += 1
                if (i + 1) % 10 == 0 or (i + 1) == len(attractions):
                    print(f"  Progress: {i + 1}/{len(attractions)} (enriched: {self.enriched}, failed: {self.failed})")
                continue
            
            # Update attraction
            success = self.update_attraction_city(
                att['id'],
                geocode_result['city'],
                geocode_result['state'],
                geocode_result['country']
            )
            
            if success:
                self.enriched += 1
            else:
                self.failed += 1
            
            # Progress update (more frequent)
            if (i + 1) % 10 == 0 or (i + 1) == len(attractions):
                print(f"  Progress: {i + 1}/{len(attractions)} (enriched: {self.enriched}, failed: {self.failed})")
            
            # Save cache periodically
            if (i + 1) % 100 == 0:
                self._save_cache()
    
    def run(self, batch_size=1000, limit=None):
        """Run the enrichment process"""
        print("=" * 80)
        print("KG City Data Enrichment - Offline Reverse Geocoding")
        print("=" * 80)
        print(f"Database: {self.database}")
        print(f"Dry run: {self.dry_run}")
        print(f"Batch size: {batch_size}")
        print(f"Cache file: {self.cache_file}")
        print(f"Cache entries: {len(self.cache)}")
        print()
        
        # Get attractions missing city data
        print("Querying attractions missing city data...")
        attractions = self.get_attractions_missing_city(limit=limit)
        total = len(attractions)
        print(f"Found {total:,} attractions needing enrichment")
        
        if total == 0:
            print("No attractions need enrichment. Exiting.")
            return
        
        # Process in batches
        total_batches = (total + batch_size - 1) // batch_size
        
        for batch_num in range(total_batches):
            start_idx = batch_num * batch_size
            end_idx = min(start_idx + batch_size, total)
            batch = attractions[start_idx:end_idx]
            
            self.process_batch(batch, batch_num + 1, total_batches)
            
            # Save cache after each batch
            self._save_cache()
        
        # Final save
        self._save_cache()
        
        # Print statistics
        print("\n" + "=" * 80)
        print("Enrichment Complete!")
        print("=" * 80)
        print(f"Total processed: {self.processed:,}")
        print(f"Successfully enriched: {self.enriched:,}")
        print(f"Failed: {self.failed:,}")
        print(f"Cache hits: {self.cached_hits:,}")
        print(f"Relationships created: {self.relationships_created:,}")
        print(f"Success rate: {(self.enriched/self.processed*100):.1f}%" if self.processed > 0 else "N/A")


def main():
    parser = argparse.ArgumentParser(description='Enrich KG with city data using offline reverse geocoding')
    parser.add_argument('--batch-size', type=int, default=1000,
                       help='Number of attractions to process per batch (default: 1000)')
    parser.add_argument('--limit', type=int, default=None,
                       help='Limit number of attractions to process (for testing)')
    parser.add_argument('--resume', action='store_true',
                       help='Resume from cache (skip already processed)')
    parser.add_argument('--dry-run', action='store_true',
                       help='Dry run mode (no database updates)')
    parser.add_argument('--cache-file', type=str, default=None,
                       help='Path to cache file (default: scripts/city_geocoding_cache.json)')
    
    args = parser.parse_args()
    
    # Connect to Neo4j
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    try:
        # Create enricher
        enricher = CityEnricher(
            driver,
            NEO4J_DATABASE,
            cache_file=args.cache_file,
            dry_run=args.dry_run
        )
        
        # Run enrichment
        enricher.run(batch_size=args.batch_size, limit=args.limit)
        
    except KeyboardInterrupt:
        print("\n\nInterrupted by user. Saving cache...")
        enricher._save_cache()
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()


if __name__ == '__main__':
    main()

