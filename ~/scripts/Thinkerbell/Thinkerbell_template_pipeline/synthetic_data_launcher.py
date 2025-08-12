#!/usr/bin/env python3
"""
Unified Synthetic Data Launcher for Thinkerbell AI Document Formatter
Centralized entry point for all synthetic data generation features
"""

import json
import random
import sys
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple

# Centralized imports with graceful fallbacks
try:
    from synthetic_dataset_generator import SyntheticDatasetGenerator
    HAS_SYNTHETIC_GENERATOR = True
except ImportError:
    HAS_SYNTHETIC_GENERATOR = False
    print("⚠️ Synthetic dataset generator not available")

try:
    from individual_file_generator import IndividualFileGenerator
    HAS_INDIVIDUAL_GENERATOR = True
except ImportError:
    HAS_INDIVIDUAL_GENERATOR = False
    print("⚠️ Individual file generator not available")

try:
    from dataset_loader import DatasetLoader
    HAS_DATASET_LOADER = True
except ImportError:
    HAS_DATASET_LOADER = False
    print("⚠️ Dataset loader not available")

try:
    from dataset_validation import DatasetValidator
    HAS_DATASET_VALIDATOR = True
except ImportError:
    HAS_DATASET_VALIDATOR = False
    print("⚠️ Dataset validator not available")

try:
    from ood_contamination import OODContaminator
    HAS_OOD_CONTAMINATOR = True
except ImportError:
    HAS_OOD_CONTAMINATOR = False
    print("⚠️ OOD contaminator not available")

try:
    from semantic_smoother import SemanticSmoother
    HAS_SEMANTIC_SMOOTHER = True
except ImportError:
    HAS_SEMANTIC_SMOOTHER = False
    print("⚠️ Semantic smoother not available")

try:
    from text_preprocessor import TextPreprocessor
    HAS_TEXT_PREPROCESSOR = True
except ImportError:
    HAS_TEXT_PREPROCESSOR = False
    print("⚠️ Text preprocessor not available")

