#!/usr/bin/env python3
"""
Export City Data Issues to Excel

This script finds and exports:
1. Entities without city property
2. Entities with multiple LOCATED_IN relationships
3. Entities with city property but missing LOCATED_IN relationship
"""

import sys
import os
import argparse
from datetime import datetime

# Add parent directory to path to import config
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(script_dir, '..'))

from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
from neo4j import GraphDatabase

try:
    import pandas as pd
except ImportError:
    print("ERROR: pandas package not found!")
    print("Please install it with: pip install pandas openpyxl")
    sys.exit(1)


def export_city_issues(output_file=None):
    """Export all city data issues to Excel"""
    
    if output_file is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = os.path.join(script_dir, f"city_data_issues_{timestamp}.xlsx")
    
    # Connect to Neo4j
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    try:
        with driver.session(database=NEO4J_DATABASE) as session:
            all_data = {}
            
            # 1. Entities without city property
            print("Finding entities without city property...")
            query1 = """
            MATCH (a:Attraction)
            WHERE a.city IS NULL
            RETURN a.id as id,
                   a.name as name,
                   a.state as state,
                   a.country as country,
                   a.latitude as latitude,
                   a.longitude as longitude,
                   labels(a) as types,
                   a.website as website,
                   a.phone as phone,
                   a.osmLink as osm_link
            ORDER BY a.name
            """
            result = session.run(query1)
            entities_no_city = []
            for record in result:
                types = [t for t in record['types'] if t not in ['Entity', 'Attraction']]
                entity_type = types[0] if types else 'Attraction'
                entities_no_city.append({
                    'ID': record['id'],
                    'Name': record['name'] or 'N/A',
                    'Type': entity_type,
                    'State': record.get('state') or 'N/A',
                    'Country': record.get('country') or 'N/A',
                    'Latitude': record.get('latitude'),
                    'Longitude': record.get('longitude'),
                    'Website': record.get('website') or '',
                    'Phone': record.get('phone') or '',
                    'OSM Link': record.get('osm_link') or ''
                })
            all_data['No City Property'] = entities_no_city
            print(f"  Found {len(entities_no_city)} entities without city property")
            
            # 2. Entities with multiple LOCATED_IN relationships
            print("Finding entities with multiple LOCATED_IN relationships...")
            query2 = """
            MATCH (a:Attraction)-[r:LOCATED_IN]->(c:City)
            WITH a, count(r) as rel_count, collect(c.name) as cities
            WHERE rel_count > 1
            RETURN a.id as id,
                   a.name as name,
                   a.city as city_property,
                   a.state as state,
                   a.country as country,
                   rel_count as relationship_count,
                   cities as city_names,
                   labels(a) as types
            ORDER BY rel_count DESC, a.name
            """
            result = session.run(query2)
            entities_multiple = []
            for record in result:
                types = [t for t in record['types'] if t not in ['Entity', 'Attraction']]
                entity_type = types[0] if types else 'Attraction'
                entities_multiple.append({
                    'ID': record['id'],
                    'Name': record['name'] or 'N/A',
                    'Type': entity_type,
                    'City Property': record.get('city_property') or 'N/A',
                    'State': record.get('state') or 'N/A',
                    'Country': record.get('country') or 'N/A',
                    'Relationship Count': record['relationship_count'],
                    'City Names': ', '.join(record['city_names'])
                })
            all_data['Multiple Relationships'] = entities_multiple
            print(f"  Found {len(entities_multiple)} entities with multiple LOCATED_IN relationships")
            
            # 3. Entities with city property but missing LOCATED_IN relationship
            print("Finding entities with city property but missing LOCATED_IN relationship...")
            query3 = """
            MATCH (a:Attraction)
            WHERE a.city IS NOT NULL
            AND NOT (a)-[:LOCATED_IN]->()
            RETURN a.id as id,
                   a.name as name,
                   a.city as city,
                   a.state as state,
                   a.country as country,
                   a.latitude as latitude,
                   a.longitude as longitude,
                   labels(a) as types,
                   a.website as website,
                   a.phone as phone,
                   a.osmLink as osm_link
            ORDER BY a.name
            """
            result = session.run(query3)
            entities_missing_rel = []
            for record in result:
                types = [t for t in record['types'] if t not in ['Entity', 'Attraction']]
                entity_type = types[0] if types else 'Attraction'
                entities_missing_rel.append({
                    'ID': record['id'],
                    'Name': record['name'] or 'N/A',
                    'Type': entity_type,
                    'City': record['city'] or 'N/A',
                    'State': record.get('state') or 'N/A',
                    'Country': record.get('country') or 'N/A',
                    'Latitude': record.get('latitude'),
                    'Longitude': record.get('longitude'),
                    'Website': record.get('website') or '',
                    'Phone': record.get('phone') or '',
                    'OSM Link': record.get('osm_link') or ''
                })
            all_data['Missing Relationship'] = entities_missing_rel
            print(f"  Found {len(entities_missing_rel)} entities with city but missing relationship")
            
            # Write to Excel with multiple sheets
            print(f"\nExporting to: {output_file}")
            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                for sheet_name, data in all_data.items():
                    if data:
                        df = pd.DataFrame(data)
                        df.to_excel(writer, sheet_name=sheet_name, index=False)
                        
                        # Adjust column widths
                        worksheet = writer.sheets[sheet_name]
                        for idx, col in enumerate(df.columns):
                            max_length = max(
                                df[col].astype(str).map(len).max(),
                                len(str(col))
                            )
                            worksheet.column_dimensions[chr(65 + idx)].width = min(max_length + 2, 50)
                    else:
                        # Create empty sheet with headers
                        empty_df = pd.DataFrame()
                        empty_df.to_excel(writer, sheet_name=sheet_name, index=False)
                
                # Summary sheet
                summary_data = {
                    'Issue Type': [
                        'Entities without city property',
                        'Entities with multiple LOCATED_IN relationships',
                        'Entities with city property but missing LOCATED_IN relationship',
                        'Export Date'
                    ],
                    'Count': [
                        len(entities_no_city),
                        len(entities_multiple),
                        len(entities_missing_rel),
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    ]
                }
                summary_df = pd.DataFrame(summary_data)
                summary_df.to_excel(writer, sheet_name='Summary', index=False)
            
            print(f"✓ Successfully exported to {output_file}")
            print(f"\nSummary:")
            print(f"  - No city property: {len(entities_no_city)}")
            print(f"  - Multiple relationships: {len(entities_multiple)}")
            print(f"  - Missing relationship: {len(entities_missing_rel)}")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()


def main():
    parser = argparse.ArgumentParser(description='Export city data issues to Excel')
    parser.add_argument('--output', type=str, default=None,
                       help='Output Excel file path (default: city_data_issues_TIMESTAMP.xlsx)')
    
    args = parser.parse_args()
    
    export_city_issues(output_file=args.output)


if __name__ == '__main__':
    main()

