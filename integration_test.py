#!/usr/bin/env python3
"""Integration test for all DAWN system fixes"""

import sys
sys.path.append('.')

from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine

def test_integration():
    print("🧪 TESTING INTEGRATED FIXES...")
    
    # Test fixed validator
    engine = FixedBusinessRuleEngine()
    
    # Generate and validate 5 samples
    success_count = 0
    for i in range(5):
        content = engine.generate_agreement_content()
        validation = engine.validate_agreement(content)
        
        if validation['overall_valid']:
            success_count += 1
            print(f"   ✅ Sample {i+1}: PASS - {content['fields']['fee']} ({content['industry']})")
        else:
            print(f"   ❌ Sample {i+1}: FAIL")
    
    print(f"\n📊 Integration test: {success_count}/5 samples passed")
    
    if success_count >= 4:
        print("🎉 SYSTEM INTEGRATION SUCCESSFUL!")
        print("\n🚀 READY TO GENERATE FULL DATASET:")
        print("   python dataset_orchestrator.py --samples 100 --coherence-threshold 0.4")
    else:
        print("❌ Integration issues detected")
    
    return success_count >= 4

if __name__ == "__main__":
    test_integration() 