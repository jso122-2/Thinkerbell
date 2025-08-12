# 🚀 ThinkerBell Production Deployment Guide

> **Sub-200ms semantic document template matching for production environments**

## 📋 Overview

This repository cleanup script prepares your ThinkerBell research codebase for production deployment by:

- ✅ **Extracting core business logic** from research code
- ✅ **Creating production-ready FastAPI application**
- ✅ **Preserving trained models and indices**
- ✅ **Removing development artifacts and test data**
- ✅ **Optimizing for sub-200ms response times**

## 🧹 Quick Start - Repository Cleanup

### Windows Users
```cmd
# Run the cleanup script
cleanup_repository.bat

# Navigate to clean directory
cd clean_thinkerbell

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env

# Start the production server
start.bat
```

### Linux/macOS Users
```bash
# Make script executable and run
chmod +x cleanup_repository.sh
./cleanup_repository.sh

# Navigate to clean directory
cd clean_thinkerbell

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env

# Start the production server
./start.sh
```

## 📁 Production Structure

After cleanup, you'll have a clean production-ready structure:

```
clean_thinkerbell/
├── api/                    # FastAPI application
│   ├── __init__.py
│   └── main.py            # Production API server
├── core/                   # Core business logic
│   ├── __init__.py
│   ├── semantic_search.py  # Extracted from faiss_service.py
│   └── template_matcher.py # Extracted from build_index_and_eval.py
├── models/                 # Trained models and indices
│   ├── thinkerbell-encoder-best/  # Trained sentence transformer
│   ├── indices/           # FAISS indices (main.index, bones.index)
│   └── artifacts/         # Embeddings and evaluation data
├── config/                 # Configuration files
│   └── style_profiles/    # Template style profiles
├── requirements.txt        # Production dependencies
├── .env.example           # Environment configuration template
├── start.bat/.sh          # Platform-specific startup scripts
└── __init__.py
```

## 🔧 API Endpoints

### Core Template Matching
```http
POST /api/match
Content-Type: application/json

{
    "text": "Your document text here...",
    "client_type": "enterprise",     // optional
    "industry": "technology",        // optional
    "max_results": 5                 // optional
}
```

**Response:**
```json
{
    "template_id": "template_001_simple_tech",
    "template_name": "Simple Tech Template",
    "confidence": 0.947,
    "match_type": "semantic",
    "processing_time_ms": 142.5,
    "metadata": {...}
}
```

### Additional Endpoints
- `GET /health` - Health check and system status
- `POST /api/embed` - Generate text embeddings
- `POST /api/search` - Raw similarity search
- `POST /api/upload` - Upload document files (TXT, PDF, DOCX)
- `GET /api/templates` - List available templates
- `GET /api/metrics` - Performance metrics

## ⚡ Performance Optimization

### Target Performance
- **Response Time:** <200ms for template matching
- **Throughput:** 100+ requests/second
- **Memory Usage:** <2GB RAM for standard deployment

### Optimization Features
- **Pre-loaded Models:** All models loaded at startup
- **Async Processing:** Non-blocking I/O operations
- **FAISS Acceleration:** Optimized vector similarity search
- **Device Detection:** Automatic CPU/GPU selection
- **Connection Pooling:** Efficient resource management

### Production Tuning
```bash
# Environment variables for optimization
API_WORKERS=4                    # Increase for higher throughput
SEARCH_TIMEOUT_MS=5000          # Request timeout
MAX_SEARCH_RESULTS=10           # Limit result set size
ENABLE_METRICS=true             # Performance monitoring
```

## 🔄 What Gets Cleaned Up

### 🗑️ **Removed Directories**
- `test_*` - All test output directories
- `*_test_*` - Test artifacts
- `*_output/` - Development outputs
- `demo_*/` - Demo datasets
- `emergency_*/` - Emergency datasets
- `synthetic_dataset/` - Synthetic training data
- `hf_cache/` - Hugging Face cache
- `logs/` - Development logs

