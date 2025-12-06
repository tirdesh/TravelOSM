"""
Neo4j Utilities for Travel Knowledge Graph
Database query functions and connection management
"""
from typing import Dict, List, Any, Optional
from neo4j import GraphDatabase
import sys
import os

# Add config path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))
from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE


class Neo4jConnection:
    """Neo4j connection manager"""
    _driver = None
    _instance = None
    
    def __init__(self):
        if Neo4jConnection._driver is None:
            Neo4jConnection._driver = GraphDatabase.driver(
                NEO4J_URI,
                auth=(NEO4J_USER, NEO4J_PASSWORD)
            )
    
    @classmethod
    def get_session(cls):
        if cls._driver is None:
            cls()
        return cls._driver.session(database=NEO4J_DATABASE)
    
    @classmethod
    def close(cls):
        if cls._driver is not None:
            cls._driver.close()
            cls._driver = None


def get_total_stats() -> Dict[str, int]:
    """Get overall database statistics"""
    with Neo4jConnection.get_session() as session:
        query = """
        MATCH (n)
        RETURN count(n) as total_nodes
        """
        result = session.run(query)
        total_nodes = result.single()['total_nodes']
        
        query = """
        MATCH (a:Attraction)
        RETURN count(a) as total_attractions
        """
        result = session.run(query)
        total_attractions = result.single()['total_attractions']
        
        query = """
        MATCH (c:City)
        RETURN count(c) as total_cities
        """
        result = session.run(query)
        total_cities = result.single()['total_cities']
        
        query = """
        MATCH ()-[r]->()
        RETURN count(r) as total_relationships
        """
        result = session.run(query)
        total_relationships = result.single()['total_relationships']
        
        return {
            'total_nodes': total_nodes,
            'total_attractions': total_attractions,
            'total_cities': total_cities,
            'total_relationships': total_relationships
        }


def get_cities(limit: int = 100) -> List[Dict[str, Any]]:
    """Get all cities sorted by attraction count"""
    with Neo4jConnection.get_session() as session:
        query = """
        MATCH (a:Attraction)-[:LOCATED_IN]->(c:City)
        RETURN c.name as name, count(a) as attraction_count
        ORDER BY attraction_count DESC
        LIMIT $limit
        """
        result = session.run(query, limit=limit)
        return [dict(record) for record in result]


def get_attraction_types() -> List[str]:
    """Get all distinct attraction type labels"""
    with Neo4jConnection.get_session() as session:
        query = """
        MATCH (a:Attraction)
        UNWIND labels(a) as label
        WITH label
        WHERE label <> 'Entity' AND label <> 'Attraction'
        RETURN DISTINCT label
        ORDER BY label ASC
        """
        result = session.run(query)
        return [record['label'] for record in result]


