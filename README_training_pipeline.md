# Thinkerbell Training Pipeline

A comprehensive training pipeline for template classification using sentence transformers with contrastive learning.

## Overview

This pipeline trains a model to classify business documents into template categories using:
- **Base Model**: `sentence-transformers/all-MiniLM-L6-v2` (384D embeddings)
- **Classification Head**: Light neural network for template prediction
- **Contrastive Learning**: NTXent loss for better representation learning
- **Mixed Objective**: Weighted combination of cross-entropy + contrastive loss

## Features

- ✅ **Automatic Data Loading**: Loads JSON samples from multiple directories
- ✅ **Deterministic Splits**: Train/Val/Test = 80/10/10 based on sample ID hash
- ✅ **Device Agnostic**: Auto-detects CUDA/CPU with optimized memory handling
- ✅ **Mixed Precision**: Automatic mixed precision training on CUDA
- ✅ **Comprehensive Logging**: JSONL logs with training metrics
- ✅ **Model Artifacts**: Saves best model, ONNX export, and embeddings
- ✅ **Reproducible**: Seed setting and deterministic training

## Dataset Format

The pipeline expects JSON files with the following structure:

```json
{
  "sample_id": "emergency_001",
  "raw_input": {
    "text": "Need influencer for Woolworths campaign. Budget is $21,938...",
    "token_count": 150
  },
  "template_mapping": {
    "best_template_match": "template_01_simple",
    "match_confidence": 0.85
  },
  "extracted_fields": {
    "client": "Woolworths",
    "fee": "$21,938"
  }
}
```

### Required Fields
- `raw_input.text` (string): The input text to classify
- `template_mapping.best_template_match` (string): Template class label

### Optional Fields
- `extracted_fields` (dict): Structured data (used for weak labeling)
- `sample_id` (string): Unique identifier (defaults to filename)

## Installation

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Verify Data**:
   ```bash
   python test_data_loading.py
   ```

## Usage

### Basic Training

```bash
python train_pipeline.py
```

### Advanced Configuration

```bash
python train_pipeline.py \
  --epochs 5 \
  --batch-size 32 \
  --lr 1e-5 \
  --model-out models/my-encoder \
  --contrastive-weight 0.4 \
  --classification-weight 0.6
```

### CLI Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `--epochs` | 2 | Number of training epochs |
| `--batch-size` | 64 | Batch size for training |
| `--lr` | 2e-5 | Learning rate |
| `--model-out` | `models/thinkerbell-encoder` | Output directory |
| `--device` | `auto` | Device (auto/cuda/cpu) |
| `--contrastive-weight` | 0.3 | Weight for contrastive loss |
| `--classification-weight` | 0.7 | Weight for classification loss |
| `--temperature` | 0.07 | Temperature for contrastive loss |
| `--seed` | 42 | Random seed |

## Output Structure

After training, the following artifacts are generated:

```
models/thinkerbell-encoder-best/
├── pytorch_model.bin          # Best model weights
├── config.json               # Model configuration
├── model.onnx                # ONNX export
└── tokenizer/                # Tokenizer files

artifacts/embeddings/
├── encoder_vectors.npy       # Float32 [N, 384] embeddings
└── metadata.jsonl           # Sample metadata

logs/
└── train_YYYYMMDD_HHMMSS.jsonl  # Training logs
```

## Training Process

### 1. Data Loading
- Scans `synthetic_dataset/` and `emergency_dataset/` directories
- Validates required fields (`raw_input.text`, `template_mapping.best_template_match`)
- Applies 512 token limit with tokenizer truncation

### 2. Dataset Splitting
- **Deterministic**: Uses MD5 hash of `sample_id`
- **Train**: 80% of data
- **Validation**: 10% of data  
- **Test**: 10% of data

### 3. Model Architecture
```
SentenceTransformer (384D)
├── Classification Head
│   ├── Dropout(0.1)
│   ├── Linear(384 → 192)
│   ├── ReLU
│   ├── Dropout(0.1)
│   └── Linear(192 → num_classes)
└── Projection Head (for contrastive)
    ├── Linear(384 → 384)
    ├── ReLU
    └── Linear(384 → 192)
```

### 4. Training Objectives
- **Classification Loss**: Cross-entropy on template predictions
- **Contrastive Loss**: NTXent with hard negative mining
- **Combined**: `λ₁ × L_cls + λ₂ × L_cont`

### 5. Contrastive Learning
- **Positive Pairs**: Same template class
- **Negative Pairs**: Different classes (mined from batch)
- **Hard Negatives**: Different class but high cosine similarity

## Monitoring Training

### Real-time Logs
```bash
tail -f logs/train_*.jsonl | jq '.'
```

### Key Metrics
- **Training Loss**: Combined objective
- **Validation Accuracy**: Template classification accuracy
- **Contrastive Loss**: Representation learning quality

## Performance Tips

### For Large Datasets
- Increase `--batch-size` (e.g., 128) if you have sufficient GPU memory
- Use multiple epochs with early stopping based on validation accuracy

### For Better Accuracy
- Increase `--contrastive-weight` for better representations
- Lower learning rate (e.g., `1e-5`) for fine-tuning
- More epochs with learning rate scheduling

