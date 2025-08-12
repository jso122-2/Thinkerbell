#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simple test to verify the package structure.
"""

import sys
import os

def test_structure():
    """Test the package structure."""
    print("Testing Thinkerbell package structure...")
    
    # Check if thinkerbell directory exists
    if not os.path.exists("thinkerbell"):
        print("❌ thinkerbell directory not found")
        return False
    
    print("✓ thinkerbell directory exists")
    
    # Check for __init__.py files
    required_init_files = [
        "thinkerbell/__init__.py",
        "thinkerbell/core/__init__.py",
        "thinkerbell/models/__init__.py",
        "thinkerbell/utils/__init__.py",
        "thinkerbell/api/__init__.py",
        "thinkerbell/data/__init__.py",
        "thinkerbell/config/__init__.py",
        "thinkerbell/scripts/__init__.py",
        "thinkerbell/tests/__init__.py",
        "thinkerbell/examples/__init__.py"
    ]
    
    for init_file in required_init_files:
        if os.path.exists(init_file):
            print(f"✓ {init_file} exists")
        else:
            print(f"❌ {init_file} missing")
            return False
    
    # Check for core Python files
    core_files = [
        "thinkerbell/core/thinkerbell_formatter.py",
        "thinkerbell/core/enhanced_thinkerbell_formatter.py",
        "thinkerbell/core/semantic_classifier.py",
        "thinkerbell/core/template_manager.py",
        "thinkerbell/models/thinkerbell_pipeline.py",
        "thinkerbell/models/semantic_thinkerbell_pipeline.py",
        "thinkerbell/config/settings.py",
        "thinkerbell/config/constants.py"
    ]
    
    for core_file in core_files:
        if os.path.exists(core_file):
            print(f"✓ {core_file} exists")
        else:
            print(f"❌ {core_file} missing")
            return False
    
    print("\n🎉 Package structure looks good!")
    return True

if __name__ == "__main__":
    success = test_structure()
    if success:
        print("\n✅ Structure test passed!")
        sys.exit(0)
    else:
        print("\n❌ Structure test failed!")
        sys.exit(1) 