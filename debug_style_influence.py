# debug_style_influence.py
# Quick debug to see what's being passed to apply_style_influence

print("🔍 Debugging StyleGenerator apply_style_influence method...")

try:
    # Try to import and inspect the StyleGenerator
    from tb_dataset.style_generator import StyleGenerator
    
    # Create instance
    generator = StyleGenerator()
    
    # Check what methods exist
    methods = [method for method in dir(generator) if not method.startswith('_')]
    print(f"✅ StyleGenerator methods: {methods}")
    
    # Check if apply_style_influence exists
    if hasattr(generator, 'apply_style_influence'):
        print("✅ apply_style_influence method exists")
        
        # Try to call it with minimal data to see what fails
        test_sample = {}
        test_profile = {'complexity': 'simple', 'industry': 'fashion'}
        
        try:
            result = generator.apply_style_influence(test_sample, test_profile)
            print(f"✅ Method works with empty sample: {type(result)}")
        except Exception as e:
            print(f"❌ Method fails with empty sample: {e}")
            
        # Try with sample that has extracted_fields
        test_sample_with_fields = {'extracted_fields': {}}
        try:
            result = generator.apply_style_influence(test_sample_with_fields, test_profile)
            print(f"✅ Method works with extracted_fields: {type(result)}")
        except Exception as e:
            print(f"❌ Method fails with extracted_fields: {e}")
            
    else:
        print("❌ apply_style_influence method missing")
        
except ImportError as e:
    print(f"❌ Import failed: {e}")
except Exception as e:
    print(f"❌ Debug failed: {e}")

print("\n🔧 Next steps:")
print("1. If method missing → Use Cursor prompt to add it")
print("2. If method exists but failing → Use Cursor prompt to fix the KeyError")
print("3. Run: python thinkerbell_pipeline.py --samples 3") 