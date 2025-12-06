#!/usr/bin/env python3
"""
AI Cypher Query Generator & Chat Interface
Natural language to Cypher conversion with conversational interface
"""
import streamlit as st
import sys
import os
import json
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from utils.neo4j_utils import execute_cypher, Neo4jConnection
from utils.llm_utils import check_ollama_connection, generate_cypher_query

st.set_page_config(
    page_title="AI Cypher Chat",
    page_icon="💬",
    layout="wide"
)

st.title("💬 AI Cypher Query Generator")
st.markdown("Ask questions in natural language, get Cypher queries and results")

# Check Ollama connection
if 'ollama_connected' not in st.session_state:
    st.session_state.ollama_connected = check_ollama_connection()

# Initialize chat history
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

# Sidebar
with st.sidebar:
    st.header("⚙️ Connection")
    
    # Ollama status
    if st.session_state.ollama_connected:
        st.success("✅ Ollama Connected")
    else:
        st.error("❌ Ollama Not Connected")
        if st.button("🔄 Retry Connection"):
            st.session_state.ollama_connected = check_ollama_connection()
            st.rerun()
    
    st.markdown("---")
    st.header("🧭 Navigation")
    
    # Navigation links
    st.page_link("app.py", label="🏠 Home", icon="🏠")
    st.page_link("pages/1_💬_AI_Cypher_Chat.py", label="💬 AI Cypher Chat", icon="💬")
    st.page_link("pages/2_📅_Day_Trip_Planner.py", label="📅 Day Trip Planner", icon="📅")
    st.page_link("pages/3_💡_KG_Assistant.py", label="💡 KG Assistant", icon="💡")

# Main content
st.subheader("💭 Ask a Question")

# Input field
user_query = st.text_area(
    "Enter your question:",
    height=100,
    key="query_input",
    placeholder="e.g., Find Italian restaurants in Boston"
)

if st.button("🚀 Generate & Run Query", type="primary", disabled=not st.session_state.ollama_connected, use_container_width=True):
    if user_query.strip():
        with st.spinner("Generating Cypher query with AI..."):
            # Generate Cypher query
            result = generate_cypher_query(user_query)
            
            if result['success']:
                cypher_query = result['cypher']
                
                # Add to chat history
                st.session_state.chat_history.append({
                    'user': user_query,
                    'cypher': cypher_query,
                    'results': None,
                    'error': None
                })
                
                # Execute query
                with st.spinner("Executing query..."):
                    try:
                        query_results = execute_cypher(cypher_query)
                        st.session_state.chat_history[-1]['results'] = query_results
                        
                        if query_results:
                            st.session_state.chat_history[-1]['result_count'] = len(query_results)
                        else:
                            st.session_state.chat_history[-1]['result_count'] = 0
                    except Exception as e:
                        st.session_state.chat_history[-1]['error'] = str(e)
                
                st.rerun()
            else:
                st.error(f"❌ Failed to generate query: {result.get('error', 'Unknown error')}")
    else:
        st.warning("Please enter a question")

# Display latest query results immediately
if st.session_state.chat_history:
    latest_chat = st.session_state.chat_history[-1]
    
    st.markdown("---")
    st.subheader("📊 Latest Query Results")
    
    # User query
    st.markdown(f"**👤 You asked:** {latest_chat['user']}")
    
    # Generated Cypher
    with st.expander("🔧 View Generated Cypher Query"):
        st.code(latest_chat['cypher'], language='cypher')
    
    # Results
    if latest_chat.get('error'):
        st.error(f"**❌ Error:** {latest_chat['error']}")
    elif latest_chat.get('results') is not None:
        results = latest_chat['results']
        if results:
            st.success(f"**✅ Found {len(results)} results**")
            
            # Display as table
            df = pd.DataFrame(results)
            st.dataframe(df, use_container_width=True, hide_index=True)
            
            # Download button
            csv = df.to_csv(index=False)
            st.download_button(
                label="📥 Download CSV",
                data=csv,
                file_name="query_results.csv",
                mime="text/csv",
                key="download_latest"
            )
        else:
            st.warning("**⚠️ Query executed but returned no results**")
    else:
        st.info("**⏳ Query not executed yet**")
    
    # Chat history (previous queries)
    if len(st.session_state.chat_history) > 1:
        st.markdown("---")
        st.subheader("📜 Previous Queries")
        
        for idx, chat in enumerate(reversed(st.session_state.chat_history[:-1]), 1):
            with st.expander(f"💬 Query {len(st.session_state.chat_history) - idx}: {chat['user'][:60]}..."):
                st.markdown(f"**Question:** {chat['user']}")
                st.code(chat['cypher'], language='cypher')
                
                if chat.get('error'):
                    st.error(f"Error: {chat['error']}")
                elif chat.get('results'):
                    st.info(f"Found {len(chat['results'])} results")
                    if len(chat['results']) > 0:
                        df_prev = pd.DataFrame(chat['results'][:5])  # Show first 5
                        st.dataframe(df_prev, use_container_width=True, hide_index=True)
                else:
                    st.info("No results")

# Schema reference
with st.expander("📚 Database Schema Reference"):
    st.markdown("""
    ### Node Labels
    - `Attraction` - Base label for all attractions
    - `Restaurant`, `Museum`, `Park`, `TourismHotel` - Specific attraction types
    - `City`, `State`, `Country` - Geographic entities
    - `Operator`, `Brand` - Business entities
    
    ### Relationships
    - `(Attraction)-[:LOCATED_IN]->(City)` - Location relationship
    - `(Attraction)-[:OPERATED_BY]->(Operator)` - Operation relationship
    - `(Attraction)-[:BRANDED_AS]->(Brand)` - Brand relationship
    - `(City)-[:IN_STATE]->(State)` - State hierarchy
    - `(State)-[:IN_COUNTRY]->(Country)` - Country hierarchy
    
    ### Common Properties
    - `name` - Attraction name
    - `city` - City name (property)
    - `latitude`, `longitude` - Coordinates
    - `openingHours` - Opening hours (OpenStreetMap format)
    - `website`, `phone`, `email` - Contact information
    - `addrStreet`, `addrCity`, `addrState`, `addrPostcode` - Address components
    - `wheelchair` - Accessibility (yes/no/limited)
    - `fee` - Entry fee (yes/no)
    - `wikipediaLink`, `wikidataLink` - External links
    - `brand` - Brand name (property)
    
    ### Useful Patterns
    ```cypher
    // Find attractions in a city
    MATCH (a:Attraction) WHERE a.city = 'Boston' RETURN a
    
    // Find by type with relationship
    MATCH (a:Museum)-[:LOCATED_IN]->(c:City {name: 'Boston'}) RETURN a
    
    // Find with opening hours
    MATCH (a:Attraction) WHERE a.openingHours IS NOT NULL RETURN a
    
    // Find with Wikipedia links
    MATCH (a:Attraction) WHERE a.wikipediaLink IS NOT NULL RETURN a
    
    // Find restaurants with full contact info
    MATCH (a:Restaurant) 
    WHERE a.website IS NOT NULL AND a.phone IS NOT NULL 
    RETURN a
    ```
    """)

