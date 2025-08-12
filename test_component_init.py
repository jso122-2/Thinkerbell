#!/usr/bin/env python3
"""
TEST COMPONENT INITIALIZATION
=============================

Test the exact component initialization that's failing in the pipeline.
"""

def test_component_initialization():
    """Test pipeline component initialization step by step"""
    print("🔧 TESTING COMPONENT INITIALIZATION")
    print("=" * 50)
    
    try:
        from thinkerbell_pipeline import ThinkerBellPipeline, PipelineConfig
        
        # Create config
        print("📋 Creating config...")
        config = PipelineConfig.from_env()
        config.samples_target = 5  # Small test
        
        # Create pipeline
        print("📋 Creating pipeline...")
        pipeline = ThinkerBellPipeline(config)
        
        print(f"Before init - business_rules: {pipeline.business_rules}")
        print(f"Before init - style_generator: {pipeline.style_generator}")
        
        # Setup environment
        print("📋 Setting up environment...")
        pipeline.setup_environment()
        
        # Initialize components manually
        print("📋 Initializing components...")
        pipeline.initialize_components()
        
        print(f"After init - business_rules: {type(pipeline.business_rules)}")
        print(f"After init - style_generator: {type(pipeline.style_generator)}")
        
        # Test business rules
        if pipeline.business_rules:
            content = pipeline.business_rules.generate_agreement_content()
            print(f"✅ Business rules work: {content['industry']}")
        else:
            print("❌ Business rules still None")
        
        return True
        
    except Exception as e:
        print(f"❌ Component initialization failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_full_run():
    """Test the full pipeline run to see where it fails"""
    print("\n🚀 TESTING FULL PIPELINE RUN")
    print("=" * 50)
    
    try:
        from thinkerbell_pipeline import ThinkerBellPipeline, PipelineConfig
        
        # Create config with minimal samples
        config = PipelineConfig.from_env()
        config.samples_target = 2  # Very small test
        config.output_dir = "test_run_output"
        
        # Create and run pipeline
        pipeline = ThinkerBellPipeline(config)
        
        print("📋 Starting pipeline run...")
        pipeline.run()
        
        print("✅ Pipeline completed successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Full pipeline run failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run the component initialization tests"""
    
    print("🧪 COMPONENT INITIALIZATION TEST")
    print("=" * 60)
    
    # Test component initialization
    init_success = test_component_initialization()
    
    if init_success:
        print("\n✅ Component initialization works!")
        
        # Test full run
        run_success = test_full_run()
        
        if run_success:
            print("\n🎉 FULL SUCCESS: Pipeline works completely!")
        else:
            print("\n⚠️ PARTIAL SUCCESS: Components work but full run fails")
    else:
        print("\n❌ INITIALIZATION FAILURE: Components don't initialize")
    
    return init_success

if __name__ == "__main__":
    main()
