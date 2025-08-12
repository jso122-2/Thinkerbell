"""
Configuration settings for Thinkerbell.
"""

import os
from pathlib import Path

class Settings:
    """Main configuration settings for Thinkerbell."""
    
    # Project paths
    BASE_DIR = Path(__file__).parent.parent.parent
    DATA_DIR = BASE_DIR / "thinkerbell" / "data"
    CONFIG_DIR = BASE_DIR / "thinkerbell" / "config"
    TEMPLATES_DIR = CONFIG_DIR / "templates"
    
    # API settings
    API_HOST = os.getenv("THINKERBELL_API_HOST", "localhost")
    API_PORT = int(os.getenv("THINKERBELL_API_PORT", "5000"))
    API_DEBUG = os.getenv("THINKERBELL_API_DEBUG", "True").lower() == "true"
    
    # Model settings
    MODEL_CACHE_DIR = BASE_DIR / "models"
    SEMANTIC_MODEL_NAME = "all-MiniLM-L6-v2"
    
    # Training settings
    TRAINING_DATA_DIR = BASE_DIR / "training_data"
    BATCH_SIZE = int(os.getenv("THINKERBELL_BATCH_SIZE", "16"))
    LEARNING_RATE = float(os.getenv("THINKERBELL_LEARNING_RATE", "2e-5"))
    MAX_EPOCHS = int(os.getenv("THINKERBELL_MAX_EPOCHS", "3"))
    
    # Semantic smoothing settings
    SEMANTIC_COHERENCE_THRESHOLD = 0.1
    BUSINESS_LOGIC_PASS_RATE = 0.85
    
    # Logging
    LOG_LEVEL = os.getenv("THINKERBELL_LOG_LEVEL", "INFO")
    LOG_FILE = BASE_DIR / "logs" / "thinkerbell.log"
    
    # Webapp settings
    WEBAPP_PORT = int(os.getenv("THINKERBELL_WEBAPP_PORT", "3000"))
    WEBAPP_HOST = os.getenv("THINKERBELL_WEBAPP_HOST", "localhost")
    
    @classmethod
    def create_directories(cls):
        """Create necessary directories if they don't exist."""
        directories = [
            cls.MODEL_CACHE_DIR,
            cls.TRAINING_DATA_DIR,
            cls.LOG_FILE.parent
        ]
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True) 