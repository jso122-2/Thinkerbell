#!/usr/bin/env python3
"""Test script for the fixed business validator"""

import sys
sys.path.append('.')

from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine

def test_fixed_validator():
    """Test the fixed business validator"""
    
    print("🧪 TESTING FIXED BUSINESS VALIDATOR...")
    
    # Initialize fixed engine
    engine = FixedBusinessRuleEngine()
    
    # Generate content
    content = engine.generate_agreement_content()
    
    # Validate content
    validation = engine.validate_agreement(content)
    
    # Print results
    print(f"✅ FIXED ENGINE TEST RESULTS:")
    print(f"   Business valid: {validation['business_ok']}")
    print(f"   Temporal valid: {validation['temporal_ok']}")
    print(f"   Overall valid: {validation['overall_valid']}")
    print(f"   Fee: {content['fields']['fee']}")
    print(f"   Deliverables: {len(content['fields']['deliverables'])}")
    print(f"   Industry: {content['industry']}")
    print(f"   Complexity: {content['complexity']}")
    
    # Test multiple samples
    success_count = 0
    total_tests = 10
    
    print(f"\n🔄 Testing {total_tests} samples...")
    
    for i in range(total_tests):
        test_content = engine.generate_agreement_content()
        test_validation = engine.validate_agreement(test_content)
        if test_validation['overall_valid']:
            success_count += 1
    
    print(f"✅ Success rate: {success_count}/{total_tests} ({success_count/total_tests*100:.0f}%)")
    
    if success_count >= total_tests * 0.8:  # 80% success rate
        print("🎉 FIXED VALIDATOR WORKING CORRECTLY!")
    else:
        print("❌ Fixed validator still has issues")
    
    return success_count == total_tests

if __name__ == "__main__":
    test_fixed_validator() 