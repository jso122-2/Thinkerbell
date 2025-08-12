# Thinkerbell Search API Service

FastAPI service that integrates with existing Thinkerbell FAISS indices and encoder models.

## Features

- **Existing Component Integration**: Reuses encoder loading logic from `run_training_cycle.py`
- **FAISS Search**: Integrates with `faiss_indices/` artifacts (main & bones indices)
- **Configuration**: Loads settings from `config.yaml` or `config.toml`
- **Device Auto-detection**: Automatically uses CUDA if available, falls back to CPU
- **Search with Fallback**: Main index search with BONES template fallback
- **Performance Tuning**: Supports efSearch override via HTTP headers

## Quick Start

### 1. Start the Service

```bash
# From the Thinkerbell repository root
uvicorn service.search_api:app --reload --port 8000
```

### 2. Health Check

```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "ok",
  "main_index_size": 1234,
  "bones_index_size": 3,
  "model_loaded": true,
  "device": "cuda",
  "version": "1.0.0"
}
```

### 3. Search Query

```bash
curl -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "influencer campaign for fashion brand",
    "k": 5
  }'
```

## API Endpoints

### POST /search

Search for similar documents using semantic similarity.

**Request:**
```json
{
  "text": "query string to search for",
  "k": 5,
  "filters": {
    "template": "optional_template_filter"
  }
}
```

**Response:**
```json
{
  "hits": [
    {
      "id": 42,
      "score": 0.8765,
      "template": "template_01_simple",
      "sample_id": "sample_001",
      "path": "/path/to/sample.json"
    }
  ],
  "timing": {
    "embed_ms": 12.5,
    "search_ms": 3.2,
    "total_ms": 15.7
  },
  "used": {
    "main": true,
    "efSearch": 64,
    "fallback": false
  },
  "total_results": 5
}
```

**Headers:**
- `X-efSearch: 128` - Override default efSearch parameter for HNSW

### GET /health

Service health and status information.

**Response:**
```json
{
  "status": "ok",
  "main_index_size": 1234,
  "bones_index_size": 3,  
  "model_loaded": true,
  "device": "cuda",
  "version": "1.0.0"
}
```

## Configuration

The service automatically loads configuration from:

1. `thinkerbell_config.yaml` (if available)
2. `config.toml` (if available)  
3. Built-in defaults

### Configuration Structure

```yaml
# From thinkerbell_config.yaml
embed_model: "sentence-transformers/all-MiniLM-L6-v2"
chunk_max_tokens: 512
```

```toml
# From config.toml
[model]
path = "models/thinkerbell-encoder-best"
name = "sentence-transformers/all-MiniLM-L6-v2"
max_tokens = 512

[indices]
main_path = "faiss_indices/main.index"
main_metadata_path = "faiss_indices/metadata.pkl"
bones_path = "faiss_indices/bones.index"
bones_metadata_path = "faiss_indices/bones_meta.json"

[search]
default_ef_search = 64
max_ef_search = 512
fallback_multiplier = 10
```

## Search Flow

1. **Text Embedding**: Query text is embedded using the trained encoder
2. **Main Index Search**: FAISS HNSW search on main index with expanded k
3. **Filtering**: Apply metadata filters if specified
4. **BONES Fallback**: If no results, search BONES template index
5. **Result Ranking**: Return top-k results with scores and metadata

## Dependencies

- **FastAPI**: Web framework
- **FAISS**: Vector similarity search
- **PyTorch**: Deep learning framework
- **Sentence Transformers**: Text embedding models
- **NumPy**: Numerical computing
- **Uvicorn**: ASGI server

## Development

### Running with Auto-reload

```bash
uvicorn service.search_api:app --reload --port 8000 --host 0.0.0.0
```

### Accessing API Documentation

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### Logging

The service logs important events including:
- Service initialization
- Model and index loading times
- Search performance metrics
- Error conditions

Log level can be controlled via Python logging configuration.

## Integration Notes

This service is designed to work seamlessly with the existing Thinkerbell ecosystem:

- **No Code Duplication**: Reuses existing model classes and search logic
- **Configuration Compatibility**: Works with existing config files
- **Artifact Compatibility**: Uses existing FAISS indices without modification
- **Performance Optimized**: Auto-detects CUDA, optimizes FAISS threading

The service serves as a lightweight API layer over the existing Thinkerbell components.
