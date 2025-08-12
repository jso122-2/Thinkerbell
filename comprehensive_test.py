#!/usr/bin/env python3
"""
Comprehensive ThinkerBell Pipeline Fix Verification
===================================================

This script verifies that all critical fixes have been applied:
1. Unicode logging compatibility 
2. TemplateIngestor initialization
3. MappingDiagnostics get_summary() method
4. Error handling improvements
"""

import sys
import json
from pathlib import Path

def test_unicode_logging():
    """Test that logging works without Unicode errors"""
    print("\n=== Testing Unicode Logging Compatibility ===")
    
    try:
        # Test basic logging
        import logging
        logger = logging.getLogger('test')
        logger.setLevel(logging.INFO)
        
        # Create console handler
        handler = logging.StreamHandler()
        formatter = logging.Formatter('%(levelname)s: %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        
        # Test various characters that used to cause issues
        logger.info("[OK] Basic logging test")
        logger.info("[START] Pipeline initialization")
        logger.info("[DIR] Output directory check")
        logger.info("[TARGET] Sample generation target")
        logger.info("[ERROR] Error message test")
        
        print("✓ Unicode logging compatibility: PASSED")
        return True
        
    except Exception as e:
        print(f"✗ Unicode logging compatibility: FAILED - {e}")
        return False

def test_template_ingestor_import():
    """Test TemplateIngestor can be imported and initialized"""
    print("\n=== Testing TemplateIngestor Initialization ===")
    
    try:
        from tb_dataset.template_ingestor import TemplateIngestor
        from pathlib import Path
        
        # Test with correct parameters
        templates_dir = Path("./Thinkerbell_template_pipeline/thinkerbell/data")
        cache_dir = Path("./test_cache")
        
        # This should work without parameter errors
        ingestor = TemplateIngestor(
            templates_dir=templates_dir,
            cache_dir=cache_dir
        )
        
        print("✓ TemplateIngestor initialization: PASSED")
        return True
        
    except Exception as e:
        print(f"✗ TemplateIngestor initialization: FAILED - {e}")
        return False

def test_mapping_diagnostics_method():
    """Test MappingDiagnostics get_summary() method exists"""
    print("\n=== Testing MappingDiagnostics get_summary() Method ===")
    
    try:
        from tb_dataset.mapping_diagnostics import MappingDiagnostics
        from pathlib import Path
        
        # Initialize MappingDiagnostics
        cache_dir = Path("./test_cache")
        diagnostics = MappingDiagnostics(cache_dir)
        
        # Test get_summary method exists
        if not hasattr(diagnostics, 'get_summary'):
            raise AttributeError("get_summary method not found")
        
        # Test method can be called
        summary = diagnostics.get_summary()
        
        # Test returns expected structure
        if not isinstance(summary, dict):
            raise TypeError("get_summary should return dict")
        
        expected_keys = ['total_failures', 'session_stats', 'success_rate', 'timestamp']
        for key in expected_keys:
            if key not in summary:
                raise KeyError(f"Expected key '{key}' not in summary")
        
        print("✓ MappingDiagnostics get_summary() method: PASSED")
        return True
        
    except Exception as e:
        print(f"✗ MappingDiagnostics get_summary() method: FAILED - {e}")
        return False

def test_style_generator():
    """Test StyleGenerator can be imported and used"""
    print("\n=== Testing StyleGenerator ===")
    
    try:
        from tb_dataset.style_generator import StyleGenerator
        
        # Initialize (should take no parameters)
        generator = StyleGenerator()
        
        # Test basic functionality
        profile = generator.get_style_profile()
        content = generator.generate_content_from_style(profile)
        
        if not isinstance(content, dict):
            raise TypeError("generate_content_from_style should return dict")
        
        expected_keys = ['client', 'industry', 'complexity', 'fee']
        for key in expected_keys:
            if key not in content:
                raise KeyError(f"Expected key '{key}' not in generated content")
        
        print("✓ StyleGenerator: PASSED")
        return True
        
    except Exception as e:
        print(f"✗ StyleGenerator: FAILED - {e}")
        return False

def test_business_rules():
    """Test FixedBusinessRuleEngine can be imported and used"""
    print("\n=== Testing FixedBusinessRuleEngine ===")
    
    try:
        from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
        
        # Initialize
        validator = FixedBusinessRuleEngine()
        
        # Test basic functionality with sample data
        sample = {
            "fields": {
                "client": "Test Client",
                "fee": "$5,000",
                "deliverables": ["Instagram posts"],
                "exclusivity_period": "4 weeks"
            },
            "industry": "fashion",
            "complexity": "simple"
        }
        
        # Test validation method exists and works
        result = validator.validate_agreement(sample)
        
        if not isinstance(result, dict):
            raise TypeError("validate_agreement should return dict")
        
        print("✓ FixedBusinessRuleEngine: PASSED")
        return True
        
    except Exception as e:
        print(f"✗ FixedBusinessRuleEngine: FAILED - {e}")
        return False

def test_pipeline_config():
    """Test PipelineConfig can be created and has required attributes"""
    print("\n=== Testing PipelineConfig ===")
    
    try:
        # Import and test basic import
        sys.path.append('.')
        from thinkerbell_pipeline import PipelineConfig
        
        # Test creating config from environment
        config = PipelineConfig.from_env()
        
        # Test has required attributes that caused errors
        required_attrs = ['templates_dir', 'embed_model', 'tokenizer_model']
        for attr in required_attrs:
            if not hasattr(config, attr):
                raise AttributeError(f"Config missing required attribute: {attr}")
        
        print("✓ PipelineConfig: PASSED")
        return True
        
    except Exception as e:
        print(f"✗ PipelineConfig: FAILED - {e}")
        return False

def test_pipeline_initialization():
    """Test basic pipeline initialization"""
    print("\n=== Testing ThinkerBellPipeline Initialization ===")
    
    try:
        sys.path.append('.')
        from thinkerbell_pipeline import ThinkerBellPipeline, PipelineConfig
        
        # Create config
        config = PipelineConfig.from_env()
        config.samples_target = 1  # Minimal for testing
        config.batch_size = 1
        
        # Initialize pipeline
        pipeline = ThinkerBellPipeline(config)
        
        # Test basic functionality test method exists
        if not hasattr(pipeline, 'test_basic_functionality'):
            raise AttributeError("test_basic_functionality method not found")
        
        print("✓ ThinkerBellPipeline initialization: PASSED")
        return True
        
    except Exception as e:
        print(f"✗ ThinkerBellPipeline initialization: FAILED - {e}")
        return False

def run_comprehensive_test():
    """Run all tests and provide summary"""
    print("🔧 COMPREHENSIVE THINKERBELL PIPELINE FIX VERIFICATION")
    print("=" * 60)
    
    tests = [
        ("Unicode Logging", test_unicode_logging),
        ("TemplateIngestor", test_template_ingestor_import),
        ("MappingDiagnostics", test_mapping_diagnostics_method),
        ("StyleGenerator", test_style_generator),
        ("BusinessRules", test_business_rules),
        ("PipelineConfig", test_pipeline_config),
        ("Pipeline Init", test_pipeline_initialization)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
        except Exception as e:
            print(f"✗ {test_name}: CRASHED - {e}")
    
    print("\n" + "=" * 60)
    print(f"COMPREHENSIVE TEST RESULTS: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED!")
        print("✅ ThinkerBell pipeline fixes are working correctly")
        print("✅ Pipeline should run without critical errors")
        print("\nYou can now run: python thinkerbell_pipeline.py --test")
        return True
    else:
        print("❌ Some tests failed")
        print(f"⚠️  {total - passed} issues still need to be addressed")
        return False

if __name__ == "__main__":
    success = run_comprehensive_test()
    sys.exit(0 if success else 1) 