def search_attractions(
    city: Optional[str] = None,
    attraction_type: Optional[str] = None,
    cuisine: Optional[str] = None,
    wheelchair: Optional[str] = None,
    fee: Optional[str] = None,
    search_name: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
) -> List[Dict[str, Any]]:
    """Search attractions with multiple filters"""
    with Neo4jConnection.get_session() as session:
        params = {}
        
        # Build base MATCH with type label if specified
        if attraction_type:
            match_clause = f"MATCH (a:Attraction:{attraction_type})"
        else:
            match_clause = "MATCH (a:Attraction)"
        
        # Build WHERE conditions
        conditions = ["a.name IS NOT NULL"]
        
        # City filter: use simpler approach - check property first, then relationship in separate query if needed
        # For now, just check the property which has better coverage
        if city:
            conditions.append("a.city = $city")
            params['city'] = city
        
        # Add other filters
        if cuisine:
            conditions.append("a.cuisine IS NOT NULL AND toLower(a.cuisine) CONTAINS toLower($cuisine)")
            params['cuisine'] = cuisine
        
        if wheelchair:
            conditions.append("a.wheelchair = $wheelchair")
            params['wheelchair'] = wheelchair
        
        if fee:
            conditions.append("a.fee = $fee")
            params['fee'] = fee
        
        if search_name:
            conditions.append("toLower(a.name) CONTAINS toLower($search_name)")
            params['search_name'] = search_name
        
        # Build complete query - WHERE must come after MATCH but before OPTIONAL MATCH for proper filtering
        query = f"""
        {match_clause}
        WHERE {' AND '.join(conditions)}
        OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:City)
        RETURN a.id as id,
               a.name as name,
               labels(a) as types,
               a.latitude as latitude,
               a.longitude as longitude,
               COALESCE(a.city, c.name) as city,
               a.state as state,
               a.cuisine as cuisine,
               a.wheelchair as wheelchair,
               a.fee as fee,
               a.phone as phone,
               a.email as email,
               a.website as website,
               a.openingHours as opening_hours,
               a.addrStreet as address_street,
               a.addrHousenumber as address_number,
               a.addrCity as address_city,
               a.addrState as address_state,
               a.addrPostcode as address_postcode,
               a.osmLink as osm_link,
               a.wikipediaLink as wikipedia_link,
               a.wikidataLink as wikidata_link,
               a.brand as brand
        ORDER BY 
            CASE WHEN a.website IS NOT NULL THEN 0 ELSE 1 END,
            CASE WHEN a.phone IS NOT NULL THEN 0 ELSE 1 END,
            a.name ASC
        SKIP $offset
        LIMIT $limit
        """
        
        params['offset'] = offset
        params['limit'] = limit
        
        result = session.run(query, **params)
        attractions = []
        for record in result:
            att = dict(record)
            # Get primary type (first non-Entity, non-Attraction label)
            types = [t for t in record['types'] if t not in ['Entity', 'Attraction']]
            att['type'] = types[0] if types else 'Attraction'
            att['types'] = types
            attractions.append(att)
        
        # If city filter didn't return results and we used property, try relationship
        if city and not attractions:
            if attraction_type:
                match_clause = f"MATCH (a:Attraction:{attraction_type})-[:LOCATED_IN]->(c:City {{name: $city}})"
            else:
                match_clause = "MATCH (a:Attraction)-[:LOCATED_IN]->(c:City {name: $city})"
            
            query2 = f"""
            {match_clause}
            WHERE a.name IS NOT NULL
            RETURN a.id as id,
                   a.name as name,
                   labels(a) as types,
                   a.latitude as latitude,
                   a.longitude as longitude,
                   COALESCE(a.city, c.name) as city,
                   a.state as state,
                   a.cuisine as cuisine,
                   a.wheelchair as wheelchair,
                   a.fee as fee,
                   a.phone as phone,
                   a.email as email,
                   a.website as website,
                   a.openingHours as opening_hours,
                   a.addrStreet as address_street,
                   a.addrHousenumber as address_number,
                   a.addrCity as address_city,
                   a.addrState as address_state,
                   a.addrPostcode as address_postcode,
                   a.osmLink as osm_link,
                   a.wikipediaLink as wikipedia_link,
                   a.wikidataLink as wikidata_link,
                   a.brand as brand
            ORDER BY 
                CASE WHEN a.website IS NOT NULL THEN 0 ELSE 1 END,
                CASE WHEN a.phone IS NOT NULL THEN 0 ELSE 1 END,
                a.name ASC
            SKIP $offset
            LIMIT $limit
            """
            
            result2 = session.run(query2, **params)
            for record in result2:
                att = dict(record)
                types = [t for t in record['types'] if t not in ['Entity', 'Attraction']]
                att['type'] = types[0] if types else 'Attraction'
                att['types'] = types
                attractions.append(att)
        
        return attractions


