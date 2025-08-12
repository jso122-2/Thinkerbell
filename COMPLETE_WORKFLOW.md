# Complete Thinkerbell Workflow

This document shows the complete end-to-end workflow for training, evaluating, and deploying the Thinkerbell model.

## 🎯 Overview

1. **Train** the encoder model
2. **Evaluate** and build FAISS indices  
3. **Deploy** as a REST API service
4. **Test** the deployed service

## 📋 Prerequisites

```bash
# Install dependencies
pip install -r requirements.txt

# Verify data is available
ls emergency_dataset/*.json | head -5
# Should show files like emergency_001_simple_fashion_inf.json
```

## 🏋️ Step 1: Train the Model

```bash
# Basic training (quick test)
python train_pipeline.py --epochs 2 --batch-size 64

# Production training (better quality)
python train_pipeline.py \
  --epochs 10 \
  --batch-size 32 \
  --lr 1e-5 \
  --contrastive-weight 0.4 \
  --classification-weight 0.6

# Monitor progress
tail -f logs/train_*.jsonl | jq '.'
```

**Expected Output:**
```
🚀 Using device: cuda
📊 Loading dataset...
Successfully loaded 500 samples
📊 Dataset split - Train: 400, Val: 50, Test: 50
🏋️  Starting training...
Epoch 1/10, Step 1/13, Loss: 2.3456
...
New best validation accuracy: 0.8400
✅ Training completed successfully!
```

**Artifacts Created:**
- `models/thinkerbell-encoder-best/` - Best model weights and config
- `artifacts/embeddings/` - Embeddings for all train+val samples
- `logs/train_*.jsonl` - Training metrics

## 📊 Step 2: Evaluate and Build Indices

```bash
# Basic evaluation and indexing
python build_index_and_eval.py

# High-quality indexing for production
python build_index_and_eval.py \
  --M 64 \
  --efC 400 \
  --efS 128
```

**Expected Output:**
```
🎯 THINKERBELL EVALUATION & INDEXING SUMMARY
===============================================================================

📊 RETRIEVAL PERFORMANCE:
  Accuracy:  0.8400
  MRR:       0.8756
  R@1:       0.8400
  R@3:       0.9200
  R@5:       0.9600

⚡ PERFORMANCE TUNING (efSearch sweep):
  efSearch   Latency/1000    R@5    
  ---------- --------------- --------
  32         12.45           0.9200
  64         18.32           0.9400
  128        28.67           0.9600
  200        42.18           0.9600
```

**Artifacts Created:**
- `faiss_indices/main.index` - HNSW index for similarity search
- `faiss_indices/bones.index` - Template signature index
- `artifacts/eval/eval_results.json` - Comprehensive evaluation results

## 🚀 Step 3: Deploy API Service

```bash
# Check prerequisites first
python start_service.py --check-only

# Start the service
python start_service.py

# Or with custom settings
python start_service.py \
  --host 0.0.0.0 \
  --port 8080 \
  --reload
```

**Expected Output:**
```
🔍 Checking prerequisites...
✅ faiss_service.py
✅ config.toml
✅ models/thinkerbell-encoder-best/config.json
✅ faiss_indices/main.index
✅ faiss_indices/bones.index

🚀 Starting Thinkerbell FAISS Service on 0.0.0.0:8000
📖 API Documentation will be available at:
   http://0.0.0.0:8000/docs

INFO:     Started server process [12345]
INFO:     Waiting for application startup.
INFO:     Model loaded with 3 classes
INFO:     Main index loaded: 450 vectors
INFO:     BONES index loaded: 3 templates
INFO:     Application startup complete.
```

## 🧪 Step 4: Test the Service

```bash
# Run comprehensive test
python test_faiss_service.py

# Test specific endpoint
curl "http://localhost:8000/health"
```

**Expected Test Output:**
```
🧪 Testing Thinkerbell FAISS Service
==================================================

1. Testing health endpoint...
✅ Health Status: healthy
   Model loaded: True
   Device: cuda
   Main index: 450 vectors
   BONES index: 3 templates

2. Testing embed endpoint...
✅ Embedding generated
   Text: Need influencer for Woolworths campaign. Budget is $21,938....
   Vector dimension: 384
   Device: cuda
   Server timing: 8.45ms
   First 5 values: ['0.1234', '-0.0567', '0.2890', '0.1122', '-0.3344']

3. Testing search endpoint...
   3.1 Basic search:
        Query: influencer campaign budget
        ✅ Found 3 results
        Server timing: embed=8.2ms, search=2.1ms
        Used main index: True
        efSearch: 64
        1. emergency_001 (score: 0.8765, template: template_01_simple)
        2. emergency_042 (score: 0.8234, template: template_01_simple)

🎉 Service test completed!
```

## 🔗 API Usage Examples

### Health Check
```bash
curl "http://localhost:8000/health"
```

### Generate Embeddings
```bash
curl -X POST "http://localhost:8000/embed" \
  -H "Content-Type: application/json" \
  -d '{"text": "Need influencer for Woolworths campaign"}'
```

### Search Similar Documents
```bash
# Basic search
curl -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -d '{"text": "influencer campaign", "k": 5}'

# Filtered search with custom efSearch
curl -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -H "X-efSearch: 128" \
  -d '{
    "text": "brand partnership agreement", 
    "k": 3, 
    "filters": {"template": "template_01_simple"}
  }'
```

## 📈 Production Deployment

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

### Load Balancing
```bash
# Multiple workers for production
python start_service.py --workers 4 --host 0.0.0.0 --port 8000
```

### Monitoring
```bash
# Watch service logs
journalctl -u thinkerbell-service -f

# Monitor API metrics
curl "http://localhost:8000/health" | jq '.indices.main.vectors'
```

## 🔧 Configuration Tuning

### Performance Optimization
```toml
# config.toml
[search]
default_ef_search = 128      # Higher = better quality, slower
max_ef_search = 512         # Limit for safety
fallback_multiplier = 15    # More candidates before filtering

[hnsw]
M = 64                      # Higher = better quality, more memory
ef_construction = 400       # Higher = better index quality
```

### Memory Optimization
```bash
# Reduce memory usage
export FAISS_MAX_THREADS=2
python start_service.py --workers 1
```

## 🐛 Troubleshooting

### Common Issues

**Service won't start**
```bash
# Check prerequisites
python start_service.py --check-only

# Check port availability
netstat -an | grep :8000
```

**Poor search quality**
```bash
# Increase efSearch
curl -H "X-efSearch: 200" ...

# Check index quality in eval results
cat artifacts/eval/eval_results.json | jq '.evaluation_metrics'
```

**High latency**
```bash
# Lower efSearch for speed
curl -H "X-efSearch: 32" ...

# Check performance tuning results
cat faiss_indices/tuning.json
```

### Performance Benchmarks

| efSearch | Latency/1000 queries | R@5 Quality |
|----------|---------------------|-------------|
| 32       | ~12ms               | 0.92        |
| 64       | ~18ms               | 0.94        |
| 128      | ~29ms               | 0.96        |
| 200      | ~42ms               | 0.96        |

## 🎉 Success Metrics

After completing the workflow, you should have:

✅ **Trained Model** with >80% validation accuracy  
✅ **FAISS Indices** with <30ms search latency  
✅ **REST API** serving embeddings and search  
✅ **Comprehensive Tests** validating all endpoints  

Your Thinkerbell system is now ready for production use! 🚀
