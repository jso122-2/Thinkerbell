# TB-Dataset: Complete Pipeline Recipe

## Quick Start (3-Step Pipeline)

```bash
# Step 1: Ingest real documents → clean text → chunk → JSONL
tb-ingest --in data/raw --out data/ingested

# Step 2: Generate synthetic samples with semantic smoothing + OOD
tb-generate --in data/ingested --out data/synth --n 5000 --ood 0.2

# Step 3: Deduplicate + group-aware split + EDA report + package
tb-pack --in data/synth/samples --out data/final --val 0.15 --test 0.15 --sim-thresh 0.95
```

## Unified Dataset Generation Blueprint

### Goal
Produce a single dataset pipeline that:
- Pulls style/tone cues from your real templates
- Generates synthetic agreements with preamble + commercial terms + clauses
- Ensures realism via semantic smoothing + business rules
- Includes OOD/edge cases for robustness
- Outputs individual JSON files ready for tokenization/training
- Hits EDA score ≥ 8.5 before training

### Pipeline Steps

#### 1. Template Ingestion & Style Profiling
```python
# Load and normalize all PDF/DOCX templates to clean markdown
from tb_dataset import DocumentIngester, TextCleaner

ingester = DocumentIngester()
cleaner = TextCleaner()

templates = ingester.ingest_directory("./thinkerbell/data/templates")
clean_templates = [cleaner.clean(t.text) for t in templates]

# Extract style profiles (tone, clause ordering, common phrasing)
style_profiles = build_style_profiles(clean_templates)  # per brand or agreement type
```

**Purpose:**
- Creates a "style fingerprint" for each agreement type
- Captures tone and phraseology for later use in synthetic preamble/content generation

#### 2. Preamble Generator Integration
```python
from tb_dataset import SyntheticGenerator, BusinessRuleEngine

preamble_gen = SyntheticGenerator(style_profiles)
business_rules = BusinessRuleEngine()

# Generate preambles that match template tone
preamble = preamble_gen.generate_preamble(
    industry="fashion", 
    complexity="medium", 
    fee_range="mid"
)
```

**Purpose:**
- Ensures the first section of each synthetic document matches Thinkerbell's business/contractual voice
- Makes synthetic samples blend seamlessly with real ones

#### 3. Synthetic Core Generator
```python
from tb_dataset import SyntheticGenerator

synth_gen = SyntheticGenerator(style_profiles)

sample_core = synth_gen.generate_sample(
    industry="fashion",
    complexity="medium", 
    fee_range="mid",
    preamble=preamble
)
```

**Purpose:**
- Generates commercial terms, clauses, deliverables, and signature blocks with realistic structure
- Pulls wording from style profiles to avoid "flat" synthetic text

#### 4. Semantic Smoothing & Validation
```python
from tb_dataset import SemanticSmoother

smoother = SemanticSmoother()

valid_sample = smoother.validate(sample_core)  # Drop or regenerate if fails coherence
```

**Purpose:**
- Prevents nonsense business scenarios
- Enforces brand–deliverable alignment, fee–complexity sanity checks, temporal logic

#### 5. OOD & Edge Case Injection
```python
from tb_dataset import OODGenerator

ood_gen = OODGenerator()
final_batch = ood_gen.inject(dataset=[valid_sample], contamination_ratio=0.2)
```

**Purpose:**
- 15–20% of dataset = "not influencer agreement" or borderline cases
- Trains model to reject wrong document types gracefully

#### 6. Individual File Output
```python
from tb_dataset import SyntheticGenerator

file_gen = SyntheticGenerator(output_dir="./synthetic_dataset")
file_gen.generate_batch(batch_size=100, samples=final_batch)
```

**Purpose:**
- Saves each sample separately for easy inspection, debugging, and EDA scoring

## Detailed Installation

### Prerequisites
- Python 3.10+
- 8GB+ RAM recommended
- ~2GB disk space for models

### Install Package
```bash
# Basic installation
pip install -e .

# With all dependencies (recommended)
pip install -e ".[all]"

# Or install specific components
pip install -e ".[models,visualization]"
```

### Download Required Models
```bash
# Download spaCy model
python -m spacy download en_core_web_sm

# Sentence transformers will auto-download on first use
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"
```

## Step-by-Step Execution

### Step 1: Document Ingestion
```bash
# Create input directory and add source documents
mkdir -p data/raw
# Copy your PDF/DOCX/TXT files to data/raw/

# Run ingestion
tb-ingest --in data/raw --out data/ingested --recursive --clean --chunk

# Options:
# --recursive: Process subdirectories
# --clean: Apply text normalization
# --chunk: Enable smart chunking
# --redact: Optional PII redaction
# --verbose: Detailed logging
```

**Output:** JSONL files in `data/ingested/` with document samples

### Step 2: Synthetic Generation
```bash
# Generate 5000 samples with 20% OOD contamination
tb-generate --in data/ingested --out data/synth --n 5000 --ood 0.2 --batch-size 50

# Options:
# --n: Number of samples to generate
# --ood: OOD contamination ratio (0.0-1.0)
# --batch-size: Samples per batch directory
# --coherence-thresh: Semantic coherence threshold
# --seed: Random seed for reproducibility
```

**Output:** Individual JSON files in `data/synth/samples/batch_XXX/`

### Step 3: Dataset Packaging
```bash
# Complete packaging with deduplication and EDA
tb-pack --in data/synth/samples --out data/final --val 0.15 --test 0.15 --sim-thresh 0.95

# Options:
# --val: Validation set ratio
# --test: Test set ratio  
# --sim-thresh: Near-duplicate similarity threshold
# --no-dedup: Skip deduplication
# --no-eda: Skip EDA analysis
# --seed: Random seed for splits
```

