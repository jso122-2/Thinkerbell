#!/usr/bin/env python3
"""
SIMPLE PIPELINE TEST
===================

Test the exact pipeline execution path to identify the failure point.
"""

def test_pipeline_config():
    """Test pipeline config creation"""
    print("🔍 Testing pipeline config...")
    
    try:
        from thinkerbell_pipeline import PipelineConfig
        
        # Test environment-based config (what the pipeline uses)
        print("📋 Creating config from environment...")
        config = PipelineConfig.from_env()
        print(f"✅ Config created successfully")
        print(f"   samples_target: {config.samples_target}")
        print(f"   output_dir: {config.output_dir}")
        print(f"   log_level: {getattr(config, 'log_level', 'NOT_SET')}")
        
        return config
        
    except Exception as e:
        print(f"❌ Config creation failed: {e}")
        import traceback
        traceback.print_exc()
        return None

def test_pipeline_init(config):
    """Test pipeline initialization with config"""
    print("\n🔍 Testing pipeline initialization...")
    
    try:
        from thinkerbell_pipeline import ThinkerBellPipeline
        
        print("📋 Creating ThinkerBell pipeline...")
        pipeline = ThinkerBellPipeline(config)
        print(f"✅ Pipeline created successfully")
        print(f"   business_rules: {type(pipeline.business_rules)}")
        print(f"   style_generator: {type(pipeline.style_generator)}")
        
        return pipeline
        
    except Exception as e:
        print(f"❌ Pipeline initialization failed: {e}")
        import traceback
        traceback.print_exc()
        return None

def test_sample_generation(pipeline):
    """Test single sample generation"""
    print("\n🔍 Testing sample generation...")
    
    try:
        # Test business rules directly
        print("📋 Testing business rules...")
        content = pipeline.business_rules.generate_agreement_content()
        print(f"✅ Business rules work: {content['industry']}")
        
        # Test the style profiles that the pipeline needs
        print("📋 Testing style profiles...")
        if hasattr(pipeline, 'style_profiles') and pipeline.style_profiles:
            print(f"✅ Style profiles available: {len(pipeline.style_profiles)}")
        else:
            print("⚠️ No style profiles found - this might be the issue!")
            
        return True
        
    except Exception as e:
        print(f"❌ Sample generation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run the simple pipeline test"""
    
    print("🧪 SIMPLE PIPELINE TEST")
    print("Diagnosing pipeline failure step by step")
    print("=" * 50)
    
    # Step 1: Test config
    config = test_pipeline_config()
    if not config:
        print("\n🚨 FAILURE: Cannot create config")
        return False
    
    # Step 2: Test pipeline init
    pipeline = test_pipeline_init(config)
    if not pipeline:
        print("\n🚨 FAILURE: Cannot initialize pipeline")
        return False
    
    # Step 3: Test sample generation
    success = test_sample_generation(pipeline)
    if not success:
        print("\n🚨 FAILURE: Cannot generate samples")
        return False
    
    print("\n🎉 ALL TESTS PASSED!")
    print("The pipeline components work individually.")
    print("The issue must be in the generation loop or batch processing.")
    
    return True

if __name__ == "__main__":
    main()
