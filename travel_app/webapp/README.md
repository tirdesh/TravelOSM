# Travel Knowledge Graph Web Application

A comprehensive Streamlit web application for exploring the Massachusetts Travel Knowledge Graph with AI-powered features using Ollama.

## Features

### 🏠 Home Dashboard
- Database statistics overview
- Top cities by attraction count
- Quick navigation to all features

### 🔍 Attraction Explorer
- Advanced search with multiple filters (city, type, cuisine, accessibility)
- Interactive map visualization
- List and map views
- Nearby attractions finder
- CSV export functionality

### 🏙️ City Analytics
- Detailed city statistics
- Attraction breakdown by type
- Cuisine distribution charts
- Accessibility and fee statistics
- City comparison mode
- Interactive maps

### 🤖 AI Search Assistant
- Natural language to Cypher query conversion
- Powered by Ollama gemma2:9b model
- Query execution and results display
- Query history and export

### 📅 Trip Planner
- Multi-day trip planning
- AI-powered attraction suggestions
- Day-by-day itinerary builder
- Map visualization of trip
- Export itinerary as JSON

### 🔗 Business Networks
- Operator explorer (656 operators)
- Brand explorer (304 brands)
- Location maps and statistics
- Network visualization

### 💬 AI Travel Advisor
- Conversational chat interface
- Context-aware recommendations
- Answers questions about attractions and planning

### 🕸️ Neo4j Graph Explorer
- Interactive Cypher query interface
- Schema browser
- Query templates
- Graph visualization (when available)

## Prerequisites

1. **Neo4j Database**: Running Neo4j instance with the travel knowledge graph data
   - Default connection: `bolt://127.0.0.1:7687`
   - Database: `myworld`
   - Configure in `config/neo4j_config.py`

2. **Ollama** (Optional, for AI features):
   - Install from https://ollama.ai
   - Run: `ollama pull gemma2:9b`
   - Should be running on `http://localhost:11434`

## Installation

1. Navigate to the webapp directory:
```bash
cd travel_app/webapp
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

Or install manually:
```bash
pip install streamlit neo4j pandas plotly pyvis networkx requests python-dotenv
```

## Running the Application

1. Make sure Neo4j is running and contains the travel knowledge graph data

2. (Optional) Start Ollama if you want to use AI features:
```bash
ollama serve
```

3. Run the Streamlit app:
```bash
streamlit run app.py
```

The application will open in your browser at `http://localhost:8501`

## Configuration

Edit `config/neo4j_config.py` to configure Neo4j connection:
- `NEO4J_URI`: Database URI (default: `bolt://127.0.0.1:7687`)
- `NEO4J_USER`: Username (default: `neo4j`)
- `NEO4J_PASSWORD`: Password
- `NEO4J_DATABASE`: Database name (default: `myworld`)

For Ollama configuration, set environment variables:
- `OLLAMA_BASE_URL`: Default `http://localhost:11434`
- `OLLAMA_MODEL`: Default `gemma2:9b`

## Application Structure

```
webapp/
├── app.py                      # Main entry point
├── pages/                      # Streamlit pages
│   ├── 1_🏠_Home.py
│   ├── 2_🔍_Explore_Attractions.py
│   ├── 3_🏙️_City_Analytics.py
│   ├── 4_🤖_AI_Search.py
│   ├── 5_📅_Trip_Planner.py
│   ├── 6_🔗_Business_Networks.py
│   ├── 7_💬_AI_Advisor.py
│   └── 8_🕸️_Neo4j_Graph.py
├── utils/                      # Utility modules
│   ├── neo4j_utils.py         # Database query functions
│   ├── llm_utils.py           # Ollama integration
│   └── visualization.py       # Charts and maps
├── config/                     # Configuration
│   └── neo4j_config.py        # Neo4j settings
└── requirements.txt            # Python dependencies
```

## Usage Tips

1. **Search Filters**: Use the sidebar filters in Attraction Explorer for precise searches
2. **AI Features**: Make sure Ollama is running for AI Search and AI Advisor to work
3. **Graph Explorer**: Use query templates to get started with Cypher queries
4. **Export Data**: Most pages support CSV/JSON export for further analysis
5. **Map Views**: Click on map markers or use the interactive zoom/pan features

## Troubleshooting

### Neo4j Connection Issues
- Verify Neo4j is running: `neo4j status`
- Check connection credentials in `config/neo4j_config.py`
- Ensure the database name matches your setup

### Ollama Connection Issues
- Verify Ollama is running: `curl http://localhost:11434/api/tags`
- Check if the model is available: `ollama list`
- Pull the model if missing: `ollama pull qwen2.5:1.5b`

### Performance Issues
- Reduce result limits in search queries
- Use filters to narrow down results
- Pagination is implemented for large result sets

## Data Statistics

The knowledge graph contains:
- **43,907** total nodes
- **7,590** attractions
- **294** cities
- **13,427** relationships
- **254** unique node label types
- **656** operators
- **304** brands

## License

See parent project license.

