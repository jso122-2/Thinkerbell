#!/usr/bin/env python3
"""
Model availability checker for tb_dataset package.
Checks if required HuggingFace models are cached locally.
"""

import logging
import sys
from pathlib import Path

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def check_tokenizer(model_name: str) -> bool:
    """Check if tokenizer is available locally."""
    try:
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
        logger.info(f"✅ Tokenizer '{model_name}' is available locally")
        return True
    except Exception as e:
        logger.warning(f"❌ Tokenizer '{model_name}' not available locally: {e}")
        return False

def check_sentence_transformer(model_name: str) -> bool:
    """Check if sentence transformer is available locally."""
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(model_name, local_files_only=True)
        logger.info(f"✅ SentenceTransformer '{model_name}' is available locally")
        return True
    except Exception as e:
        logger.warning(f"❌ SentenceTransformer '{model_name}' not available locally: {e}")
        return False

def download_models():
    """Download models for offline use."""
    logger.info("🔄 Attempting to download models for offline use...")
    
    models_to_download = [
        ("tokenizer", "sentence-transformers/all-mpnet-base-v2"),
        ("sentence_transformer", "all-MiniLM-L6-v2")
    ]
    
    success_count = 0
    
    for model_type, model_name in models_to_download:
        try:
            if model_type == "tokenizer":
                from transformers import AutoTokenizer
                tokenizer = AutoTokenizer.from_pretrained(model_name)
                logger.info(f"✅ Downloaded tokenizer: {model_name}")
            else:
                from sentence_transformers import SentenceTransformer
                model = SentenceTransformer(model_name)
                logger.info(f"✅ Downloaded sentence transformer: {model_name}")
            
            success_count += 1
            
        except Exception as e:
            logger.error(f"❌ Failed to download {model_type} '{model_name}': {e}")
    
    return success_count == len(models_to_download)

def main():
    """Main function to check model availability."""
    logger.info("🔍 Checking model availability for tb_dataset package")
    logger.info("=" * 60)
    
    # Check required models
    tokenizer_ok = check_tokenizer("sentence-transformers/all-mpnet-base-v2")
    sentence_transformer_ok = check_sentence_transformer("all-MiniLM-L6-v2")
    
    logger.info("=" * 60)
    
    if tokenizer_ok and sentence_transformer_ok:
        logger.info("🎉 All models are available locally! You can run tb_dataset offline.")
        return True
    else:
        logger.warning("⚠️  Some models are missing. Running tb_dataset may require internet connection.")
        
        response = input("\n🤔 Would you like to attempt downloading missing models? (y/n): ")
        if response.lower().startswith('y'):
            success = download_models()
            if success:
                logger.info("🎉 All models downloaded successfully! You can now run tb_dataset offline.")
                return True
            else:
                logger.error("❌ Failed to download some models. Check your internet connection.")
                return False
        else:
            logger.info("💡 To run offline, download models manually:")
            logger.info("   python -c \"from transformers import AutoTokenizer; AutoTokenizer.from_pretrained('sentence-transformers/all-mpnet-base-v2')\"")
            logger.info("   python -c \"from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')\"")
            return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 