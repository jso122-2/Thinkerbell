#!/usr/bin/env python3
"""
Offline Dataset Generation Script

This script runs the unified dataset generator in offline mode,
using only cached models and fallback tokenization when models
are unavailable.

Usage:
    python run_offline_generation.py
    python run_offline_generation.py --samples 100
"""

import sys
import os
import logging
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

def setup_offline_mode():
    """Configure environment for offline operation."""
    # Set offline environment variables
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_DATASETS_OFFLINE"] = "1"
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    
    print("🔌 Offline mode enabled - no model downloads")

def run_offline_generation(samples=10, output_dir="./offline_output"):
    """Run dataset generation in offline mode."""
    
    # Setup offline environment first
    setup_offline_mode()
    
    # Import after setting offline mode
    from dataset_orchestrator import DatasetOrchestrator
    
    print(f"🚀 Starting Offline Dataset Generation")
    print(f"📊 Samples: {samples}")
    print(f"📁 Output: {output_dir}")
    print(f"🔧 Mode: Offline (fallback tokenization)")
    
    try:
        # Create orchestrator
        orchestrator = DatasetOrchestrator(
            templates_dir=Path("./tb_dataset/normalized_docs"),
            output_dir=Path(output_dir),
            cache_dir=Path(output_dir) / "cache"
        )
        
        print("\n📋 Step 1: Loading Style Profiles (Offline)")
        style_profiles = orchestrator.load_or_create_style_profiles(force_rebuild=False)
        
        if not style_profiles:
            print("⚠️  No style profiles available, using defaults")
        else:
            print(f"✅ Loaded {len(style_profiles)} style profiles")
        
        print("\n🎯 Step 2: Generating Dataset (Offline Mode)")
        stats = orchestrator.generate_dataset(
            sample_count=samples,
            batch_size=min(samples, 10),  # Small batches for testing
            ood_ratio=0.3,  # Higher OOD ratio for testing
            coherence_threshold=0.1  # Lower threshold for offline mode
        )
        
        print("\n📊 Step 3: Saving Results")
        orchestrator.save_dataset_metadata()
        quality_report = orchestrator.generate_quality_report()
        
        print("\n✅ Generation Complete!")
        print(f"📈 Samples Generated: {stats['samples_generated']}")
        print(f"🚫 Samples Rejected: {stats['samples_failed']}")
        print(f"⏱️  Processing Time: {stats['processing_time']:.1f}s")
        
        if quality_report:
            eda_score = quality_report.get('eda_score_estimate', 0)
            print(f"🎯 EDA Score: {eda_score:.1f}/10.0")
        
        print(f"\n📁 Output saved to: {output_dir}")
        
        return True
        
    except Exception as e:
        print(f"❌ Generation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Offline Dataset Generation")
    parser.add_argument('--samples', type=int, default=10, help='Number of samples (default: 10)')
    parser.add_argument('--output-dir', type=str, default='./offline_output', help='Output directory')
    parser.add_argument('--verbose', action='store_true', help='Enable verbose logging')
    
    args = parser.parse_args()
    
    # Setup logging
    if args.verbose:
        logging.basicConfig(level=logging.DEBUG)
    else:
        logging.basicConfig(level=logging.WARNING)  # Suppress most logs for clean output
    
    print("=" * 60)
    print("🔌 OFFLINE DATASET GENERATION")
    print("=" * 60)
    print("This mode uses:")
    print("• Cached models only (no downloads)")
    print("• Fallback tokenization (word-based)")
    print("• Local style profiles")
    print("• Reduced validation thresholds")
    print("=" * 60)
    
    success = run_offline_generation(
        samples=args.samples,
        output_dir=args.output_dir
    )
    
    if success:
        print("\n🎉 Success! Check the output directory for generated samples.")
        return 0
    else:
        print("\n💥 Failed! Check the error messages above.")
        return 1

if __name__ == "__main__":
    sys.exit(main()) 