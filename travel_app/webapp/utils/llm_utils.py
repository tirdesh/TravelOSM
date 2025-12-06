#!/usr/bin/env python3
"""
LLM Utilities for Ollama Integration
Natural language query generation and conversational AI
"""
import requests
import json
import os
from typing import Dict, List, Optional, Any

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma2:9b")

def init_ollama_client(base_url: str = None, model: str = None):
    """Initialize Ollama client configuration"""
    global OLLAMA_BASE_URL, OLLAMA_MODEL
    if base_url:
        OLLAMA_BASE_URL = base_url
    if model:
        OLLAMA_MODEL = model
    return OLLAMA_BASE_URL, OLLAMA_MODEL

def check_ollama_connection() -> bool:
    """Check if Ollama is running and accessible"""
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        return response.status_code == 200
    except:
        return False

def generate_cypher_query(user_query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
    """Convert natural language query to Cypher using Ollama"""
    
    # Few-shot examples
    examples = """
Examples of natural language to Cypher conversion:

User: "Find Italian restaurants in Boston"
Cypher: MATCH (a:Restaurant)-[:LOCATED_IN]->(c:City {name: 'Boston'}) WHERE toLower(a.cuisine) CONTAINS 'italian' RETURN a.name as name, a.latitude as latitude, a.longitude as longitude, a.city as city, labels(a) as types

User: "Show me museums near Cambridge"
Cypher: MATCH (a:Museum)-[:LOCATED_IN]->(c:City {name: 'Cambridge'}) RETURN a.name as name, a.latitude as latitude, a.longitude as longitude, a.city as city

User: "What parks are wheelchair accessible in Somerville?"
Cypher: MATCH (a:Park)-[:LOCATED_IN]->(c:City {name: 'Somerville'}) WHERE a.wheelchair = 'yes' RETURN a.name as name, a.latitude as latitude, a.longitude as longitude, a.city as city

User: "Find all Papa Gino's locations"
Cypher: MATCH (a:Attraction)-[:BRANDED_AS]->(b:Brand {name: 'Papa Gino\\'s'}) RETURN a.name as name, a.latitude as latitude, a.longitude as longitude, a.city as city, labels(a) as types

Schema:
- Nodes: Attraction, Restaurant, Museum, Park, Hotel, City, Operator, Brand
- Relationships: LOCATED_IN (Attraction -> City), OPERATED_BY (Attraction -> Operator), BRANDED_AS (Attraction -> Brand)
- Properties: name, city, state, latitude, longitude, cuisine, wheelchair, fee, openingHours

Generate ONLY the Cypher query, no explanations.
"""
    
    prompt = f"""{examples}

User query: {user_query}
Cypher query:"""
    
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "top_p": 0.9
                }
            },
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            cypher_query = result.get('response', '').strip()
            
            # Clean up the response (remove markdown code blocks if present)
            if '```' in cypher_query:
                lines = cypher_query.split('\n')
                cypher_query = '\n'.join([l for l in lines if not l.strip().startswith('```')])
            cypher_query = cypher_query.strip()
            
            return {
                'cypher': cypher_query,
                'success': True,
                'explanation': f"Generated Cypher query for: {user_query}"
            }
        else:
            return {
                'cypher': None,
                'success': False,
                'error': f"Ollama API error: {response.status_code}"
            }
    except requests.exceptions.RequestException as e:
        return {
            'cypher': None,
            'success': False,
            'error': f"Connection error: {str(e)}"
        }

def summarize_results(results: List[Dict], query: str) -> str:
    """Summarize query results using Ollama"""
    if not results:
        return "No results found."
    
    results_summary = f"Found {len(results)} results:\n"
    for i, r in enumerate(results[:10], 1):  # Limit to first 10
        results_summary += f"{i}. {r.get('name', 'Unknown')} - {r.get('city', 'Unknown')}\n"
    
    if len(results) > 10:
        results_summary += f"... and {len(results) - 10} more results.\n"
    
    prompt = f"""Summarize these search results in a user-friendly way:

Query: {query}

Results:
{results_summary}

Provide a brief, natural language summary (2-3 sentences)."""
    
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.7}
            },
            timeout=30
        )
        
        if response.status_code == 200:
            return response.json().get('response', '').strip()
        else:
            return f"Found {len(results)} results matching your query."
    except:
        return f"Found {len(results)} results matching your query."

def recommend_attractions(user_preferences: Dict[str, Any], city: Optional[str] = None) -> Dict[str, Any]:
    """Generate attraction recommendations based on user preferences"""
    
    preferences_text = f"""
User preferences:
- City: {city or 'Any'}
- Attraction types: {', '.join(user_preferences.get('types', []))}
- Budget: {user_preferences.get('budget', 'Any')}
- Accessibility: {user_preferences.get('wheelchair', 'Any')}
- Interests: {', '.join(user_preferences.get('interests', []))}
"""
    
    prompt = f"""Based on these preferences, suggest what types of attractions to visit and provide reasoning:

{preferences_text}

Provide recommendations in this format:
1. Recommended attraction types and why
2. Specific features to look for
3. Any tips or considerations"""
    
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.8}
            },
            timeout=30
        )
        
        if response.status_code == 200:
            return {
                'recommendations': response.json().get('response', '').strip(),
                'success': True
            }
        else:
            return {
                'recommendations': "I recommend exploring museums, restaurants, and parks based on your preferences.",
                'success': False
            }
    except:
        return {
            'recommendations': "I recommend exploring museums, restaurants, and parks based on your preferences.",
            'success': False
        }

def generate_response(prompt: str, context: str = "") -> str:
    """Generate a natural language response using Ollama"""
    full_prompt = f"{context}\n\n{prompt}" if context else prompt
    
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": full_prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9
                }
            },
            timeout=30
        )
        
        if response.status_code == 200:
            return response.json().get('response', '').strip()
        else:
            return "I'm sorry, I'm having trouble generating a response right now."
    except Exception as e:
        return f"Error: {str(e)}. Please make sure Ollama is running."

def chat_response(user_message: str, conversation_history: List[Dict] = None) -> Dict[str, Any]:
    """Generate conversational response using Ollama"""
    
    if conversation_history is None:
        conversation_history = []
    
    # Build conversation context
    context = "You are a helpful travel advisor for Massachusetts. You can answer questions about attractions, restaurants, museums, parks, and help with trip planning.\n\n"
    
    # Add conversation history
    for msg in conversation_history[-5:]:  # Last 5 messages
        role = msg.get('role', 'user')
        content = msg.get('content', '')
        context += f"{role.capitalize()}: {content}\n"
    
    context += f"User: {user_message}\nAssistant:"
    
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": context,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9
                }
            },
            timeout=30
        )
        
        if response.status_code == 200:
            return {
                'response': response.json().get('response', '').strip(),
                'success': True
            }
        else:
            return {
                'response': "I'm sorry, I'm having trouble connecting right now. Please try again.",
                'success': False
            }
    except Exception as e:
        return {
            'response': f"I'm having connection issues. Please make sure Ollama is running. Error: {str(e)}",
            'success': False
        }

