#!/usr/bin/env python3
"""
Export attractions missing city data to Excel file

This script exports all attractions that are missing city information
to an Excel file for review.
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


def export_untagged_attractions(output_file=None, limit=None):
    """Export attractions missing city data to Excel"""
    
    if output_file is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = os.path.join(script_dir, f"untagged_attractions_{timestamp}.xlsx")
    
    # Connect to Neo4j
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    try:
        with driver.session(database=NEO4J_DATABASE) as session:
            # Query for attractions missing city data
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
                   a.city as city,
                   a.state as state,
                   a.country as country,
                   a.website as website,
                   a.phone as phone,
                   a.email as email,
                   labels(a) as types,
                   a.osmLink as osm_link,
                   r IS NOT NULL as has_relationship,
                   c.name as city_node_name
            ORDER BY a.name
            """
            
            if limit:
                query += f" LIMIT {limit}"
            
            print("Querying Neo4j for untagged attractions...")
            result = session.run(query)
            
            # Collect data
            attractions = []
            for record in result:
                types = [t for t in record['types'] if t not in ['Entity', 'Attraction']]
                attraction_type = types[0] if types else 'Attraction'
                
                attractions.append({
                    'ID': record['id'],
                    'Name': record['name'] or 'N/A',
                    'Type': attraction_type,
                    'Latitude': record['latitude'],
                    'Longitude': record['longitude'],
                    'City (Property)': record['city'] or 'MISSING',
                    'State': record['state'] or 'MISSING',
                    'Country': record['country'] or 'MISSING',
                    'Has LOCATED_IN Relationship': 'Yes' if record['has_relationship'] else 'No',
                    'City Node Name': record['city_node_name'] or 'N/A',
                    'Website': record['website'] or '',
                    'Phone': record['phone'] or '',
                    'Email': record['email'] or '',
                    'OSM Link': record['osm_link'] or ''
                })
            
            if not attractions:
                print("No untagged attractions found!")
                return
            
            # Create DataFrame
            df = pd.DataFrame(attractions)
            
            # Create summary statistics
            total = len(df)
            missing_city_prop = len(df[df['City (Property)'] == 'MISSING'])
            missing_relationship = len(df[df['Has LOCATED_IN Relationship'] == 'No'])
            has_coords = len(df[df['Latitude'].notna() & df['Longitude'].notna()])
            
            print(f"\nFound {total:,} untagged attractions")
            print(f"  - Missing city property: {missing_city_prop:,}")
            print(f"  - Missing LOCATED_IN relationship: {missing_relationship:,}")
            print(f"  - Have coordinates: {has_coords:,}")
            
            # Write to Excel with formatting
            print(f"\nExporting to: {output_file}")
            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                # Main data sheet
                df.to_excel(writer, sheet_name='Untagged Attractions', index=False)
                
                # Summary sheet
                summary_data = {
                    'Metric': [
                        'Total Untagged Attractions',
                        'Missing City Property',
                        'Missing LOCATED_IN Relationship',
                        'Have Coordinates',
                        'Export Date'
                    ],
                    'Value': [
                        total,
                        missing_city_prop,
                        missing_relationship,
                        has_coords,
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    ]
                }
                summary_df = pd.DataFrame(summary_data)
                summary_df.to_excel(writer, sheet_name='Summary', index=False)
                
                # Get worksheet to adjust column widths
                worksheet = writer.sheets['Untagged Attractions']
                for idx, col in enumerate(df.columns):
                    max_length = max(
                        df[col].astype(str).map(len).max(),
                        len(str(col))
                    )
                    # Set column width (with some padding)
                    worksheet.column_dimensions[chr(65 + idx)].width = min(max_length + 2, 50)
            
            print(f"✓ Successfully exported {total:,} attractions to {output_file}")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.close()


def main():
    parser = argparse.ArgumentParser(description='Export untagged attractions to Excel')
    parser.add_argument('--output', type=str, default=None,
                       help='Output Excel file path (default: untagged_attractions_TIMESTAMP.xlsx)')
    parser.add_argument('--limit', type=int, default=None,
                       help='Limit number of attractions to export (for testing)')
    
    args = parser.parse_args()
    
    export_untagged_attractions(output_file=args.output, limit=args.limit)


if __name__ == '__main__':
    main()