### 🗑️ **Removed Files**
- `*.log` - Log files
- `*.pyc` - Python bytecode
- `__pycache__/` - Python cache directories
- `*.tmp` - Temporary files
- `.DS_Store`, `Thumbs.db` - OS files

### ✅ **Preserved Assets**
- `models/` → Trained models and embeddings
- `faiss_indices/` → Search indices
- `style_profiles/` → Template configurations
- `thinkerbell/` → Core package modules
- `faiss_service.py` → Production API base
- `build_index_and_eval.py` → Template matching logic

## 🐳 Docker Deployment

### Option 1: Docker Compose (Recommended)
```yaml
# docker-compose.yml is auto-generated
version: '3.8'
services:
  thinkerbell-api:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./models:/app/models:ro
      - ./config:/app/config:ro
    environment:
      - MODEL_PATH=/app/models/thinkerbell-encoder-best
      - FAISS_INDEX_PATH=/app/models/indices
```

```bash
# Deploy with Docker
docker-compose up -d
```

### Option 2: Direct Docker
```bash
# Build and run
docker build -t thinkerbell-api .
docker run -p 8000:8000 \
  -v $(pwd)/models:/app/models:ro \
  -v $(pwd)/config:/app/config:ro \
  thinkerbell-api
```

## 🔐 Production Configuration

### Environment Variables
```bash
# .env file configuration
MODEL_PATH=./models/thinkerbell-encoder-best
FAISS_INDEX_PATH=./models/indices
STYLE_PROFILES_PATH=./config/style_profiles

API_HOST=0.0.0.0
API_PORT=8000
API_WORKERS=1

LOG_LEVEL=INFO
ENABLE_METRICS=true

# Optional: Authentication
API_KEY_REQUIRED=false
JWT_SECRET_KEY=your-secret-key-here
```

### Security Considerations
- **CORS Configuration:** Restrict origins in production
- **Rate Limiting:** Implement request rate limits
- **Authentication:** Add API key or JWT authentication
- **HTTPS:** Use reverse proxy (nginx) for SSL termination
- **Input Validation:** Sanitize uploaded files

## 📊 Monitoring and Metrics

### Health Monitoring
```bash
# Check service health
curl http://localhost:8000/health

# Get performance metrics
curl http://localhost:8000/api/metrics
```

### Performance Metrics
- Search latency percentiles
- Index size and memory usage
- Model loading times
- Request throughput

### Logging
```bash
# Structured JSON logging
{
    "timestamp": "2024-01-15T10:30:00Z",
    "level": "INFO",
    "message": "Template match completed",
    "processing_time_ms": 142.5,
    "template_id": "template_001_simple_tech"
}
```

## 🚨 Troubleshooting

### Common Issues

**Models not loading:**
```bash
# Check model paths
ls -la models/thinkerbell-encoder-best/
ls -la models/indices/

# Verify file permissions
chmod -R 755 models/
```

**Performance issues:**
```bash
# Check GPU availability
python -c "import torch; print(torch.cuda.is_available())"

# Monitor resource usage
htop
nvidia-smi  # If using GPU
```

**Memory errors:**
```bash
# Reduce batch size or model precision
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.0
```

### Support
- **Logs:** Check `uvicorn` logs for detailed error information
- **Metrics:** Use `/api/metrics` endpoint for performance data
- **Health:** Monitor `/health` endpoint for service status

## 🎯 Success Metrics

After successful deployment, you should achieve:

- ✅ **Response Time:** <200ms average
- ✅ **Availability:** 99.9% uptime
- ✅ **Accuracy:** >95% template match confidence
- ✅ **Throughput:** 100+ requests/second
- ✅ **Memory:** <2GB RAM usage

## 🔄 Next Steps

1. **Load Testing:** Use tools like `wrk` or `hey` to test performance
2. **Monitoring:** Set up Prometheus/Grafana for metrics
3. **CI/CD:** Implement automated deployment pipeline
4. **Backup:** Regular backup of model files and indices
5. **Updates:** Plan for model retraining and deployment

---

**🎉 Your ThinkerBell production deployment is ready!**

Access your API at: http://localhost:8000
Documentation at: http://localhost:8000/docs
