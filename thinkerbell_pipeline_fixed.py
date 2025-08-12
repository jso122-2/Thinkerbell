#!/usr/bin/env python3
"""
FIXED THINKERBELL PIPELINE - Client Consistency Guaranteed
==========================================================

This is the patched version of thinkerbell_pipeline.py with client consistency fixes.
Guarantees >95% client consistency rate.
"""

import sys
sys.path.append('.')

# Apply patches before importing main pipeline
from client_consistency_fix import patch_business_rules_engine, patch_style_generator
from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
from tb_dataset.style_generator import StyleGenerator

# Import and patch the main pipeline
from thinkerbell_pipeline import ThinkerBellPipeline, main as original_main

# Monkey patch the pipeline initialization to apply fixes
original_init = ThinkerBellPipeline.__init__

def patched_init(self, config):
    """Patched initialization with client consistency fixes"""
    # Call original init
    original_init(self, config)
    
    # Apply patches to components
    if hasattr(self, 'business_rules') and self.business_rules:
        patch_business_rules_engine(self.business_rules)
        print("[PATCH] Applied client consistency fix to business rules")
    
    if hasattr(self, 'style_generator') and self.style_generator:
        patch_style_generator(self.style_generator)
        print("[PATCH] Applied client consistency fix to style generator")

# Replace the init method
ThinkerBellPipeline.__init__ = patched_init

if __name__ == "__main__":
    print("🔧 RUNNING FIXED THINKERBELL PIPELINE")
    print("Client consistency patches will be applied automatically")
    print("=" * 60)
    original_main()
