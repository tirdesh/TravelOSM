#!/usr/bin/env python3
"""
Comprehensive Neo4j Database Audit Script
Analyzes data structure, schema consistency, and data quality metrics
"""
from neo4j import GraphDatabase
import os
import importlib.util
import json
from datetime import datetime
from collections import defaultdict

def load_config():
    """Load Neo4j configuration from config file or environment variables"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, '..', 'config', 'neo4j_config.py')
    
    uri = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "")
    database = os.getenv("NEO4J_DATABASE", "neo4j")
    
    if os.path.exists(config_path):
        spec = importlib.util.spec_from_file_location("neo4j_config", config_path)
        neo4j_config = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(neo4j_config)
        uri = getattr(neo4j_config, 'NEO4J_URI', uri)
        user = getattr(neo4j_config, 'NEO4J_USER', user)
        password = getattr(neo4j_config, 'NEO4J_PASSWORD', password) or password
        database = getattr(neo4j_config, 'NEO4J_DATABASE', database)
    
    return uri, user, password, database

def audit_database():
    """Run comprehensive database audit"""
    uri, user, password, database = load_config()
    
    if not password:
        print("❌ Error: Neo4j password not set")
        print("   Set NEO4J_PASSWORD environment variable or update config file")
        return None
    
    driver = GraphDatabase.driver(uri, auth=(user, password))
    audit_results = {
        'timestamp': datetime.now().isoformat(),
        'database': database,
        'uri': uri,
        'node_counts': {},
        'relationship_counts': {},
        'schema_issues': [],
        'data_quality': {},
        'geography_hierarchy': {},
        'top_cities': [],
        'duplicate_analysis': {},
        'property_coverage': {},
        'recommendations': []
    }
    
    try:
        with driver.session(database=database) as session:
            print("=" * 80)
            print("COMPREHENSIVE NEO4J DATABASE AUDIT")
            print("=" * 80)
            print(f"Database: {database}")
            print(f"Timestamp: {audit_results['timestamp']}\n")
            
            # 1. Total node count
            print("1. NODE COUNTS")
            print("-" * 80)
            result = session.run("MATCH (n) RETURN count(n) as count")
            total_nodes = result.single()['count']
            print(f"Total nodes: {total_nodes:,}")
            audit_results['total_nodes'] = total_nodes
            
            if total_nodes == 0:
                print("\n⚠️  Database is empty! No data imported.")
                audit_results['schema_issues'].append("Database is empty")
                return audit_results
            
            # 2. Nodes by label
            print("\nNodes by label:")
            result = session.run("""
                MATCH (n)
                UNWIND labels(n) as label
                RETURN label, count(*) as count
                ORDER BY count DESC
            """)
            node_counts = {}
            for record in result:
                label = record['label']
                count = record['count']
                node_counts[label] = count
                print(f"  {label}: {count:,}")
            audit_results['node_counts'] = node_counts
            
            # 3. Relationship counts
            print("\n2. RELATIONSHIP COUNTS")
            print("-" * 80)
            result = session.run("MATCH ()-[r]->() RETURN count(r) as count")
            total_rels = result.single()['count']
            print(f"Total relationships: {total_rels:,}")
            audit_results['total_relationships'] = total_rels
            
            print("\nRelationships by type:")
            result = session.run("""
                MATCH ()-[r]->()
                RETURN type(r) as rel_type, count(*) as count
                ORDER BY count DESC
            """)
            rel_counts = {}
            for record in result:
                rel_type = record['rel_type']
                count = record['count']
                rel_counts[rel_type] = count
                print(f"  {rel_type}: {count:,}")
            audit_results['relationship_counts'] = rel_counts
            
            # 4. Schema consistency checks
            print("\n3. SCHEMA CONSISTENCY CHECKS")
            print("-" * 80)
            
            # Check for BRANDED_AS vs HAS_BRAND
            branded_as_count = rel_counts.get('BRANDED_AS', 0)
            has_brand_count = rel_counts.get('HAS_BRAND', 0)
            
            print(f"BRANDED_AS relationships: {branded_as_count:,}")
            print(f"HAS_BRAND relationships: {has_brand_count:,}")
            
            if branded_as_count > 0 and has_brand_count > 0:
                audit_results['schema_issues'].append(
                    "Both BRANDED_AS and HAS_BRAND relationships exist - inconsistency detected"
                )
                print("  ⚠️  WARNING: Both relationship types exist - should use only one")
            elif has_brand_count > 0:
                audit_results['schema_issues'].append(
                    "Uses HAS_BRAND but import script creates BRANDED_AS - mismatch"
                )
                print("  ⚠️  WARNING: HAS_BRAND found but import script creates BRANDED_AS")
            elif branded_as_count > 0:
                print("  ✓ Using BRANDED_AS (consistent with import script)")
            
            # Check for Network nodes
            network_count = node_counts.get('Network', 0)
            in_network_count = rel_counts.get('IN_NETWORK', 0)
            
            print(f"\nNetwork nodes: {network_count:,}")
            print(f"IN_NETWORK relationships: {in_network_count:,}")
            
            if network_count == 0 and in_network_count == 0:
                audit_results['schema_issues'].append(
                    "No Network nodes or IN_NETWORK relationships found - feature not implemented"
                )
                print("  ⚠️  NOTE: Network support not yet implemented")
            elif network_count > 0 or in_network_count > 0:
                print("  ✓ Network support found")
            
            # 5. Geography hierarchy integrity
            print("\n4. GEOGRAPHY HIERARCHY")
            print("-" * 80)
            
            result = session.run("MATCH (c:Country) RETURN count(c) as count")
            countries = result.single()['count']
            
            result = session.run("MATCH (s:State) RETURN count(s) as count")
            states = result.single()['count']
            
            result = session.run("MATCH (city:City) RETURN count(city) as count")
            cities = result.single()['count']
            
            print(f"Countries: {countries:,}")
            print(f"States: {states:,}")
            print(f"Cities: {cities:,}")
            
            audit_results['geography_hierarchy'] = {
                'countries': countries,
                'states': states,
                'cities': cities
            }
            
            # Check IN_COUNTRY relationships
            result = session.run("""
                MATCH (s:State)-[r:IN_COUNTRY]->(c:Country)
                RETURN count(r) as count
            """)
            state_to_country = result.single()['count']
            print(f"State→Country (IN_COUNTRY): {state_to_country:,}")
            
            if states > 0 and state_to_country == 0:
                audit_results['schema_issues'].append(
                    f"States exist ({states}) but no IN_COUNTRY relationships found"
                )
                print("  ⚠️  WARNING: States without IN_COUNTRY relationships")
            
            # Check IN_STATE relationships
            result = session.run("""
                MATCH (city:City)-[r:IN_STATE]->(s:State)
                RETURN count(r) as count
            """)
            city_to_state = result.single()['count']
            print(f"City→State (IN_STATE): {city_to_state:,}")
            
            # Check LOCATED_IN relationships
            result = session.run("""
                MATCH (a:Attraction)-[r:LOCATED_IN]->(city:City)
                RETURN count(r) as count
            """)
            attraction_to_city = result.single()['count']
            attraction_count = node_counts.get('Attraction', 0)
            print(f"Attraction→City (LOCATED_IN): {attraction_to_city:,} / {attraction_count:,} attractions")
            
            if attraction_count > 0:
                coverage = (attraction_to_city / attraction_count * 100) if attraction_count > 0 else 0
                print(f"  Coverage: {coverage:.1f}%")
                if coverage < 90:
                    audit_results['schema_issues'].append(
                        f"Only {coverage:.1f}% of attractions have LOCATED_IN relationships"
                    )
            
            # 6. Top cities
            print("\n5. TOP CITIES BY ATTRACTION COUNT")
            print("-" * 80)
            result = session.run("""
                MATCH (city:City)
                RETURN city.name as name, city.state as state, city.country as country,
                       COALESCE(city.attractionCount, 0) as count
                ORDER BY count DESC
                LIMIT 20
            """)
            top_cities = []
            for record in result:
                city_info = {
                    'name': record['name'],
                    'state': record['state'],
                    'country': record['country'],
                    'attraction_count': record['count']
                }
                top_cities.append(city_info)
                location = record['name']
                if record['state']:
                    location += f", {record['state']}"
                print(f"  {location}: {record['count']:,} attractions")
            audit_results['top_cities'] = top_cities
            
            # 7. Duplicate city analysis
            print("\n6. DUPLICATE CITY ANALYSIS")
            print("-" * 80)
            result = session.run("""
                MATCH (city:City)
                RETURN city.name as name, city.state as state, count(*) as count
                ORDER BY count DESC
                HAVING count > 1
                LIMIT 10
            """)
            duplicates = list(result)
            if duplicates:
                print(f"Found {len(duplicates)} duplicate city entries:")
                for record in duplicates:
                    print(f"  {record['name']}, {record['state']}: {record['count']} duplicates")
                audit_results['schema_issues'].append(
                    f"Found {len(duplicates)} duplicate city entries"
                )
            else:
                print("  ✓ No duplicate cities found")
            
            # 8. Data quality - property coverage
            print("\n7. DATA QUALITY - PROPERTY COVERAGE")
            print("-" * 80)
            
            result = session.run("""
                MATCH (n:Attraction)
                RETURN 
                    count(n) as total,
                    count(n.name) as with_name,
                    count(n.latitude) as with_lat,
                    count(n.longitude) as with_lon,
                    count(n.city) as with_city,
                    count(n.phone) as with_phone,
                    count(n.website) as with_website,
                    count(n.email) as with_email,
                    count(n.openingHours) as with_hours,
                    count(n.wheelchair) as with_wheelchair,
                    count(n.fee) as with_fee,
                    count(n.cuisine) as with_cuisine,
                    count(n.description) as with_description
            """)
            coverage = result.single()
            total = coverage['total']
            
            properties = [
                ('name', 'with_name'),
                ('latitude', 'with_lat'),
                ('longitude', 'with_lon'),
                ('city', 'with_city'),
                ('phone', 'with_phone'),
                ('website', 'with_website'),
                ('email', 'with_email'),
                ('openingHours', 'with_hours'),
                ('wheelchair', 'with_wheelchair'),
                ('fee', 'with_fee'),
                ('cuisine', 'with_cuisine'),
                ('description', 'with_description')
            ]
            
            property_coverage = {}
            for prop_name, count_key in properties:
                count = coverage[count_key]
                percentage = (count / total * 100) if total > 0 else 0
                property_coverage[prop_name] = {
                    'count': count,
                    'percentage': percentage
                }
                print(f"  {prop_name}: {count:,}/{total:,} ({percentage:.1f}%)")
            
            audit_results['property_coverage'] = property_coverage
            
            # Check coordinate completeness
            coord_coverage = property_coverage.get('latitude', {}).get('percentage', 0)
            if coord_coverage < 90:
                audit_results['schema_issues'].append(
                    f"Only {coord_coverage:.1f}% of attractions have coordinates"
                )
            
            # 9. Operator and Brand analysis
            print("\n8. OPERATOR AND BRAND ANALYSIS")
            print("-" * 80)
            
            operator_count = node_counts.get('Operator', 0)
            brand_count = node_counts.get('Brand', 0)
            
            print(f"Operator nodes: {operator_count:,}")
            print(f"Brand nodes: {brand_count:,}")
            
            if operator_count > 0:
                result = session.run("""
                    MATCH (a:Attraction)-[:OPERATED_BY]->(o:Operator)
                    RETURN count(DISTINCT o) as operators, count(a) as attractions
                """)
                op_data = result.single()
                print(f"  {op_data['operators']} operators with {op_data['attractions']} attractions")
            
            if brand_count > 0:
                # Check which relationship type is used
                if branded_as_count > 0:
                    result = session.run("""
                        MATCH (a:Attraction)-[:BRANDED_AS]->(b:Brand)
                        RETURN count(DISTINCT b) as brands, count(a) as attractions
                    """)
                elif has_brand_count > 0:
                    result = session.run("""
                        MATCH (a:Attraction)-[:HAS_BRAND]->(b:Brand)
                        RETURN count(DISTINCT b) as brands, count(a) as attractions
                    """)
                else:
                    result = None
                
                if result:
                    brand_data = result.single()
                    print(f"  {brand_data['brands']} brands with {brand_data['attractions']} attractions")
            
            # 10. OSM Type distribution
            print("\n9. OSM TYPE DISTRIBUTION")
            print("-" * 80)
            result = session.run("""
                MATCH (n:Entity)
                WHERE n.osmType IS NOT NULL
                RETURN n.osmType as type, count(n) as count
                ORDER BY count DESC
            """)
            osm_types = {}
            for record in result:
                osm_types[record['type']] = record['count']
                print(f"  {record['type']}: {record['count']:,}")
            
            # 11. Generate recommendations
            print("\n10. RECOMMENDATIONS")
            print("-" * 80)
            recommendations = []
            
            if branded_as_count > 0 and has_brand_count > 0:
                recommendations.append(
                    "Fix relationship inconsistency: Choose either BRANDED_AS or HAS_BRAND consistently"
                )
            
            if network_count == 0:
                recommendations.append(
                    "Add Network support to import script to enable network explorer feature"
                )
            
            if coord_coverage < 95:
                recommendations.append(
                    f"Improve coordinate coverage: Currently {coord_coverage:.1f}%, aim for >95%"
                )
            
            if attraction_to_city < attraction_count * 0.9:
                recommendations.append(
                    "Ensure all attractions have LOCATED_IN relationships to cities"
                )
            
            coverage_low = [p for p, data in property_coverage.items() 
                          if data['percentage'] < 50 and p not in ['email', 'description']]
            if coverage_low:
                recommendations.append(
                    f"Improve property coverage for: {', '.join(coverage_low)}"
                )
            
            if duplicates:
                recommendations.append(
                    "Resolve duplicate city entries using merge operations"
                )
            
            if not recommendations:
                recommendations.append("No critical issues found - database is in good shape!")
            
            for i, rec in enumerate(recommendations, 1):
                print(f"  {i}. {rec}")
            
            audit_results['recommendations'] = recommendations
            
            # 12. Summary
            print("\n" + "=" * 80)
            print("AUDIT SUMMARY")
            print("=" * 80)
            print(f"Total nodes: {total_nodes:,}")
            print(f"Total relationships: {total_rels:,}")
            print(f"Schema issues found: {len(audit_results['schema_issues'])}")
            print(f"Recommendations: {len(recommendations)}")
            
            if audit_results['schema_issues']:
                print("\n⚠️  Schema Issues:")
                for issue in audit_results['schema_issues']:
                    print(f"  - {issue}")
            
            print("\n" + "=" * 80)
            
            return audit_results
            
    except Exception as e:
        print(f"❌ Error during audit: {e}")
        import traceback
        traceback.print_exc()
        audit_results['error'] = str(e)
        return audit_results
    finally:
        driver.close()

def save_audit_report(audit_results, output_file=None):
    """Save audit results to JSON file"""
    if not audit_results:
        return
    
    if output_file is None:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = os.path.join(script_dir, f"audit_report_{timestamp}.json")
    
    with open(output_file, 'w') as f:
        json.dump(audit_results, f, indent=2)
    
    print(f"\n📄 Audit report saved to: {output_file}")
    return output_file

def main():
    """Main function"""
    print("Starting comprehensive database audit...\n")
    
    audit_results = audit_database()
    
    if audit_results:
        # Save report
        report_file = save_audit_report(audit_results)
        
        # Return exit code based on issues found
        if audit_results.get('schema_issues'):
            print("\n⚠️  Audit completed with issues found")
            return 1
        else:
            print("\n✅ Audit completed successfully")
            return 0
    else:
        print("\n❌ Audit failed")
        return 1

if __name__ == '__main__':
    exit(main())

