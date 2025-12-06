# What Can You Do With the TTL Knowledge Graph File?

The `massachusettsTriples.ttl` file is an RDF (Resource Description Framework) knowledge graph containing semantic representations of geographic entities from Massachusetts. Here are various ways you can use it:

## 1. **Query with SPARQL**

SPARQL is the query language for RDF. You can query the knowledge graph to find specific information.

### Using Python (rdflib):
```python
from rdflib import Graph

g = Graph()
g.parse("massachusettsTriples.ttl", format="turtle")

# Find all pharmacies
results = g.query("""
    SELECT ?name WHERE {
        ?resource a <http://www.worldkg.org/schema/Pharmacy> .
        ?resource <http://www.w3.org/2000/01/rdf-schema#label> ?name .
    }
    LIMIT 10
""")

for row in results:
    print(row.name)
```

### Using SPARQL endpoints:
- **Apache Jena Fuseki**: Load the TTL file and query via web interface
- **Virtuoso**: Enterprise-grade triple store
- **Blazegraph**: High-performance graph database

## 2. **Load into RDF Stores/Triplestores**

### Popular triplestores:
- **Apache Jena**: Open-source Java framework
- **Virtuoso**: Commercial/Open-source
- **GraphDB**: Ontotext's RDF database
- **Stardog**: Enterprise knowledge graph platform
- **Blazegraph**: High-performance graph database

### Example with Jena Fuseki:
```bash
# Start Fuseki server
./fuseki-server --file=massachusettsTriples.ttl /massachusetts

# Access at http://localhost:3030
# Query via web interface or SPARQL endpoint
```

## 3. **Python Analysis with rdflib**

```python
from rdflib import Graph, Namespace, RDF, RDFS

# Load the graph
g = Graph()
g.parse("massachusettsTriples.ttl", format="turtle")

# Define namespaces
WKGS = Namespace("http://www.worldkg.org/schema/")

# Find all entity types
types = set()
for s, p, o in g.triples((None, RDF.type, None)):
    if str(o).startswith("http://www.worldkg.org/schema/"):
        types.add(o)

print(f"Found {len(types)} different entity types")
```

## 4. **Geospatial Queries**

The file includes GeoSPARQL-compliant spatial data (WKT points). You can:

- Find entities within a bounding box
- Calculate distances between entities
- Find nearest neighbors
- Perform spatial joins

### Example GeoSPARQL query:
```sparql
SELECT ?entity ?name ?location
WHERE {
    ?entity rdfs:label ?name .
    ?entity wkgs:spatialObject ?geo .
    ?geo geo:asWKT ?location .
    FILTER(bif:st_intersects(?location, 
        "POLYGON((-71.5 42.0, -70.5 42.0, -70.5 42.5, -71.5 42.5, -71.5 42.0))"^^geo:wktLiteral))
}
```

## 5. **Integration with Other Knowledge Graphs**

The file includes links to:
- **Wikidata**: Via `wkgs:wikidata` properties
- **Wikipedia**: Via `wkgs:wikipedia` properties
- **OpenStreetMap**: Via `wkgs:osmLink` properties

You can:
- Link to DBpedia
- Merge with Wikidata
- Create federated queries across multiple knowledge graphs

## 6. **Visualization**

### Tools:
- **Gephi**: Network visualization (convert RDF to graph format)
- **Cytoscape**: Graph visualization
- **yEd**: Graph editor
- **WebVOWL**: Visualize ontologies
- **LodLive**: Browse RDF data

### Convert to graph format:
```python
import networkx as nx
from rdflib import Graph

g = Graph()
g.parse("massachusettsTriples.ttl", format="turtle")

# Create NetworkX graph
nx_graph = nx.DiGraph()
for s, p, o in g:
    nx_graph.add_edge(str(s), str(o), label=str(p))

# Export for Gephi
nx.write_gexf(nx_graph, "massachusetts.gexf")
```

## 7. **Machine Learning & NLP Applications**

- **Entity Recognition**: Use as training data
- **Relation Extraction**: Learn patterns from the graph
- **Question Answering**: Build QA systems over geographic data
- **Recommendation Systems**: Based on geographic proximity and entity types

## 8. **Research & Analysis**

- **Geographic Distribution Analysis**: Where are certain entity types located?
- **Network Analysis**: How are entities connected?
- **Semantic Analysis**: What types of entities co-occur?
- **Temporal Analysis**: If you have multiple snapshots, track changes over time

## 9. **Application Development**

### Build:
- **Location-based services**: Find nearby amenities
- **Geographic search engines**: Semantic search over geographic data
- **Tourism applications**: Discover points of interest
- **Urban planning tools**: Analyze city infrastructure
- **Business intelligence**: Analyze commercial entities

## 10. **Export to Other Formats**

Convert to other formats as needed:

```python
from rdflib import Graph

g = Graph()
g.parse("massachusettsTriples.ttl", format="turtle")

# Export to JSON-LD
g.serialize("massachusetts.jsonld", format="json-ld")

# Export to RDF/XML
g.serialize("massachusetts.rdf", format="xml")

# Export to N-Triples
g.serialize("massachusetts.nt", format="nt")
```

## Quick Start Examples

See `query_examples.py` for ready-to-run Python examples that demonstrate:
- Finding entities by type
- Counting entities
- Querying with names
- Getting statistics

Run it with:
```bash
source venv/bin/activate
python3 query_examples.py
```

## Next Steps

1. **Explore the data**: Run the query examples to see what's in the graph
2. **Set up a triplestore**: For efficient querying of large datasets
3. **Build an application**: Use the knowledge graph for your specific use case
4. **Integrate with other data**: Link to other knowledge graphs or datasets

## Resources

- **SPARQL Tutorial**: https://www.w3.org/TR/sparql11-query/
- **rdflib Documentation**: https://rdflib.readthedocs.io/
- **GeoSPARQL**: https://www.ogc.org/standards/geosparql
- **Apache Jena**: https://jena.apache.org/
- **WorldKG Paper**: Check the README for citation information

