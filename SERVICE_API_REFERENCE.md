# Thinkerbell FAISS Service API Reference

Complete API documentation for the Thinkerbell FAISS Service.

## 🚀 Quick Start

```bash
# Start service
uvicorn faiss_service:app --host 0.0.0.0 --port 8000

# Or use convenience script
python start_service.py
```

## 📋 Base URL

```
http://localhost:8000
```

## 🔗 Endpoints

### POST /embed

Generate 384-dimensional embeddings for input text.

**Request:**
```json
{
  "text": "Sample business document text"
}
```

**Response:**
```json
{
  "vector": [0.123, -0.456, 0.789, ...],  // 384 float values
  "device": "cuda",                       // or "cpu"
  "timing": {
    "embed_ms": 12.5
  }
}
```

**Curl Example:**
```bash
curl -X POST "http://localhost:8000/embed" \
  -H "Content-Type: application/json" \
  -d '{"text": "Need influencer for campaign"}'
```

### POST /search

Search for similar documents using text similarity.

**Request:**
```json
{
  "text": "Query text",
  "k": 5,                                 // number of results (1-100)
  "filters": {                           // optional metadata filters
    "template": "template_01_simple"
  }
}
```

**Headers:**
- `X-efSearch` (optional): Override default efSearch parameter (1-512)

**Response:**
```json
{
  "hits": [
    {
      "id": 42,
      "score": 0.8765,                   // similarity score (0-1)
      "template": "template_01_simple",
      "sample_id": "emergency_001",
      "path": "/path/to/original/file.json"
    }
  ],
  "timing": {
    "embed_ms": 12.5,
    "search_ms": 3.2
  },
  "used": {
    "main": true,                        // true if MAIN index used
    "efSearch": 64,                      // actual efSearch value
    "fallback": false                    // true if BONES fallback used
  },
  "total_results": 5
}
```

**Curl Examples:**
```bash
# Basic search
curl -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -d '{"text": "influencer campaign", "k": 3}'

# High-quality search with template filter
curl -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -H "X-efSearch: 128" \
  -d '{
    "text": "brand partnership agreement",
    "k": 5,
    "filters": {"template": "template_01_simple"}
  }'
```

### GET /health

Service health and status information.

**Response:**
```json
{
  "status": "healthy",                   // "healthy", "degraded", "unhealthy"
  "model": {
    "loaded": true,
    "device": "cuda",
    "classes": 3
  },
  "indices": {
    "main": {
      "loaded": true,
      "vectors": 1234,
      "last_modified": "2024-01-15T10:30:00Z"
    },
    "bones": {
      "loaded": true,
      "templates": 3,
      "last_modified": "2024-01-15T10:30:00Z"
    }
  },
  "version": "1.0.0"
}
```

**Curl Example:**
```bash
curl "http://localhost:8000/health"
```

## ⚙️ Configuration

### config.toml

```toml
[model]
path = "models/thinkerbell-encoder-best"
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

[server]
host = "0.0.0.0"
port = 8000
enable_cors = false
```

### Environment Variables

```bash
# FAISS threading
export FAISS_MAX_THREADS=8

# CUDA device selection
export CUDA_VISIBLE_DEVICES=0
```

## 🔍 Search Behavior

### Main Index (HNSW)
1. Query text is embedded using the trained model
2. HNSW index searched with efSearch parameter
3. Results expanded by `fallback_multiplier` for filtering
4. Metadata filters applied if specified
5. Results limited to requested `k`

### BONES Fallback
If Main index returns no results:
1. Query embedded using trained model
2. BONES template index searched (FlatIP)
3. Best matching template identified
4. Samples with that template returned from metadata

### Performance Tuning

| efSearch | Latency | Quality | Use Case |
|----------|---------|---------|----------|
| 32       | Fastest | Good    | Real-time applications |
| 64       | Fast    | Better  | Default recommendation |
| 128      | Medium  | High    | High-quality search |
| 200      | Slow    | Highest | Offline/batch processing |

## 📊 Error Handling

### HTTP Status Codes

- **200 OK**: Request successful
- **422 Unprocessable Entity**: Invalid request format
- **500 Internal Server Error**: Service error
- **503 Service Unavailable**: Model not loaded

### Error Response Format

```json
{
  "detail": "Error description"
}
```

### Common Errors

**Model not loaded (503)**
```json
{
  "detail": "Model not loaded"
}
```

**Invalid efSearch header (422)**
```json
{
  "detail": "X-efSearch must be between 1 and 512"
}
```

**Text too long (422)**
```json
{
  "detail": "Text exceeds maximum length of 10000 characters"
}
```

## 🧪 Testing

### Python Client
```python
import requests

# Health check
response = requests.get("http://localhost:8000/health")
print(response.json())

# Embed text
response = requests.post(
    "http://localhost:8000/embed",
    json={"text": "Sample text"}
)
embedding = response.json()["vector"]

# Search
response = requests.post(
    "http://localhost:8000/search",
    json={"text": "query text", "k": 5},
    headers={"X-efSearch": "128"}
)
results = response.json()["hits"]
```

### Test Script
```bash
# Comprehensive testing
python test_faiss_service.py

# Show curl examples
python test_faiss_service.py --curl-only
```

## 📚 Interactive Documentation

The service provides auto-generated interactive documentation:

- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

These interfaces allow you to:
- Explore all endpoints
- Try requests directly in the browser
- Download OpenAPI specification
- View detailed request/response schemas

## 🔒 Security Considerations

### Production Deployment

```python
# Enable CORS if needed
# config.toml
[server]
enable_cors = true

# Or configure specific origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://your-domain.com"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
```

### Rate Limiting
Consider adding rate limiting for production:

```python
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@app.post("/search")
@limiter.limit("10/minute")
async def search_endpoint(request: Request, ...):
    ...
```

### Authentication
Add API key authentication:

```python
from fastapi import Security
from fastapi.security import APIKeyHeader

api_key_header = APIKeyHeader(name="X-API-Key")

async def get_api_key(api_key: str = Security(api_key_header)):
    if api_key != "your-secret-key":
        raise HTTPException(status_code=403)
    return api_key
```

## 🚀 Deployment

### Docker
```dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
EXPOSE 8000

CMD ["uvicorn", "faiss_service:app", "--host", "0.0.0.0", "--port", "8000"]
```

### systemd Service
```ini
[Unit]
Description=Thinkerbell FAISS Service
After=network.target

[Service]
Type=exec
User=www-data
WorkingDirectory=/opt/thinkerbell
ExecStart=/opt/thinkerbell/venv/bin/uvicorn faiss_service:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

### Load Balancing
```bash
# Multiple workers
uvicorn faiss_service:app --host 0.0.0.0 --port 8000 --workers 4

# Or use gunicorn
gunicorn faiss_service:app -w 4 -k uvicorn.workers.UvicornWorker
```
