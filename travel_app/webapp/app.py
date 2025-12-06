#!/usr/bin/env python3
"""
Travel Knowledge Graph Web Application
Redesigned with AI Cypher Chat and Day Trip Planner
"""
import streamlit as st

st.set_page_config(
    page_title="Travel Knowledge Graph",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 1rem;
    }
    .feature-card {
        padding: 1.5rem;
        border-radius: 0.5rem;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

# Sidebar navigation
with st.sidebar:
    st.title("🗺️ Travel KG")
    st.markdown("---")
    
    st.markdown("### Navigation")
    
    pages = {
        "💬 AI Cypher Chat": "pages/1_💬_AI_Cypher_Chat.py",
        "📅 Day Trip Planner": "pages/2_📅_Day_Trip_Planner.py",
        "💡 KG Assistant": "pages/3_💡_KG_Assistant.py"
    }
    
    for page_name, page_path in pages.items():
        st.page_link(page_path, label=page_name, icon=page_name.split()[0])
    
    st.markdown("---")
    st.markdown("### Connection")
    
    # Check Ollama connection
    from utils.llm_utils import check_ollama_connection
    if 'ollama_connected' not in st.session_state:
        st.session_state.ollama_connected = check_ollama_connection()
    
    if st.session_state.ollama_connected:
        st.success("✅ Ollama Connected")
    else:
        st.error("❌ Ollama Not Connected")
        if st.button("🔄 Retry"):
            st.session_state.ollama_connected = check_ollama_connection()
            st.rerun()

# Main content area
st.markdown('<div class="main-header">🗺️ Travel Knowledge Graph</div>', unsafe_allow_html=True)
st.markdown("### AI-Powered Travel Planning & Exploration")

st.markdown("""
Welcome! This application uses **AI (Large Language Models)** and a **Knowledge Graph** to help you:
""")

col1, col2 = st.columns(2)

with col1:
    st.markdown("""
    <div class="feature-card">
        <h2>💬 AI Cypher Chat</h2>
        <p>Ask questions in natural language and get Cypher queries with results:</p>
        <ul>
            <li>Natural language to Cypher conversion</li>
            <li>Interactive query execution</li>
            <li>Chat history and results export</li>
            <li>Example queries included</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div class="feature-card">
        <h2>📅 Day Trip Planner</h2>
        <p>Plan perfect day trips using AI suggestions:</p>
        <ul>
            <li>AI-generated itinerary recommendations</li>
            <li>Opening hours & addresses included</li>
            <li>Interactive map visualization</li>
            <li>Wikipedia links & directions</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)

st.markdown("---")

col3 = st.columns(1)[0]
with col3:
    st.markdown("""
    <div class="feature-card">
        <h2>💡 KG Assistant</h2>
        <p>Chat with your Knowledge Graph and discover capabilities:</p>
        <ul>
            <li>Ask "What can I do with this database?"</li>
            <li>Learn about available data and queries</li>
            <li>Get suggestions for exploration</li>
            <li>Understand the database structure</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)

st.markdown("---")

# Quick stats
st.subheader("📊 Database Overview")
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Total Nodes", "43,907")

with col2:
    st.metric("Attractions", "7,590")

with col3:
    st.metric("Cities", "294")

with col4:
    st.metric("Relationships", "13,427")

st.markdown("---")

# Features highlight
st.subheader("✨ Key Features")

features_col1, features_col2 = st.columns(2)

with features_col1:
    st.markdown("""
    **💬 AI Cypher Chat:**
    - Natural language query interface
    - Automatic Cypher generation
    - Query execution & results display
    - CSV export functionality
    """)

with features_col2:
    st.markdown("""
    **📅 Day Trip Planner:**
    - AI-powered itinerary generation
    - Rich data (opening hours, addresses)
    - Map visualization
    - Wikipedia links & directions
    
    **💡 KG Assistant:**
    - Conversational interface
    - Learn about database capabilities
    - Get query suggestions
    - Explore data structure
    """)

st.markdown("---")

st.caption("**Data Source:** OpenStreetMap | **AI:** Ollama (gemma2:9b) | **Database:** Neo4j")
