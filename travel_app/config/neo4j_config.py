#!/usr/bin/env python3
"""
Neo4j Connection Configuration
Update these values to match your Neo4j setup
"""

# Neo4j Connection Settings
NEO4J_URI = "bolt://127.0.0.1:7687"  # Use bolt:// for basic authentication
NEO4J_USER = "neo4j"  # Default username
NEO4J_PASSWORD = "12345678"  # Your Neo4j password (set this!)
NEO4J_DATABASE = "myworld"  # Database name (default is "neo4j")

# Import Settings
BATCH_SIZE = 5000  # Number of nodes/relationships to process per batch
CLEAR_DATABASE_FIRST = False  # Set to True to delete all data before importing

# TTL File
TTL_FILE = "massachusettsTriples.ttl"

