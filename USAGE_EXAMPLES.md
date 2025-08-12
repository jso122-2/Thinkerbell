# Thinkerbell Pipeline Usage Examples

This document provides complete workflows for training and evaluating the Thinkerbell encoder.

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Train the Model
```bash
# Basic training (2 epochs, default settings)
python train_pipeline.py

# Advanced training
python train_pipeline.py \
  --epochs 10 \
  --batch-size 32 \
  --lr 1e-5 \
  --contrastive-weight 0.4 \
  --classification-weight 0.6
```

### 3. Evaluate and Build Indices
```bash
# After training completes, build indices and evaluate
python build_index_and_eval.py

# Advanced configuration
python build_index_and_eval.py \
  --M 64 \
  --efC 400 \
  --efS 128 \
  --out my_indices
```

## 📊 Expected Workflow

### Training Phase
1. **Data Loading**: Automatically scans `emergency_dataset/` and `synthetic_dataset/`
2. **Preprocessing**: Tokenizes text, caps at 512 tokens
3. **Splitting**: Deterministic 80/10/10 split by sample_id hash
4. **Training**: Mixed objective (classification + contrastive)
5. **Artifacts**: Saves best model, embeddings, metadata

### Evaluation Phase
1. **Model Loading**: Loads best trained model
2. **Test Set**: Rebuilds test split using same hash logic
3. **Evaluation**: Computes R@1/3/5, MRR, accuracy
4. **Indexing**: Builds HNSW and FlatIP indices
5. **Tuning**: Sweeps efSearch parameters for optimal performance

## 🗂️ Output Structure

After both scripts complete, you'll have:

```
models/
└── thinkerbell-encoder-best/
    ├── pytorch_model.bin      # Best model weights
    ├── config.json           # Model configuration
    ├── model.onnx           # ONNX export
    └── tokenizer/           # Tokenizer files

artifacts/
├── embeddings/
│   ├── encoder_vectors.npy  # [N, 384] embeddings
│   └── metadata.jsonl      # Sample metadata
└── eval/
    └── eval_results.json    # Evaluation metrics

faiss_indices/
├── main.index              # HNSW index for all embeddings
├── metadata.pkl           # Embedding metadata
├── bones.index            # Template signature index
├── bones_meta.json        # Template names
└── tuning.json           # Performance tuning results

logs/
└── train_YYYYMMDD_HHMMSS.jsonl  # Training logs
```

## 📈 Performance Examples

### Training Output
```
🚀 Using device: cuda
   GPU: NVIDIA GeForce RTX 3080
   Memory: 10.0 GB

📊 Loading dataset...
Found 500 JSON files in emergency_dataset
Successfully loaded 500 samples

📊 Dataset split - Train: 400, Val: 50, Test: 50

🏋️  Starting training...
Epoch 1/10, Step 1/13, Loss: 2.3456
Epoch 1/10, Step 10/13, Loss: 1.8234
...
Epoch 1 - Val Accuracy: 0.8200, Val Loss: 0.5432
New best validation accuracy: 0.8200
```

### Evaluation Output
```
🎯 THINKERBELL EVALUATION & INDEXING SUMMARY
===============================================================================

📊 RETRIEVAL PERFORMANCE:
  Accuracy:  0.8400
  MRR:       0.8756
  R@1:       0.8400
  R@3:       0.9200
  R@5:       0.9600

📋 TEST SET COMPOSITION:
  template_01_simple: 45 samples
  template_02_medium: 3 samples
  template_03_complex: 2 samples

⚡ PERFORMANCE TUNING (efSearch sweep):
  efSearch   Latency/1000    R@5    
  ---------- --------------- --------
  32         12.45           0.9200
  64         18.32           0.9400
  128        28.67           0.9600
  200        42.18           0.9600
```

## 🔧 Configuration Options