### For Speed
- Use CUDA with `--device cuda`
- Enable mixed precision training (automatic on CUDA)
- Increase `num_workers` in DataLoader (modify code)

## Model Loading Example

```python
import torch
import json
from sentence_transformers import SentenceTransformer

# Load configuration
with open('models/thinkerbell-encoder-best/config.json') as f:
    config = json.load(f)

# Load model
model = ContrastiveClassificationModel(
    model_name=config['model_name'],
    num_classes=config['num_classes']
)
model.load_state_dict(torch.load('models/thinkerbell-encoder-best/pytorch_model.bin'))

# Inference
text = "Sample business document text..."
# ... (tokenize and predict)
```

## Troubleshooting

### Common Issues

**No samples found**:
- Verify JSON files exist in `emergency_dataset/` or `synthetic_dataset/`
- Check JSON structure matches expected format
- Run `python test_data_loading.py` to debug

**CUDA out of memory**:
- Reduce `--batch-size` (try 32, 16, 8)
- Reduce sequence length in code (`max_tokens = 256`)

**Poor accuracy**:
- Check class distribution in logs
- Verify template labels are consistent
- Increase training epochs
- Adjust loss weights

**Slow training**:
- Ensure CUDA is available and detected
- Increase batch size if memory allows
- Check data loading bottlenecks

### Device Detection

The pipeline automatically detects the best device:

```
🚀 Using device: cuda
   GPU: NVIDIA GeForce RTX 3080
   Memory: 10.0 GB
```

Or falls back to CPU:
```
🚀 Using device: cpu
```

## Implementation Notes

### Reproducibility
- Seeds PyTorch, NumPy, and Python random
- Deterministic CUDA operations when available
- Hash-based dataset splitting ensures consistent splits

### Memory Optimization
- Pin memory for CUDA data loading
- Non-blocking tensor transfers
- Gradient accumulation support (modify code if needed)

### Error Handling
- Graceful handling of corrupted JSON files
- Missing field validation
- CUDA memory error recovery

## Extending the Pipeline

### Custom Loss Functions
Modify the training loop in `train_model()` to add:
- Focal loss for imbalanced classes
- Label smoothing
- Curriculum learning

### Data Augmentation
Add to `ThinkerBellDataset.__getitem__()`:
- Text augmentation (synonyms, paraphrasing)
- Back-translation
- Mixup for embeddings

### Advanced Architectures
Replace `ContrastiveClassificationModel` with:
- Multi-head attention
- Hierarchical classification
- Few-shot learning components

## Evaluation and Indexing

After training, use `build_index_and_eval.py` to evaluate the model and build FAISS indices:

### Basic Usage
```bash
python build_index_and_eval.py
```

### Advanced Configuration
```bash
python build_index_and_eval.py \
  --embeddings artifacts/embeddings/encoder_vectors.npy \
  --meta artifacts/embeddings/metadata.jsonl \
  --out faiss_indices \
  --M 64 \
  --efC 400 \
  --efS 128
```

### Features
- **Evaluation**: Computes R@1/3/5, MRR, accuracy on held-out test set
- **MAIN Index**: HNSW index for fast similarity search over all embeddings
- **BONES Index**: FlatIP index over template signatures (averaged embeddings)
- **Performance Tuning**: Automatic efSearch parameter sweep with latency/accuracy tradeoffs

### Output Structure
```
faiss_indices/
├── main.index                # HNSW index file
├── metadata.pkl             # Sample metadata for main index
├── bones.index              # Template signatures index
├── bones_meta.json          # Template names and metadata
└── tuning.json              # Performance tuning results

artifacts/eval/
└── eval_results.json        # Comprehensive evaluation metrics
```

## FastAPI Service

Deploy the trained model and indices as a REST API using `faiss_service.py`:

### Start Service
```bash
# Basic startup
uvicorn faiss_service:app --host 0.0.0.0 --port 8000

# Development mode with auto-reload
uvicorn faiss_service:app --host 0.0.0.0 --port 8000 --reload

# Custom configuration
python faiss_service.py --host 0.0.0.0 --port 8080 --config my_config.toml
```

### API Endpoints

**POST /embed** - Generate embeddings
```bash
curl -X POST "http://localhost:8000/embed" \
  -H "Content-Type: application/json" \
  -d '{"text": "Need influencer for campaign"}'
```

**POST /search** - Search similar documents
```bash
curl -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -H "X-efSearch: 128" \
  -d '{"text": "influencer campaign", "k": 5, "filters": {"template": "template_01_simple"}}'
```

**GET /health** - Service status
```bash
curl "http://localhost:8000/health"
```

### Features
- **Auto-loading**: Loads model and indices at startup
- **Fallback**: MAIN index → BONES template signatures if no results
- **Filtering**: Metadata-based result filtering
- **Performance**: Configurable efSearch parameters via headers
- **Monitoring**: Health endpoint with detailed status
- **Documentation**: Auto-generated OpenAPI docs at `/docs`

### Test the Service
```bash
# Run test client
python test_faiss_service.py

# Test specific URL
python test_faiss_service.py --url http://your-server:8000

# Show curl examples only
python test_faiss_service.py --curl-only
```

## License

MIT License - See LICENSE file for details.
