"""
Scripts and command-line tools for Thinkerbell.
"""

from .generate_training_dataset import generate_training_dataset
from .demo_batch_inspector import run_batch_inspector_demo

__all__ = [
    "generate_training_dataset",
    "run_batch_inspector_demo"
] 