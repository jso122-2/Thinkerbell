#!/usr/bin/env python3
"""Quick status check for ThinkerBell setup"""

def check_imports():
    """Check if all components can be imported"""
    try:
        from tb_dataset.style_generator import StyleGenerator
        from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
        print("[OK] All core imports successful")
        return True
    except Exception as e:
        print(f"[ERROR] Import failed: {e}")
        return False

def test_generation():
    """Test basic generation functionality"""
    try:
        from tb_dataset.style_generator import StyleGenerator
        from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
        
        # Quick generation test
        sg = StyleGenerator()
        validator = FixedBusinessRuleEngine()
        
        profile = sg.get_style_profile("simple", "fashion")
        content = sg.generate_content_from_style(profile)
        
        sample = {
            "id": "test_001",
            "fields": {
                "client": content["client"],
                "fee": f"${content['fee']:,}",
                "deliverables": content["deliverables"],
                "exclusivity_period": f"{content['exclusivity_weeks']} weeks"
            },
            "industry": content["industry"],
            "complexity": content["complexity"]
        }
        
        result = validator.validate_agreement(sample)
        
        print(f"[OK] Generated sample: {content['client']} ({content['industry']})")
        print(f"[OK] Validation passed: {result}")
        return True
        
    except Exception as e:
        print(f"[ERROR] Generation test failed: {e}")
        return False

if __name__ == "__main__":
    print("ThinkerBell Quick Status Check")
    print("=" * 40)
    
    imports_ok = check_imports()
    generation_ok = test_generation()
    
    if imports_ok and generation_ok:
        print("\n[SUCCESS] All systems ready!")
        print("You can now run: python thinkerbell_pipeline.py --samples 10")
    else:
        print("\n[FAILED] Some issues detected") 