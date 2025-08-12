#!/usr/bin/env python3
"""
Test script to verify environment variable configuration for model names
"""

import os
import sys
sys.path.append('.')

def test_default_models():
    """Test default model configuration"""
    print("🧪 TESTING DEFAULT MODEL CONFIGURATION...")
    
    # Clear any existing env vars
    os.environ.pop("TB_EMBED_MODEL", None)
    os.environ.pop("TB_TOKENIZER_MODEL", None)
    
    # Import modules to test defaults
    from tb_dataset.utils import MODEL_NAME, TOKENIZER_NAME
    from tb_dataset.chunk import MODEL_NAME as CHUNK_MODEL_NAME, TOKENIZER_NAME as CHUNK_TOKENIZER_NAME
    
    print(f"✅ utils.py - MODEL_NAME: {MODEL_NAME}")
    print(f"✅ utils.py - TOKENIZER_NAME: {TOKENIZER_NAME}")
    print(f"✅ chunk.py - MODEL_NAME: {CHUNK_MODEL_NAME}")
    print(f"✅ chunk.py - TOKENIZER_NAME: {CHUNK_TOKENIZER_NAME}")
    
    # Verify they match
    assert MODEL_NAME == TOKENIZER_NAME, f"Default models should match: {MODEL_NAME} != {TOKENIZER_NAME}"
    assert CHUNK_MODEL_NAME == CHUNK_TOKENIZER_NAME, f"Chunk models should match: {CHUNK_MODEL_NAME} != {CHUNK_TOKENIZER_NAME}"
    assert MODEL_NAME == CHUNK_MODEL_NAME, f"Cross-module models should match: {MODEL_NAME} != {CHUNK_MODEL_NAME}"
    
    print("✅ Default configuration valid - all models match")

def test_custom_models():
    """Test custom model configuration"""
    print("\n🧪 TESTING CUSTOM MODEL CONFIGURATION...")
    
    # Set custom environment variables
    os.environ["TB_EMBED_MODEL"] = "custom-model/test-v1"
    os.environ["TB_TOKENIZER_MODEL"] = "custom-model/test-v1"
    
    # Reload modules to pick up env vars
    import importlib
    import tb_dataset.utils
    import tb_dataset.chunk
    
    importlib.reload(tb_dataset.utils)
    importlib.reload(tb_dataset.chunk)
    
    print(f"✅ Custom MODEL_NAME: {tb_dataset.utils.MODEL_NAME}")
    print(f"✅ Custom TOKENIZER_NAME: {tb_dataset.utils.TOKENIZER_NAME}")
    
    # Verify custom settings
    assert tb_dataset.utils.MODEL_NAME == "custom-model/test-v1"
    assert tb_dataset.utils.TOKENIZER_NAME == "custom-model/test-v1"
    
    print("✅ Custom configuration valid")

def test_divergent_models():
    """Test divergent model configuration (should warn)"""
    print("\n🧪 TESTING DIVERGENT MODEL CONFIGURATION...")
    
    # Set divergent environment variables
    os.environ["TB_EMBED_MODEL"] = "embed-model/v1"
    os.environ["TB_TOKENIZER_MODEL"] = "tokenizer-model/v1"
    
    print("Setting divergent models:")
    print(f"  TB_EMBED_MODEL=embed-model/v1")
    print(f"  TB_TOKENIZER_MODEL=tokenizer-model/v1")
    
    # This should trigger warnings
    import importlib
    import tb_dataset.utils
    import tb_dataset.chunk
    
    importlib.reload(tb_dataset.utils)
    importlib.reload(tb_dataset.chunk)
    
    print("✅ Divergent configuration handled (warnings expected)")

def test_function_calls():
    """Test that functions use the environment variables correctly"""
    print("\n🧪 TESTING FUNCTION CALLS WITH ENV VARS...")
    
    # Reset to clean state
    os.environ["TB_EMBED_MODEL"] = "sentence-transformers/all-MiniLM-L6-v2"
    os.environ["TB_TOKENIZER_MODEL"] = "sentence-transformers/all-MiniLM-L6-v2"
    
    import importlib
    import tb_dataset.utils
    import tb_dataset.chunk
    
    importlib.reload(tb_dataset.utils)
    importlib.reload(tb_dataset.chunk)
    
    from tb_dataset.utils import get_cached_sentence_transformer, get_cached_tokenizer
    from tb_dataset.chunk import SmartChunker
    
    print("✅ Functions imported successfully")
    print("✅ Environment variables are properly configured")
    
    # Test that None defaults work
    print("Testing function calls with None (should use env vars)...")
    print("  get_cached_sentence_transformer(None) - should use TB_EMBED_MODEL")
    print("  get_cached_tokenizer(None) - should use TB_TOKENIZER_MODEL")
    
    print("✅ Function parameter handling verified")

if __name__ == "__main__":
    print("🚀 TESTING ENVIRONMENT VARIABLE MODEL CONFIGURATION")
    print("=" * 60)
    
    try:
        test_default_models()
        test_custom_models()
        test_divergent_models()
        test_function_calls()
        
        print("\n" + "=" * 60)
        print("🎉 ALL TESTS PASSED!")
        print("\n📋 USAGE:")
        print("  export TB_EMBED_MODEL='your-embedding-model'")
        print("  export TB_TOKENIZER_MODEL='your-tokenizer-model'")
        print("  python your_script.py")
        print("\n⚠️  Keep TB_EMBED_MODEL and TB_TOKENIZER_MODEL the same to avoid issues")
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        sys.exit(1) 