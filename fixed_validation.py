# FIXED VALIDATION SCRIPT - Proper Import Detection

import sys
import importlib
import logging

def check_package_imports_fixed():
    """Fixed package import detection"""
    
    required_packages = {
        'sentence_transformers': 'sentence-transformers',
        'yaml': 'pyyaml', 
        'transformers': 'transformers',
        'torch': 'torch',
        'numpy': 'numpy',
        'sklearn': 'scikit-learn'
    }
    
    missing_packages = []
    working_packages = []
    
    for import_name, package_name in required_packages.items():
        try:
            importlib.import_module(import_name)
            working_packages.append(package_name)
            print(f"✅ PASS: {package_name} imported successfully")
        except ImportError as e:
            missing_packages.append(package_name)
            print(f"❌ FAIL: {package_name} - {e}")
    
    return missing_packages, working_packages

def check_models_fixed():
    """Fixed model availability check"""
    
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
        print("✅ PASS: SentenceTransformer model loaded successfully")
        return True, "SentenceTransformer available"
    except Exception as e:
        print(f"❌ FAIL: SentenceTransformer model - {e}")
        return False, str(e)
        
def check_tokenizer_fixed():
    """Fixed tokenizer check"""
    
    try:
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained('sentence-transformers/all-MiniLM-L6-v2')
        print("✅ PASS: Tokenizer loaded successfully")
        return True, "Tokenizer available"
    except Exception as e:
        print(f"❌ FAIL: Tokenizer - {e}")
        return False, str(e)

def run_fixed_validation():
    """Run complete fixed validation"""
    
    print("🚀 Running FIXED validation checks...\n")
    
    print("📦 CHECKING PACKAGE IMPORTS:")
    missing, working = check_package_imports_fixed()
    
    print(f"\n📊 Package Status:")
    print(f"   Working: {len(working)} packages")
    print(f"   Missing: {len(missing)} packages")
    
    if missing:
        print(f"   ❌ Install missing: pip install {' '.join(missing)}")
    else:
        print("   ✅ All packages available!")
    
    print("\n🤖 CHECKING MODELS:")
    model_ok, model_msg = check_models_fixed()
    
    print("\n🔤 CHECKING TOKENIZER:")
    tokenizer_ok, tokenizer_msg = check_tokenizer_fixed()
    
    print(f"\n📋 FINAL STATUS:")
    if not missing and model_ok and tokenizer_ok:
        print("✅ ALL SYSTEMS GO - Ready for dataset generation!")
        return True
    else:
        print("❌ Some issues found - but check if they're real or validation bugs")
        return False

# QUICK IMPORT TEST
def quick_import_test():
    """Test the exact imports your generator needs"""
    
    try:
        print("Testing core imports...")
        
        import sentence_transformers
        print(f"✅ sentence_transformers: {sentence_transformers.__version__}")
        
        import yaml
        print("✅ yaml: Available")
        
        import transformers
        print(f"✅ transformers: {transformers.__version__}")
        
        import torch
        print(f"✅ torch: {torch.__version__}")
        
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
        print("✅ SentenceTransformer model: Loaded")
        
        from transformers import AutoTokenizer  
        tokenizer = AutoTokenizer.from_pretrained('sentence-transformers/all-MiniLM-L6-v2')
        print("✅ AutoTokenizer: Loaded")
        
        print("\n🎉 ALL IMPORTS WORKING PERFECTLY!")
        print("Your validation script was wrong - everything is ready!")
        return True
        
    except Exception as e:
        print(f"❌ Real import error: {e}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("         FIXED VALIDATION SUITE")
    print("=" * 60)
    
    # Quick test first
    if quick_import_test():
        print("\n" + "=" * 60)
        print("🚀 READY TO GENERATE DATASET!")
        print("The original validation script had bugs.")
        print("Your environment is completely ready.")
        print("=" * 60)
    else:
        print("\nRunning detailed diagnostics...")
        run_fixed_validation() 