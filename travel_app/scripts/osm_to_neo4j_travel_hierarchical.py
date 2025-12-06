#!/usr/bin/env python3
"""
OSM PBF to Neo4j import for travel app with geography hierarchy
- Prevents duplicate city nodes (merges properties if city exists)
- Creates geography hierarchy: Country -> State -> City -> Attractions
- Keeps nodes separated by state (no mixing between states)
- Scales for multiple states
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
from collections import defaultdict
from difflib import SequenceMatcher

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

class HierarchicalTravelOSM2Neo4jHandler(osmium.SimpleHandler):
    def __init__(self, neo4j_driver, database, state_filter=None, batch_size=1000, pbf_filename=None):
        osmium.SimpleHandler.__init__(self)
        self.driver = neo4j_driver
        self.database = database
        self.state_filter = state_filter  # Filter by state name
        self.batch_size = batch_size
        self.pbf_filename = pbf_filename  # For state inference from filename
        
        # Infer state from filename if not provided
        if not self.state_filter and pbf_filename:
            inferred = self._infer_state_from_filename(pbf_filename)
            if inferred:
                self.state_filter = self._normalize_state_name(inferred)
        
        # Normalize state filter if provided
        if self.state_filter:
            self.state_filter = self._normalize_state_name(self.state_filter)
        
        # Load ontology mappings
        script_dir = os.path.dirname(os.path.abspath(__file__))
        data_dir = os.path.join(script_dir, '..', 'data')
        self.supersub = pd.read_csv(os.path.join(data_dir, 'OSM_Ontology_map_features.csv'), sep='\t', encoding='utf-8')
        self.key_list = pd.read_csv(os.path.join(data_dir, 'Key_List.csv'), sep='\t', encoding='utf-8')
        self.key_list = list(self.key_list['key'])
        self.supersub = self.supersub.drop_duplicates()
        self.dict_class = self.supersub.groupby('key')['value'].apply(list).reset_index(name='subclasses').set_index('key').to_dict()['subclasses']
        
        # Batch collections
        self.attractions_batch = []  # Attractions to create
        self.geography_batch = []  # Geography nodes (Country, State, City) to create/update
        
        # Track geography nodes we've seen (to avoid duplicates in batch)
        self.seen_countries = set()
        self.seen_states = set()
        self.seen_cities = set()
        
        # Store node locations for way centroid calculation
        # Note: This can use significant memory for large files
        # Consider using a more memory-efficient approach if needed
        self.node_locations = {}  # node_id -> (lat, lon)
        
        # City name normalization cache
        # Maps original city names to normalized names (removes state suffixes, fixes typos)
        self.city_name_cache = {}  # (original_city, state) -> normalized_city
        self.known_cities = {}  # (normalized_city, state, country) -> canonical_city_name
        # Used for fuzzy matching - stores all normalized city names per state
        self.city_names_by_state = defaultdict(set)  # state -> {normalized_city_names}
        
        # Counters
        self.processed_count = 0
        self.processed_nodes = 0
        self.processed_ways = 0
        self.processed_relations = 0
        self.skipped_count = 0
        self.imported_attractions = 0
        self.created_countries = 0
        self.created_states = 0
        self.created_cities = 0
        self.updated_cities = 0
        
        # Normalization statistics
        self.state_suffix_removed = 0
        self.typos_fixed = 0
        
        # Data quality statistics
        self.duplicate_entities_updated = 0
        
        # Track operators, brands, and networks for relationship creation
        self.operator_entities = defaultdict(set)  # operator_name -> {entity_ids}
        self.brand_entities = defaultdict(set)  # brand_name -> {entity_ids}
        self.network_entities = defaultdict(set)  # network_name -> {entity_ids}
        
        # Track relation members and their roles
        self.relation_members = []  # [(relation_id, member_id, member_type, role)]
    
    def _infer_state_from_filename(self, filename):
        """Infer state abbreviation from PBF filename (e.g., massachusetts-latest.osm.pbf -> 'Ma')"""
        if not filename:
            return None
        
        filename_lower = filename.lower()
        
        # Comprehensive US state name mappings (all 50 states + DC)
        state_mappings = {
            # Alabama
            'alabama': 'Al', 'al': 'Al',
            # Alaska
            'alaska': 'Ak', 'ak': 'Ak',
            # Arizona
            'arizona': 'Az', 'az': 'Az',
            # Arkansas
            'arkansas': 'Ar', 'ar': 'Ar',
            # California
            'california': 'Ca', 'cal': 'Ca', 'ca': 'Ca',
            # Colorado
            'colorado': 'Co', 'co': 'Co',
            # Connecticut
            'connecticut': 'Ct', 'ct': 'Ct',
            # Delaware
            'delaware': 'De', 'de': 'De',
            # Florida
            'florida': 'Fl', 'fl': 'Fl',
            # Georgia
            'georgia': 'Ga', 'ga': 'Ga',
            # Hawaii
            'hawaii': 'Hi', 'hi': 'Hi',
            # Idaho
            'idaho': 'Id', 'id': 'Id',
            # Illinois
            'illinois': 'Il', 'il': 'Il',
            # Indiana
            'indiana': 'In', 'in': 'In',
            # Iowa
            'iowa': 'Ia', 'ia': 'Ia',
            # Kansas
            'kansas': 'Ks', 'ks': 'Ks',
            # Kentucky
            'kentucky': 'Ky', 'ky': 'Ky',
            # Louisiana
            'louisiana': 'La', 'la': 'La',
            # Maine
            'maine': 'Me', 'me': 'Me',
            # Maryland
            'maryland': 'Md', 'md': 'Md',
            # Massachusetts
            'massachusetts': 'Ma', 'mass': 'Ma', 'ma': 'Ma',
            # Michigan
            'michigan': 'Mi', 'mi': 'Mi',
            # Minnesota
            'minnesota': 'Mn', 'mn': 'Mn',
            # Mississippi
            'mississippi': 'Ms', 'ms': 'Ms',
            # Missouri
            'missouri': 'Mo', 'mo': 'Mo',
            # Montana
            'montana': 'Mt', 'mt': 'Mt',
            # Nebraska
            'nebraska': 'Ne', 'ne': 'Ne',
            # Nevada
            'nevada': 'Nv', 'nv': 'Nv',
            # New Hampshire
            'new_hampshire': 'Nh', 'new hampshire': 'Nh', 'nh': 'Nh',
            # New Jersey
            'new_jersey': 'Nj', 'new jersey': 'Nj', 'nj': 'Nj',
            # New Mexico
            'new_mexico': 'Nm', 'new mexico': 'Nm', 'nm': 'Nm',
            # New York
            'new_york': 'Ny', 'new york': 'Ny', 'ny': 'Ny',
            # North Carolina
            'north_carolina': 'Nc', 'north carolina': 'Nc', 'nc': 'Nc',
            # North Dakota
            'north_dakota': 'Nd', 'north dakota': 'Nd', 'nd': 'Nd',
            # Ohio
            'ohio': 'Oh', 'oh': 'Oh',
            # Oklahoma
            'oklahoma': 'Ok', 'ok': 'Ok',
            # Oregon
            'oregon': 'Or', 'or': 'Or',
            # Pennsylvania
            'pennsylvania': 'Pa', 'pa': 'Pa',
            # Rhode Island
            'rhode_island': 'Ri', 'rhode island': 'Ri', 'ri': 'Ri',
            # South Carolina
            'south_carolina': 'Sc', 'south carolina': 'Sc', 'sc': 'Sc',
            # South Dakota
            'south_dakota': 'Sd', 'south dakota': 'Sd', 'sd': 'Sd',
            # Tennessee
            'tennessee': 'Tn', 'tn': 'Tn',
            # Texas
            'texas': 'Tx', 'tx': 'Tx',
            # Utah
            'utah': 'Ut', 'ut': 'Ut',
            # Vermont
            'vermont': 'Vt', 'vt': 'Vt',
            # Virginia
            'virginia': 'Va', 'va': 'Va',
            # Washington
            'washington': 'Wa', 'wa': 'Wa',
            # West Virginia
            'west_virginia': 'Wv', 'west virginia': 'Wv', 'wv': 'Wv',
            # Wisconsin
            'wisconsin': 'Wi', 'wi': 'Wi',
            # Wyoming
            'wyoming': 'Wy', 'wy': 'Wy',
            # District of Columbia
            'district_of_columbia': 'Dc', 'district of columbia': 'Dc', 'dc': 'Dc', 'washington_dc': 'Dc', 'washington dc': 'Dc'
        }
        
        for key, value in state_mappings.items():
            if key in filename_lower:
                return value
        
        return None
    
    def _normalize_state_name(self, state_name):
        """Normalize state name to standard abbreviation for comparison"""
        if not state_name:
            return None
        
        state_lower = state_name.lower().strip()
        
        # Comprehensive US state mappings (full name -> abbreviation)
        state_mappings = {
            # Full names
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
            # Common abbreviations (already normalized)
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
        
        # Check if already normalized abbreviation or full name
        if state_lower in state_mappings:
            return state_mappings[state_lower]
        
        # Return capitalized version if not found (for non-US states)
        return ' '.join(word.capitalize() for word in state_name.strip().split())
    
    def is_tourism_entity(self, tags):
        """Check if entity (node, way, or relation) has tourism-related tags"""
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
    
    def calculate_centroid(self, node_refs):
        """Calculate centroid from a list of node references"""
        if not node_refs:
            return None, None
        
        valid_coords = []
        for node_ref in node_refs:
            if node_ref in self.node_locations:
                lat, lon = self.node_locations[node_ref]
                if lat is not None and lon is not None:
                    valid_coords.append((lat, lon))
        
        if not valid_coords:
            return None, None
        
        # Calculate centroid (average of all coordinates)
        avg_lat = sum(coord[0] for coord in valid_coords) / len(valid_coords)
        avg_lon = sum(coord[1] for coord in valid_coords) / len(valid_coords)
        
        return avg_lat, avg_lon
    
    def normalize_city_name(self, city_name, state_name=None):
        """
        Normalize city name by removing state suffixes and fixing common issues
        Returns normalized city name
        """
        if not city_name:
            return None
        
        # Check cache first
        cache_key = (city_name, state_name)
        if cache_key in self.city_name_cache:
            return self.city_name_cache[cache_key]
        
        # Start with title case normalization
        normalized = ' '.join(word.capitalize() for word in city_name.strip().split())
        original = normalized
        
        # Remove state suffixes (comma-separated or space-separated)
        # Patterns: "City, MA", "City Ma", "City Massachusetts", etc.
        state_patterns = [
            r',\s*(MA|Massachusetts|Mass|MA\.|Mass\.|RI|Rhode Island|CT|Connecticut|NH|New Hampshire|VT|Vermont|ME|Maine)\s*$',
            r'\s+(MA|Massachusetts|Mass|MA\.|Mass\.|RI|Rhode Island|CT|Connecticut|NH|New Hampshire|VT|Vermont|ME|Maine)\s*$',
        ]
        
        for pattern in state_patterns:
            before = normalized
            normalized = re.sub(pattern, '', normalized, flags=re.IGNORECASE)
            if before != normalized:
                self.state_suffix_removed += 1
        
        normalized = normalized.strip()
        
        # Cache the result
        self.city_name_cache[cache_key] = normalized
        return normalized
    
    def find_similar_city(self, city_name, state_name, country_name, similarity_threshold=0.85):
        """
        Find similar city name using fuzzy matching (for typo correction)
        Returns canonical city name if similar one exists, otherwise returns normalized city_name
        """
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
            # Calculate similarity (0.0 to 1.0)
            similarity = SequenceMatcher(None, normalized.lower(), known_city.lower()).ratio()
            
            # Also check if one is a substring of the other (for cases like "Springfield" vs "Springield")
            if normalized.lower() in known_city.lower() or known_city.lower() in normalized.lower():
                similarity = max(similarity, 0.9)
            
            # Check for single character differences (typos)
            if len(normalized) > 3 and len(known_city) > 3:
                if abs(len(normalized) - len(known_city)) <= 1:
                    # Check if they differ by only 1 character
                    diff_count = sum(1 for a, b in zip(normalized.lower(), known_city.lower()) if a != b)
                    if diff_count <= 1:
                        similarity = max(similarity, 0.95)
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_match = known_city
        
        # If we found a similar city above threshold, use it
        if best_match and best_similarity >= similarity_threshold:
            # Use the canonical name (the one we saw first)
            canonical_key = (best_match, state_name, country_name)
            if canonical_key in self.known_cities:
                canonical_name = self.known_cities[canonical_key]
            else:
                canonical_name = best_match
            
            # Track typo fix if names are different
            if normalized != canonical_name:
                self.typos_fixed += 1
            
            # Cache this mapping
            self.city_name_cache[(city_name, state_name)] = canonical_name
            self.known_cities[cache_key] = canonical_name
            return canonical_name
        
        # No similar city found, this is a new city
        self.known_cities[cache_key] = normalized
        self.city_names_by_state[state_name].add(normalized)
        return normalized
    
    def extract_geography(self, tags):
        """
        Extract city, state, and country from tags
        Returns: (city_name, state_name, country_name)
        """
        city_name = None
        state_name = None
        country_name = None
        
        if isinstance(tags, dict):
            # Extract city
            for key in ['addr:city', 'city', 'addr:place', 'is_in:city']:
                if key in tags:
                    city_name = str(tags[key]).strip()
                    if city_name:
                        break
            
            # Extract state
            for key in ['addr:state', 'state', 'is_in:state', 'addr:province', 'province']:
                if key in tags:
                    state_name = str(tags[key]).strip()
                    if state_name:
                        break
            
            # Extract country
            for key in ['addr:country', 'country', 'is_in:country', 'addr:country_code']:
                if key in tags:
                    country_name = str(tags[key]).strip()
                    if country_name:
                        break
        else:
            # Handle iterable format
            for key, value in tags:
                key_str = str(key)
                value_str = str(value).strip()
                
                if not city_name and key_str in ['addr:city', 'city', 'addr:place', 'is_in:city']:
                    if value_str:
                        city_name = value_str
                elif not state_name and key_str in ['addr:state', 'state', 'is_in:state', 'addr:province', 'province']:
                    if value_str:
                        state_name = value_str
                elif not country_name and key_str in ['addr:country', 'country', 'is_in:country', 'addr:country_code']:
                    if value_str:
                        country_name = value_str
        
        # Normalize state and country first
        if state_name:
            state_name = ' '.join(word.capitalize() for word in state_name.strip().split())
            # Normalize state name to abbreviation (e.g., "Massachusetts" -> "Ma")
            # This prevents duplicate state nodes with different name formats
            state_name = self._normalize_state_name(state_name)
        if country_name:
            country_name = ' '.join(word.capitalize() for word in country_name.strip().split())
        
        # Normalize country values (Usa -> Us, United States -> Us, etc.)
        if country_name:
            country_lower = country_name.lower()
            if country_lower in ['usa', 'united states', 'united states of america', 'us']:
                country_name = 'Us'  # Standardize to 'Us'
        
        # Infer country from state if missing (US states)
        if not country_name and state_name:
            # Comprehensive US state abbreviations and names (all 50 states + DC)
            us_states = {
                # Abbreviations
                'Al', 'Ak', 'Az', 'Ar', 'Ca', 'Co', 'Ct', 'De', 'Fl', 'Ga', 'Hi', 'Id',
                'Il', 'In', 'Ia', 'Ks', 'Ky', 'La', 'Me', 'Md', 'Ma', 'Mi', 'Mn', 'Ms',
                'Mo', 'Mt', 'Ne', 'Nv', 'Nh', 'Nj', 'Nm', 'Ny', 'Nc', 'Nd', 'Oh', 'Ok',
                'Or', 'Pa', 'Ri', 'Sc', 'Sd', 'Tn', 'Tx', 'Ut', 'Vt', 'Va', 'Wa', 'Wv',
                'Wi', 'Wy', 'Dc',
                # Full names
                'Alabama', 'Alaska', 'Arizona', 'Arkansas', 'California', 'Colorado', 
                'Connecticut', 'Delaware', 'Florida', 'Georgia', 'Hawaii', 'Idaho',
                'Illinois', 'Indiana', 'Iowa', 'Kansas', 'Kentucky', 'Louisiana',
                'Maine', 'Maryland', 'Massachusetts', 'Michigan', 'Minnesota', 'Mississippi',
                'Missouri', 'Montana', 'Nebraska', 'Nevada', 'New Hampshire', 'New Jersey',
                'New Mexico', 'New York', 'North Carolina', 'North Dakota', 'Ohio', 'Oklahoma',
                'Oregon', 'Pennsylvania', 'Rhode Island', 'South Carolina', 'South Dakota',
                'Tennessee', 'Texas', 'Utah', 'Vermont', 'Virginia', 'Washington', 
                'West Virginia', 'Wisconsin', 'Wyoming', 'District Of Columbia'
            }
            if state_name in us_states or any(state_name.lower() == s.lower() for s in us_states):
                country_name = 'Us'  # Match the format used in city nodes
        
        # Normalize city name: remove state suffixes and fix typos
        if city_name:
            # First normalize (remove state suffixes)
            normalized_city = self.normalize_city_name(city_name, state_name)
            # Then find similar cities (typo correction)
            city_name = self.find_similar_city(normalized_city, state_name, country_name)
        
        return city_name, state_name, country_name
    
    def to_camel_case_classAppend(self, key, val):
        try:
            return self.supersub.loc[(self.supersub['value'] == val) & (self.supersub['key'] == key)]['appendedClass'].values[0]
        except:
            return None
    
    def to_camel_case_key(self, input_str):
        input_str = input_str.replace(':', '_')
        words = input_str.split('_')
        return words[0] + "".join(x.title() for x in words[1:])
    
    def flush_geography_batch(self):
        """Flush geography nodes (Country, State, City) to Neo4j using MERGE"""
        if not self.geography_batch:
            return
        
        # Sort by type to ensure correct order: Country -> State -> City
        type_order = {'Country': 0, 'State': 1, 'City': 2}
        sorted_batch = sorted(self.geography_batch, key=lambda x: type_order.get(x['type'], 99))
        
        with self.driver.session(database=self.database) as session:
            for geo_data in sorted_batch:
                try:
                    geo_type = geo_data['type']
                    
                    if geo_type == 'Country':
                        # MERGE Country node
                        query = """
                        MERGE (c:Country:Entity {name: $name})
                        ON CREATE SET c.id = 'country_' + elementId(c), c.createdAt = datetime()
                        ON MATCH SET c.updatedAt = datetime()
                        """
                        result = session.run(query, name=geo_data['name'])
                        self.created_countries += 1
                    
                    elif geo_type == 'State':
                        # MERGE State node with country context
                        # First ensure Country exists, then create State and link
                        query = """
                        MERGE (c:Country:Entity {name: $country})
                        ON CREATE SET c.id = 'country_' + elementId(c), c.createdAt = datetime()
                        WITH c
                        MERGE (s:State:Entity {name: $name, country: $country})
                        ON CREATE SET s.id = 'state_' + elementId(s), s.createdAt = datetime()
                        ON MATCH SET s.updatedAt = datetime()
                        MERGE (s)-[:IN_COUNTRY]->(c)
                        """
                        session.run(query, name=geo_data['name'], country=geo_data['country'])
                        self.created_states += 1
                    
                    elif geo_type == 'City':
                        # MERGE City node with state and country context (prevents duplicates)
                        # If city exists, just update timestamp - don't create duplicate
                        # Ensure State exists first, then create/update City and link
                        state_name = geo_data.get('state')
                        country_name = geo_data.get('country', 'Us')  # Default to 'Us' if missing
                        
                        if state_name:
                            # Ensure State exists first
                            query = """
                            MERGE (c:Country:Entity {name: $country})
                            ON CREATE SET c.id = 'country_' + elementId(c), c.createdAt = datetime()
                            WITH c
                            MERGE (s:State:Entity {name: $state, country: $country})
                            ON CREATE SET s.id = 'state_' + elementId(s), s.createdAt = datetime()
                            MERGE (s)-[:IN_COUNTRY]->(c)
                            WITH s
                            MERGE (city:City:Entity {name: $name, state: $state, country: $country})
                            ON CREATE SET 
                                city.id = 'city_' + elementId(city),
                                city.createdAt = datetime()
                            ON MATCH SET 
                                city.updatedAt = datetime()
                            MERGE (city)-[:IN_STATE]->(s)
                            """
                            result = session.run(query, 
                                               name=geo_data['name'], 
                                               state=state_name,
                                               country=country_name)
                        else:
                            # City without state - create standalone (shouldn't happen often)
                            query = """
                            MERGE (city:City:Entity {name: $name, state: $state, country: $country})
                            ON CREATE SET 
                                city.id = 'city_' + elementId(city),
                                city.createdAt = datetime()
                            ON MATCH SET 
                                city.updatedAt = datetime()
                            """
                            result = session.run(query, 
                                               name=geo_data['name'], 
                                               state=geo_data.get('state'),
                                               country=country_name)
                        
                        # Check if it was created or matched
                        summary = result.consume()
                        if summary.counters.nodes_created > 0:
                            self.created_cities += 1
                        else:
                            self.updated_cities += 1
                
                except Exception as e:
                    print(f"Error creating geography node: {e}")
        
        self.geography_batch = []
        self.seen_countries.clear()
        self.seen_states.clear()
        self.seen_cities.clear()
    
    def flush_attractions_batch(self):
        """Flush attractions batch to Neo4j and create LOCATED_IN relationships"""
        if not self.attractions_batch:
            return
        
        with self.driver.session(database=self.database) as session:
            for att_data in self.attractions_batch:
                try:
                    labels = list(att_data['labels'])
                    if 'Entity' not in labels:
                        labels.append('Entity')
                    # Add Attraction label for easier querying
                    if any('Tourism' in l or l in ['Museum', 'Hotel', 'Restaurant', 'Viewpoint', 'Attraction', 
                                                    'Aquarium', 'Gallery', 'Artwork', 'ThemePark', 'Zoo'] for l in labels):
                        if 'Attraction' not in labels:
                            labels.append('Attraction')
                    
                    label_str = ':'.join(labels)
                    entity_id = att_data['properties']['id']
                    
                    # MERGE entity - if exists, add/update properties; if not, create new
                    # This handles duplicates by merging properties into existing node
                    # ON MATCH: Uses += to merge properties - adds new ones, updates existing ones
                    # Note: Labels can't be dynamically added in ON MATCH, so we handle them separately
                    query = f"""
                    MERGE (a:Entity {{id: $id}})
                    ON CREATE SET a:{label_str}, a = $props
                    ON MATCH SET a += $update_props
                    """
                    # For update, exclude id (merge key) and only include non-null properties
                    # The += operator: adds new properties, updates existing ones with new values
                    # Example: existing {name: "Old", city: "Boston"} + new {name: "New", state: "MA"}
                    #         = result {name: "New", city: "Boston", state: "MA"}
                    update_props = {k: v for k, v in att_data['properties'].items() 
                                   if k != 'id' and v is not None}
                    
                    result = session.run(query, 
                                       id=entity_id, 
                                       props=att_data['properties'],
                                       update_props=update_props)
                    summary = result.consume()
                    
                    # Add labels to existing node if it already existed
                    if summary.counters.nodes_created == 0:
                        # Node already existed - add any new labels
                        for label in labels:
                            if label != 'Entity':  # Entity is always present
                                add_label_query = f"MATCH (a:Entity {{id: $id}}) SET a:{label}"
                                try:
                                    session.run(add_label_query, id=entity_id)
                                except:
                                    pass  # Label might already exist
                        self.duplicate_entities_updated += 1
                    else:
                        self.imported_attractions += 1
                    
                    # Create LOCATED_IN relationship to City (if city info available)
                    city_name = att_data.get('city_name')
                    state_name = att_data.get('state_name')
                    country_name = att_data.get('country_name')
                    
                    # Try to create relationship even if country is missing (match on city+state)
                    if city_name and state_name:
                        if country_name:
                            # Full match with country
                            rel_query = """
                            MATCH (a:Entity {id: $attraction_id})
                            MATCH (city:City {name: $city_name, state: $state_name, country: $country_name})
                            MERGE (a)-[:LOCATED_IN]->(city)
                            WITH city
                            SET city.attractionCount = COALESCE(city.attractionCount, 0) + 1
                            """
                            session.run(rel_query, 
                                       attraction_id=att_data['properties']['id'],
                                       city_name=city_name,
                                       state_name=state_name,
                                       country_name=country_name)
                        else:
                            # Match without country (more flexible)
                            rel_query = """
                            MATCH (a:Entity {id: $attraction_id})
                            MATCH (city:City {name: $city_name, state: $state_name})
                            MERGE (a)-[:LOCATED_IN]->(city)
                            WITH city
                            SET city.attractionCount = COALESCE(city.attractionCount, 0) + 1
                            """
                            try:
                                session.run(rel_query, 
                                           attraction_id=att_data['properties']['id'],
                                           city_name=city_name,
                                           state_name=state_name)
                            except:
                                pass  # Skip if no matching city found
                    
                    # Note: Only create LOCATED_IN to City (not to State)
                    # All entities are in the same state (MA, US) based on the PBF file
                
                except Exception as e:
                    pass
            
            # Create operator, brand, and network relationships after batch flush
            # (inside the with block so session is still open)
            self._create_operator_relationships(session)
            self._create_brand_relationships(session)
            self._create_network_relationships(session)
        
        if self.imported_attractions % 1000 == 0:
            print(f"  Imported {self.imported_attractions:,} attractions...", end='\r')
        
        self.attractions_batch = []
    
    def _create_operator_relationships(self, session):
        """Create OPERATED_BY relationships - group entities by operator"""
        if not self.operator_entities:
            return
        
        for operator_name, entity_ids in self.operator_entities.items():
            if not entity_ids:
                continue
            
            # Create or get Operator node
            operator_query = """
            MERGE (op:Operator:Entity {name: $name})
            ON CREATE SET op.id = 'operator_' + elementId(op), op.createdAt = datetime()
            RETURN op
            """
            session.run(operator_query, name=operator_name)
            
            # Link all entities with this operator to the Operator node
            entity_id_list = list(entity_ids)
            for entity_id in entity_id_list:
                query = """
                MATCH (e:Entity {id: $entity_id})
                MATCH (op:Operator {name: $operator_name})
                MERGE (e)-[:OPERATED_BY]->(op)
                """
                try:
                    session.run(query, entity_id=entity_id, operator_name=operator_name)
                except:
                    pass
        
        # Clear after processing
        self.operator_entities.clear()
    
    def _create_brand_relationships(self, session):
        """Create BRANDED_AS relationships - group entities by brand"""
        if not self.brand_entities:
            return
        
        for brand_name, entity_ids in self.brand_entities.items():
            if not entity_ids:
                continue
            
            # Create or get Brand node
            brand_query = """
            MERGE (b:Brand:Entity {name: $name})
            ON CREATE SET b.id = 'brand_' + elementId(b), b.createdAt = datetime()
            RETURN b
            """
            session.run(brand_query, name=brand_name)
            
            # Link all entities with this brand to the Brand node
            entity_id_list = list(entity_ids)
            for entity_id in entity_id_list:
                query = """
                MATCH (e:Entity {id: $entity_id})
                MATCH (b:Brand {name: $brand_name})
                MERGE (e)-[:BRANDED_AS]->(b)
                """
                try:
                    session.run(query, entity_id=entity_id, brand_name=brand_name)
                except:
                    pass
        
        # Clear after processing
        self.brand_entities.clear()
    
    def _create_network_relationships(self, session):
        """Create IN_NETWORK relationships - group entities by network"""
        if not self.network_entities:
            return
        
        for network_name, entity_ids in self.network_entities.items():
            if not entity_ids:
                continue
            
            # Create or get Network node
            network_query = """
            MERGE (n:Network:Entity {name: $name})
            ON CREATE SET n.id = 'network_' + elementId(n), n.createdAt = datetime()
            RETURN n
            """
            session.run(network_query, name=network_name)
            
            # Link all entities with this network to the Network node
            entity_id_list = list(entity_ids)
            for entity_id in entity_id_list:
                query = """
                MATCH (e:Entity {id: $entity_id})
                MATCH (net:Network {name: $network_name})
                MERGE (e)-[:IN_NETWORK]->(net)
                """
                try:
                    session.run(query, entity_id=entity_id, network_name=network_name)
                except:
                    pass
        
        # Clear after processing
        self.network_entities.clear()
    
    def _create_relation_member_relationships(self):
        """Create relationships from OSM relation members with their roles"""
        if not self.relation_members:
            return
        
        with self.driver.session(database=self.database) as session:
            for relation_id, member_id, member_type, role in self.relation_members:
                # Create relationship with role as property
                # Common roles: outer, inner, admin_centre, label, etc.
                query = """
                MATCH (r:Entity {id: $relation_id})
                MATCH (m:Entity {id: $member_id})
                MERGE (r)-[rel:MEMBER_OF {role: $role, memberType: $member_type}]->(m)
                """
                try:
                    session.run(query, 
                               relation_id=relation_id,
                               member_id=member_id,
                               role=role,
                               member_type=member_type)
                except:
                    pass  # Skip if entities don't exist (they might not be tourism-related)
    
    def process_entity(self, entity_id, entity_type, tags, lat=None, lon=None):
        """
        Process a single OSM entity (node, way, or relation) and prepare for Neo4j
        entity_type: 'node', 'way', or 'relation'
        """
        labels = set(['Entity'])
        properties = {'id': f'{entity_type}_{entity_id}', 'osmType': entity_type, 'osmId': str(entity_id)}
        
        # Add coordinates
        if lat is not None and lon is not None:
            properties['latitude'] = float(lat)
            properties['longitude'] = float(lon)
            properties['wkt'] = f'Point({lon} {lat})'
        
        # Add OSM link based on type
        if entity_type == 'node':
            properties['osmLink'] = f'https://www.openstreetmap.org/node/{entity_id}'
        elif entity_type == 'way':
            properties['osmLink'] = f'https://www.openstreetmap.org/way/{entity_id}'
        elif entity_type == 'relation':
            properties['osmLink'] = f'https://www.openstreetmap.org/relation/{entity_id}'
        
        # Extract geography
        city_name, state_name, country_name = self.extract_geography(tags)
        
        # Apply state filter if specified (use exact matching with normalized state names)
        if self.state_filter and state_name:
            # Normalize both for exact match
            filter_normalized = self._normalize_state_name(self.state_filter)
            state_normalized = self._normalize_state_name(state_name)
            if filter_normalized != state_normalized:
                self.skipped_count += 1
                return
        
        # Store geography info for relationship creation
        attraction_geo = {}
        if city_name:
            properties['city'] = city_name
            attraction_geo['city_name'] = city_name
        if state_name:
            properties['state'] = state_name
            attraction_geo['state_name'] = state_name
        if country_name:
            properties['country'] = country_name
            attraction_geo['country_name'] = country_name
        
        # Add geography nodes to batch (if not already seen in this batch)
        if country_name and country_name not in self.seen_countries:
            self.geography_batch.append({
                'type': 'Country',
                'name': country_name
            })
            self.seen_countries.add(country_name)
        
        if state_name and country_name:
            state_key = f"{state_name}::{country_name}"
            if state_key not in self.seen_states:
                self.geography_batch.append({
                    'type': 'State',
                    'name': state_name,
                    'country': country_name
                })
                self.seen_states.add(state_key)
        
        # Create city node if we have city and state (country can be inferred)
        if city_name and state_name:
            # Use country if available, otherwise it will be inferred in the City creation query
            city_country = country_name if country_name else 'Us'  # Default to 'Us' for US states
            city_key = f"{city_name}::{state_name}::{city_country}"
            if city_key not in self.seen_cities:
                self.geography_batch.append({
                    'type': 'City',
                    'name': city_name,
                    'state': state_name,
                    'country': city_country
                })
                self.seen_cities.add(city_key)
        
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
            
            # Track operator, brand, and network for relationship creation (will be tracked after entity ID is set)
            elif key == 'operator':
                properties['operator'] = val
            
            elif key == 'brand':
                properties['brand'] = val
            
            elif key == 'network':
                properties['network'] = val
            
            # Add travel-relevant properties (including OSM wiki/links)
            elif key in ['opening_hours', 'phone', 'website', 'email', 'addr:street',
                        'addr:postcode', 'wheelchair', 'fee', 'wikipedia', 'wikidata',
                        'addr:housenumber', 'addr:state', 'addr:country', 'addr:city',
                        'url', 'contact:website', 'contact:url', 'official_website']:
                prop_name = self.to_camel_case_key(key)
                properties[prop_name] = val
                
                # Also store OSM wiki links in a dedicated property for easy access
                if key == 'wikipedia':
                    properties['wikipediaLink'] = f'https://en.wikipedia.org/wiki/{val.replace(" ", "_")}'
                elif key == 'wikidata':
                    properties['wikidataLink'] = f'https://www.wikidata.org/wiki/{val}'
            
            # Add other properties from key_list
            elif key in self.key_list:
                prop_name = self.to_camel_case_key(key)
                properties[prop_name] = val
        
        # Track operator, brand, and network for relationship creation (now that entity ID is set)
        entity_id = properties.get('id')
        if entity_id:
            if 'operator' in properties:
                self.operator_entities[properties['operator']].add(entity_id)
            if 'brand' in properties:
                self.brand_entities[properties['brand']].add(entity_id)
            if 'network' in properties:
                self.network_entities[properties['network']].add(entity_id)
        
        # Add to attractions batch with geography info
        self.attractions_batch.append({
            'labels': labels,
            'properties': properties,
            **attraction_geo
        })
        
        # Flush if batch is full
        if len(self.attractions_batch) >= self.batch_size:
            self.flush_attractions_batch()
        
        # Flush geography batch periodically (every 100 items)
        if len(self.geography_batch) >= 100:
            self.flush_geography_batch()
    
    def node(self, n):
        """Handle OSM node - store location and process if tourism-related"""
        # Always store node location for way centroid calculation
        if n.location.valid():
            self.node_locations[n.id] = (n.location.lat, n.location.lon)
        
        # Only process nodes with tourism tags
        if len(n.tags) <= 1:
            return
        
        # Check if tourism node
        if not self.is_tourism_entity(n.tags):
            self.skipped_count += 1
            return
        
        self.processed_count += 1
        self.processed_nodes += 1
        if self.processed_count % 5000 == 0:
            print(f"  Processed {self.processed_count:,} tourism entities (N:{self.processed_nodes}, W:{self.processed_ways}, R:{self.processed_relations}), skipped {self.skipped_count:,}...")
        
        lat = n.location.lat if n.location.valid() else None
        lon = n.location.lon if n.location.valid() else None
        
        # Convert tags to dict
        tags_dict = {}
        for k, v in n.tags:
            tags_dict[str(k)] = str(v)
        
        self.process_entity(n.id, 'node', tags_dict, lat, lon)
    
    def way(self, w):
        """Handle OSM way - process if tourism-related"""
        if len(w.tags) <= 1:
            return
        
        # Check if tourism way
        if not self.is_tourism_entity(w.tags):
            self.skipped_count += 1
            return
        
        self.processed_count += 1
        self.processed_ways += 1
        if self.processed_count % 5000 == 0:
            print(f"  Processed {self.processed_count:,} tourism entities (N:{self.processed_nodes}, W:{self.processed_ways}, R:{self.processed_relations}), skipped {self.skipped_count:,}...")
        
        # Convert tags to dict
        tags_dict = {}
        for k, v in w.tags:
            tags_dict[str(k)] = str(v)
        
        # Get node references for centroid calculation
        node_refs = [node.ref for node in w.nodes]
        
        # Calculate centroid from node locations
        lat, lon = self.calculate_centroid(node_refs)
        
        # Process the way
        self.process_entity(w.id, 'way', tags_dict, lat, lon)
    
    def relation(self, r):
        """Handle OSM relation - process if tourism-related"""
        if len(r.tags) <= 1:
            return
        
        # Check if tourism relation
        if not self.is_tourism_entity(r.tags):
            self.skipped_count += 1
            return
        
        self.processed_count += 1
        self.processed_relations += 1
        if self.processed_count % 5000 == 0:
            print(f"  Processed {self.processed_count:,} tourism entities (N:{self.processed_nodes}, W:{self.processed_ways}, R:{self.processed_relations}), skipped {self.skipped_count:,}...")
        
        # Convert tags to dict
        tags_dict = {}
        for k, v in r.tags:
            tags_dict[str(k)] = str(v)
        
        # Try to get location from relation members
        # Relations can have nodes, ways, and other relations as members
        # For simplicity, we'll try to get location from node members
        node_refs = []
        relation_id = f'relation_{r.id}'
        
        # Extract member roles for relationship creation
        for member in r.members:
            if member.type == 'n':  # Node member
                node_refs.append(member.ref)
                # Track relation member with role
                member_id = f'node_{member.ref}'
                role = member.role if member.role else 'member'
                self.relation_members.append((relation_id, member_id, 'node', role))
            elif member.type == 'w':  # Way member
                member_id = f'way_{member.ref}'
                role = member.role if member.role else 'member'
                self.relation_members.append((relation_id, member_id, 'way', role))
            elif member.type == 'r':  # Relation member
                member_id = f'relation_{member.ref}'
                role = member.role if member.role else 'member'
                self.relation_members.append((relation_id, member_id, 'relation', role))
        
        # Calculate centroid from node member locations
        lat, lon = self.calculate_centroid(node_refs)
        
        # Process the relation
        self.process_entity(r.id, 'relation', tags_dict, lat, lon)
    
    def finish(self):
        """Called when processing is complete"""
        # Flush remaining batches
        self.flush_attractions_batch()
        self.flush_geography_batch()
        
        # Create relation member relationships with roles
        self._create_relation_member_relationships()
        
        # Final flush of operator, brand, and network relationships
        with self.driver.session(database=self.database) as session:
            self._create_operator_relationships(session)
            self._create_brand_relationships(session)
            self._create_network_relationships(session)
        
        print(f"\n\nImport complete!")
        print(f"Processed {self.processed_count:,} tourism entities:")
        print(f"  - Nodes: {self.processed_nodes:,}")
        print(f"  - Ways: {self.processed_ways:,}")
        print(f"  - Relations: {self.processed_relations:,}")
        print(f"Skipped {self.skipped_count:,} non-tourism entities")
        print(f"Imported {self.imported_attractions:,} attractions to Neo4j")
        print(f"Created/Updated geography:")
        print(f"  - Countries: {self.created_countries}")
        print(f"  - States: {self.created_states}")
        print(f"  - Cities: {self.created_cities} created, {self.updated_cities} updated")
        print(f"\nCity name normalization:")
        print(f"  - State suffixes removed: {self.state_suffix_removed:,}")
        print(f"  - Typos fixed (merged similar names): {self.typos_fixed:,}")
        print(f"\nDuplicate handling:")
        print(f"  - Existing entities updated with new properties: {self.duplicate_entities_updated:,}")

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
    
    # Get PBF file and optional state filter
    pbf_file = sys.argv[1] if len(sys.argv) > 1 else "massachusetts-251201.osm.pbf"
    state_filter = sys.argv[2] if len(sys.argv) > 2 else None
    
    # If file doesn't exist, try looking in parent directory
    if not os.path.exists(pbf_file):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        parent_dir = os.path.join(script_dir, '..', '..')
        parent_pbf = os.path.join(parent_dir, pbf_file)
        if os.path.exists(parent_pbf):
            pbf_file = parent_pbf
        else:
            print(f"Error: PBF file not found: {pbf_file}")
            print(f"Also tried: {parent_pbf}")
            print("\nPlease provide the full path to your OSM PBF file.")
            print("Example: python3 scripts/osm_to_neo4j_travel_hierarchical.py ../massachusetts-251201.osm.pbf [StateName]")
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
                    session.run("CREATE RANGE INDEX IF NOT EXISTS FOR (n:Country) ON (n.name)")
                    session.run("CREATE RANGE INDEX IF NOT EXISTS FOR (n:State) ON (n.name)")
                    session.run("CREATE RANGE INDEX IF NOT EXISTS FOR (n:State) ON (n.country)")
                    session.run("CREATE RANGE INDEX IF NOT EXISTS FOR (n:City) ON (n.name)")
                    session.run("CREATE RANGE INDEX IF NOT EXISTS FOR (n:City) ON (n.state)")
                    session.run("CREATE RANGE INDEX IF NOT EXISTS FOR (n:City) ON (n.country)")
                except:
                    # Fall back to Neo4j 4.x syntax
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.id)")
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.name)")
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:Country) ON (n.name)")
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:State) ON (n.name)")
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:State) ON (n.country)")
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:City) ON (n.name)")
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:City) ON (n.state)")
                    session.run("CREATE INDEX IF NOT EXISTS FOR (n:City) ON (n.country)")
                print("Indexes created\n")
            except Exception as e:
                print(f"Index creation: {e}\n")
        
        # Create handler
        print(f"Processing OSM file: {pbf_file}")
        if state_filter:
            print(f"Filtering for state: {state_filter}")
        print("Processing tourism/attraction entities (nodes, ways, and relations)...")
        print("Creating geography hierarchy: Country -> State -> City -> Attractions\n")
        
        # Extract filename from path for state inference
        pbf_filename = os.path.basename(pbf_file) if pbf_file else None
        
        handler = HierarchicalTravelOSM2Neo4jHandler(driver, database, 
                                                     state_filter=state_filter, 
                                                     batch_size=1000,
                                                     pbf_filename=pbf_filename)
        
        start_time = time.time()
        handler.apply_file(pbf_file)
        handler.finish()
        
        elapsed = time.time() - start_time
        print(f"\nTotal time: {elapsed:.2f} seconds ({elapsed/60:.2f} minutes)")
        
        # Show summary
        with driver.session(database=database) as session:
            # Total nodes
            result = session.run("MATCH (n) RETURN count(n) as count")
            node_count = result.single()['count']
            
            # Geography summary
            result = session.run("MATCH (c:Country) RETURN count(c) as count")
            country_count = result.single()['count']
            
            result = session.run("MATCH (s:State) RETURN count(s) as count")
            state_count = result.single()['count']
            
            result = session.run("MATCH (city:City) RETURN count(city) as count")
            city_count = result.single()['count']
            
            result = session.run("MATCH (a:Attraction) RETURN count(a) as count")
            attraction_count = result.single()['count']
            
            # Breakdown by OSM entity type
            result = session.run("MATCH (n:Entity) WHERE n.osmType IS NOT NULL RETURN n.osmType as type, count(n) as count ORDER BY count DESC")
            entity_breakdown = list(result)
            
            print("\n" + "="*60)
            print("Database Summary:")
            print("="*60)
            print(f"Total nodes: {node_count:,}")
            print(f"\nEntity Types:")
            for record in entity_breakdown:
                print(f"  {record['type'].title()}s: {record['count']:,}")
            print(f"\nGeography Hierarchy:")
            print(f"  Countries: {country_count}")
            print(f"  States: {state_count}")
            print(f"  Cities: {city_count}")
            print(f"  Attractions: {attraction_count:,}")
            
            # Top cities by attraction count
            result = session.run("""
                MATCH (city:City)
                RETURN city.name as name, city.state as state, city.country as country, 
                       COALESCE(city.attractionCount, 0) as count
                ORDER BY count DESC
                LIMIT 10
            """)
            
            print("\nTop cities by attraction count:")
            for record in result:
                location = f"{record['name']}"
                if record['state']:
                    location += f", {record['state']}"
                if record['country']:
                    location += f", {record['country']}"
                print(f"  {location}: {record['count']} attractions")
            
            # States breakdown
            result = session.run("""
                MATCH (s:State)
                OPTIONAL MATCH (city:City)-[:IN_STATE]->(s)
                RETURN s.name as name, s.country as country, count(city) as city_count
                ORDER BY city_count DESC
                LIMIT 10
            """)
            
            print("\nTop states by city count:")
            for record in result:
                location = f"{record['name']}"
                if record['country']:
                    location += f", {record['country']}"
                print(f"  {location}: {record['city_count']} cities")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()

if __name__ == '__main__':
    main()

