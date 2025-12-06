#!/usr/bin/env python3
"""
Comprehensive Neo4j Database Exploration Script
Explores the database structure, entities, relationships, and sample data
Generates detailed documentation markdown file
"""
from neo4j import GraphDatabase
import os
import importlib.util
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

def get_node_labels(session):
    """Get all node labels and their counts"""
    result = session.run("""
        MATCH (n)
        UNWIND labels(n) as label
        RETURN label, count(*) as count
        ORDER BY count DESC
    """)
    return {record['label']: record['count'] for record in result}

def get_relationship_types(session):
    """Get all relationship types and their counts"""
    result = session.run("""
        MATCH ()-[r]->()
        RETURN type(r) as rel_type, count(*) as count
        ORDER BY count DESC
    """)
    return {record['rel_type']: record['count'] for record in result}

def get_sample_entities(session, label, limit=5):
    """Get sample entities for a given label"""
    query = f"""
        MATCH (n:{label})
        RETURN n
        LIMIT {limit}
    """
    result = session.run(query)
    samples = []
    for record in result:
        node = record['n']
        samples.append(dict(node.items()))
    return samples

def get_entity_properties(session, label):
    """Get all properties used by entities with a given label"""
    query = f"""
        MATCH (n:{label})
        RETURN keys(n) as properties
        LIMIT 1000
    """
    result = session.run(query)
    all_properties = set()
    for record in result:
        all_properties.update(record['properties'])
    return sorted(all_properties)

def get_property_statistics(session, label, property_name):
    """Get statistics for a specific property"""
    query = f"""
        MATCH (n:{label})
        WHERE n.{property_name} IS NOT NULL
        RETURN 
            count(n) as count,
            count(DISTINCT n.{property_name}) as distinct_values,
            collect(DISTINCT n.{property_name})[0..10] as sample_values
    """
    result = session.run(query)
    return result.single()

def get_top_cities(session, limit=20):
    """Get top cities by attraction count"""
    query = """
        MATCH (city:City)
        OPTIONAL MATCH (a:Attraction)-[:LOCATED_IN]->(city)
        RETURN city.name as name, city.state as state, city.country as country,
               count(a) as attraction_count
        ORDER BY attraction_count DESC
        LIMIT $limit
    """
    result = session.run(query, limit=limit)
    return [dict(record) for record in result]

def get_attraction_types(session):
    """Get distribution of attraction types (labels)"""
    query = """
        MATCH (a:Attraction)
        UNWIND labels(a) as label
        WITH label
        WHERE label <> 'Entity' AND label <> 'Attraction'
        RETURN label, count(*) as count
        ORDER BY count DESC
    """
    result = session.run(query)
    return {record['label']: record['count'] for record in result}

def get_relationship_patterns(session):
    """Get all relationship patterns (from -> type -> to)"""
    query = """
        MATCH (a)-[r]->(b)
        WITH labels(a)[0] as from_label, 
             type(r) as rel_type, 
             labels(b)[0] as to_label
        RETURN from_label, rel_type, to_label, count(*) as count
        ORDER BY count DESC
    """
    result = session.run(query)
    patterns = []
    for record in result:
        patterns.append({
            'from': record['from_label'],
            'type': record['rel_type'],
            'to': record['to_label'],
            'count': record['count']
        })
    return patterns

def get_operators_with_locations(session, limit=10):
    """Get top operators by location count"""
    query = """
        MATCH (a:Attraction)-[:OPERATED_BY]->(o:Operator)
        RETURN o.name as name, count(a) as location_count,
               collect(DISTINCT a.city)[0..5] as cities
        ORDER BY location_count DESC
        LIMIT $limit
    """
    result = session.run(query, limit=limit)
    return [dict(record) for record in result]

def get_brands_with_locations(session, limit=10):
    """Get top brands by location count"""
    query = """
        MATCH (a:Attraction)-[:BRANDED_AS]->(b:Brand)
        RETURN b.name as name, count(a) as location_count,
               collect(DISTINCT a.city)[0..5] as cities
        ORDER BY location_count DESC
        LIMIT $limit
    """
    result = session.run(query, limit=limit)
    return [dict(record) for record in result]

def get_nearby_relationships_stats(session):
    """Get statistics about NEARBY relationships"""
    query = """
        MATCH (a1:Attraction)-[r:NEARBY]->(a2:Attraction)
        RETURN 
            count(r) as total_relationships,
            avg(r.distanceKm) as avg_distance,
            min(r.distanceKm) as min_distance,
            max(r.distanceKm) as max_distance,
            percentileCont(r.distanceKm, 0.5) as median_distance
    """
    result = session.run(query)
    return result.single()

