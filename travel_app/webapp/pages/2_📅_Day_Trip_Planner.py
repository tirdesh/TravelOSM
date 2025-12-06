#!/usr/bin/env python3
"""
Day Trip Planner
AI-powered trip planning using LLM and Knowledge Graph
"""
import streamlit as st
import sys
import os
import json
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from utils.neo4j_utils import get_cities, search_attractions, find_nearby_attractions
from utils.visualization import create_attraction_map
from utils.llm_utils import check_ollama_connection, generate_response

st.set_page_config(
    page_title="Day Trip Planner",
    page_icon="📅",
    layout="wide"
)

st.title("📅 AI Day Trip Planner")
st.markdown("Plan your perfect day trip using AI and the Knowledge Graph")

# Check Ollama
if 'ollama_connected' not in st.session_state:
    st.session_state.ollama_connected = check_ollama_connection()

# Initialize trip state
if 'trip_plan' not in st.session_state:
    st.session_state.trip_plan = {
        'city': None,
        'date': None,
        'interests': [],
        'budget': 'Medium',
        'start_time': '09:00',
        'attractions': [],
        'itinerary': []
    }

# Sidebar
with st.sidebar:
    st.header("⚙️ Connection")
    
    # Ollama status
    if 'ollama_connected' not in st.session_state:
        st.session_state.ollama_connected = check_ollama_connection()
    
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

# Trip Settings (moved to main area)
st.subheader("⚙️ Trip Settings")

col1, col2, col3 = st.columns(3)

with col1:
    # City selection
    if 'cities' not in st.session_state:
        with st.spinner("Loading cities..."):
            st.session_state.cities = get_cities()
    
    city_names = [c['name'] for c in st.session_state.cities[:50]]
    selected_city = st.selectbox("📍 City", city_names, index=0 if 'Boston' in city_names else 0)
    
    # Date
    trip_date = st.date_input("📅 Date", value=datetime.now().date())

with col2:
    # Start time
    start_time = st.time_input("⏰ Start Time", value=datetime.strptime("09:00", "%H:%M").time())
    
    # Budget
    budget = st.selectbox("💰 Budget", ["Free", "Low", "Medium", "High"], index=2)
    
    # Accessibility
    wheelchair_required = st.checkbox("♿ Wheelchair Access Required")

with col3:
    # Interests
    interests = st.multiselect(
        "🎯 Interests",
        ["Museums", "Restaurants", "Parks", "History", "Art", "Food", "Nature", "Entertainment"],
        default=["Museums", "Restaurants"]
    )
    
    if st.button("🗑️ Clear Plan"):
        st.session_state.trip_plan['attractions'] = []
        st.session_state.trip_plan['itinerary'] = []
        st.rerun()

# Update trip plan
st.session_state.trip_plan['city'] = selected_city
st.session_state.trip_plan['date'] = trip_date
st.session_state.trip_plan['start_time'] = start_time.strftime("%H:%M")
st.session_state.trip_plan['budget'] = budget
st.session_state.trip_plan['interests'] = interests
st.session_state.trip_plan['wheelchair'] = wheelchair_required

st.markdown("---")

# Main content
tab1, tab2, tab3 = st.tabs(["🤖 AI Planning", "🗺️ Map View", "📋 Itinerary"])

with tab1:
    st.subheader("🤖 Generate Your Day Trip with AI")
    
    if not st.session_state.ollama_connected:
        st.warning("⚠️ Ollama not connected. AI planning requires Ollama to be running.")
        st.info("Setup: Install Ollama and run `ollama pull gemma2:9b` then `ollama serve`")
    else:
        # Natural language input
        user_request = st.text_area(
            "Describe your ideal day trip:",
            height=120,
            placeholder=f"e.g., 'I want to visit museums and have lunch in {selected_city}. I prefer places with opening hours and addresses. Make it wheelchair accessible.'",
            key="trip_request"
        )
        
        col1, col2 = st.columns([1, 4])
        with col1:
            generate_plan = st.button("🚀 Generate Trip Plan", type="primary")
        
        if generate_plan and user_request.strip():
            with st.spinner("🤖 AI is planning your perfect day trip..."):
                # Build context for LLM
                context = f"""
                User wants to plan a day trip in {selected_city} on {trip_date}.
                Interests: {', '.join(interests)}
                Budget: {budget}
                Start time: {start_time}
                Wheelchair accessible: {wheelchair_required}
                
                User's specific request: {user_request}
                
                Available data in Knowledge Graph:
                - Attractions with opening hours (1,530 available)
                - Attractions with addresses (4,289 available)
                - Attractions with Wikipedia links (202 available)
                - Restaurants with website + phone (1,552 available)
                """
                
                # Get AI suggestions
                ai_response = generate_response(
                    f"Help plan a day trip. {user_request}",
                    context=context
                )
                
                # Query KG for attractions based on interests
                attraction_type_map = {
                    'Museums': 'Museum',
                    'Restaurants': 'Restaurant',
                    'Parks': 'Park',
                    'History': 'Museum',
                    'Art': ['Museum', 'Gallery', 'Artwork'],
                    'Food': 'Restaurant',
                    'Nature': 'Park',
                    'Entertainment': 'Theatre'
                }
                
                suggested_attractions = []
                for interest in interests:
                    types = attraction_type_map.get(interest, [])
                    if isinstance(types, str):
                        types = [types]
                    
                    for att_type in types:
                        results = search_attractions(
                            city=selected_city,
                            attraction_type=att_type,
                            wheelchair='yes' if wheelchair_required else None,
                            limit=10
                        )
                        
                        # Filter for rich data (opening hours, addresses)
                        rich_results = [
                            r for r in results 
                            if r.get('opening_hours') or r.get('address_street') or r.get('website')
                        ]
                        suggested_attractions.extend(rich_results[:5])
                
                # Remove duplicates
                seen = set()
                unique_attractions = []
                for att in suggested_attractions:
                    att_id = att.get('id') or att.get('name')
                    if att_id and att_id not in seen:
                        seen.add(att_id)
                        unique_attractions.append(att)
                
                st.session_state.trip_plan['attractions'] = unique_attractions[:10]
                
                # Display AI response
                st.markdown("### 💡 AI Suggestions")
                st.info(ai_response)
                
                # Display suggested attractions
                if unique_attractions:
                    st.markdown("### 🎯 Suggested Attractions")
                    selected_attractions = st.multiselect(
                        "Select attractions for your itinerary:",
                        [f"{a['name']} ({a.get('type', 'Attraction')})" for a in unique_attractions],
                        key="attraction_selector"
                    )
                    
                    if st.button("✅ Add Selected to Itinerary"):
                        selected_items = []
                        for sel in selected_attractions:
                            for att in unique_attractions:
                                if f"{att['name']} ({att.get('type', 'Attraction')})" == sel:
                                    selected_items.append(att)
                                    break
                        
                        st.session_state.trip_plan['itinerary'] = selected_items
                        st.success(f"✅ Added {len(selected_items)} attractions to itinerary!")
                        st.rerun()

