# 🎯 Thinkerbell Demo Setup

Complete demo environment for the Thinkerbell semantic search system.

## 🏗️ Architecture

The Thinkerbell demo uses a **unified FastAPI architecture**:

```
┌─────────────────────────────────────────────────────────┐
│                    FastAPI Service                      │
│                 (service/search_api.py)                 │
├─────────────────────────────────────────────────────────┤
│  🔧 REST API           │  🌐 HTML Frontend             │
│  • /search             │  • Served at /                │
│  • /health             │  • Custom HTML/CSS/JS         │
│  • /docs               │  • No separate server needed  │
├─────────────────────────────────────────────────────────┤
│  📊 Backend Components                                  │
│  • FAISS indices (main + bones)                        │  
│  • Trained encoder models                              │
│  • Configuration management                            │
│  • Device auto-detection (CUDA/CPU)                    │
└─────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### Option 1: Use Demo Script (Recommended)
```bash
# Start demo with browser auto-open
python scripts/make_demo.py --open-ui

# Start demo on custom port  
python scripts/make_demo.py --api-port 9000
```

### Option 2: Manual Start
```bash
# Start FastAPI server directly
uvicorn service.search_api:app --reload --port 8000

# Open browser to: http://localhost:8000/
```

## 📁 File Structure

```
Thinkerbell/
├── scripts/
│   ├── make_demo.py        # 🎯 Demo launcher script
│   └── README.md           # Script documentation
├── service/
│   └── search_api.py       # 🔧 FastAPI backend + frontend server  
├── frontend/
│   ├── index.html          # 🌐 HTML search interface
│   └── README.md           # Frontend documentation
├── faiss_indices/          # 📊 FAISS search indices
│   ├── main.index          # Main vector index
│   ├── metadata.pkl        # Main index metadata
│   ├── bones.index         # Template signature index
│   └── bones_meta.json     # BONES metadata
├── models/                 # 🧠 Trained encoder models
├── logs/                   # 📝 Service logs
└── config files            # ⚙️ Configuration
    ├── config.toml
    └── thinkerbell_config.yaml
```

## 🎮 Demo Features

### 🔍 Search Interface
- **Semantic Search**: Enter natural language queries
- **Configurable Results**: Set number of results (k=1-100)  
- **Template Filtering**: Filter by specific template types
- **Performance Tuning**: Adjust efSearch parameter for accuracy/speed
- **Real-time Results**: See search timing and confidence scores

### 📊 Status Dashboard  
- **Service Health**: Live status monitoring
- **Index Information**: Vector counts and template sizes
- **Device Info**: CUDA/CPU detection and usage
- **Performance Metrics**: Search timing and throughput

### 🛠️ Developer Tools
- **API Documentation**: Interactive docs at `/docs`
- **Health Endpoints**: Monitoring at `/health`
- **Log Capture**: All activity logged to `logs/backend.log`
- **Auto-reload**: Development mode with live reloading

## 🌐 URLs

When running on default port 8000:

| Service | URL | Description |
|---------|-----|-------------|
| 🌐 **Frontend** | http://localhost:8000/ | Main search interface |
| 🔧 **Health Check** | http://localhost:8000/health | Service status API |
| 🔍 **Search API** | http://localhost:8000/search | REST search endpoint |
| 📖 **API Docs** | http://localhost:8000/docs | Interactive API documentation |
| 📊 **ReDoc** | http://localhost:8000/redoc | Alternative API documentation |

## ⚙️ Configuration

The system automatically loads configuration from:

1. **`thinkerbell_config.yaml`** - Main application config
2. **`config.toml`** - FastAPI and search parameters  
3. **Built-in defaults** - Fallback configuration

### Key Settings
```yaml
# Model configuration
embed_model: "sentence-transformers/all-MiniLM-L6-v2"
chunk_max_tokens: 512

# Search parameters  
default_ef_search: 64
max_ef_search: 512

# Index paths
main_index: "faiss_indices/main.index"
bones_index: "faiss_indices/bones.index"
```

## 🧪 Testing

### Health Check
```bash
curl http://localhost:8000/health
```

### Search API Test
```bash
curl -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "influencer campaign for fashion brand",
    "k": 5
  }'
```

### Frontend Test
Navigate to http://localhost:8000/ and enter a search query.

## 🔧 Development

### Prerequisites
- Python 3.8+
- pip packages: `fastapi uvicorn torch sentence-transformers faiss-cpu numpy`
- Optional: CUDA for GPU acceleration

### Setup
```bash
# Install dependencies
pip install fastapi uvicorn torch sentence-transformers faiss-cpu numpy

# Start development server
python scripts/make_demo.py --open-ui
```

### Adding Features
1. **Backend**: Modify `service/search_api.py`
2. **Frontend**: Edit `frontend/index.html`  
3. **Config**: Update `config.toml` or `thinkerbell_config.yaml`
4. **Demo**: Extend `scripts/make_demo.py`

## 🐛 Troubleshooting

### Common Issues

**❌ Port already in use**
```bash
python scripts/make_demo.py --api-port 9000
```

**❌ Model not found**
- Check `models/` directory exists
- Verify model path in configuration
- Run training pipeline if needed

**❌ FAISS indices missing**
- Check `faiss_indices/` directory  
- Run `python run_training_cycle.py` to build indices
- Verify index file permissions

**❌ Search returns 500 error**
- Check backend logs: `tail -f logs/backend.log`
- Verify encoder model is loaded
- Check FAISS index compatibility

### Debug Mode
```bash
# Enable verbose logging
uvicorn service.search_api:app --log-level debug --port 8000
```

### Log Analysis
```bash
# Monitor backend logs
tail -f logs/backend.log

# Check service status
curl http://localhost:8000/health | jq
```

## 🚀 Production Deployment

The demo setup is designed for development. For production:

1. **Use production ASGI server**:
   ```bash
   gunicorn service.search_api:app -w 4 -k uvicorn.workers.UvicornWorker
   ```

2. **Add reverse proxy** (nginx/apache)

3. **Configure SSL/TLS** 

4. **Set environment variables** for configuration

5. **Use production database** for metadata

6. **Implement authentication** if needed

7. **Add monitoring** (Prometheus/Grafana)

## 📚 Next Steps

1. **Try the demo**: `python scripts/make_demo.py --open-ui`
2. **Explore the API**: Visit http://localhost:8000/docs
3. **Test searches**: Use the frontend interface
4. **Check logs**: Monitor `logs/backend.log`
5. **Customize**: Modify configuration and restart

The demo provides a complete, production-ready foundation for semantic search applications with the Thinkerbell system.
