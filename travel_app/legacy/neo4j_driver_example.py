#!/usr/bin/env python3
"""
Example of using Neo4j Python driver to import and query the knowledge graph
Requires: pip install neo4j
"""
from neo4j import GraphDatabase
from rdflib import Graph, RDF, RDFS, URIRef, Literal

class Neo4jImporter:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
    
    def close(self):
        self.driver.close()
    
    def clear_database(self):
        """Clear all nodes and relationships"""
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
            print("Database cleared")
    
    def import_from_rdf(self, ttl_file, batch_size=1000):
        """Import RDF triples directly into Neo4j"""
        g = Graph()
        g.parse(ttl_file, format="turtle")
        
        print(f"Loading {len(g)} triples...")
        
        # First pass: Create nodes
        nodes_created = set()
        with self.driver.session() as session:
            batch = []
            for s, p, o in g:
                source_id = str(s).split('/')[-1] if '/' in str(s) else str(s)
                
                if source_id not in nodes_created:
                    # Get labels
                    labels = []
                    for _, _, label_obj in g.triples((s, RDF.type, None)):
                        if isinstance(label_obj, URIRef) and 'worldkg.org/schema/' in str(label_obj):
                            label = str(label_obj).split('/')[-1]
                            labels.append(label)
                    
                    if not labels:
                        labels = ['Entity']
                    
                    # Get properties
                    props = {'id': source_id}
                    for _, prop, obj in g.triples((s, None, None)):
                        if prop == RDF.type:
                            continue
                        if prop == RDFS.label and isinstance(obj, Literal):
                            props['name'] = str(obj)
                        elif isinstance(obj, Literal):
                            prop_name = str(prop).split('/')[-1].replace(':', '_')
                            props[prop_name] = str(obj)
                    
                    # Create node
                    label_str = ':'.join(labels)
                    query = f"CREATE (n:{label_str} $props)"
                    session.run(query, props=props)
                    nodes_created.add(source_id)
                    
                    if len(nodes_created) % batch_size == 0:
                        print(f"  Created {len(nodes_created):,} nodes...")
        
        print(f"Created {len(nodes_created):,} nodes")
        
        # Second pass: Create relationships
        rels_created = 0
        with self.driver.session() as session:
            for s, p, o in g:
                if isinstance(o, URIRef):
                    source_id = str(s).split('/')[-1] if '/' in str(s) else str(s)
                    target_id = str(o).split('/')[-1] if '/' in str(o) else str(o)
                    
                    if target_id in nodes_created:
                        rel_type = str(p).split('/')[-1].replace(':', '_').upper()
                        
                        query = """
                        MATCH (source {id: $source_id})
                        MATCH (target {id: $target_id})
                        MERGE (source)-[r:%s]->(target)
                        """ % rel_type
                        
                        session.run(query, source_id=source_id, target_id=target_id)
                        rels_created += 1
                        
                        if rels_created % batch_size == 0:
                            print(f"  Created {rels_created:,} relationships...")
        
        print(f"Created {rels_created:,} relationships")
    
    def query_example(self):
        """Example queries"""
        with self.driver.session() as session:
            # Find all pharmacies
            result = session.run("""
                MATCH (n:Pharmacy)
                WHERE n.name IS NOT NULL
                RETURN n.name as name, n.id as id
                LIMIT 10
            """)
            
            print("\nPharmacies:")
            for record in result:
                print(f"  {record['name']} (ID: {record['id']})")
            
            # Count entities by type
            result = session.run("""
                MATCH (n)
                RETURN labels(n)[0] as type, count(n) as count
                ORDER BY count DESC
                LIMIT 10
            """)
            
            print("\nEntity counts by type:")
            for record in result:
                print(f"  {record['type']}: {record['count']:,}")

def main():
    # Configure your Neo4j connection
    URI = "bolt://localhost:7687"
    USER = "neo4j"
    PASSWORD = "your_password"  # Change this!
    
    importer = Neo4jImporter(URI, USER, PASSWORD)
    
    try:
        # Clear existing data (optional)
        # importer.clear_database()
        
        # Import from TTL
        # importer.import_from_rdf("massachusettsTriples.ttl")
        
        # Run example queries
        importer.query_example()
        
    finally:
        importer.close()

if __name__ == '__main__':
    print("Neo4j Driver Example")
    print("=" * 60)
    print("Before running:")
    print("1. Install Neo4j: https://neo4j.com/download/")
    print("2. Start Neo4j server")
    print("3. Install Python driver: pip install neo4j")
    print("4. Update URI, USER, and PASSWORD in the script")
    print("5. Uncomment the import line to load data")
    print("=" * 60)
    # main()  # Uncomment when ready

