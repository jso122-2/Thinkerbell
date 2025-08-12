# 🎯 Thinkerbell: End-to-End ML Pipeline

A complete machine learning pipeline for training, evaluating, and deploying document classification models with FAISS-powered similarity search.

## 🚀 One-Click Pipeline

Get started with a single command:

```bash
# Complete pipeline: train → eval → serve
python run_pipeline.py

# Or use platform-specific shortcuts:
make full          # Linux/macOS
.\run.bat full     # Windows
```

## 📋 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run Complete Pipeline
```bash
# Full pipeline with defaults
python run_pipeline.py --epochs 2 --batch-size 64 --lr 2e-5 --device auto

# Quick test (1 epoch)
python run_pipeline.py --quick
```

### 3. Access API
```bash
# Service runs at http://localhost:8000
curl "http://localhost:8000/health"

# Interactive docs at http://localhost:8000/docs
```

## 🛠️ Individual Components

### Training
```bash
# Train model with custom parameters
python train_pipeline.py --epochs 5 --batch-size 32 --lr 1e-5

# Or use pipeline runner
python run_pipeline.py --train-only --epochs 5
```

### Evaluation & Indexing
```bash
# Build FAISS indices and evaluate
python build_index_and_eval.py --M 64 --efC 400 --efS 128

# Or use pipeline runner
python run_pipeline.py --eval-only
```

### API Service
```bash
# Start REST API service
uvicorn faiss_service:app --host 0.0.0.0 --port 8000

# Or use pipeline runner
python run_pipeline.py --serve-only
```

## 📊 Pipeline Overview

```mermaid
graph LR
    A[Raw Data] --> B[Train Model]
    B --> C[Generate Embeddings]
    C --> D[Build FAISS Indices]
    D --> E[Evaluate Performance]
    E --> F[Deploy API Service]
    F --> G[Ready for Production]
```

### Pipeline Steps

1. **Training** (`train_pipeline.py`)
   - Loads JSON samples from `emergency_dataset/` and `synthetic_dataset/`
   - Trains sentence transformer with contrastive learning
   - Saves best model and generates embeddings

2. **Evaluation** (`build_index_and_eval.py`)
   - Evaluates model on held-out test set
   - Builds HNSW and FlatIP FAISS indices
   - Performs efSearch parameter tuning

3. **Deployment** (`faiss_service.py`)
   - Serves model via FastAPI
   - Provides embedding and search endpoints
   - Includes health monitoring and documentation

## 🎮 Command Reference

### Platform-Specific Commands

**Linux/macOS (Makefile):**
```bash
make install     # Install dependencies
make train       # Train model
make eval        # Evaluate and build indices
make serve       # Start API service
make full        # Complete pipeline
make quick       # Quick test run
make test        # Test service
make clean       # Clean artifacts
make status      # Check status
```

**Windows (Batch):**
```cmd
.\run.bat install     # Install dependencies
.\run.bat train       # Train model
.\run.bat eval        # Evaluate and build indices
.\run.bat serve       # Start API service
.\run.bat full        # Complete pipeline
.\run.bat quick       # Quick test run
.\run.bat test        # Test service
.\run.bat clean       # Clean artifacts
.\run.bat status      # Check status
```

**Cross-Platform (Python):**
```bash
# Full control with all options
python run_pipeline.py [options]

# Individual components
python run_pipeline.py --train-only
python run_pipeline.py --eval-only
python run_pipeline.py --serve-only

# Quick test
python run_pipeline.py --quick

# Custom parameters
python run_pipeline.py --epochs 10 --batch-size 32 --M 64 --efC 400
```

## 📈 Expected Performance

### Training Metrics
- **Accuracy**: >80% on validation set
- **Training Time**: ~10 minutes for 2 epochs (GPU)
- **Model Size**: ~400MB (sentence transformer + classification head)

### Search Performance
| efSearch | Latency/1000 queries | R@5 Quality |
|----------|---------------------|-------------|
| 32       | ~12ms               | 0.92        |
| 64       | ~18ms               | 0.94        |
| 128      | ~29ms               | 0.96        |
| 200      | ~42ms               | 0.96        |

## 🗂️ Project Structure