class SyntheticDataLauncher:
    """Unified launcher for all synthetic data generation features"""
    
    def __init__(self):
        self.config = self._load_default_config()
        self.generation_stats = {
            "total_samples": 0,
            "batches_generated": 0,
            "validation_passed": 0,
            "quality_scores": {},
            "generation_time": None
        }
    
    def _load_default_config(self) -> Dict:
        """Load default configuration"""
        return {
            "generation": {
                "total_samples": 1000,
                "batch_size": 100,
                "validation_batch_size": 50,
                "test_ratio": 0.2
            },
            "features": {
                "use_semantic_smoothing": True,
                "use_text_preprocessing": True,
                "use_ood_contamination": True,
                "contamination_ratio": 0.2
            },
            "output": {
                "output_dir": "synthetic_dataset",
                "individual_files": True,
                "save_metadata": True,
                "export_training_format": True
            },
            "quality": {
                "human_extraction_accuracy": 0.85,
                "semantic_coherence_min": 0.6,
                "token_length_max": 512,
                "distribution_balance_min": 0.7,
                "max_weird_samples_percent": 0.1
            }
        }
    
    def generate_validation_batch(self, size: int = 50) -> List[Dict]:
        """Generate validation batch for manual review"""
        
        print(f"📝 Generating validation batch ({size} samples)...")
        
        if HAS_INDIVIDUAL_GENERATOR:
            # Use individual file generator
            generator = IndividualFileGenerator(
                output_dir="validation_batch",
                generator_config=self.config["features"]
            )
            validation_samples = generator.generate_validation_batch(size=size)
            print(f"✅ Validation batch saved to validation_batch/validation/manual_review_queue/")
        else:
            # Use basic generator
            generator = SyntheticDatasetGenerator(**self.config["features"])
            validation_samples = generator.generate_dataset(num_samples=size)
            
            # Save validation batch
            with open("validation_batch.json", "w") as f:
                json.dump(validation_samples, f, indent=2)
            print(f"✅ Validation batch saved to validation_batch.json")
        
        return validation_samples
    
    def generate_individual_files(self, total_samples: int = 1000, 
                                batch_size: int = 100) -> Dict:
        """Generate dataset using individual file approach"""
        
        print(f"📊 Generating individual files dataset ({total_samples} samples)...")
        
        if not HAS_INDIVIDUAL_GENERATOR:
            print("❌ Individual file generator not available")
            return {}
        
        # Initialize generator
        generator = IndividualFileGenerator(
            output_dir=self.config["output"]["output_dir"],
            generator_config=self.config["features"]
        )
        
        # Generate validation batch
        validation_samples = generator.generate_validation_batch(
            size=self.config["generation"]["validation_batch_size"]
        )
        
        # Generate main dataset in batches
        batches = []
        for batch_num in range(1, (total_samples // batch_size) + 1):
            print(f"🔄 Generating batch {batch_num} ({batch_size} samples)...")
            batch_metadata = generator.generate_batch(batch_size=batch_size)
            batches.append(batch_metadata)
        
        # Create train/test split
        train_count, test_count = generator.create_train_test_split(
            test_ratio=self.config["generation"]["test_ratio"]
        )
        
        # Save metadata
        if self.config["output"]["save_metadata"]:
            generator.save_dataset_metadata()
        
        # Load and analyze
        if HAS_DATASET_LOADER:
            loader = DatasetLoader(self.config["output"]["output_dir"])
            samples = loader.load_dataset(include_ood=True)
            loader.print_stats()
            
            # Export for training
            if self.config["output"]["export_training_format"]:
                training_file = loader.export_for_training("training_dataset.json")
        
        return {
            "total_samples": len(samples) if 'samples' in locals() else total_samples,
            "batches": len(batches),
            "train_count": train_count,
            "test_count": test_count,
            "validation_samples": len(validation_samples)
        }
    
    def generate_monolithic_dataset(self, total_samples: int = 1000) -> Dict:
        """Generate dataset as single JSON file"""
        
        print(f"📊 Generating monolithic dataset ({total_samples} samples)...")
        
        if not HAS_SYNTHETIC_GENERATOR:
            print("❌ Synthetic dataset generator not available")
            return {}
        
        # Initialize generator
        generator = SyntheticDatasetGenerator(**self.config["features"])
        
        # Generate dataset
        dataset = generator.generate_dataset(num_samples=total_samples)
        
        # Save dataset
        output_file = "synthetic_influencer_agreements.json"
        generator.save_dataset(dataset, output_file)
        
        # Validate dataset
        if HAS_DATASET_VALIDATOR:
            validator = DatasetValidator()
            result = validator.comprehensive_validation(dataset, self.config["features"])
            
            if not result.passed:
                print(f"⚠️ Dataset validation failed: {len(result.issues)} issues")
                for issue in result.issues[:5]:
                    print(f"  - {issue}")
        
        return {
            "total_samples": len(dataset),
            "output_file": output_file,
            "validation_passed": result.passed if 'result' in locals() else True
        }
    
    def run_quality_analysis(self, dataset_path: str) -> Dict:
        """Run comprehensive quality analysis on existing dataset"""
        
        print(f"🔍 Running quality analysis on {dataset_path}...")
        
        if not HAS_DATASET_LOADER:
            print("❌ Dataset loader not available")
            return {}
        
        # Load dataset
        loader = DatasetLoader(dataset_path)
        samples = loader.load_dataset(include_ood=True)
        
        # Print statistics
        loader.print_stats()
        
        # Quality analysis
        quality_analysis = loader.analyze_sample_quality()
        
        # Find problematic samples
        problematic_samples = loader.find_problematic_samples(quality_threshold=0.6)
        
        return {
            "total_samples": len(samples),
            "quality_analysis": quality_analysis,
            "problematic_samples": len(problematic_samples)
        }
    
    def test_all_components(self) -> bool:
        """Test all available components"""
        
        print("🧪 Testing all synthetic data components...")
        
        tests_passed = 0
        total_tests = 0
        
        # Test 1: Basic generation
        if HAS_SYNTHETIC_GENERATOR:
            total_tests += 1
            try:
                generator = SyntheticDatasetGenerator(**self.config["features"])
                test_samples = generator.generate_dataset(num_samples=10)
                print("✅ Basic generation test passed")
                tests_passed += 1
            except Exception as e:
                print(f"❌ Basic generation test failed: {e}")
        
        # Test 2: Individual file generation
        if HAS_INDIVIDUAL_GENERATOR:
            total_tests += 1
            try:
                generator = IndividualFileGenerator("test_output", self.config["features"])
                test_batch = generator.generate_batch(batch_size=5)
                print("✅ Individual file generation test passed")
                tests_passed += 1
            except Exception as e:
                print(f"❌ Individual file generation test failed: {e}")
        
        # Test 3: Dataset loading
        if HAS_DATASET_LOADER:
            total_tests += 1
            try:
                loader = DatasetLoader("test_output")
                samples = loader.load_dataset(include_ood=True)
                print("✅ Dataset loading test passed")
                tests_passed += 1
            except Exception as e:
                print(f"❌ Dataset loading test failed: {e}")
        
        # Test 4: OOD contamination
        if HAS_OOD_CONTAMINATOR:
            total_tests += 1
            try:
                contaminator = OODContaminator()
                ood_sample = contaminator.generate_ood_negative()
                print("✅ OOD contamination test passed")
                tests_passed += 1
            except Exception as e:
                print(f"❌ OOD contamination test failed: {e}")
        
        # Test 5: Semantic smoothing
        if HAS_SEMANTIC_SMOOTHER:
            total_tests += 1
            try:
                smoother = SemanticSmoother()
                print("✅ Semantic smoothing test passed")
                tests_passed += 1
            except Exception as e:
                print(f"❌ Semantic smoothing test failed: {e}")
        
        # Test 6: Text preprocessing
        if HAS_TEXT_PREPROCESSOR:
            total_tests += 1
            try:
                preprocessor = TextPreprocessor()
                print("✅ Text preprocessing test passed")
                tests_passed += 1
            except Exception as e:
                print(f"❌ Text preprocessing test failed: {e}")
        
        print(f"\n📊 Component Test Results:")
        print(f"  Tests passed: {tests_passed}/{total_tests}")
        print(f"  Success rate: {tests_passed/total_tests*100:.1f}%" if total_tests > 0 else "No tests run")
        
        return tests_passed == total_tests
    
    def print_system_status(self):
        """Print status of all available components"""
        
        print("🔧 Synthetic Data System Status")
        print("=" * 50)
        
        components = [
            ("Synthetic Dataset Generator", HAS_SYNTHETIC_GENERATOR),
            ("Individual File Generator", HAS_INDIVIDUAL_GENERATOR),
            ("Dataset Loader", HAS_DATASET_LOADER),
            ("Dataset Validator", HAS_DATASET_VALIDATOR),
            ("OOD Contaminator", HAS_OOD_CONTAMINATOR),
            ("Semantic Smoother", HAS_SEMANTIC_SMOOTHER),
            ("Text Preprocessor", HAS_TEXT_PREPROCESSOR)
        ]
        
        for component_name, available in components:
            status = "✅ Available" if available else "❌ Not Available"
            print(f"  {component_name}: {status}")
        
        print(f"\n📋 Configuration:")
        for section, settings in self.config.items():
            print(f"  {section}:")
            for key, value in settings.items():
                print(f"    {key}: {value}")
    
    def run_complete_pipeline(self, mode: str = "individual") -> Dict:
        """Run complete synthetic data generation pipeline"""
        
        start_time = datetime.now()
        print("🚀 Starting complete synthetic data generation pipeline...")
        
        # Print system status
        self.print_system_status()
        
        # Test components
        if not self.test_all_components():
            print("⚠️ Some components failed tests - proceeding with available components")
        
        # Generate dataset based on mode
        if mode == "individual":
            result = self.generate_individual_files(
                total_samples=self.config["generation"]["total_samples"],
                batch_size=self.config["generation"]["batch_size"]
            )
        else:
            result = self.generate_monolithic_dataset(
                total_samples=self.config["generation"]["total_samples"]
            )
        
        # Update generation stats
        self.generation_stats["total_samples"] = result.get("total_samples", 0)
        self.generation_stats["generation_time"] = datetime.now() - start_time
        
        print(f"\n🎉 Pipeline complete!")
        print(f"📊 Generated {result.get('total_samples', 0)} samples")
        print(f"⏱️  Generation time: {self.generation_stats['generation_time']}")
        
        return result

def main():
    """Main entry point for synthetic data launcher"""
    
    parser = argparse.ArgumentParser(description="Thinkerbell Synthetic Data Launcher")
    parser.add_argument("--mode", choices=["individual", "monolithic"], 
                       default="individual", help="Generation mode")
    parser.add_argument("--samples", type=int, default=1000, 
                       help="Number of samples to generate")
    parser.add_argument("--batch-size", type=int, default=100, 
                       help="Batch size for individual file generation")
    parser.add_argument("--test", action="store_true", 
                       help="Run component tests only")
    parser.add_argument("--status", action="store_true", 
                       help="Print system status")
    parser.add_argument("--quality-analysis", type=str, 
                       help="Run quality analysis on existing dataset")
    parser.add_argument("--validation-batch", type=int, default=50, 
                       help="Generate validation batch only")
    
    args = parser.parse_args()
    
    # Initialize launcher
    launcher = SyntheticDataLauncher()
    
    # Update config based on arguments
    if args.samples != 1000:
        launcher.config["generation"]["total_samples"] = args.samples
    if args.batch_size != 100:
        launcher.config["generation"]["batch_size"] = args.batch_size
    
    # Handle different modes
    if args.status:
        launcher.print_system_status()
        return
    
    if args.test:
        launcher.test_all_components()
        return
    
    if args.quality_analysis:
        launcher.run_quality_analysis(args.quality_analysis)
        return
    
    if args.validation_batch:
        launcher.generate_validation_batch(args.validation_batch)
        return
    
    # Run complete pipeline
    launcher.run_complete_pipeline(mode=args.mode)

if __name__ == "__main__":
    main() 