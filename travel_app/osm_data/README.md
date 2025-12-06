# OSM Data Export/Import

This directory contains exported Neo4j graph data in JSON format.

## Files Structure

Each export creates a timestamped directory (e.g., `graph_export_20251203_235807/`) containing:

- **nodes.json** - All nodes with properties and labels
- **relationships.json** - All relationships with properties and types
- **node_id_mapping.json** - Mapping between Neo4j elementIds and node IDs
- **metadata.json** - Export metadata and statistics

## Export Graph

To export the current Neo4j graph:

```bash
cd travel_app/scripts
python3 export_graph_to_json.py
```

Options:
- `--output DIR_NAME` - Specify output directory name (default: auto-generated timestamp)
- `--batch-size N` - Batch size for processing (default: 10000)

## Import Graph

To import a previously exported graph:

```bash
cd travel_app/scripts
python3 import_graph_from_json.py --import-dir graph_export_20251203_235807
```

Options:
- `--import-dir DIR_NAME` - Directory name from osm_data folder
- `--clear` - Clear database before importing (WARNING: deletes all existing data!)
- `--list` - List available export directories
- `--batch-size N` - Batch size for processing (default: 1000)

### List Available Exports

```bash
python3 import_graph_from_json.py --list
```

### Import with Database Clear

```bash
python3 import_graph_from_json.py --import-dir graph_export_20251203_235807 --clear
```

## Data Format

### Nodes JSON Format
```json
{
  "id": "node_123",
  "element_id": "4:123:0",
  "labels": ["Entity", "Attraction", "Restaurant"],
  "properties": {
    "name": "Example Restaurant",
    "city": "Boston",
    "latitude": 42.35,
    "longitude": -71.06
  }
}
```

### Relationships JSON Format
```json
{
  "id": "rel_456",
  "element_id": "5:456:0",
  "type": "LOCATED_IN",
  "start_node_id": "node_123",
  "end_node_id": "node_789",
  "properties": {}
}
```

## Notes

- The export preserves all node properties, labels, relationship types, and relationship properties
- Data types (strings, numbers, dates, arrays) are preserved in JSON format
- The import script recreates nodes and relationships exactly as they were exported
- Use `--clear` flag carefully as it will delete all existing data in the database

