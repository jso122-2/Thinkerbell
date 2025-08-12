#!/usr/bin/env python3
"""Test the MappingDiagnostics get_summary() fix"""

from pathlib import Path
from tb_dataset.mapping_diagnostics import MappingDiagnostics

def test_mapping_diagnostics():
    """Test that MappingDiagnostics.get_summary() works correctly"""
    
    print("Testing MappingDiagnostics.get_summary() fix...")
    
    # Initialize MappingDiagnostics
    cache_dir = Path("./test_cache")
    md = MappingDiagnostics(cache_dir)
    
    # Test the get_summary method
    try:
        summary = md.get_summary()
        print("[OK] get_summary() method exists and works")
        
        # Check that it returns expected keys
        expected_keys = ['total_failures', 'session_stats', 'success_rate', 'timestamp']
        for key in expected_keys:
            if key in summary:
                print(f"[OK] Key '{key}' present in summary")
            else:
                print(f"[WARNING] Key '{key}' missing from summary")
        
        print(f"[INFO] Summary contains {len(summary)} keys")
        print(f"[INFO] Total mappings attempted: {summary.get('total_mappings_attempted', 0)}")
        print(f"[INFO] Success rate: {summary.get('success_rate', 0):.1f}%")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] get_summary() failed: {e}")
        return False

def test_pipeline_integration():
    """Test that the pipeline can call get_summary() without errors"""
    
    print("\nTesting pipeline integration...")
    
    try:
        # Simulate what the pipeline does
        cache_dir = Path("./thinkerbell_output/cache")
        cache_dir.mkdir(parents=True, exist_ok=True)
        
        md = MappingDiagnostics(cache_dir)
        
        # This is what the pipeline calls
        diagnostics_data = md.get_summary()
        
        print("[OK] Pipeline-style get_summary() call works")
        print(f"[INFO] Diagnostics data type: {type(diagnostics_data)}")
        print(f"[INFO] Data is JSON serializable: {isinstance(diagnostics_data, dict)}")
        
        # Test JSON serialization (what save_diagnostics does)
        import json
        json_str = json.dumps(diagnostics_data, indent=2)
        print("[OK] Diagnostics data is JSON serializable")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] Pipeline integration test failed: {e}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("    MAPPING DIAGNOSTICS get_summary() FIX TEST")
    print("=" * 60)
    
    test1_passed = test_mapping_diagnostics()
    test2_passed = test_pipeline_integration()
    
    print("\n" + "=" * 60)
    if test1_passed and test2_passed:
        print("[SUCCESS] All tests passed!")
        print("The MappingDiagnostics.get_summary() fix is working correctly.")
        print("The pipeline should no longer get AttributeError for get_summary().")
    else:
        print("[FAILED] Some tests failed")
    print("=" * 60) 