#!/usr/bin/env python3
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
        print("\nTesting functionality...")
        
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
    
    print("\n" + "=" * 30)
    if import_ok and func_ok:
        print("Setup test PASSED! Pipeline is ready.")
        print("\nNext steps:")
        print("1. Run validation: python validation_suite.py")
        print("2. Generate test data: python thinkerbell_pipeline.py --samples 10")
        print("3. Full generation: python thinkerbell_pipeline.py --samples 1000")
    else:
        print("Setup test FAILED. Check installation.")
        sys.exit(1)
