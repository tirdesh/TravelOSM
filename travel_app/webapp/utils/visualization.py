#!/usr/bin/env python3
"""
Visualization Utilities
Helper functions for maps, charts, and graph visualizations
"""
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from typing import List, Dict, Any, Optional
import math

def create_attraction_map(attractions: List[Dict[str, Any]], center_lat: Optional[float] = None, 
                         center_lon: Optional[float] = None, title: str = "Attractions Map") -> go.Figure:
    """Create an interactive map of attractions using Plotly"""
    if not attractions:
        # Return empty map
        fig = go.Figure()
        fig.add_trace(go.Scattermapbox())
        fig.update_layout(
            mapbox=dict(style="open-street-map", center=dict(lat=42.35, lon=-71.08), zoom=10),
            height=600,
            title=title
        )
        return fig
    
    # Filter attractions with coordinates
    valid_attractions = [a for a in attractions if a.get('latitude') and a.get('longitude')]
    
    if not valid_attractions:
        fig = go.Figure()
        fig.add_trace(go.Scattermapbox())
        fig.update_layout(
            mapbox=dict(style="open-street-map", center=dict(lat=42.35, lon=-71.08), zoom=10),
            height=600,
            title=title
        )
        return fig
    
    # Calculate center if not provided
    if center_lat is None or center_lon is None:
        lats = [a['latitude'] for a in valid_attractions]
        lons = [a['longitude'] for a in valid_attractions]
        center_lat = sum(lats) / len(lats)
        center_lon = sum(lons) / len(lons)
    
    # Prepare data
    names = [a.get('name', 'Unknown') for a in valid_attractions]
    lats = [a['latitude'] for a in valid_attractions]
    lons = [a['longitude'] for a in valid_attractions]
    types = [a.get('type', 'Attraction') for a in valid_attractions]
    cities = [a.get('city', 'Unknown') for a in valid_attractions]
    
    # Create hover text
    hover_texts = []
    for a in valid_attractions:
        text = f"<b>{a.get('name', 'Unknown')}</b><br>"
        text += f"Type: {a.get('type', 'Attraction')}<br>"
        text += f"City: {a.get('city', 'Unknown')}"
        if a.get('cuisine'):
            text += f"<br>Cuisine: {a['cuisine']}"
        hover_texts.append(text)
    
    # Create map
    fig = go.Figure(go.Scattermapbox(
        lat=lats,
        lon=lons,
        mode='markers',
        marker=dict(size=10, color='blue', opacity=0.7),
        text=names,
        hovertext=hover_texts,
        hoverinfo='text',
        customdata=[a.get('id') for a in valid_attractions]
    ))
    
    # Update layout
    fig.update_layout(
        title=title,
        mapbox=dict(
            style="open-street-map",
            center=dict(lat=center_lat, lon=center_lon),
            zoom=11
        ),
        height=600,
        margin=dict(l=0, r=0, t=40, b=0)
    )
    
    return fig

def create_city_type_chart(type_breakdown: Dict[str, int], title: str = "Attractions by Type") -> go.Figure:
    """Create a bar chart for attraction types"""
    if not type_breakdown:
        fig = go.Figure()
        fig.update_layout(title=title, xaxis_title="Type", yaxis_title="Count")
        return fig
    
    types = list(type_breakdown.keys())
    counts = list(type_breakdown.values())
    
    # Sort by count descending
    sorted_data = sorted(zip(types, counts), key=lambda x: x[1], reverse=True)
    types, counts = zip(*sorted_data)
    
    fig = go.Figure(data=[
        go.Bar(x=list(types), y=list(counts))
    ])
    
    fig.update_layout(
        title=title,
        xaxis_title="Attraction Type",
        yaxis_title="Count",
        height=500,
        xaxis=dict(tickangle=-45)
    )
    
    return fig

def create_cuisine_pie_chart(cuisine_dist: Dict[str, int], title: str = "Cuisine Distribution") -> go.Figure:
    """Create a pie chart for cuisine distribution"""
    if not cuisine_dist:
        fig = go.Figure()
        fig.update_layout(title=title)
        return fig
    
    cuisines = list(cuisine_dist.keys())
    counts = list(cuisine_dist.values())
    
    fig = go.Figure(data=[
        go.Pie(labels=cuisines, values=counts)
    ])
    
    fig.update_layout(
        title=title,
        height=500
    )
    
    return fig

def create_accessibility_chart(accessibility: Dict[str, int], title: str = "Accessibility") -> go.Figure:
    """Create a bar chart for accessibility stats"""
    if not accessibility:
        fig = go.Figure()
        fig.update_layout(title=title, xaxis_title="Wheelchair Access", yaxis_title="Count")
        return fig
    
    labels = list(accessibility.keys())
    values = list(accessibility.values())
    
    fig = go.Figure(data=[
        go.Bar(x=labels, y=values)
    ])
    
    fig.update_layout(
        title=title,
        xaxis_title="Wheelchair Access",
        yaxis_title="Count",
        height=400
    )
    
    return fig

def create_fee_chart(fee_dist: Dict[str, int], title: str = "Fee Distribution") -> go.Figure:
    """Create a pie chart for fee distribution"""
    if not fee_dist:
        fig = go.Figure()
        fig.update_layout(title=title)
        return fig
    
    fees = list(fee_dist.keys())
    counts = list(fee_dist.values())
    
    fig = go.Figure(data=[
        go.Pie(labels=fees, values=counts)
    ])
    
    fig.update_layout(
        title=title,
        height=400
    )
    
    return fig

def create_graph_visualization(nodes: List[Dict], relationships: List[Dict], 
                               title: str = "Knowledge Graph") -> Any:
    """Create a network graph visualization using pyvis"""
    try:
        from pyvis.network import Network
        
        net = Network(height="600px", width="100%", bgcolor="#222222", font_color="white")
        net.force_atlas_2based()
        
        # Add nodes
        for node in nodes:
            node_id = str(node.get('id', node.get('properties', {}).get('id', '')))
            labels = node.get('labels', [])
            label = labels[0] if labels else 'Node'
            name = node.get('properties', {}).get('name', node_id)
            
            net.add_node(node_id, label=name, title=f"{label}: {name}")
        
        # Add edges
        for rel in relationships:
            from_id = str(rel.get('from', ''))
            to_id = str(rel.get('to', ''))
            rel_type = rel.get('type', 'RELATED')
            
            if from_id and to_id:
                net.add_edge(from_id, to_id, title=rel_type, label=rel_type)
        
        return net
    except ImportError:
        # Fallback: return a simple dict representation
        return {
            'nodes': nodes,
            'relationships': relationships,
            'error': 'pyvis not available, returning data structure'
        }

def format_address(attraction: Dict[str, Any]) -> str:
    """Format address from attraction properties"""
    parts = []
    
    if attraction.get('address_number'):
        parts.append(attraction['address_number'])
    
    if attraction.get('address_street'):
        parts.append(attraction['address_street'])
    
    if attraction.get('address_city'):
        parts.append(attraction['address_city'])
    
    if attraction.get('address_state'):
        parts.append(attraction['address_state'])
    
    if attraction.get('address_postcode'):
        parts.append(attraction['address_postcode'])
    
    return ', '.join(parts) if parts else 'Address not available'

def calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance between two points using Haversine formula (in km)"""
    R = 6371.0  # Earth radius in kilometers
    
    lat1_rad = math.radians(lat1)
    lon1_rad = math.radians(lon1)
    lat2_rad = math.radians(lat2)
    lon2_rad = math.radians(lon2)
    
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    
    a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2)**2
    c = 2 * math.asin(math.sqrt(a))
    
    return R * c