### Training Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `--epochs` | 2 | Number of training epochs |
| `--batch-size` | 64 | Training batch size |
| `--lr` | 2e-5 | Learning rate |
| `--model-out` | `models/thinkerbell-encoder` | Model output directory |
| `--contrastive-weight` | 0.3 | Weight for contrastive loss |
| `--classification-weight` | 0.7 | Weight for classification loss |
| `--temperature` | 0.07 | Temperature for contrastive learning |

### Evaluation Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `--embeddings` | `artifacts/embeddings/encoder_vectors.npy` | Embeddings file |
| `--meta` | `artifacts/embeddings/metadata.jsonl` | Metadata file |
| `--out` | `faiss_indices` | Output directory for indices |
| `--M` | 32 | HNSW M parameter (higher = better quality) |
| `--efC` | 200 | HNSW efConstruction (higher = better index) |
| `--efS` | 64 | HNSW efSearch (higher = better search quality) |

## 🎯 Use Cases

### Research Experiments
```bash
# High-quality training for research
python train_pipeline.py \
  --epochs 20 \
  --batch-size 16 \
  --lr 5e-6 \
  --contrastive-weight 0.5

# High-quality indexing
python build_index_and_eval.py \
  --M 64 \
  --efC 400 \
  --efS 200
```

### Production Deployment
```bash
# Balanced training
python train_pipeline.py \
  --epochs 5 \
  --batch-size 64 \
  --lr 2e-5

# Fast indexing
python build_index_and_eval.py \
  --M 32 \
  --efC 200 \
  --efS 64
```

### Quick Prototyping
```bash
# Fast training
python train_pipeline.py \
  --epochs 1 \
  --batch-size 128

# Basic indexing
python build_index_and_eval.py
```

## 🐛 Troubleshooting

### Common Issues

**"No valid samples found"**
- Check that `emergency_dataset/` or `synthetic_dataset/` contain JSON files
- Verify JSON structure has `raw_input.text` and `template_mapping.best_template_match`

**CUDA out of memory**
- Reduce `--batch-size` (try 32, 16, 8)
- Use `--device cpu` for CPU training

**Poor accuracy**
- Increase `--epochs` (try 10-20)
- Adjust loss weights (`--contrastive-weight`, `--classification-weight`)
- Check data quality and class distribution

**Slow search performance**
- Lower `--efS` for faster search (trade-off with quality)
- Increase `--M` for better index structure
- Use `faiss-gpu` for GPU acceleration

### Monitoring Training

Watch training progress:
```bash
# Monitor logs in real-time
tail -f logs/train_*.jsonl | jq '.'

# Check GPU usage
nvidia-smi
```

### Loading Trained Models

```python
import torch
import json
from train_pipeline import ContrastiveClassificationModel

# Load model configuration
with open('models/thinkerbell-encoder-best/config.json') as f:
    config = json.load(f)

# Initialize and load model
model = ContrastiveClassificationModel(
    model_name=config['model_name'],
    num_classes=config['num_classes']
)
model.load_state_dict(torch.load('models/thinkerbell-encoder-best/pytorch_model.bin'))
model.eval()

# Use for inference...
```

### Using FAISS Indices

```python
import faiss
import pickle
import numpy as np

# Load main index
index = faiss.read_index('faiss_indices/main.index')

# Load metadata
with open('faiss_indices/metadata.pkl', 'rb') as f:
    metadata = pickle.load(f)

# Search for similar vectors
query_vector = np.random.random((1, 384)).astype(np.float32)
query_vector = query_vector / np.linalg.norm(query_vector)

distances, indices = index.search(query_vector, k=5)
print("Top 5 similar samples:")
for i, (dist, idx) in enumerate(zip(distances[0], indices[0])):
    print(f"{i+1}. {metadata[idx]['sample_id']} (similarity: {1-dist:.4f})")
```

## 📚 Next Steps

1. **Experiment with hyperparameters** for your specific dataset
2. **Monitor training metrics** to avoid overfitting
3. **Tune FAISS parameters** for your latency/quality requirements
4. **Deploy indices** for production similarity search
5. **Integrate with your application** using the provided examples

For more details, see the comprehensive documentation in `README_training_pipeline.md`.
