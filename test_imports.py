"""
Test script to verify all imports work correctly.
"""

import sys
import os

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_imports():
    """Test all major imports."""
    try:
        print("Testing imports...")
        
        # Test main package import
        import thinkerbell
        print("✓ Main package imported successfully")
        
        # Test core components
        from thinkerbell.core import ThinkerbellFormatter, EnhancedThinkerbellFormatter, SemanticClassifier, TemplateManager
        print("✓ Core components imported successfully")
        
        # Test models
        from thinkerbell.models import ThinkerbellPipeline, SemanticThinkerbellPipeline
        print("✓ Models imported successfully")
        
        # Test utils
        from thinkerbell.utils import TextPreprocessor, SemanticSmoother, BusinessLogicValidator, TrainingDataPreparation
        print("✓ Utils imported successfully")
        
        # Test API
        from thinkerbell.api import SemanticBridge, BackendServer
        print("✓ API components imported successfully")
        
        # Test data
        from thinkerbell.data import SyntheticDatasetGenerator, BatchClassifierInspector
        print("✓ Data components imported successfully")
        
        # Test config
        from thinkerbell.config import Settings, FEE_LOGIC, INDUSTRY_COHERENCE, QUALITY_METRICS
        print("✓ Config imported successfully")
        
        # Test scripts
        from thinkerbell.scripts import generate_training_dataset, run_batch_inspector_demo
        print("✓ Scripts imported successfully")
        
        # Test tests
        from thinkerbell.tests import test_semantic_smoother, test_debug_format, test_semantic_diagnosis
        print("✓ Tests imported successfully")
        
        print("\n🎉 All imports successful! The package structure is working correctly.")
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

def test_basic_functionality():
    """Test basic functionality."""
    try:
        print("\nTesting basic functionality...")
        
        # Test settings
        from thinkerbell.config import Settings
        settings = Settings()
        print("✓ Settings initialized")
        
        # Test formatter
        from thinkerbell.core import ThinkerbellFormatter
        formatter = ThinkerbellFormatter()
        print("✓ Formatter initialized")
        
        # Test classifier
        from thinkerbell.core import SemanticClassifier
        classifier = SemanticClassifier()
        print("✓ Classifier initialized")
        
        # Test template manager
        from thinkerbell.core import TemplateManager
        template_manager = TemplateManager()
        print("✓ Template manager initialized")
        
        # Test pipeline
        from thinkerbell.models import ThinkerbellPipeline
        pipeline = ThinkerbellPipeline()
        print("✓ Pipeline initialized")
        
        print("🎉 Basic functionality tests passed!")
        return True
        
    except Exception as e:
        print(f"❌ Functionality test error: {e}")
        return False

if __name__ == "__main__":
    print("Testing Thinkerbell package structure...\n")
    
    imports_ok = test_imports()
    functionality_ok = test_basic_functionality()
    
    if imports_ok and functionality_ok:
        print("\n✅ All tests passed! The package is properly organized.")
        sys.exit(0)
    else:
        print("\n❌ Some tests failed. Please check the errors above.")
        sys.exit(1) 