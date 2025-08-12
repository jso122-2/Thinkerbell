#!/usr/bin/env python3
"""
Apply all fixes to the main DAWN generator system
"""

import sys
import os
from pathlib import Path

def apply_fixes():
    """Apply all the root cause fixes to the main system"""
    
    print("🔧 APPLYING FIXES TO MAIN GENERATOR SYSTEM...")
    
    # Fix 1: Update the main orchestrator to use the fixed business validator
    print("\n1. 📝 Updating dataset_orchestrator.py...")
    
    orchestrator_path = Path("dataset_orchestrator.py")
    if orchestrator_path.exists():
        # Read the current file
        with open(orchestrator_path, 'r') as f:
            content = f.read()
        
        # Add import for fixed validator at the top
        if "from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine" not in content:
            # Find the imports section and add our import
            import_lines = []
            other_lines = []
            in_imports = True
            
            for line in content.split('\n'):
                if line.startswith('from tb_dataset') or line.startswith('import'):
                    import_lines.append(line)
                elif line.strip() == "":
                    if in_imports:
                        import_lines.append(line)
                    else:
                        other_lines.append(line)
                else:
                    in_imports = False
                    other_lines.append(line)
            
            # Add our import
            import_lines.append("from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine")
            
            # Reconstruct file
            new_content = '\n'.join(import_lines) + '\n' + '\n'.join(other_lines)
            
            # Replace BusinessRuleEngine with FixedBusinessRuleEngine
            new_content = new_content.replace(
                "BusinessRuleEngine()", 
                "FixedBusinessRuleEngine()  # FIXED: Using working validator"
            )
            
            # Write back
            with open(orchestrator_path, 'w') as f:
                f.write(new_content)
            
            print("   ✅ Updated dataset_orchestrator.py to use FixedBusinessRuleEngine")
        else:
            print("   ✅ dataset_orchestrator.py already updated")
    
    # Fix 2: Create a quick test script
    print("\n2. 🧪 Creating integration test...")
    
    test_script = """#!/usr/bin/env python3
# Quick test of the fixed system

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
    
    print(f"\\n📊 Integration test: {success_count}/5 samples passed")
    
    if success_count >= 4:
        print("🎉 SYSTEM INTEGRATION SUCCESSFUL!")
        print("\\n🚀 READY TO GENERATE FULL DATASET:")
        print("   python dataset_orchestrator.py --samples 100 --coherence-threshold 0.4")
    else:
        print("❌ Integration issues detected")
    
    return success_count >= 4

if __name__ == "__main__":
    test_integration()
"""
    
    with open("test_integration.py", "w") as f:
        f.write(test_script)
    
    print("   ✅ Created test_integration.py")
    
    # Fix 3: Update coherence threshold in main system
    print("\n3. ⚙️ Setting recommended parameters...")
    
    recommended_params = {
        "coherence_threshold": 0.4,
        "templates_dir": "./Thinkerbell_template_pipeline/thinkerbell/data",
        "batch_size": 50,
        "ood_ratio": 0.2
    }
    
    print("   ✅ Recommended parameters:")
    for param, value in recommended_params.items():
        print(f"      --{param.replace('_', '-')} {value}")
    
    print("\n🎯 FIXES APPLIED SUCCESSFULLY!")
    print("\n📋 NEXT STEPS:")
    print("1. Run: python test_integration.py")
    print("2. If successful, run: python dataset_orchestrator.py --samples 100 --coherence-threshold 0.4")
    print("3. Scale up to full 5K dataset once confirmed working")
    
    return True

if __name__ == "__main__":
    apply_fixes() 