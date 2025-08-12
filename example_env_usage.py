#!/usr/bin/env python3
"""
Example script showing how to use environment variable model configuration
"""

import os
import sys
sys.path.append('.')

# Example 1: Using default models
print("🔹 EXAMPLE 1: Using default models")
print("No environment variables set - uses default 'sentence-transformers/all-MiniLM-L6-v2'")

from tb_dataset.utils import MODEL_NAME, TOKENIZER_NAME, get_cached_sentence_transformer, get_cached_tokenizer
from tb_dataset.chunk import SmartChunker

print(f"Default MODEL_NAME: {MODEL_NAME}")
print(f"Default TOKENIZER_NAME: {TOKENIZER_NAME}")

# Example 2: Setting custom models via environment variables
print("\n🔹 EXAMPLE 2: Setting custom models")
print("Setting TB_EMBED_MODEL and TB_TOKENIZER_MODEL environment variables")

# Set environment variables before importing (in real usage, set these before running Python)
os.environ["TB_EMBED_MODEL"] = "sentence-transformers/all-mpnet-base-v2"
os.environ["TB_TOKENIZER_MODEL"] = "sentence-transformers/all-mpnet-base-v2"

# Reload to pick up new environment variables
import importlib
import tb_dataset.utils
import tb_dataset.chunk

importlib.reload(tb_dataset.utils)
importlib.reload(tb_dataset.chunk)

from tb_dataset.utils import MODEL_NAME as NEW_MODEL_NAME, TOKENIZER_NAME as NEW_TOKENIZER_NAME

print(f"New MODEL_NAME: {NEW_MODEL_NAME}")
print(f"New TOKENIZER_NAME: {NEW_TOKENIZER_NAME}")

# Example 3: Using the models
print("\n🔹 EXAMPLE 3: Using the configured models")

# These will use the environment variable values
print("Creating SmartChunker (will use TB_TOKENIZER_MODEL)...")
try:
    chunker = SmartChunker(max_tokens=256, offline_mode=True)
    print("✅ SmartChunker created successfully")
except Exception as e:
    print(f"⚠️  SmartChunker creation failed (expected in offline mode): {e}")

print("\nCalling get_cached_sentence_transformer() with None (will use TB_EMBED_MODEL)...")
try:
    model = get_cached_sentence_transformer(model_name=None, offline_mode=True)
    if model:
        print("✅ SentenceTransformer loaded successfully")
    else:
        print("⚠️  SentenceTransformer not available (expected in offline mode)")
except Exception as e:
    print(f"⚠️  SentenceTransformer loading failed (expected in offline mode): {e}")

print("\nCalling get_cached_tokenizer() with None (will use TB_TOKENIZER_MODEL)...")
try:
    tokenizer = get_cached_tokenizer(model_name=None, offline_mode=True)
    if tokenizer:
        print("✅ Tokenizer loaded successfully")
    else:
        print("⚠️  Tokenizer not available (expected in offline mode)")
except Exception as e:
    print(f"⚠️  Tokenizer loading failed (expected in offline mode): {e}")

print("\n🎯 SUMMARY:")
print("✅ Environment variables TB_EMBED_MODEL and TB_TOKENIZER_MODEL are now configurable")
print("✅ Functions use these variables when model_name=None is passed")
print("✅ Both utils.py and chunk.py respect the environment configuration")
print("⚠️  Keep both variables the same to avoid embedding/tokenization mismatches")

print("\n📋 SHELL USAGE:")
print("# Linux/Mac:")
print("export TB_EMBED_MODEL='your-model-name'")
print("export TB_TOKENIZER_MODEL='your-model-name'")
print("python your_script.py")
print("\n# Windows:")
print("set TB_EMBED_MODEL=your-model-name")
print("set TB_TOKENIZER_MODEL=your-model-name")
print("python your_script.py") 