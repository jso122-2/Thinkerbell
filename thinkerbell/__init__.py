"""
Thinkerbell - AI-Powered Document Formatter

A modular Python package for intelligent document formatting and template management.
"""

__version__ = "1.0.0"
__author__ = "Thinkerbell Team"

# Core imports
from .core import (
    ThinkerbellFormatter,
    EnhancedThinkerbellFormatter,
    SemanticClassifier,
    TemplateManager
)

from .models import (
    ThinkerbellPipeline,
    SemanticThinkerbellPipeline
)

# API imports
from .api import semantic_bridge

# Utils imports
from .utils import text_preprocessor

__all__ = [
    "ThinkerbellFormatter",
    "EnhancedThinkerbellFormatter", 
    "SemanticClassifier",
    "TemplateManager",
    "ThinkerbellPipeline",
    "SemanticThinkerbellPipeline",
    "semantic_bridge",
    "text_preprocessor"
] 