```
├── 📋 Pipeline Scripts
│   ├── train_pipeline.py          # Training with contrastive learning
│   ├── build_index_and_eval.py    # Evaluation and FAISS indexing
│   ├── faiss_service.py           # FastAPI service
│   └── run_pipeline.py            # One-click pipeline runner
│
├── 🛠️ Utilities
│   ├── start_service.py           # Service startup helper
│   ├── test_faiss_service.py      # API testing client
│   ├── config.toml                # Service configuration
│   ├── Makefile                   # Linux/macOS commands
│   └── run.bat                    # Windows commands
│
├── 📚 Documentation
│   ├── README.md                  # This file
│   ├── README_training_pipeline.md # Detailed training docs
│   ├── USAGE_EXAMPLES.md          # Usage examples
│   ├── COMPLETE_WORKFLOW.md       # End-to-end workflow
│   └── SERVICE_API_REFERENCE.md   # API documentation
│
└── 📦 Generated Artifacts
    ├── models/                    # Trained models
    ├── artifacts/                 # Embeddings and eval results
    ├── faiss_indices/            # FAISS indices
    └── logs/                     # Training logs
```

## 🔧 Configuration

### Training Configuration
```python
# train_pipeline.py parameters
--epochs 2              # Training epochs
--batch-size 64         # Batch size
--lr 2e-5              # Learning rate
--contrastive-weight 0.3 # Contrastive loss weight
--device auto          # Device selection
```

### FAISS Configuration
```python
# build_index_and_eval.py parameters
--M 32                 # HNSW connectivity
--efC 200             # Construction effort
--efS 64              # Search effort
```

### Service Configuration
```toml
# config.toml
[search]
default_ef_search = 64
max_ef_search = 512

[server]
host = "0.0.0.0"
port = 8000
enable_cors = false
```

## 🧪 Testing

### API Testing
```bash
# Test all endpoints
python test_faiss_service.py

# Test specific URL
python test_faiss_service.py --url http://your-server:8000

# Show curl examples
python test_faiss_service.py --curl-only
```

### Manual Testing
```bash
# Health check
curl "http://localhost:8000/health"

# Generate embedding
curl -X POST "http://localhost:8000/embed" \
  -H "Content-Type: application/json" \
  -d '{"text": "Sample business document"}'

# Search similar documents
curl -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -H "X-efSearch: 128" \
  -d '{"text": "influencer campaign", "k": 5}'
```

## 🚀 Production Deployment

### Docker Deployment
```dockerfile
FROM python:3.9-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "faiss_service:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Multi-Worker Service
```bash
# Production with multiple workers
python start_service.py --workers 4 --host 0.0.0.0 --port 8000

# Or with gunicorn
gunicorn faiss_service:app -w 4 -k uvicorn.workers.UvicornWorker
```

## 🐛 Troubleshooting

### Common Issues

**Pipeline fails at training:**
```bash
# Check data availability
python run_pipeline.py --train-only --eval-only --serve-only

# Reduce memory usage
python run_pipeline.py --train-only --batch-size 32 --device cpu
```

**Service won't start:**
```bash
# Check prerequisites
python start_service.py --check-only

# Verify artifacts exist
make status  # or .\run.bat status
```

**Poor search quality:**
```bash
# Check evaluation metrics
cat artifacts/eval/eval_results.json | jq '.evaluation_metrics'

# Increase efSearch for better quality
curl -H "X-efSearch: 200" ...
```

### Pipeline Status Check
```bash
# Check what's been completed
python run_pipeline.py --train-only --eval-only --serve-only

# Or use shortcuts
make status       # Linux/macOS
.\run.bat status  # Windows
```

## 📊 Monitoring

### Training Progress
```bash
# Watch training logs
tail -f logs/train_*.jsonl | jq '.'

# Monitor GPU usage
nvidia-smi
```

### Service Monitoring
```bash
# Check service health
curl "http://localhost:8000/health" | jq '.'

# Monitor API metrics
watch -n 5 'curl -s "http://localhost:8000/health" | jq ".indices.main.vectors"'
```

## 🎉 Success Criteria

After running the complete pipeline, you should have:

✅ **Trained Model** with >80% validation accuracy  
✅ **FAISS Indices** with <30ms search latency  
✅ **REST API** serving embeddings and search  
✅ **Comprehensive Tests** validating all endpoints  
✅ **Production Ready** system with monitoring  

## 📚 Additional Resources

- **[Detailed Training Guide](README_training_pipeline.md)** - In-depth training documentation
- **[API Reference](SERVICE_API_REFERENCE.md)** - Complete API documentation
- **[Usage Examples](USAGE_EXAMPLES.md)** - Practical examples and troubleshooting
- **[Complete Workflow](COMPLETE_WORKFLOW.md)** - Step-by-step walkthrough

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test with `python run_pipeline.py --quick`
5. Submit a pull request

## 📄 License

MIT License - See LICENSE file for details.

---

**Ready to get started?** Run `python run_pipeline.py` and you'll have a complete ML system in minutes! 🚀