def explore_database():
    """Main exploration function"""
    uri, user, password, database = load_config()
    
    if not password:
        print("❌ Error: Neo4j password not set")
        return None
    
    driver = GraphDatabase.driver(uri, auth=(user, password))
    
    exploration_data = {
        'timestamp': datetime.now().isoformat(),
        'database': database,
        'uri': uri,
        'node_labels': {},
        'relationship_types': {},
        'sample_data': {},
        'property_coverage': {},
        'top_cities': [],
        'attraction_types': {},
        'relationship_patterns': [],
        'operators': [],
        'brands': [],
        'nearby_stats': {}
    }
    
    try:
        with driver.session(database=database) as session:
            print("🔍 Exploring Neo4j Database...")
            print("=" * 80)
            
            # Total counts
            print("\n1. Getting total node and relationship counts...")
            result = session.run("MATCH (n) RETURN count(n) as count")
            total_nodes = result.single()['count']
            result = session.run("MATCH ()-[r]->() RETURN count(r) as count")
            total_relationships = result.single()['count']
            
            exploration_data['total_nodes'] = total_nodes
            exploration_data['total_relationships'] = total_relationships
            
            print(f"   Total nodes: {total_nodes:,}")
            print(f"   Total relationships: {total_relationships:,}")
            
            if total_nodes == 0:
                print("\n⚠️  Database is empty!")
                return exploration_data
            
            # Node labels
            print("\n2. Analyzing node labels...")
            node_labels = get_node_labels(session)
            exploration_data['node_labels'] = node_labels
            print(f"   Found {len(node_labels)} unique labels")
            
            # Relationship types
            print("\n3. Analyzing relationship types...")
            relationship_types = get_relationship_types(session)
            exploration_data['relationship_types'] = relationship_types
            print(f"   Found {len(relationship_types)} relationship types")
            
            # Attraction types
            print("\n4. Analyzing attraction types...")
            attraction_types = get_attraction_types(session)
            exploration_data['attraction_types'] = attraction_types
            print(f"   Found {len(attraction_types)} attraction subtypes")
            
            # Sample data for each label
            print("\n5. Collecting sample data...")
            for label in node_labels.keys():
                if node_labels[label] > 0:
                    print(f"   Sampling {label}...")
                    samples = get_sample_entities(session, label, limit=3)
                    exploration_data['sample_data'][label] = samples
            
            # Property coverage for Attractions
            print("\n6. Analyzing property coverage...")
            if 'Attraction' in node_labels:
                properties = get_entity_properties(session, 'Attraction')
                property_stats = {}
                for prop in properties[:20]:  # Limit to first 20 most common
                    try:
                        stats = get_property_statistics(session, 'Attraction', prop)
                        property_stats[prop] = {
                            'count': stats['count'],
                            'distinct_values': stats['distinct_values'],
                            'sample_values': stats['sample_values']
                        }
                    except:
                        pass
                exploration_data['property_coverage'] = property_stats
                print(f"   Analyzed {len(property_stats)} properties")
            
            # Top cities
            print("\n7. Getting top cities...")
            top_cities = get_top_cities(session, limit=20)
            exploration_data['top_cities'] = top_cities
            print(f"   Found {len(top_cities)} top cities")
            
            # Relationship patterns
            print("\n8. Analyzing relationship patterns...")
            patterns = get_relationship_patterns(session)
            exploration_data['relationship_patterns'] = patterns
            print(f"   Found {len(patterns)} relationship patterns")
            
            # Operators
            if 'Operator' in node_labels and node_labels['Operator'] > 0:
                print("\n9. Getting top operators...")
                operators = get_operators_with_locations(session, limit=10)
                exploration_data['operators'] = operators
                print(f"   Found {len(operators)} top operators")
            
            # Brands
            if 'Brand' in node_labels and node_labels['Brand'] > 0:
                print("\n10. Getting top brands...")
                brands = get_brands_with_locations(session, limit=10)
                exploration_data['brands'] = brands
                print(f"   Found {len(brands)} top brands")
            
            # Nearby relationships
            if 'NEARBY' in relationship_types:
                print("\n11. Analyzing NEARBY relationships...")
                nearby_stats = get_nearby_relationships_stats(session)
                exploration_data['nearby_stats'] = dict(nearby_stats)
                print(f"   Found {nearby_stats['total_relationships']:,} NEARBY relationships")
            
            print("\n✅ Database exploration complete!")
            return exploration_data
            
    except Exception as e:
        print(f"❌ Error during exploration: {e}")
        import traceback
        traceback.print_exc()
        return None
    finally:
        driver.close()