def get_cuisine_types() -> List[str]:
    """Get all distinct cuisine types (note: cuisine property is rarely populated in database)"""
    with Neo4jConnection.get_session() as session:
        query = """
            MATCH (a:Attraction)
            WHERE a.cuisine IS NOT NULL AND a.cuisine <> ''
            RETURN DISTINCT a.cuisine as cuisine
            ORDER BY cuisine ASC
        """
        
        result = session.run(query)
        cuisines = [record['cuisine'] for record in result]
        
        # If no cuisines found, return empty list (cuisine data is not well-populated)
        return cuisines


def get_city_statistics(city_name: str) -> Dict[str, Any]:
    """Get detailed statistics for a city"""
    with Neo4jConnection.get_session() as session:
        # Total attractions - check both property and relationship
        query = """
            MATCH (a:Attraction)
            WHERE a.city = $city_name OR EXISTS((a)-[:LOCATED_IN]->(:City {name: $city_name}))
            RETURN count(a) as total_attractions
        """
        result = session.run(query, city_name=city_name)
        total_attractions = result.single()['total_attractions']
        
        # Breakdown by type
        query = """
            MATCH (a:Attraction)
            WHERE a.city = $city_name OR EXISTS((a)-[:LOCATED_IN]->(:City {name: $city_name}))
            UNWIND labels(a) as label
            WITH label
            WHERE label <> 'Entity' AND label <> 'Attraction'
            RETURN label, count(*) as count
            ORDER BY count DESC
        """
        result = session.run(query, city_name=city_name)
        type_breakdown = {record['label']: record['count'] for record in result}
        
        # Cuisine distribution
        query = """
            MATCH (a:Attraction)
            WHERE (a.city = $city_name OR EXISTS((a)-[:LOCATED_IN]->(:City {name: $city_name})))
              AND a.cuisine IS NOT NULL
            RETURN a.cuisine as cuisine, count(*) as count
            ORDER BY count DESC
            LIMIT 20
        """
        result = session.run(query, city_name=city_name)
        cuisine_dist = {record['cuisine']: record['count'] for record in result}
        
        # Accessibility stats
        query = """
            MATCH (a:Attraction)
            WHERE (a.city = $city_name OR EXISTS((a)-[:LOCATED_IN]->(:City {name: $city_name})))
              AND a.wheelchair IS NOT NULL
            RETURN a.wheelchair as wheelchair, count(*) as count
        """
        result = session.run(query, city_name=city_name)
        accessibility = {record['wheelchair']: record['count'] for record in result}
        
        # Fee distribution
        query = """
            MATCH (a:Attraction)
            WHERE (a.city = $city_name OR EXISTS((a)-[:LOCATED_IN]->(:City {name: $city_name})))
              AND a.fee IS NOT NULL
            RETURN a.fee as fee, count(*) as count
        """
        result = session.run(query, city_name=city_name)
        fee_dist = {record['fee']: record['count'] for record in result}
        
        # Top attractions by type
        top_by_type = {}
        for att_type in list(type_breakdown.keys())[:10]:  # Top 10 types
            query = f"""
                MATCH (a:Attraction:{att_type})
                WHERE a.city = $city_name OR EXISTS((a)-[:LOCATED_IN]->(:City {{name: $city_name}}))
                AND a.name IS NOT NULL
                RETURN a.name as name, a.latitude as lat, a.longitude as lon
                LIMIT 10
            """
            result = session.run(query, city_name=city_name)
            top_by_type[att_type] = [dict(record) for record in result]
        
        return {
            'total_attractions': total_attractions,
            'type_breakdown': type_breakdown,
            'cuisine_distribution': cuisine_dist,
            'accessibility': accessibility,
            'fee_distribution': fee_dist,
            'top_by_type': top_by_type
        }


