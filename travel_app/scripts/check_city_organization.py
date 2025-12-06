#!/usr/bin/env python3
"""
Check if OSM data is organized by city (geographic clustering)
This helps determine if we can optimize processing by city batching
"""
import osmium
import sys
import os
from collections import defaultdict

class CityOrganizationChecker(osmium.SimpleHandler):
    def __init__(self, sample_size=10000):
        osmium.SimpleHandler.__init__(self)
        self.sample_size = sample_size
        self.processed = 0
        self.city_sequence = []  # Track city order as we process
        self.city_positions = defaultdict(list)  # Track positions where each city appears
        self.last_city = None
        self.city_changes = 0  # Count how many times city changes
        self.same_city_streaks = []  # Track consecutive same-city entities
        self.current_streak = 0
        
    def get_city_from_tags(self, tags):
        """Extract city from tags"""
        if isinstance(tags, dict):
            for key in ['addr:city', 'city', 'addr:place', 'is_in:city']:
                if key in tags:
                    return str(tags[key]).strip()
        else:
            for k, v in tags:
                if str(k) in ['addr:city', 'city', 'addr:place', 'is_in:city']:
                    return str(v).strip()
        return None
    
    def node(self, n):
        if len(n.tags) <= 1:
            return
        
        if self.processed >= self.sample_size:
            return
        
        city = self.get_city_from_tags(n.tags)
        if city:
            self.city_sequence.append(city)
            self.city_positions[city].append(self.processed)
            
            if city != self.last_city:
                self.city_changes += 1
                if self.last_city is not None:
                    self.same_city_streaks.append(self.current_streak)
                self.current_streak = 1
            else:
                self.current_streak += 1
            
            self.last_city = city
            self.processed += 1
            
            if self.processed % 1000 == 0:
                print(f"  Processed {self.processed:,} entities...", flush=True)
    
    def way(self, w):
        if len(w.tags) <= 1:
            return
        
        if self.processed >= self.sample_size:
            return
        
        city = self.get_city_from_tags(w.tags)
        if city:
            self.city_sequence.append(city)
            self.city_positions[city].append(self.processed)
            
            if city != self.last_city:
                self.city_changes += 1
                if self.last_city is not None:
                    self.same_city_streaks.append(self.current_streak)
                self.current_streak = 1
            else:
                self.current_streak += 1
            
            self.last_city = city
            self.processed += 1
            
            if self.processed % 1000 == 0:
                print(f"  Processed {self.processed:,} entities...", flush=True)
    
    def relation(self, r):
        if len(r.tags) <= 1:
            return
        
        if self.processed >= self.sample_size:
            return
        
        city = self.get_city_from_tags(r.tags)
        if city:
            self.city_sequence.append(city)
            self.city_positions[city].append(self.processed)
            
            if city != self.last_city:
                self.city_changes += 1
                if self.last_city is not None:
                    self.same_city_streaks.append(self.current_streak)
                self.current_streak = 1
            else:
                self.current_streak += 1
            
            self.last_city = city
            self.processed += 1
            
            if self.processed % 1000 == 0:
                print(f"  Processed {self.processed:,} entities...", flush=True)
    
    def analyze(self):
        """Analyze city organization"""
        if not self.city_sequence:
            return None
        
        total_entities = len(self.city_sequence)
        unique_cities = len(self.city_positions)
        avg_streak = sum(self.same_city_streaks) / len(self.same_city_streaks) if self.same_city_streaks else 0
        
        # Calculate city distribution
        city_counts = {city: len(positions) for city, positions in self.city_positions.items()}
        
        # Check if cities are clustered (low change rate = clustered)
        change_rate = self.city_changes / total_entities if total_entities > 0 else 1.0
        
        return {
            'total_entities': total_entities,
            'unique_cities': unique_cities,
            'city_changes': self.city_changes,
            'change_rate': change_rate,
            'avg_streak': avg_streak,
            'city_counts': city_counts,
            'is_clustered': change_rate < 0.1  # Less than 10% changes = clustered
        }

def main():
    # Get PBF file path
    script_dir = os.path.dirname(os.path.abspath(__file__))
    default_pbf = os.path.join(script_dir, '..', '..', 'massachusetts-251201.osm.pbf')
    
    # Parse arguments
    if len(sys.argv) > 1:
        # Check if first arg is a number (sample size) or file path
        if sys.argv[1].isdigit():
            # First arg is sample size, use default file
            pbf_file = default_pbf
            sample_size = int(sys.argv[1])
        elif os.path.exists(sys.argv[1]) or sys.argv[1].endswith('.osm.pbf'):
            # First arg is file path
            pbf_file = sys.argv[1]
            sample_size = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 10000
        else:
            # Try as file path anyway
            pbf_file = sys.argv[1]
            sample_size = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 10000
    else:
        pbf_file = default_pbf
        sample_size = 10000
    
    if not os.path.exists(pbf_file):
        print(f"Error: PBF file not found: {pbf_file}")
        print("\nUsage: python3 check_city_organization.py [path/to/file.osm.pbf] [sample_size]")
        return
    
    print(f"Checking city organization in: {pbf_file}")
    print(f"Sample size: {sample_size:,} entities\n")
    
    checker = CityOrganizationChecker(sample_size=sample_size)
    try:
        checker.apply_file(pbf_file)
    except Exception as e:
        print(f"Error processing OSM file: {e}")
        import traceback
        traceback.print_exc()
        return
    
    results = checker.analyze()
    if not results:
        print("No entities with city data found in sample.")
        return
    
    print("\n" + "="*60)
    print("CITY ORGANIZATION ANALYSIS")
    print("="*60)
    print(f"Total entities analyzed: {results['total_entities']:,}")
    print(f"Unique cities found: {results['unique_cities']}")
    print(f"City changes: {results['city_changes']:,}")
    print(f"Change rate: {results['change_rate']:.2%}")
    print(f"Average same-city streak: {results['avg_streak']:.1f} entities")
    print(f"\nOrganization: {'✅ CLUSTERED by city' if results['is_clustered'] else '❌ NOT clustered (random order)'}")
    
    print(f"\nTop 10 cities by frequency:")
    sorted_cities = sorted(results['city_counts'].items(), key=lambda x: x[1], reverse=True)[:10]
    for city, count in sorted_cities:
        print(f"  {city}: {count:,} entities")
    
    print("\n" + "="*60)
    print("CONCLUSION:")
    if results['is_clustered']:
        print("✅ Data IS organized by city - can optimize with city-based batching")
    else:
        print("❌ Data is NOT organized by city - entities are in random order")
        print("   Optimization: Cannot batch by city, must process sequentially")
    print("="*60)

if __name__ == '__main__':
    main()