def generate_markdown_documentation(exploration_data, output_file=None):
    """Generate markdown documentation from exploration data"""
    if not exploration_data:
        return None
    
    if output_file is None:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        output_file = os.path.join(script_dir, '..', 'DATABASE_EXPLORATION.md')
    
    md = []
    md.append("# Neo4j Database Exploration Report")
    md.append("")
    md.append(f"**Generated:** {exploration_data['timestamp']}")
    md.append(f"**Database:** {exploration_data['database']}")
    md.append(f"**URI:** {exploration_data['uri']}")
    md.append("")
    md.append("---")
    md.append("")
    
    # Overview
    md.append("## Overview")
    md.append("")
    md.append(f"- **Total Nodes:** {exploration_data.get('total_nodes', 0):,}")
    md.append(f"- **Total Relationships:** {exploration_data.get('total_relationships', 0):,}")
    md.append(f"- **Node Labels:** {len(exploration_data['node_labels'])}")
    md.append(f"- **Relationship Types:** {len(exploration_data['relationship_types'])}")
    md.append("")
    
    # Node Labels
    md.append("## Node Labels")
    md.append("")
    md.append("| Label | Count |")
    md.append("|-------|-------|")
    for label, count in sorted(exploration_data['node_labels'].items(), 
                              key=lambda x: x[1], reverse=True):
        md.append(f"| `{label}` | {count:,} |")
    md.append("")
    
    # Relationship Types
    md.append("## Relationship Types")
    md.append("")
    md.append("| Type | Count |")
    md.append("|------|-------|")
    for rel_type, count in sorted(exploration_data['relationship_types'].items(),
                                 key=lambda x: x[1], reverse=True):
        md.append(f"| `{rel_type}` | {count:,} |")
    md.append("")
    
    # Relationship Patterns
    md.append("## Relationship Patterns")
    md.append("")
    md.append("| From | Relationship | To | Count |")
    md.append("|------|-------------|----|-------|")
    for pattern in exploration_data['relationship_patterns']:
        md.append(f"| `{pattern['from']}` | `{pattern['type']}` | `{pattern['to']}` | {pattern['count']:,} |")
    md.append("")
    
    # Attraction Types
    if exploration_data['attraction_types']:
        md.append("## Attraction Types Distribution")
        md.append("")
        md.append("| Type | Count |")
        md.append("|------|-------|")
        for att_type, count in sorted(exploration_data['attraction_types'].items(),
                                     key=lambda x: x[1], reverse=True):
            md.append(f"| `{att_type}` | {count:,} |")
        md.append("")
    
    # Top Cities
    if exploration_data['top_cities']:
        md.append("## Top Cities by Attraction Count")
        md.append("")
        md.append("| Rank | City | State | Country | Attractions |")
        md.append("|------|------|-------|---------|-------------|")
        for i, city in enumerate(exploration_data['top_cities'][:20], 1):
            md.append(f"| {i} | {city['name']} | {city.get('state', 'N/A')} | {city.get('country', 'N/A')} | {city['attraction_count']:,} |")
        md.append("")
    
    # Property Coverage
    if exploration_data['property_coverage']:
        md.append("## Property Coverage for Attractions")
        md.append("")
        md.append("| Property | Entities with Property | Distinct Values | Sample Values |")
        md.append("|----------|------------------------|-----------------|---------------|")
        for prop, stats in sorted(exploration_data['property_coverage'].items()):
            sample_str = ', '.join([str(v)[:30] for v in stats['sample_values'][:3]])
            if len(sample_str) > 50:
                sample_str = sample_str[:47] + "..."
            md.append(f"| `{prop}` | {stats['count']:,} | {stats['distinct_values']:,} | {sample_str} |")
        md.append("")
    
    # Sample Data
    md.append("## Sample Data by Entity Type")
    md.append("")
    for label, samples in exploration_data['sample_data'].items():
        if samples:
            md.append(f"### {label} (Sample)")
            md.append("")
            for i, sample in enumerate(samples[:3], 1):
                md.append(f"**Example {i}:**")
                md.append("```json")
                # Format sample data nicely
                formatted = {}
                for key, value in sample.items():
                    if value is not None:
                        if isinstance(value, float):
                            formatted[key] = round(value, 6)
                        else:
                            formatted[key] = str(value)[:100]  # Truncate long values
                import json
                md.append(json.dumps(formatted, indent=2))
                md.append("```")
                md.append("")
    
    # Operators
    if exploration_data['operators']:
        md.append("## Top Operators by Location Count")
        md.append("")
        md.append("| Operator | Locations | Sample Cities |")
        md.append("|----------|-----------|---------------|")
        for op in exploration_data['operators']:
            cities_str = ', '.join([str(c) for c in op.get('cities', [])[:3] if c])
            md.append(f"| {op['name']} | {op['location_count']:,} | {cities_str} |")
        md.append("")
    
    # Brands
    if exploration_data['brands']:
        md.append("## Top Brands by Location Count")
        md.append("")
        md.append("| Brand | Locations | Sample Cities |")
        md.append("|-------|-----------|---------------|")
        for brand in exploration_data['brands']:
            cities_str = ', '.join([str(c) for c in brand.get('cities', [])[:3] if c])
            md.append(f"| {brand['name']} | {brand['location_count']:,} | {cities_str} |")
        md.append("")
    
    # Nearby Statistics
    if exploration_data['nearby_stats']:
        stats = exploration_data['nearby_stats']
        md.append("## NEARBY Relationship Statistics")
        md.append("")
        md.append(f"- **Total Relationships:** {stats.get('total_relationships', 0):,}")
        if stats.get('avg_distance'):
            md.append(f"- **Average Distance:** {stats['avg_distance']:.2f} km")
            md.append(f"- **Minimum Distance:** {stats['min_distance']:.2f} km")
            md.append(f"- **Maximum Distance:** {stats['max_distance']:.2f} km")
            md.append(f"- **Median Distance:** {stats['median_distance']:.2f} km")
        md.append("")
    
    # Entity Structure Details
    md.append("## Entity Structure Details")
    md.append("")
    
    # Attraction structure
    if 'Attraction' in exploration_data['node_labels']:
        md.append("### Attraction Nodes")
        md.append("")
        md.append("Attractions are the core entities in the knowledge graph. They represent:")
        md.append("- Museums, galleries, parks, monuments")
        md.append("- Restaurants, cafes, bars")
        md.append("- Hotels, accommodations")
        md.append("- Entertainment venues")
        md.append("- Natural features and viewpoints")
        md.append("")
        md.append("**Key Relationships:**")
        md.append("- `LOCATED_IN` → City")
        md.append("- `OPERATED_BY` → Operator (if applicable)")
        md.append("- `BRANDED_AS` → Brand (if applicable)")
        md.append("- `NEARBY` → Other Attractions (spatial relationships)")
        md.append("")
    
    # Geography structure
    if any(x in exploration_data['node_labels'] for x in ['City', 'State', 'Country']):
        md.append("### Geography Hierarchy")
        md.append("")
        md.append("The graph uses a hierarchical geography structure:")
        md.append("")
        md.append("```")
        md.append("Country ← IN_COUNTRY ← State ← IN_STATE ← City ← LOCATED_IN ← Attraction")
        md.append("```")
        md.append("")
        if 'Country' in exploration_data['node_labels']:
            md.append(f"- **Countries:** {exploration_data['node_labels'].get('Country', 0):,}")
        if 'State' in exploration_data['node_labels']:
            md.append(f"- **States:** {exploration_data['node_labels'].get('State', 0):,}")
        if 'City' in exploration_data['node_labels']:
            md.append(f"- **Cities:** {exploration_data['node_labels'].get('City', 0):,}")
        md.append("")
    
    # Business structure
    if 'Operator' in exploration_data['node_labels'] or 'Brand' in exploration_data['node_labels']:
        md.append("### Business Relationships")
        md.append("")
        if 'Operator' in exploration_data['node_labels']:
            md.append(f"- **Operators:** {exploration_data['node_labels']['Operator']:,} distinct operators")
            md.append("  - Links attractions that are operated by the same business")
        if 'Brand' in exploration_data['node_labels']:
            md.append(f"- **Brands:** {exploration_data['node_labels']['Brand']:,} distinct brands")
            md.append("  - Links attractions that share the same brand/franchise")
        md.append("")
    
    md.append("---")
    md.append("")
    md.append(f"*Report generated on {exploration_data['timestamp']}*")
    
    # Write to file
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md))
    
    print(f"\n📄 Documentation saved to: {output_file}")
    return output_file

def main():
    """Main function"""
    print("Starting database exploration...\n")
    
    exploration_data = explore_database()
    
    if exploration_data:
        print("\nGenerating markdown documentation...")
        doc_file = generate_markdown_documentation(exploration_data)
        print(f"\n✅ Documentation generated: {doc_file}")
        return 0
    else:
        print("\n❌ Exploration failed")
        return 1

if __name__ == '__main__':
    exit(main())