def find_nearby_attractions(latitude: float, longitude: float, radius_km: float, limit: int = 50) -> List[Dict[str, Any]]:
    """Find attractions within radius using Haversine formula"""
    with Neo4jConnection.get_session() as session:
        query = """
        MATCH (a:Attraction)
        WHERE a.latitude IS NOT NULL AND a.longitude IS NOT NULL AND a.name IS NOT NULL
        WITH a,
             6371 * 2 * asin(sqrt(
                 sin(radians($lat - a.latitude) / 2) ^ 2 +
                 cos(radians(a.latitude)) *
                 cos(radians($lat)) *
                 sin(radians($lon - a.longitude) / 2) ^ 2
             )) AS distance
        WHERE distance <= $radius
        RETURN a.id as id,
               a.name as name,
               labels(a) as types,
               a.latitude as latitude,
               a.longitude as longitude,
               a.city as city,
               distance AS distance_km
        ORDER BY distance ASC
        LIMIT $limit
        """
        
        result = session.run(query, lat=latitude, lon=longitude, radius=radius_km, limit=limit)
        attractions = []
        for record in result:
            att = dict(record)
            types = [t for t in record['types'] if t not in ['Entity', 'Attraction']]
            att['type'] = types[0] if types else 'Attraction'
            attractions.append(att)
        
        return attractions


def execute_cypher(query: str, **params) -> List[Dict[str, Any]]:
    """Execute a raw Cypher query"""
    with Neo4jConnection.get_session() as session:
        result = session.run(query, **params)
        return [dict(record) for record in result]


def get_operators(limit: int = 100) -> List[Dict[str, Any]]:
    """Get all operators sorted by location count"""
    with Neo4jConnection.get_session() as session:
        query = """
        MATCH (a:Attraction)-[:OPERATED_BY]->(o:Operator)
        RETURN o.name as name, count(a) as location_count
        ORDER BY location_count DESC
        LIMIT $limit
        """
        result = session.run(query, limit=limit)
        return [dict(record) for record in result]


def get_brands(limit: int = 100) -> List[Dict[str, Any]]:
    """Get all brands sorted by location count"""
    with Neo4jConnection.get_session() as session:
        query = """
        MATCH (a:Attraction)-[:BRANDED_AS]->(b:Brand)
        RETURN b.name as name, count(a) as location_count
        ORDER BY location_count DESC
        LIMIT $limit
        """
        result = session.run(query, limit=limit)
        return [dict(record) for record in result]


def get_operator_locations(operator_name: str) -> List[Dict[str, Any]]:
    """Get all locations for an operator"""
    with Neo4jConnection.get_session() as session:
        query = """
            MATCH (a:Attraction)-[:OPERATED_BY]->(o:Operator {name: $operator_name})
            OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:City)
            RETURN a.id as id,
                   a.name as name,
                   labels(a) as types,
                   a.latitude as latitude,
                   a.longitude as longitude,
                   COALESCE(a.city, c.name) as city,
                   a.state as state,
                   a.phone as phone,
                   a.website as website
            ORDER BY COALESCE(a.city, c.name), a.name
        """
        
        result = session.run(query, operator_name=operator_name)
        locations = []
        for record in result:
            loc = dict(record)
            types = [t for t in record['types'] if t not in ['Entity', 'Attraction']]
            loc['type'] = types[0] if types else 'Attraction'
            locations.append(loc)
        
        return locations


def get_brand_locations(brand_name: str) -> List[Dict[str, Any]]:
    """Get all locations for a brand"""
    with Neo4jConnection.get_session() as session:
        query = """
            MATCH (a:Attraction)-[:BRANDED_AS]->(b:Brand {name: $brand_name})
            OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:City)
            RETURN a.id as id,
                   a.name as name,
                   labels(a) as types,
                   a.latitude as latitude,
                   a.longitude as longitude,
                   COALESCE(a.city, c.name) as city,
                   a.state as state,
                   a.phone as phone,
                   a.website as website
            ORDER BY COALESCE(a.city, c.name), a.name
        """
        
        result = session.run(query, brand_name=brand_name)
        locations = []
        for record in result:
            loc = dict(record)
            types = [t for t in record['types'] if t not in ['Entity', 'Attraction']]
            loc['type'] = types[0] if types else 'Attraction'
            locations.append(loc)
        
        return locations
