# Install GPU Support for Thinkerbell

## Your System Configuration
✅ **NVIDIA GeForce RTX 3060** - GPU detected  
✅ **CUDA 12.6** - Compatible version installed  
✅ **Driver 560.94** - Current and compatible  

## Current Status
❌ **PyTorch**: CPU-only version (2.8.0+cpu)  
❌ **FAISS**: CPU-only version (faiss-cpu)  
✅ **GPU Acceleration Code**: Already implemented and ready  

## Installation Steps

### Step 1: Install CUDA-Compatible PyTorch

The large download (2.4GB) was interrupted earlier. Here are the commands to install GPU support:

```bash
# Method 1: Direct CUDA 12.1 installation (recommended)
pip uninstall torch torchvision torchaudio -y
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# Method 2: If cu121 doesn't work, try cu118
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118

# Method 3: Latest stable with CUDA (if above fail)
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124
```

### Step 2: Install FAISS GPU

```bash
# For Windows with CUDA 12.x
conda install faiss-gpu -c conda-forge

# OR if using pip (may require conda-forge channel)
conda install -c conda-forge faiss-gpu

# Alternative: Build from source (advanced)
# pip install faiss-gpu --no-binary faiss-gpu
```

### Step 3: Verify Installation

```bash
# Test PyTorch CUDA
python -c "import torch; print(f'CUDA available: {torch.cuda.is_available()}'); print(f'Device count: {torch.cuda.device_count()}'); print(f'Current device: {torch.cuda.current_device() if torch.cuda.is_available() else \"CPU\"}'); print(f'Device name: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"N/A\"}')"

# Test FAISS GPU
python -c "import faiss; print(f'FAISS version: {faiss.__version__}'); res = faiss.StandardGpuResources(); print('FAISS GPU available: True')" 2>/dev/null || echo "FAISS GPU not available"

# Test Thinkerbell GPU integration
python -c "from tb_dataset.device_utils import log_device_info; log_device_info()"
```

### Step 4: Test Performance

Run the comprehensive test:
```bash
python -c "
import time
from sentence_transformers import SentenceTransformer
from tb_dataset.device_utils import get_sentence_transformer_device, log_device_info

log_device_info()

# Test SentenceTransformer GPU
device = get_sentence_transformer_device()
print(f'Testing with device: {device}')

model = SentenceTransformer('all-MiniLM-L6-v2', device=device)
texts = ['Test sentence for GPU acceleration'] * 1000

start = time.time()
embeddings = model.encode(texts, batch_size=32)
duration = time.time() - start

print(f'Encoded {len(texts)} texts in {duration:.2f} seconds')
print(f'Throughput: {len(texts)/duration:.1f} texts/second')
print(f'Embeddings shape: {embeddings.shape}')
"
```

## Alternative Installation Method (Conda)

If pip installation fails, use conda:

```bash
# Create new conda environment with GPU support
conda create -n thinkerbell-gpu python=3.12
conda activate thinkerbell-gpu

# Install PyTorch with CUDA
conda install pytorch torchvision torchaudio pytorch-cuda=12.1 -c pytorch -c nvidia

# Install FAISS GPU
conda install faiss-gpu -c conda-forge

# Install other requirements
pip install sentence-transformers transformers
pip install -r requirements.txt
```

## Troubleshooting

### Issue: "CUDA out of memory"
```bash
# Solution 1: Reduce batch sizes
python -m tb_dataset.cli_generate --device cuda --batch-size 16

# Solution 2: Force CPU for specific runs
python -m tb_dataset.cli_generate --device cpu
```

### Issue: "FAISS GPU not available"
```bash
# Check installation
conda list faiss
pip list | grep faiss

# Reinstall if needed
conda uninstall faiss-cpu faiss-gpu
conda install faiss-gpu -c conda-forge
```

### Issue: "RuntimeError: No CUDA GPUs are available"
```bash
# Check NVIDIA drivers
nvidia-smi

# Check PyTorch CUDA compilation
python -c "import torch; print(torch.version.cuda)"

# Restart after driver/CUDA updates
```

## Performance Expectations

With GPU acceleration enabled on your RTX 3060:

| Operation | CPU Performance | GPU Performance | Speedup |
|-----------|----------------|-----------------|---------|
| SentenceTransformer encoding | ~50 texts/sec | ~200-400 texts/sec | 4-8x |
| FAISS similarity search | ~100 queries/sec | ~500-1000 queries/sec | 5-10x |
| Overall pipeline | Baseline | 3-5x faster | 3-5x |

## Usage After Installation

Once GPU support is installed, all existing commands will automatically use GPU:

```bash
# These will automatically use GPU when available
python -m tb_dataset.cli_generate --in data --out output --n 1000
python -m tb_dataset.cli_ingest --in docs --out processed
python -m tb_dataset.eda --input dataset --output analysis

# Force CPU if needed
python -m tb_dataset.cli_generate --device cpu --in data --out output --n 1000

# Force GPU explicitly
python -m tb_dataset.cli_generate --device cuda --in data --out output --n 1000
```

## Expected Output After Successful Installation

```
=== Device Configuration ===
PyTorch available: True
PyTorch version: 2.8.0+cu121
CUDA available: True
CUDA version: 12.1
GPU count: 1
GPU 0: NVIDIA GeForce RTX 3060
FAISS GPU available: True
Selected device: cuda
=== End Device Configuration ===

SentenceTransformer will use device: cuda
✅ Successfully using FAISS GPU acceleration!
```

## Download Size Information

- **PyTorch CUDA**: ~2.4GB (one-time download)
- **FAISS GPU**: ~50MB
- **Total**: ~2.5GB

The large download is because PyTorch CUDA includes the entire CUDA runtime and cuDNN libraries.

## Next Steps

1. **Install PyTorch CUDA** (choose a time when you can download 2.4GB)
2. **Install FAISS GPU** via conda
3. **Test the installation** with the verification commands
4. **Enjoy 4-8x performance improvement** in your Thinkerbell workflows!

The GPU acceleration code is already implemented and waiting - you just need the GPU-enabled packages installed. 