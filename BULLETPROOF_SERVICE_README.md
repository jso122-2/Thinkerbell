# 🎯 Bulletproof FAISS Service Documentation

## Overview

The Bulletproof FAISS Service is a production-ready ML service that transforms the basic FAISS search into a robust, confidence-aware system with automated routing and quality guarantees.

### 🔥 **Key Features**

- **K-Kerneling**: Exponential weighting (α=8.0) for robust probability estimation
- **Confidence Gates**: Multi-threshold abstention policy (confidence + margin + entropy)
- **Temperature Calibration**: Proper uncertainty quantification
- **OOD Detection**: Mahalanobis distance-based out-of-distribution detection
- **Auto-Tuning**: Dynamic efSearch optimization based on p95 latency
- **Canary Testing**: Continuous quality monitoring with smoke tests
- **Backward Compatibility**: Maintains compatibility with existing API

## 🚀 **Quick Start**

### 1. Setup Required Artifacts

Ensure you have all K-kerneling artifacts from the enhanced build pipeline:

```bash
faiss_indices/
├── main.index              # Main HNSW index
├── bones.index             # BONES fallback index  
├── metadata.pkl            # Main index metadata
├── bones_meta.json         # BONES metadata
├── policy.json             # Confidence gates policy ✨
├── centroids.npy           # Template centroids ✨
├── centroids_meta.json     # Centroids metadata ✨
└── cov_diag.npy           # Diagonal covariance ✨

artifacts/eval/
├── calibration.json        # Temperature calibration ✨
└── canaries.json          # Canary test queries ✨
```

### 2. Start the Service

```bash
# Basic startup
python bulletproof_faiss_service.py

# With custom config
python bulletproof_faiss_service.py --config custom_config.toml --port 8001

# Development mode with auto-reload
python bulletproof_faiss_service.py --reload
```

### 3. Test the Service

```bash
# Run comprehensive test suite
python test_bulletproof_service.py

# Manual testing
curl -X POST "http://localhost:8000/enhanced-search" \
  -H "Content-Type: application/json" \
  -d '{"text": "Fashion influencer collaboration", "k": 3}'
```

## 📡 **API Endpoints**

### Enhanced Search (New)

**`POST /enhanced-search`** - K-kerneling with confidence gates

```json
{
  "text": "Fashion influencer collaboration",
  "k": 5,
  "filters": {"template": "template_style_1"},
  "return_confidence": true,
  "enable_fallback": true
}
```

**Response:**
```json
{
  "template_id": "template_style_1",
  "template_name": "Simple Fashion Template", 
  "confidence": 0.87,
  "decision": "commit",
  "decision_reason": "High confidence match (p=0.870, margin=0.743, entropy=0.45)",
  "probabilities": {
    "template_style_1": 0.87,
    "template_style_2": 0.13
  },
  "metrics": {
    "entropy": 0.45,
    "margin": 0.74,
    "mahalanobis_distance": 1.2,
    "processing_time_ms": 45.2
  },
  "neighbors": [...],
  "fallback_used": false,
  "timing": {
    "embed_ms": 12.5,
    "search_ms": 8.7,
    "kerneling_ms": 24.0,
    "total_ms": 45.2
  }
}
```

### Enhanced Health Check

**`GET /health-enhanced`** - Comprehensive health with canaries

```json
{
  "status": "healthy",
  "model": {"loaded": true, "device": "cuda", "classes": 3},
  "indices": {
    "main": {"loaded": true, "vectors": 1234},
    "bones": {"loaded": true, "templates": 3}
  },
  "artifacts": {
    "policy_loaded": true,
    "temperature": 1.25,
    "centroids_count": 3,
    "covariance_loaded": true,
    "canaries_count": 3
  },
  "performance": {
    "latency": {"p95_ms": 85.2, "mean_ms": 42.1},
    "rates": {"commit_rate": 0.89, "abstention_rate": 0.11},
    "tuning": {"current_ef_search": 64, "auto_tune_enabled": true}
  },
  "canaries": [
    {
      "query_id": "canary_simple",
      "expected_template": "template_style_1",
      "actual_template": "template_style_1", 
      "confidence": 0.92,
      "success": true,
      "processing_time_ms": 38.5
    }
  ]
}
```

### Backward Compatible Endpoints

All original endpoints remain functional:
- **`POST /embed`** - Text embedding
- **`POST /search`** - Traditional search 
- **`GET /health`** - Basic health check

## 🎯 **Confidence Gates Decision Logic**

The service uses a sophisticated decision tree:

```python
# 1. OOD Detection (Mahalanobis distance)
if mahalanobis_distance > policy["mahalanobis_threshold"]:  # Default: 3.0
    return "ood_fallback"

# 2. Confidence Gates (Multi-threshold)
if prob_top >= policy["confidence_threshold"] and      # Default: 0.55
   margin >= policy["margin_threshold"] and            # Default: 0.15  
   entropy <= policy["entropy_threshold"]:             # Default: 1.2
    return "commit"
else:
    return "abstain_fallback"
```

### Decision Types

- **`commit`**: High confidence, route to best template
- **`abstain_fallback`**: Low confidence, route to BONES
- **`ood_fallback`**: Out-of-distribution, unknown input type

## ⚙️ **Configuration**

