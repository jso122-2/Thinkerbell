#!/usr/bin/env python3
"""
Simple test script for ThinkerBell pipeline without emoji characters
"""

import sys
import os
import json
from pathlib import Path

def test_basic_imports():
    """Test that all required modules can be imported"""
    
    print("Testing basic imports...")
    
    try:
        from tb_dataset.style_generator import StyleGenerator
        print("✓ StyleGenerator imported")
        
        from tb_dataset.template_ingestor import TemplateIngestor
        print("✓ TemplateIngestor imported")
        
        from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
        print("✓ FixedBusinessRuleEngine imported")
        
        from tb_dataset.mapping_diagnostics import MappingDiagnostics
        print("✓ MappingDiagnostics imported")
        
        return True
        
    except Exception as e:
        print(f"✗ Import failed: {e}")
        return False

def test_style_generator():
    """Test StyleGenerator functionality"""
    
    print("\nTesting StyleGenerator...")
    
    try:
        from tb_dataset.style_generator import StyleGenerator
        
        sg = StyleGenerator()
        profiles = sg.style_profiles
        
        print(f"✓ StyleGenerator created with {len(profiles)} profiles")
        
        # Test profile selection
        profile = sg.get_style_profile("simple", "fashion")
        print(f"✓ Got profile: {profile['complexity']}/{profile['industry']}")
        
        # Test content classification
        style_name = sg.classify_content_style("This is about Cotton On fashion")
        print(f"✓ Classified content: {style_name}")
        
        return True
        
    except Exception as e:
        print(f"✗ StyleGenerator test failed: {e}")
        return False

def test_business_rules():
    """Test business rule validation"""
    
    print("\nTesting FixedBusinessRuleEngine...")
    
    try:
        from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
        
        engine = FixedBusinessRuleEngine()
        
        # Test sample data
        sample_data = {
            "fields": {
                "client": "Test Client",
                "fee": "$5,000",
                "deliverables": ["Instagram posts", "Stories"],
                "exclusivity_period": "4 weeks"
            },
            "industry": "fashion",
            "complexity": "simple"
        }
        
        result = engine.validate_sample(sample_data)
        print(f"✓ Validation result: {result}")
        
        return True
        
    except Exception as e:
        print(f"✗ Business rules test failed: {e}")
        return False

def test_directory_creation():
    """Test output directory creation"""
    
    print("\nTesting directory creation...")
    
    try:
        output_dir = Path("test_output")
        output_dir.mkdir(exist_ok=True)
        
        # Create subdirectories
        (output_dir / "samples").mkdir(exist_ok=True)
        (output_dir / "cache").mkdir(exist_ok=True)
        (output_dir / "metadata").mkdir(exist_ok=True)
        
        print(f"✓ Output directories created: {output_dir}")
        
        return True
        
    except Exception as e:
        print(f"✗ Directory creation failed: {e}")
        return False

def test_simple_generation():
    """Test minimal generation workflow"""
    
    print("\nTesting simple generation...")
    
    try:
        from tb_dataset.style_generator import StyleGenerator
        from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
        
        # Initialize components
        style_gen = StyleGenerator()
        validator = FixedBusinessRuleEngine()
        
        # Generate 3 simple samples
        samples = []
        
        for i in range(3):
            # Get random style profile
            profile = style_gen.get_style_profile()
            
            # Generate content from style
            content = style_gen.generate_content_from_style(profile)
            
            # Add required structure for validation
            sample = {
                "id": f"test_sample_{i:03d}",
                "fields": {
                    "client": content["client"],
                    "fee": f"${content['fee']:,}",
                    "deliverables": content["deliverables"],
                    "exclusivity_period": f"{content['exclusivity_weeks']} weeks"
                },
                "industry": content["industry"],
                "complexity": content["complexity"],
                "text": f"Influencer agreement with {content['client']} for {', '.join(content['deliverables'])}."
            }
            
            # Validate sample
            validation_result = validator.validate_sample(sample)
            sample["validation"] = validation_result
            
            samples.append(sample)
            print(f"✓ Generated sample {i+1}: {content['client']} ({content['industry']})")
        
        # Save samples
        output_file = Path("test_output") / "generated_samples.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(samples, f, indent=2, ensure_ascii=False)
        
        print(f"✓ Saved {len(samples)} samples to: {output_file}")
        
        return True
        
    except Exception as e:
        print(f"✗ Simple generation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all tests"""
    
    print("=" * 60)
    print("         SIMPLE THINKERBELL TEST")
    print("=" * 60)
    
    tests = [
        test_basic_imports,
        test_style_generator,
        test_business_rules,
        test_directory_creation,
        test_simple_generation
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"✗ Test {test.__name__} crashed: {e}")
    
    print(f"\n{'='*60}")
    print(f"RESULTS: {passed}/{total} tests passed")
    
    if passed == total:
        print("ALL TESTS PASSED - Your system is working!")
        return True
    else:
        print("Some tests failed - check errors above")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 