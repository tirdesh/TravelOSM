#!/usr/bin/env python3
"""
Check OSM PBF file directly for missing attractions
"""
import osmium
import sys
import os

# Missing attractions to check
MISSING_ATTRACTIONS = {
    "Boston Public Garden": ["public garden", "boston public garden"],
    "Old State House": ["old state house"],
    "Isabella Stewart Gardner Museum": ["gardner museum", "isabella gardner"],
    "Charles River Esplanade": ["esplanade", "charles river esplanade"],
    "Museum of Fine Arts": ["museum of fine arts", "mfa"],
    "Boston Common": ["boston common"]  # Check if it's a way/relation
}

class AttractionChecker(osmium.SimpleHandler):
    def __init__(self):
        osmium.SimpleHandler.__init__(self)
        self.found = {}
        for name in MISSING_ATTRACTIONS.keys():
            self.found[name] = []
    
    def node(self, n):
        if not n.tags:
            return
        
        name = None
        tags_dict = {}
        for tag in n.tags:
            tags_dict[tag.k] = tag.v
            if tag.k == 'name':
                name = tag.v
        
        if not name:
            return
        
        name_lower = name.lower()
        
        # Check each attraction
        for attraction_name, search_terms in MISSING_ATTRACTIONS.items():
            for term in search_terms:
                if term.lower() in name_lower:
                    self.found[attraction_name].append({
                        'type': 'node',
                        'id': n.id,
                        'name': name,
                        'tags': dict(tags_dict),
                        'lat': n.location.lat if n.location.valid() else None,
                        'lon': n.location.lon if n.location.valid() else None
                    })
                    break
    
    def way(self, w):
        if not w.tags:
            return
        
        name = None
        tags_dict = {}
        for tag in w.tags:
            tags_dict[tag.k] = tag.v
            if tag.k == 'name':
                name = tag.v
        
        if not name:
            return
        
        name_lower = name.lower()
        
        # Check each attraction
        for attraction_name, search_terms in MISSING_ATTRACTIONS.items():
            for term in search_terms:
                if term.lower() in name_lower:
                    self.found[attraction_name].append({
                        'type': 'way',
                        'id': w.id,
                        'name': name,
                        'tags': dict(tags_dict)
                    })
                    break
    
    def relation(self, r):
        if not r.tags:
            return
        
        name = None
        tags_dict = {}
        for tag in r.tags:
            tags_dict[tag.k] = tag.v
            if tag.k == 'name':
                name = tag.v
        
        if not name:
            return
        
        name_lower = name.lower()
        
        # Check each attraction
        for attraction_name, search_terms in MISSING_ATTRACTIONS.items():
            for term in search_terms:
                if term.lower() in name_lower:
                    self.found[attraction_name].append({
                        'type': 'relation',
                        'id': r.id,
                        'name': name,
                        'tags': dict(tags_dict)
                    })
                    break

def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    pbf_file = os.path.join(script_dir, '..', '..', 'massachusetts-251201.osm.pbf')
    
    if not os.path.exists(pbf_file):
        print(f"Error: PBF file not found at {pbf_file}")
        print("Please ensure the Massachusetts OSM PBF file is in the project root")
        return
    
    print("=" * 80)
    print("Checking OSM PBF File for Missing Attractions")
    print("=" * 80)
    print(f"File: {pbf_file}")
    print(f"Size: {os.path.getsize(pbf_file) / (1024*1024):.1f} MB")
    print("\nScanning OSM data...")
    print("(This may take a few minutes)\n")
    
    checker = AttractionChecker()
    
    try:
        checker.apply_file(pbf_file)
    except Exception as e:
        print(f"Error processing file: {e}")
        import traceback
        traceback.print_exc()
        return
    
    print("=" * 80)
    print("RESULTS")
    print("=" * 80)
    
    for attraction_name in MISSING_ATTRACTIONS.keys():
        print(f"\n{attraction_name}:")
        print("-" * 80)
        
        if checker.found[attraction_name]:
            for item in checker.found[attraction_name]:
                print(f"  ✓ Found ({item['type']} {item['id']}): {item['name']}")
                if 'lat' in item and item['lat']:
                    print(f"    Location: {item['lat']}, {item['lon']}")
                
                # Show relevant tags
                relevant_tags = []
                for key in ['tourism', 'leisure', 'historic', 'amenity', 'place', 'landuse']:
                    if key in item['tags']:
                        relevant_tags.append(f"{key}={item['tags'][key]}")
                if relevant_tags:
                    print(f"    Tags: {', '.join(relevant_tags)}")
        else:
            print(f"  ✗ Not found in OSM PBF file")
    
    # Summary
    found_count = sum(1 for name in MISSING_ATTRACTIONS.keys() if checker.found[name])
    print(f"\n\n{'='*80}")
    print("SUMMARY")
    print(f"{'='*80}")
    print(f"Found in OSM: {found_count}/{len(MISSING_ATTRACTIONS)}")
    print(f"Missing from OSM: {len(MISSING_ATTRACTIONS) - found_count}/{len(MISSING_ATTRACTIONS)}")

if __name__ == '__main__':
    main()