### Default Policy (policy.json)
```json
{
  "confidence_threshold": 0.55,    // Min top probability
  "margin_threshold": 0.15,        // Min margin (p1 - p2)
  "entropy_threshold": 1.2,        // Max entropy
  "mahalanobis_threshold": 3.0,    // Max distance to centroids
  "alpha": 8.0                     // Kernel weighting parameter
}
```

### Auto-Tuning Configuration
```toml
[search]
default_ef_search = 64
max_ef_search = 512
min_ef_search = 16
p95_target_ms = 200.0
auto_tune_interval_requests = 100

[performance]
max_threads = 8
enable_auto_tune = true
latency_window_size = 1000
```

## 📊 **Performance Monitoring**

### Target SLA Gates

- **Latency**: P95 < 200ms
- **Commit Rate**: > 85% (abstention < 15%)
- **Canary Pass Rate**: 100%
- **User Satisfaction**: > 90% on commits

### Real-time Metrics

The service continuously tracks:
- Request latency percentiles (P50, P95, P99)
- Decision rates (commit, abstention, OOD)
- Fallback usage rates
- Auto-tuning decisions

### Canary Testing

Automated smoke tests run continuously:
- **Simple queries** → expect template_style_1
- **Medium complexity** → expect template_style_2  
- **Complex documents** → expect template_style_4

## 🔧 **Auto-Tuning System**

The service automatically optimizes performance:

### efSearch Auto-Tuning
```python
# Every 100 requests:
if p95_latency > target_p95 * 1.1:
    ef_search = max(min_ef_search, ef_search * 0.75)  # Reduce for speed
elif p95_latency < target_p95 * 0.7:  
    ef_search = min(max_ef_search, ef_search * 1.25)  # Increase for accuracy
```

### Thread Optimization
```python
# Pin FAISS threads for consistent performance
faiss.omp_set_num_threads(min(8, os.cpu_count()))
```

## 🛡️ **Production Safeguards**

### Error Handling
- Graceful degradation when artifacts missing
- Fallback to traditional search if K-kerneling fails
- Never-fail BONES routing for edge cases

### Memory Management  
- LRU cache for template centroids
- Sliding window for latency history (1000 samples)
- Precomputed covariance inverse for speed

### Logging & Observability
- Structured logging for all decisions
- Abstention reason tracking
- Performance metric collection
- Diagnostic endpoints for debugging

## 🧪 **Testing & Validation**

### Test Suite Coverage

Run the comprehensive test suite:
```bash
python test_bulletproof_service.py
```

**Test Categories:**
1. **Enhanced Search**: Confidence gates, decision routing
2. **Performance Gates**: Latency, commit rates, SLA compliance  
3. **Canary Health**: Smoke tests, quality monitoring
4. **Backward Compatibility**: Original API endpoints

### Expected Results
```
🎯 BULLETPROOF FAISS SERVICE TEST SUMMARY
================================================================================
📊 Overall Results: 4/4 tests passed (100.0%)

📋 Detailed Results:
  ✅ PASS High Confidence - Simple Fashion
  ✅ PASS Medium Confidence - Professional Agreement  
  ✅ PASS Low Confidence - Ambiguous Content
  ✅ PASS Performance Gates
  ✅ PASS Canary Health
  ✅ PASS Backward Compatibility

🎉 ALL TESTS PASSED! Bulletproof service is ready for production.
```

## 🔄 **Migration Guide**

### From Original FAISS Service

1. **Install bulletproof service** alongside existing service
2. **Generate K-kerneling artifacts** using enhanced build pipeline
3. **Run parallel testing** to validate behavior
4. **Gradual rollout** using load balancer routing
5. **Monitor canary tests** for quality assurance

### Rollback Plan

The service maintains 100% backward compatibility:
- All original endpoints work unchanged
- Can disable confidence gates via configuration
- Fallback to traditional search if artifacts missing

## 🚨 **Troubleshooting**

### Common Issues

**Service won't start:**
```bash
# Check if required artifacts exist
ls faiss_indices/policy.json
ls artifacts/eval/calibration.json

# Check logs for missing dependencies
python bulletproof_faiss_service.py 2>&1 | grep ERROR
```

**High abstention rate:**
```bash
# Check policy thresholds
curl http://localhost:8000/health-enhanced | jq '.artifacts'

# Lower confidence threshold if needed
vim faiss_indices/policy.json
```

**Poor canary performance:**
```bash
# Check canary results
curl http://localhost:8000/health-enhanced | jq '.canaries'

# Update canary queries if needed
vim artifacts/eval/canaries.json
```

### Debug Endpoints

- **`GET /health-enhanced`**: Full system status
- **Service logs**: Structured decision logging
- **Performance metrics**: Real-time latency tracking

---

## 🎯 **Production Deployment Checklist**

- [ ] K-kerneling artifacts generated and validated
- [ ] Canary queries tested and passing
- [ ] Performance gates verified (P95 < 200ms)
- [ ] Auto-tuning enabled and configured
- [ ] Monitoring and alerting set up
- [ ] Load balancer health checks configured
- [ ] Rollback plan tested and documented

**🚀 The Bulletproof FAISS Service is ready for production deployment with confidence gates, auto-tuning, and quality guarantees!**

