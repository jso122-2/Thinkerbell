# Thinkerbell Tools - Ubuntu Setup

This directory contains all the Thinkerbell synthetic data generation tools optimized for Ubuntu environment.

## 🚀 Quick Start

### 1. Setup (First Time Only)

```bash
# Navigate to your Thinkerbell directory
cd ~/scripts/Thinkerbell

# Run the setup script
bash setup_ubuntu.sh
```

### 2. Load the Tools

```bash
# Load the tools into your current shell
source ~/scripts/Thinkerbell/thinkerbell_tools.sh

# Or use the alias (after restarting terminal)
thinkerbell
```

### 3. Use the Tools

```bash
# Check system status
main status

# Test all components
main test

# Generate validation batch
main validation 50

# Generate full dataset
main generate individual 1000

# Run quality analysis
main quality synthetic_dataset/
```

## 📁 Directory Structure

```
~/scripts/Thinkerbell/
├── Thinkerbell_template_pipeline/     # Main Python tools
│   ├── synthetic_data_launcher.py     # 🎯 Unified launcher
│   ├── synthetic_dataset_generator.py # 🔧 Dataset generator
│   ├── individual_file_generator.py   # 📄 Individual files
│   ├── dataset_loader.py             # 📂 Dataset loading
│   ├── dataset_validation.py         # ✅ Validation
│   ├── ood_contamination.py         # 🛡️ OOD contamination
│   ├── semantic_smoother.py         # 🧠 Semantic coherence
│   ├── text_preprocessor.py         # 📝 Text preprocessing
│   ├── requirements.txt              # 📦 Dependencies
│   └── README.md                     # 📖 Documentation
├── thinkerbell_tools.sh              # 🛠️ Shell script
├── launch.sh                         # 🚀 Simple launcher
├── setup_ubuntu.sh                   # ⚙️ Setup script
└── README_UBUNTU.md                  # 📖 This file
```

## 🛠️ Available Commands

### System Commands
- `main status` - Show system status and available components
- `main test` - Test all components
- `main install` - Install dependencies
- `main help` - Show help message

### Generation Commands
- `main validation [SIZE]` - Generate validation batch (default: 50)
- `main generate [MODE] [SAMPLES]` - Generate full dataset
  - Modes: `individual`, `monolithic`
  - Default samples: 1000

### Analysis Commands
- `main quality [PATH]` - Run quality analysis on dataset

## 📋 Examples

### Basic Usage
```bash
# Load tools
source ~/scripts/Thinkerbell/thinkerbell_tools.sh

# Check status
main status

# Test components
main test

# Generate validation batch
main validation 100

# Generate individual files dataset
main generate individual 1000

# Generate monolithic dataset
main generate monolithic 500

# Run quality analysis
main quality synthetic_dataset/
```

### Using Aliases (after restarting terminal)
```bash
# Check status
thinkerbell status

# Test components
tb test

# Generate dataset
thinkerbell generate individual 1000
```

## 🔧 Troubleshooting

### Missing Dependencies
```bash
# Install dependencies
main install

# Or manually install
pip3 install numpy pandas scikit-learn nltk textstat regex
```

### Permission Issues
```bash
# Make scripts executable
chmod +x ~/scripts/Thinkerbell/thinkerbell_tools.sh
chmod +x ~/scripts/Thinkerbell/launch.sh
```

### Python Path Issues
```bash
# Check Python version
python3 --version

# Install pip if missing
sudo apt update
sudo apt install python3-pip
```

### Missing Files
```bash
# Create missing files
main create-files
```

## 📊 Output Structure

### Individual File Mode
```
synthetic_dataset/
├── metadata/
│   ├── dataset_metadata.json
│   └── generation_config.json
├── samples/
│   ├── batch_001/
│   │   ├── sample_001_simple_fashion_inf.json
│   │   ├── sample_002_medium_food_inf.json
│   │   └── batch_metadata.json
│   └── batch_002/
├── validation/
│   ├── manual_review_queue/
│   └── approved_samples/
└── test_set/
    └── holdout_samples/
```

### Monolithic Mode
```
synthetic_influencer_agreements.json
training_dataset.json
validation_batch.json
```

## 🎯 Features

### ✅ **Unified Launcher**
- Single entry point for all operations
- Centralized imports with graceful fallbacks
- Comprehensive configuration management
- Component testing and system status

### ✅ **Individual File Generation**
- Version control friendly
- Debugging support
- Manual review system
- Incremental generation
- Parallel processing

### ✅ **Quality Control**
- Distribution balance tracking
- Human extractability validation
- Semantic coherence checking
- Token length management
- OOD contamination

### ✅ **Production Features**
- Train/test splitting at file level
- Quality analysis and problematic sample detection
- Comprehensive metadata tracking
- Export for training in various formats
- Error handling and graceful degradation

## 📈 Quality Metrics

### Distribution Balance
- **Fee ranges**: 40% low ($1.5K-8K), 40% mid ($8K-18K), 20% premium ($18K-35K)
- **Complexity**: 50% simple, 30% medium, 20% complex
- **Industries**: Balanced across fashion, food, tech, home, beauty, automotive
- **Classification**: 80% influencer agreements, 20% OOD samples

### Quality Scores
- **Semantic coherence**: >0.6 (business logic makes sense)
- **Human extractability**: >0.85 (humans can extract fields)
- **Token length compliance**: >90% within 512 tokens
- **Distribution balance**: >0.7 (realistic data distribution)

## 🚀 Production Workflow

### 1. Initial Setup
```bash
cd ~/scripts/Thinkerbell
bash setup_ubuntu.sh
source ~/.bashrc
```

### 2. Validate System
```bash
thinkerbell status
thinkerbell test
```

### 3. Generate Validation Batch
```bash
thinkerbell validation 100
# Review samples in synthetic_dataset/validation/manual_review_queue/
```

### 4. Generate Full Dataset
```bash
thinkerbell generate individual 1000
```

### 5. Quality Analysis
```bash
thinkerbell quality synthetic_dataset/
```

## 📚 API Reference

### Main Functions
- `main status` - Show system status
- `main test` - Test all components
- `main validation [size]` - Generate validation batch
- `main generate [mode] [samples]` - Generate dataset
- `main quality [path]` - Run quality analysis
- `main help` - Show help

### Configuration
All configuration is handled through the `synthetic_data_launcher.py` file. Key settings:
- Generation parameters (samples, batch size, test ratio)
- Feature flags (semantic smoothing, text preprocessing, OOD contamination)
- Output settings (directory, file format, metadata)
- Quality thresholds (extractability, coherence, token limits)

## 🤝 Contributing

1. **Fork the repository**
2. **Create a feature branch**
3. **Add tests** for new functionality
4. **Run quality checks** with `thinkerbell test`
5. **Submit a pull request**

## 📄 License

This project is part of the Thinkerbell AI Document Formatter system.

---

**🎯 Ready to generate production-quality synthetic data for your AI document formatter!** 