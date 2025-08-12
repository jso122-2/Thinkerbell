#!/usr/bin/env python3
"""
DEBUG PIPELINE FAILURE
======================

Investigate why the pipeline is failing with 'NoneType' object has no attribute 'title'
when the business rules engine works fine in isolation.
"""

import sys
import traceback

def debug_business_rules():
    """Test business rules in isolation"""
    print("🔍 TESTING BUSINESS RULES IN ISOLATION")
    print("=" * 50)
    
    try:
        from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
        engine = FixedBusinessRuleEngine()
        
        # Test without parameters
        content = engine.generate_agreement_content()
        print(f"✅ SUCCESS: Generated content")
        print(f"   Industry: {content['industry']}")
        print(f"   Client: {content['fields']['client']}")
        print(f"   Campaign: {content['fields']['campaign']}")
        
        # Test with None parameters explicitly
        content2 = engine.generate_agreement_content(industry=None, complexity=None)
        print(f"✅ SUCCESS: Generated content with None params")
        print(f"   Industry: {content2['industry']}")
        print(f"   Client: {content2['fields']['client']}")
        
        return True
        
    except Exception as e:
        print(f"❌ FAILED: Business rules error: {e}")
        traceback.print_exc()
        return False

def debug_pipeline_components():
    """Test pipeline components step by step"""
    print("\n🔍 TESTING PIPELINE COMPONENTS")
    print("=" * 50)
    
    try:
        # Import pipeline modules
        from thinkerbell_pipeline import Config, setup_logging
        from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
        from tb_dataset.style_generator import StyleGenerator
        
        # Create a minimal config
        print("📋 Creating minimal config...")
        config = Config()
        config.samples = 5
        config.output_dir = "debug_test"
        config.batch_size = 5
        
        print("📋 Setting up logging...")
        setup_logging(config)
        
        print("📋 Testing business rules component...")
        business_rules = FixedBusinessRuleEngine()
        content = business_rules.generate_agreement_content()
        print(f"✅ Business rules work: {content['industry']}")
        
        print("📋 Testing style generator component...")
        style_generator = StyleGenerator()
        print(f"✅ Style generator created")
        
        return True
        
    except Exception as e:
        print(f"❌ FAILED: Pipeline components error: {e}")
        traceback.print_exc()
        return False

def debug_full_pipeline():
    """Test the full pipeline initialization"""
    print("\n🔍 TESTING FULL PIPELINE INITIALIZATION")
    print("=" * 50)
    
    try:
        from thinkerbell_pipeline import Config, ThinkerBellPipeline
        
        # Create proper config
        config = Config()
        config.samples = 5
        config.output_dir = "debug_test"
        config.batch_size = 5
        config.embed_model = "sentence-transformers/all-MiniLM-L6-v2"
        config.tokenizer_model = "sentence-transformers/all-MiniLM-L6-v2"
        
        print("📋 Creating ThinkerBell pipeline...")
        pipeline = ThinkerBellPipeline(config)
        
        print("📋 Testing pipeline business rules...")
        content = pipeline.business_rules.generate_agreement_content()
        print(f"✅ Pipeline business rules work: {content['industry']}")
        
        return True
        
    except Exception as e:
        print(f"❌ FAILED: Full pipeline error: {e}")
        traceback.print_exc()
        return False

def debug_monkey_patches():
    """Check if there are any active monkey patches interfering"""
    print("\n🔍 CHECKING FOR MONKEY PATCH INTERFERENCE")
    print("=" * 50)
    
    try:
        from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
        
        # Check the actual method
        engine = FixedBusinessRuleEngine()
        method = engine.generate_agreement_content
        
        print(f"📋 Method type: {type(method)}")
        print(f"📋 Method name: {method.__name__}")
        print(f"📋 Method module: {method.__module__}")
        
        # Check if it's been patched
        if hasattr(method, '__wrapped__'):
            print(f"⚠️ Method has been wrapped/patched!")
            print(f"   Original: {method.__wrapped__}")
        else:
            print(f"✅ Method appears to be original")
        
        # Test the method directly
        result = method()
        print(f"✅ Direct method call works: {result['industry']}")
        
        return True
        
    except Exception as e:
        print(f"❌ FAILED: Monkey patch check error: {e}")
        traceback.print_exc()
        return False

def main():
    """Run all diagnostic tests"""
    
    print("🚨 THINKERBELL PIPELINE FAILURE DIAGNOSTIC")
    print("Investigating 'NoneType' object has no attribute 'title' error")
    print("=" * 70)
    
    # Run tests in order
    tests = [
        ("Business Rules Isolation", debug_business_rules),
        ("Pipeline Components", debug_pipeline_components),
        ("Full Pipeline", debug_full_pipeline),
        ("Monkey Patch Check", debug_monkey_patches)
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        try:
            results[test_name] = test_func()
        except Exception as e:
            print(f"\n💥 CRITICAL ERROR in {test_name}: {e}")
            results[test_name] = False
    
    print(f"\n📊 DIAGNOSTIC SUMMARY:")
    print("=" * 30)
    
    for test_name, passed in results.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"  {test_name}: {status}")
    
    # Analysis
    if all(results.values()):
        print(f"\n🎉 ALL TESTS PASSED!")
        print("   The issue may be in the specific pipeline execution flow.")
        print("   Recommend checking the actual generation loop.")
    else:
        failed_tests = [name for name, passed in results.items() if not passed]
        print(f"\n🚨 FAILED TESTS: {', '.join(failed_tests)}")
        print("   These components need investigation.")
    
    return all(results.values())

if __name__ == "__main__":
    main()
