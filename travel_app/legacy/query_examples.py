#!/usr/bin/env python3
"""
Examples of how to query and use the Massachusetts TTL knowledge graph file
"""
from rdflib import Graph, Namespace, RDF, RDFS
from collections import Counter

# Load the knowledge graph
g = Graph()
g.parse("massachusettsTriples.ttl", format="turtle")

print(f"Loaded {len(g)} triples\n")

# Define namespaces
WKG = Namespace("http://www.worldkg.org/resource/")
WKGS = Namespace("http://www.worldkg.org/schema/")
GEO = Namespace("http://www.opengis.net/ont/geosparql#")

# Example 1: Find all pharmacies
print("=" * 60)
print("Example 1: Find all pharmacies")
print("=" * 60)
pharmacies = g.query("""
    SELECT ?resource ?name
    WHERE {
        ?resource a wkgs:Pharmacy .
        ?resource rdfs:label ?name .
    }
    LIMIT 10
""", initNs={"wkgs": WKGS, "rdfs": RDFS})

for row in pharmacies:
    print(f"  {row.name} -> {row.resource}")

# Example 2: Find all restaurants
print("\n" + "=" * 60)
print("Example 2: Find all restaurants")
print("=" * 60)
restaurants = g.query("""
    SELECT ?resource ?name
    WHERE {
        ?resource a wkgs:Restaurant .
        ?resource rdfs:label ?name .
    }
    LIMIT 10
""", initNs={"wkgs": WKGS, "rdfs": RDFS})

for row in restaurants:
    print(f"  {row.name} -> {row.resource}")

# Example 3: Count entities by type
print("\n" + "=" * 60)
print("Example 3: Count entities by type (top 10)")
print("=" * 60)
# Count entities by type using Python
type_counter = Counter()
for s, p, o in g.triples((None, RDF.type, None)):
    if str(o).startswith("http://www.worldkg.org/schema/"):
        type_counter[o] += 1

# Get top 10
for entity_type, count in type_counter.most_common(10):
    type_name = str(entity_type).split("/")[-1]
    print(f"  {type_name}: {count} entities")

# Example 4: Find entities with Wikipedia links
print("\n" + "=" * 60)
print("Example 4: Find entities with Wikipedia links")
print("=" * 60)
wikipedia_entities = g.query("""
    SELECT ?resource ?name ?wikipedia
    WHERE {
        ?resource rdfs:label ?name .
        ?resource wkgs:wikipedia ?wikipedia .
    }
    LIMIT 5
""", initNs={"wkgs": WKGS, "rdfs": RDFS})

for row in wikipedia_entities:
    print(f"  {row.name}: {row.wikipedia}")

# Example 5: Find all banks
print("\n" + "=" * 60)
print("Example 5: Find all banks")
print("=" * 60)
banks = g.query("""
    SELECT ?resource ?name
    WHERE {
        ?resource a wkgs:Bank .
        ?resource rdfs:label ?name .
    }
    LIMIT 10
""", initNs={"wkgs": WKGS, "rdfs": RDFS})

for row in banks:
    print(f"  {row.name} -> {row.resource}")

# Example 6: Get statistics
print("\n" + "=" * 60)
print("Example 6: Knowledge Graph Statistics")
print("=" * 60)
# Count total entities
entities = set()
for s, p, o in g.triples((None, RDF.type, None)):
    if str(o).startswith("http://www.worldkg.org/schema/"):
        entities.add(s)
print(f"  Total entities: {len(entities)}")

# Count entities with names
entities_with_names = set()
for s, p, o in g.triples((None, RDFS.label, None)):
    entities_with_names.add(s)
print(f"  Entities with names: {len(entities_with_names)}")

