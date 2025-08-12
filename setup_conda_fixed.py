#!/usr/bin/env python3
"""
ThinkerBell Pipeline Setup for Conda Environments (Fixed)
========================================================

Setup script optimized for conda/miniconda environments on Windows.
"""

import os
import sys
import subprocess
import platform
from pathlib import Path
import json
import yaml
from datetime import datetime

def log_info(message):
    print(f"[INFO] {message}")

def log_success(message):
    print(f"[SUCCESS] {message}")

def log_warning(message):
    print(f"[WARNING] {message}")

def log_error(message):
    print(f"[ERROR] {message}")

def check_environment():
    """Check if we're in a conda environment"""
    log_info("Checking environment...")
    
    # Check if in conda environment
    conda_env = os.environ.get('CONDA_DEFAULT_ENV')
    if conda_env:
        log_success(f"Running in conda environment: {conda_env}")
    else:
        log_warning("Not in conda environment, but proceeding...")
    
    # Check Python version
    python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    log_success(f"Python version: {python_version}")
    
    # Check platform
    system = platform.system()
    log_success(f"Platform: {system}")
    
    return True

def install_dependencies():
    """Install required dependencies"""
    log_info("Installing dependencies...")
    
    # Use conda-compatible requirements file
    req_file = "requirements_conda.txt"
    if not Path(req_file).exists():
        log_error(f"Requirements file {req_file} not found!")
        return False
    
    log_info(f"Using requirements file: {req_file}")
    
    try:
        # Install requirements
        result = subprocess.run([
            sys.executable, "-m", "pip", "install", "-r", req_file
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            log_success("Dependencies installed successfully")
        else:
            # Try individual packages if batch install fails
            log_warning("Batch install failed, trying individual packages...")
            
            core_packages = [
                "transformers", "sentence-transformers", "torch", "spacy", 
                "nltk", "tqdm", "pyyaml", "jsonlines", "PyPDF2", "python-docx", 
                "pdfplumber", "requests", "jsonschema", "psutil", "python-dotenv", 
                "rich"
            ]
            
            for package in core_packages:
                try:
                    subprocess.run([
                        sys.executable, "-m", "pip", "install", package
                    ], capture_output=True, text=True, check=True)
                    log_success(f"Installed {package}")
                except:
                    log_warning(f"Failed to install {package}")
            
    except Exception as e:
        log_error(f"Error installing dependencies: {e}")
        return False
    
    return True

def download_models():
    """Download required models"""
    log_info("Downloading required models...")
    
    try:
        # Download sentence transformer model
        log_info("Downloading sentence transformer model...")
        result = subprocess.run([
            sys.executable, "-c", 
            "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            log_success("Sentence transformer model downloaded")
        else:
            log_warning("Failed to download sentence transformer model")
            
    except Exception as e:
        log_warning(f"Model download error: {e}")
    
    try:
        # Download tokenizer model
        log_info("Downloading tokenizer model...")
        result = subprocess.run([
            sys.executable, "-c", 
            "from transformers import AutoTokenizer; AutoTokenizer.from_pretrained('sentence-transformers/all-MiniLM-L6-v2')"
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            log_success("Tokenizer model downloaded")
        else:
            log_warning("Failed to download tokenizer model")
            
    except Exception as e:
        log_warning(f"Tokenizer download error: {e}")
    
    return True

def install_spacy_models():
    """Install spaCy language models"""
    log_info("Installing spaCy models...")
    
    try:
        result = subprocess.run([
            sys.executable, "-m", "spacy", "download", "en_core_web_sm"
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            log_success("spaCy models installed")
        else:
            log_warning("spaCy model installation failed - will use fallback")
            
    except Exception as e:
        log_warning(f"spaCy installation warning: {e}")

def create_configuration():
    """Create default configuration"""
    log_info("Creating configuration files...")
    
    # Create default config if it doesn't exist
    config_file = "thinkerbell_config.yaml"
    if not Path(config_file).exists():
        default_config = {
            'samples_target': 5000,
            'batch_size': 100,
            'output_dir': "./thinkerbell_output",
            'embed_model': "sentence-transformers/all-MiniLM-L6-v2",
            'tokenizer_model': "sentence-transformers/all-MiniLM-L6-v2",
            'coherence_threshold': 0.4,
            'templates_dir': "./Thinkerbell_template_pipeline/thinkerbell/data",
            'offline_mode': False,
            'log_level': "INFO",
            'save_diagnostics': True,
            'save_intermediate': True,
            'checkpoint_interval': 500,
            'parallel_workers': 4,
            'max_retries': 3
        }
        
        with open(config_file, 'w', encoding='utf-8') as f:
            yaml.dump(default_config, f, indent=2)
        
        log_success("Configuration file created")
    else:
        log_info("Configuration file already exists")
    
    # Create environment file
    env_file = ".env"
    env_content = """# ThinkerBell Environment Configuration
TB_EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2
TB_TOKENIZER_MODEL=sentence-transformers/all-MiniLM-L6-v2
TB_OFFLINE_MODE=false
TB_LOG_LEVEL=INFO
"""
    
    with open(env_file, 'w', encoding='utf-8') as f:
        f.write(env_content)
    
    log_success("Environment file created")

def create_directories():
    """Create necessary directories"""
    log_info("Creating directory structure...")
    
    directories = [
        "thinkerbell_output/samples",
        "thinkerbell_output/logs", 
        "thinkerbell_output/diagnostics",
        "thinkerbell_output/checkpoints",
        "thinkerbell_output/cache",
        "style_profiles",
        "hf_cache"
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
    
    log_success("Directory structure created")

def create_test_script():
    """Create test script"""
    log_info("Creating test script...")
    
    test_script = '''#!/usr/bin/env python3
"""Quick test of ThinkerBell pipeline setup"""

import sys
import os
sys.path.append('.')

def test_imports():
    """Test if modules can be imported"""
    try:
        print("Testing imports...")
        from tb_dataset.utils import MODEL_NAME, TOKENIZER_NAME
        print(f"MODEL_NAME: {MODEL_NAME}")
        print(f"TOKENIZER_NAME: {TOKENIZER_NAME}")
        
        from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
        print("FixedBusinessRuleEngine imported")
        
        from tb_dataset.chunk import SmartChunker
        print("SmartChunker imported")
        
        return True
    except Exception as e:
        print(f"Import error: {e}")
        return False

def test_functionality():
    """Test basic functionality"""
    try:
        print("\\nTesting functionality...")
        
        # Test business rules
        from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
        engine = FixedBusinessRuleEngine()
        content = engine.generate_agreement_content()
        validation = engine.validate_agreement(content)
        
        if validation['overall_valid']:
            print("Business rules engine working")
        else:
            print("Business rules validation failed")
        
        # Test chunker
        from tb_dataset.chunk import SmartChunker
        chunker = SmartChunker(max_tokens=256, offline_mode=True)
        chunks = chunker.chunk_text("This is a test document. It has multiple sentences for testing purposes.")
        
        if chunks:
            print(f"Text chunker working ({len(chunks)} chunks)")
        else:
            print("Text chunker produced no output")
        
        return True
    except Exception as e:
        print(f"Functionality test error: {e}")
        return False

if __name__ == "__main__":
    print("ThinkerBell Setup Test")
    print("=" * 30)
    
    import_ok = test_imports()
    func_ok = test_functionality()
    
    print("\\n" + "=" * 30)
    if import_ok and func_ok:
        print("Setup test PASSED! Pipeline is ready.")
        print("\\nNext steps:")
        print("1. Run validation: python validation_suite.py")
        print("2. Generate test data: python thinkerbell_pipeline.py --samples 10")
        print("3. Full generation: python thinkerbell_pipeline.py --samples 1000")
    else:
        print("Setup test FAILED. Check installation.")
        sys.exit(1)
'''
    
    with open("quick_test.py", 'w', encoding='utf-8') as f:
        f.write(test_script)
    
    log_success("Test script created: quick_test.py")

def main():
    """Main setup function"""
    print("ThinkerBell Pipeline Setup for Conda")
    print("=" * 45)
    print(f"Setup started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    success = True
    
    try:
        # Run setup steps
        success &= check_environment()
        success &= install_dependencies()
        success &= download_models()
        install_spacy_models()  # Non-critical
        create_configuration()
        create_directories()
        create_test_script()
        
        print("\n" + "=" * 45)
        if success:
            print("ThinkerBell Setup Complete!")
            print()
            print("Installation directory:", os.getcwd())
            print("Configuration file: thinkerbell_config.yaml")
            print("Python environment:", sys.executable)
            print()
            print("Next Steps:")
            print("1. Test setup: python quick_test.py")
            print("2. Run validation: python validation_suite.py")
            print("3. Generate test data: python thinkerbell_pipeline.py --samples 10")
            print("4. Start monitoring: python monitoring_dashboard.py --simulate")
            print()
            print("For full documentation, see: deployment_guide.md")
        else:
            print("Setup completed with errors. Check messages above.")
            
    except KeyboardInterrupt:
        print("\nSetup interrupted by user")
    except Exception as e:
        print(f"\nSetup failed: {e}")
        return False
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 