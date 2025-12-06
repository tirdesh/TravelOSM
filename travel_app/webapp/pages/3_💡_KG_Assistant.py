#!/usr/bin/env python3
"""
KG Assistant - Chat with your Neo4j Knowledge Graph
Ask questions about what you can do with the database
"""
import streamlit as st
import sys
import os
import json
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from utils.neo4j_utils import get_total_stats, execute_cypher, get_cities, get_attraction_types
from utils.llm_utils import check_ollama_connection, generate_response

st.set_page_config(
    page_title="KG Assistant",
    page_icon="💡",
    layout="wide"
)

st.title("💡 KG Assistant")
st.markdown("Ask me anything about your Neo4j Knowledge Graph!")

# Check Ollama connection
if 'ollama_connected' not in st.session_state:
    st.session_state.ollama_connected = check_ollama_connection()

# Initialize chat history
if 'kg_chat_history' not in st.session_state:
    st.session_state.kg_chat_history = []

# Load database schema info
@st.cache_data
def get_kg_info():
    """Get knowledge graph information"""
    stats = get_total_stats()
    
    # Get sample data
    cities = get_cities(limit=10)
    types = get_attraction_types()
    
    return {
        'stats': stats,
        'sample_cities': cities,
        'attraction_types': types[:20]  # Top 20 types
    }

# Sidebar
with st.sidebar:
    st.header("⚙️ Connection")
    
    if st.session_state.ollama_connected:
        st.success("✅ Ollama Connected")
    else:
        st.error("❌ Ollama Not Connected")
        if st.button("🔄 Retry Connection"):
            st.session_state.ollama_connected = check_ollama_connection()
            st.rerun()
    
    st.markdown("---")
    st.header("🧭 Navigation")
    
    st.page_link("app.py", label="🏠 Home", icon="🏠")
    st.page_link("pages/1_💬_AI_Cypher_Chat.py", label="💬 AI Cypher Chat", icon="💬")
    st.page_link("pages/2_📅_Day_Trip_Planner.py", label="📅 Day Trip Planner", icon="📅")
    st.page_link("pages/3_💡_KG_Assistant.py", label="💡 KG Assistant", icon="💡")
    
    if st.button("🗑️ Clear Chat"):
        st.session_state.kg_chat_history = []
        st.rerun()

# Load KG info
kg_info = get_kg_info()

# Build context about the KG
kg_context = f"""
You are a helpful assistant for a Neo4j Knowledge Graph about travel and tourism in Massachusetts.

Database Statistics:
- Total Nodes: {kg_info['stats']['total_nodes']:,}
- Attractions: {kg_info['stats']['total_attractions']:,}
- Cities: {kg_info['stats']['total_cities']:,}
- Relationships: {kg_info['stats']['total_relationships']:,}

Sample Cities (top 10): {', '.join([c['name'] for c in kg_info['sample_cities']])}

Main Attraction Types: {', '.join(kg_info['attraction_types'][:15])}

Database Schema:
- Node Labels: Attraction, Restaurant, Museum, Park, TourismHotel, City, State, Country, Operator, Brand
- Relationships: LOCATED_IN, OPERATED_BY, BRANDED_AS, IN_STATE, IN_COUNTRY, MEMBER_OF
- Key Properties: name, city, latitude, longitude, openingHours, website, phone, email, address components, wheelchair, fee, wikipediaLink, wikidataLink

Available Features:
1. Search attractions by city, type, accessibility, fee
2. Find attractions with opening hours, addresses, contact info
3. Query restaurants with websites and phone numbers
4. Find attractions with Wikipedia links
5. Explore brands and operators
6. Geographic queries (nearby attractions)
7. Network analysis (relationships between entities)

Common Questions:
- "What can I do with this database?"
- "What types of attractions are available?"
- "What cities have the most attractions?"
- "What queries can I run?"
- "Tell me about the data structure"
- "What relationships exist?"

Be conversational, helpful, and specific. When users ask "what can I do?", provide concrete examples of queries and features.
"""

# Display chat history
if st.session_state.kg_chat_history:
    for msg in st.session_state.kg_chat_history:
        if msg['role'] == 'user':
            with st.chat_message("user"):
                st.write(msg['content'])
        else:
            with st.chat_message("assistant"):
                st.write(msg['content'])

# Check if we need to generate a response for the latest user message
if st.session_state.kg_chat_history and st.session_state.kg_chat_history[-1]['role'] == 'user':
    # Generate response for the latest user message
    user_question = st.session_state.kg_chat_history[-1]['content']
    
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            # Build prompt with context
            full_prompt = f"""You are helping a user understand their Neo4j Knowledge Graph about Massachusetts travel data.

Context about the database:
{kg_context}

User question: {user_question}

Provide a helpful, conversational response. If they're asking "what can I do?" or similar exploratory questions, give concrete examples of queries they could run. Be specific about what data is available. Mention specific numbers from the stats when relevant.
"""
            
            # Get AI response
            if st.session_state.ollama_connected:
                response = generate_response(full_prompt)
            else:
                response = "⚠️ Ollama is not connected. Please connect Ollama to use the assistant."
            
            st.write(response)
            
            # Add to history
            st.session_state.kg_chat_history.append({
                'role': 'assistant',
                'content': response
            })
    
    st.rerun()

# Input area
user_question = st.chat_input("Ask me anything about the Knowledge Graph...")

if user_question:
    # Add user message to history
    st.session_state.kg_chat_history.append({
        'role': 'user',
        'content': user_question
    })
    st.rerun()

# Example questions (only show if no chat history)
if not st.session_state.kg_chat_history:
    st.markdown("---")
    st.markdown("### 💡 Example Questions")
    
    examples = [
        "What can I do with this knowledge graph?",
        "What types of data are available?",
        "What cities have the most attractions?",
        "What relationships exist in the database?",
        "What queries can I run?",
        "Tell me about the attraction types",
        "How can I find restaurants with contact information?",
        "What's the structure of this database?",
        "What interesting queries can I try?",
        "How many museums are in the database?",
    ]
    
    cols = st.columns(2)
    for idx, example in enumerate(examples):
        with cols[idx % 2]:
            if st.button(f"💭 {example}", key=f"example_{idx}", use_container_width=True):
                # Add directly to chat
                st.session_state.kg_chat_history.append({
                    'role': 'user',
                    'content': example
                })
                st.rerun()

# Quick stats display
with st.expander("📊 Quick Database Stats"):
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Nodes", f"{kg_info['stats']['total_nodes']:,}")
    
    with col2:
        st.metric("Attractions", f"{kg_info['stats']['total_attractions']:,}")
    
    with col3:
        st.metric("Cities", f"{kg_info['stats']['total_cities']:,}")
    
    with col4:
        st.metric("Relationships", f"{kg_info['stats']['total_relationships']:,}")
    
    st.markdown("---")
    st.markdown(f"**Top Cities:** {', '.join([c['name'] for c in kg_info['sample_cities'][:10]])}")
    st.markdown(f"**Sample Attraction Types:** {', '.join(kg_info['attraction_types'][:15])}")