**Output:** 
- `data/final/train/`, `data/final/val/`, `data/final/test/` directories
- `data/final/train.jsonl`, `data/final/val.jsonl`, `data/final/test.jsonl` 
- `data/final/split_stats.json` with comprehensive statistics
- `data/final/eda/` with visualizations and analysis

## Directory Structure After Pipeline

```
data/
├── raw/                          # Input documents
│   ├── contracts.pdf
│   ├── agreements.docx
│   └── memos.txt
├── ingested/                     # Processed documents  
│   ├── contracts_abc123.jsonl
│   ├── agreements_def456.jsonl
│   └── memos_ghi789.jsonl
├── synth/                        # Synthetic generation
│   ├── samples/
│   │   ├── batch_001/
│   │   │   ├── sample_000001.json
│   │   │   └── ...
│   │   └── batch_002/
│   └── metadata/
│       └── generation_report.json
└── final/                        # Training-ready dataset
    ├── train/                    # Training samples (70%)
    ├── val/                      # Validation samples (15%)
    ├── test/                     # Test samples (15%)
    ├── train.jsonl              # Flattened training data
    ├── val.jsonl                # Flattened validation data
    ├── test.jsonl               # Flattened test data
    ├── split_stats.json         # Comprehensive statistics
    ├── metadata/                # Split metadata and group mappings
    ├── eda/                     # EDA analysis and charts
    └── deduplication_reports/   # Duplicate detection results
```

## Quality Assurance

### Red Flag Monitoring
The pipeline automatically monitors for:
- **Class Imbalance:** <10% or >90% of any document type
- **Long Texts:** >1000 tokens or >5000 characters
- **High Duplicate Rate:** >20% duplicates removed
- **OOD Issues:** <10% or >30% OOD contamination
- **Low Complexity Diversity:** <5% of any complexity level

### EDA Score Target
- **Coherence:** Mean semantic coherence ≥ 0.75
- **Business Validation:** ≥90% samples pass business logic
- **Temporal Validation:** ≥95% samples pass temporal constraints  
- **Label Balance:** No single class >85% or <5%
- **Length Distribution:** 95% samples between 200-800 tokens

### Manual Quality Check
```bash
# Inspect first 5 samples from each split
head -5 data/final/train.jsonl | jq '.'
head -5 data/final/val.jsonl | jq '.'
head -5 data/final/test.jsonl | jq '.'

# Check split statistics
cat data/final/split_stats.json | jq '.quality_metrics'

# Review EDA charts
open data/final/eda/label_frequencies.png
open data/final/eda/length_distributions.png
open data/final/eda/embeddings_umap.png
```

## Troubleshooting

### Common Issues

**PyMuPDF not found:**
```bash
pip install PyMuPDF>=1.20.0
```

**spaCy model missing:**
```bash
python -m spacy download en_core_web_sm
```

**Out of memory during generation:**
```bash
# Reduce batch size
tb-generate --batch-size 25 --n 2500
```

**High duplicate rate:**
```bash
# Increase generation diversity
tb-generate --coherence-thresh 0.6 --ood 0.25
```

**Poor EDA scores:**
```bash
# Check business rules configuration
# Review generated samples manually
# Adjust generation parameters
```

### Performance Optimization

**For Large Datasets (>10K samples):**
```bash
# Use performance enhancements
pip install -e ".[performance]"

# Parallel processing
tb-generate --batch-size 100 --workers 4

# Skip expensive analysis
tb-pack --no-eda --sim-thresh 0.98
```

**For Development/Testing:**
```bash
# Quick pipeline test
tb-ingest --in data/raw --out data/ingested --verbose
tb-generate --in data/ingested --out data/synth --n 100 --ood 0.2
tb-pack --in data/synth/samples --out data/final --no-eda
```

## Integration with Training Pipeline

### Data Loading
```python
import json
from pathlib import Path

def load_split(split_file):
    """Load a dataset split."""
    samples = []
    with open(split_file, 'r', encoding='utf-8') as f:
        for line in f:
            samples.append(json.loads(line))
    return samples

# Load training data
train_data = load_split('data/final/train.jsonl')
val_data = load_split('data/final/val.jsonl') 
test_data = load_split('data/final/test.jsonl')
```

### Sample Format
Each sample contains:
```json
{
  "sample_id": "sample_000123",
  "generator_version": "v1",
  "raw_input": {
    "text": "Agreement text...",
    "token_count": 372,
    "style": "formal"
  },
  "classification": {
    "document_type": "INFLUENCER_AGREEMENT",
    "complexity": "medium",
    "industry": "fashion"
  },
  "extracted_fields": {
    "client": "Fashion Brand Ltd",
    "fee": "$8,500",
    "deliverables": ["Instagram posts", "Stories"],
    "engagement_term": "2 months"
  },
  "validation": {
    "semantic_coherence": 0.87,
    "business_ok": true,
    "temporal_ok": true
  },
  "is_ood": false
}
```

## Success Criteria

✅ **Pipeline Completion:** All 3 steps execute without errors  
✅ **Data Quality:** EDA score ≥ 8.5/10  
✅ **Diversity:** Balanced complexity, industry, and document type distribution  
✅ **Realism:** Mean semantic coherence ≥ 0.75  
✅ **Robustness:** 15-25% OOD contamination  
✅ **Scale:** 3000+ clean samples after deduplication  
✅ **Consistency:** No group leakage across train/val/test splits

---

**Next Steps:** After successful pipeline execution, review the first 5 samples from each split and the EDA summary to validate data quality before training. 