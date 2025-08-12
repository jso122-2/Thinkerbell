# Installation Guide - Thinkerbell Dataset Generator

## 📋 Prerequisites

- **Python**: 3.8 or higher
- **Memory**: 4GB RAM minimum, 8GB+ recommended
- **Storage**: 2GB free space for models and generated data
- **OS**: Windows (with WSL), Linux, or macOS

## 🚀 Quick Installation

### Option 1: Full Installation (Recommended)
```bash
# Clone or copy the project
cd Thinkerbell

# Install with all dependencies
pip install -r requirements.txt

# Download spaCy model
python -m spacy download en_core_web_sm

# Test installation
python -c "from tb_dataset import SemanticSmoother; print('✅ Installation successful!')"
```

### Option 2: Minimal Installation
```bash
# Install only essential dependencies
pip install -r requirements-minimal.txt

# Download spaCy model
python -m spacy download en_core_web_sm

# Test installation
python dataset_orchestrator.py --help
```

### Option 3: Offline Installation
```bash
# For environments without internet access to model repositories
pip install -r requirements-offline.txt

# Test offline functionality
python dataset_orchestrator.py --samples 5 --offline
```

## 🐍 Environment-Specific Instructions

### WSL/Ubuntu (Recommended for ML)
```bash
# Update system
sudo apt update

# Install Python and pip
sudo apt install python3 python3-pip python3-venv

# Create virtual environment
python3 -m venv thinkerbell-env
source thinkerbell-env/bin/activate

# Install dependencies
pip install -r requirements.txt

# Download models
python -m spacy download en_core_web_sm
```

### Windows
```powershell
# Using Anaconda (recommended)
conda create -n thinkerbell python=3.9
conda activate thinkerbell

# Install dependencies
pip install -r requirements.txt

# Download models
python -m spacy download en_core_web_sm
```

### macOS
```bash
# Using Homebrew
brew install python@3.9

# Create virtual environment
python3 -m venv thinkerbell-env
source thinkerbell-env/bin/activate

# Install dependencies
pip install -r requirements.txt

# Download models
python -m spacy download en_core_web_sm
```

## 📦 Installation Options

### Development Setup
```bash
# Install with development tools
pip install -r requirements.txt
pip install -e .

# Install development dependencies
pip install pytest black flake8 jupyter

# Setup pre-commit hooks (optional)
pre-commit install
```

### Production Setup
```bash
# Minimal production installation
pip install -r requirements-minimal.txt

# Setup for batch processing
export TOKENIZERS_PARALLELISM=false
export TRANSFORMERS_OFFLINE=1  # If no internet access
```

### Docker Setup (Optional)
```bash
# Build Docker image
docker build -t thinkerbell-generator .

# Run container
docker run -v $(pwd)/output:/app/output thinkerbell-generator --samples 100
```

## 🧪 Verify Installation

### Basic Functionality Test
```bash
# Test imports
python -c "
from tb_dataset import (
    DocumentIngester, TextCleaner, SmartChunker,
    SyntheticGenerator, BusinessRuleEngine, OODGenerator, SemanticSmoother
)
print('✅ All imports successful!')
"

# Test dataset generation
python dataset_orchestrator.py --samples 5 --batch-size 5 --output-dir ./test_output
```

### Full System Test
```bash
# Generate small test dataset
python dataset_orchestrator.py \
    --samples 10 \
    --batch-size 5 \
    --ood-ratio 0.3 \
    --coherence-threshold 0.1 \
    --output-dir ./test_output \
    --verbose

# Check output
ls -la test_output/samples/batch_001/
```

## 🚨 Troubleshooting

### Common Issues

**Import Error: `sentence_transformers`**
```bash
# Solution: Install transformers
pip install transformers sentence-transformers torch
```

**spaCy Model Not Found**
```bash
# Solution: Download model
python -m spacy download en_core_web_sm

# Alternative: Use conda
conda install -c conda-forge spacy-model-en_core_web_sm
```

**CUDA/GPU Issues**
```bash
# For CPU-only installation
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
```

**Memory Issues**
```bash
# Reduce batch size
python dataset_orchestrator.py --samples 100 --batch-size 10

# Use offline mode (less memory)
python dataset_orchestrator.py --samples 100 --offline
```

**Permission Issues (Linux/WSL)**
```bash
# Fix permissions
chmod +x dataset_orchestrator.py
chmod -R 755 tb_dataset/
```

### Environment Variables
```bash
# For offline operation
export TRANSFORMERS_OFFLINE=1
export HF_DATASETS_OFFLINE=1

# For performance
export TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=4
```

## 🎯 Quick Start Commands

After installation:

```bash
# Basic generation
python dataset_orchestrator.py --samples 100

# With custom parameters
python dataset_orchestrator.py \
    --samples 1000 \
    --batch-size 100 \
    --ood-ratio 0.2 \
    --coherence-threshold 0.6

# Offline mode
python dataset_orchestrator.py --samples 500 --offline

# Help
python dataset_orchestrator.py --help
```

## 📊 Performance Tips

1. **Use SSD storage** for faster file I/O
2. **Increase RAM** for larger batch sizes  
3. **Use offline mode** if models are pre-downloaded
4. **Adjust batch size** based on available memory
5. **Use WSL/Linux** for better ML library performance

## 🔧 Advanced Configuration

### Custom Model Paths
```python
# In your code
import os
os.environ['TRANSFORMERS_CACHE'] = '/path/to/model/cache'
os.environ['HF_HOME'] = '/path/to/huggingface/cache'
```

### Memory Optimization
```bash
# Limit PyTorch threads
export OMP_NUM_THREADS=2
export MKL_NUM_THREADS=2

# Reduce batch size for large datasets
python dataset_orchestrator.py --samples 10000 --batch-size 50
```

## ✅ Installation Complete!

You're now ready to generate high-quality synthetic datasets! 🎉

For usage examples, see the main README.md or run:
```bash
python dataset_orchestrator.py --help
``` 