with tab2:
    st.subheader("🗺️ Trip Map")
    
    if st.session_state.trip_plan.get('itinerary'):
        attractions = st.session_state.trip_plan['itinerary']
        
        # Calculate center
        lats = [a.get('latitude') for a in attractions if a.get('latitude')]
        lons = [a.get('longitude') for a in attractions if a.get('longitude')]
        
        if lats and lons:
            center_lat = sum(lats) / len(lats)
            center_lon = sum(lons) / len(lons)
            
            fig = create_attraction_map(
                attractions, 
                center_lat, 
                center_lon,
                title=f"Day Trip Map - {selected_city}"
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("No coordinates available for map visualization")
    else:
        st.info("👆 Generate a trip plan to see attractions on the map")

with tab3:
    st.subheader("📋 Your Itinerary")
    
    if st.session_state.trip_plan.get('itinerary'):
        itinerary = st.session_state.trip_plan['itinerary']
        current_time = datetime.combine(trip_date, start_time)
        
        st.markdown(f"**📍 {selected_city}** • **📅 {trip_date}** • **⏰ Starting at {start_time}**")
        st.markdown("---")
        
        for idx, attraction in enumerate(itinerary, 1):
            with st.container():
                col1, col2 = st.columns([4, 1])
                
                with col1:
                    st.markdown(f"### {idx}. {attraction.get('name', 'Unknown')}")
                    
                    # Type and city
                    att_type = attraction.get('type', 'Attraction')
                    city = attraction.get('city', 'Unknown')
                    st.caption(f"🏷️ {att_type} • 📍 {city}")
                    
                    # Address
                    if attraction.get('address_street'):
                        addr = f"{attraction.get('address_number', '')} {attraction.get('address_street', '')}".strip()
                        if addr:
                            st.write(f"📍 **Address:** {addr}")
                            if attraction.get('address_city'):
                                st.caption(f"{attraction.get('address_city')}, {attraction.get('address_state', '')} {attraction.get('address_postcode', '')}")
                    
                    # Opening hours
                    if attraction.get('opening_hours'):
                        st.write(f"🕐 **Hours:** {attraction['opening_hours']}")
                    
                    # Contact info
                    contact_info = []
                    if attraction.get('website'):
                        contact_info.append(f"[🌐 Website]({attraction['website']})")
                    if attraction.get('phone'):
                        contact_info.append(f"📞 {attraction['phone']}")
                    if attraction.get('email'):
                        contact_info.append(f"✉️ {attraction['email']}")
                    
                    if contact_info:
                        st.write(" | ".join(contact_info))
                    
                    # Wikipedia link
                    if attraction.get('wikipedia_link'):
                        st.write(f"[📚 Learn More on Wikipedia]({attraction['wikipedia_link']})")
                    
                    # Coordinates
                    if attraction.get('latitude') and attraction.get('longitude'):
                        lat, lon = attraction['latitude'], attraction['longitude']
                        maps_url = f"https://www.google.com/maps?q={lat},{lon}"
                        st.write(f"[🗺️ Get Directions]({maps_url})")
                
                with col2:
                    if st.button("❌ Remove", key=f"remove_{idx}"):
                        st.session_state.trip_plan['itinerary'].remove(attraction)
                        st.rerun()
                
                st.markdown("---")
        
        # Export itinerary
        itinerary_data = {
            'city': selected_city,
            'date': str(trip_date),
            'start_time': start_time,
            'attractions': [
                {
                    'name': a.get('name'),
                    'type': a.get('type'),
                    'address': f"{a.get('address_number', '')} {a.get('address_street', '')}".strip(),
                    'city': a.get('city'),
                    'opening_hours': a.get('opening_hours'),
                    'website': a.get('website'),
                    'phone': a.get('phone'),
                    'coordinates': {
                        'lat': a.get('latitude'),
                        'lon': a.get('longitude')
                    }
                }
                for a in itinerary
            ]
        }
        
        st.download_button(
            label="📥 Download Itinerary (JSON)",
            data=json.dumps(itinerary_data, indent=2),
            file_name=f"day_trip_{selected_city}_{trip_date}.json",
            mime="application/json"
        )
    else:
        st.info("👆 Generate a trip plan in the AI Planning tab to see your itinerary here")

