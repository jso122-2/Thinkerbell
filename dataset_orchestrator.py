#!/usr/bin/env python3
"""
Unified Style-Influenced Synthetic Dataset Generator

This script orchestrates the complete pipeline for generating synthetic datasets
that are influenced by real template styles while maintaining business logic
and semantic coherence.

Usage:
    python dataset_orchestrator.py --samples 1000 --batch-size 100 --ood-ratio 0.2
    python dataset_orchestrator.py --help

Example:
    # Generate 500 samples with template style influence
    python dataset_orchestrator.py --samples 500 --templates-dir ./tb_dataset/normalized_docs
    
    # Generate 1000 samples with custom OOD ratio and batch size
    python dataset_orchestrator.py --samples 1000 --batch-size 50 --ood-ratio 0.15
    
    # Generate with specific industry distribution
    python dataset_orchestrator.py --samples 800 --industry-dist "fashion:0.4,food:0.3,tech:0.2,home:0.1"
"""

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Any
import tempfile
import shutil

try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False
    # Fallback tqdm function
    def tqdm(iterable, *args, **kwargs):
        return iterable

# Add tb_dataset to path
sys.path.insert(0, str(Path(__file__).parent))

from tb_dataset import (
    DocumentIngester, TextCleaner, SmartChunker,
    SyntheticGenerator, BusinessRuleEngine, OODGenerator, SemanticSmoother
)
from tb_dataset.template_ingestor import TemplateIngestor, StyleProfile
from tb_dataset.style_influenced_generator import StyleInfluencedGenerator
from tb_dataset.utils import ensure_dir


def setup_logging(verbose: bool = False):
    """Setup logging configuration."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )


def setup_offline_environment():
    """Setup environment for offline operation."""
    import os
    
    # Set environment variables for offline mode
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_DATASETS_OFFLINE"] = "1"
    os.environ["HF_HUB_OFFLINE"] = "1"
    
    # Disable SSL verification for local models (if needed)
    os.environ["CURL_INSECURE"] = "1"
    
    logging.getLogger(__name__).info("Configured environment for offline operation")


class DatasetOrchestrator:
    """
    Orchestrates the complete style-influenced synthetic dataset generation pipeline.
    """
    
    def __init__(self,
                 templates_dir: Path,
                 output_dir: Path,
                 cache_dir: Optional[Path] = None,
                 offline_mode: bool = False,
                 with_preambles: bool = True,
                 min_coherence: float = 0.72,
                 max_rewrites: int = 2):
        """
        Initialize the dataset orchestrator.
        
        Args:
            templates_dir: Directory containing real template files
            output_dir: Directory for output dataset
            cache_dir: Directory for caching style profiles (optional)
            offline_mode: Force offline-only mode (no downloads)
            with_preambles: Whether to generate preambles for samples
            min_coherence: Minimum coherence threshold for preambles
            max_rewrites: Maximum preamble rewrite attempts
        """
        self.templates_dir = Path(templates_dir)
        self.output_dir = Path(output_dir)
        self.cache_dir = Path(cache_dir) if cache_dir else output_dir / 'cache'
        self.offline_mode = offline_mode
        self.with_preambles = with_preambles
        self.min_coherence = min_coherence
        self.max_rewrites = max_rewrites
        
        # Initialize components
        self.template_ingestor = None
        self.style_profiles = {}
        self.style_generator = None
        
        # Statistics
        self.stats = {
            'start_time': None,
            'end_time': None,
            'processing_time': 0,
            'templates_loaded': 0,
            'style_profiles_created': 0,
            'samples_generated': 0,
            'samples_failed': 0,
            'ood_samples': 0,
            'quality_metrics': {}
        }
        
        self.logger = logging.getLogger(__name__)
    
    def load_or_create_style_profiles(self, force_rebuild: bool = False) -> Dict[str, StyleProfile]:
        """
        Load existing style profiles or create new ones from templates.
        
        Args:
            force_rebuild: Force rebuilding profiles even if cached versions exist
            
        Returns:
            Dictionary mapping profile_id to StyleProfile
        """
        self.logger.info("Loading or creating style profiles...")
        
        # Check for cached profiles
        profiles_cache_dir = self.cache_dir / 'style_profiles'
        index_file = profiles_cache_dir / 'style_profiles_index.json'
        
        if not force_rebuild and index_file.exists():
            self.logger.info("Loading cached style profiles...")
            self.template_ingestor = TemplateIngestor(self.templates_dir, self.cache_dir)
            self.style_profiles = self.template_ingestor.load_style_profiles(profiles_cache_dir)
            
            if self.style_profiles:
                self.logger.info(f"Loaded {len(self.style_profiles)} cached style profiles")
                self.stats['style_profiles_created'] = len(self.style_profiles)
                return self.style_profiles
        
        # Create new style profiles
        self.logger.info("Creating new style profiles from templates...")
        
        # Initialize template ingestor with cache directory for diagnostics
        self.template_ingestor = TemplateIngestor(self.templates_dir, self.cache_dir)
        
        # Load templates
        templates = self.template_ingestor.load_all_templates()
        self.stats['templates_loaded'] = len(templates)
        
        if not templates:
            self.logger.warning("No templates found! Using default style profile.")
            # Create a minimal default profile
            default_profile = StyleProfile('default')
            default_profile.formality_score = 0.7
            default_profile.tone_markers = {'dominant_tone': 'formal', 'formal_count': 10, 'casual_count': 2}
            default_profile.template_count = 1
            self.style_profiles = {'default': default_profile}
        else:
            # Build style profiles
            self.style_profiles = self.template_ingestor.build_style_profiles(group_by='auto')
        
        self.stats['style_profiles_created'] = len(self.style_profiles)
        
        # Cache the profiles
        ensure_dir(profiles_cache_dir)
        self.template_ingestor.save_style_profiles(profiles_cache_dir)
        
        self.logger.info(f"Created and cached {len(self.style_profiles)} style profiles")
        
        return self.style_profiles
    
    def initialize_generator(self):
        """Initialize the style-influenced generator."""
        if not self.style_profiles:
            raise ValueError("Style profiles must be loaded before initializing generator")
        
        self.logger.info("Initializing style-influenced generator...")
        self.style_generator = StyleInfluencedGenerator(
            style_profiles=self.style_profiles,
            offline_mode=self.offline_mode,
            cache_dir=self.cache_dir,
            with_preambles=self.with_preambles,
            min_coherence=self.min_coherence,
            max_rewrites=self.max_rewrites
        )
        self.logger.info(f"Style-influenced generator ready (preambles: {'enabled' if self.with_preambles else 'disabled'})")
    
    def generate_dataset(self,
                        sample_count: int,
                        batch_size: int = 100,
                        ood_ratio: float = 0.2,
                        industry_distribution: Optional[Dict[str, float]] = None,
                        complexity_distribution: Optional[Dict[str, float]] = None,
                        coherence_threshold: float = 0.6) -> Dict[str, Any]:
        """
        Generate the complete dataset.
        
        Args:
            sample_count: Total number of samples to generate
            batch_size: Number of samples per batch directory
            ood_ratio: Ratio of OOD samples (0.0-1.0)
            industry_distribution: Industry distribution weights
            complexity_distribution: Complexity distribution weights
            coherence_threshold: Minimum coherence score to accept samples
            
        Returns:
            Generation statistics and metadata
        """
        self.logger.info(f"Starting dataset generation: {sample_count} samples")
        self.stats['start_time'] = time.time()
        
        # Ensure generator is initialized
        if not self.style_generator:
            self.initialize_generator()
        
        # Create output directories
        samples_dir = self.output_dir / 'samples'
        ensure_dir(samples_dir)
        
        # Generate samples in batches
        total_generated = 0
        total_failed = 0
        total_ood = 0
        quality_scores = []
        
        batch_num = 1
        remaining_samples = sample_count
        
        while remaining_samples > 0:
            current_batch_size = min(batch_size, remaining_samples)
            batch_dir = samples_dir / f'batch_{batch_num:03d}'
            ensure_dir(batch_dir)
            
            self.logger.info(f"Generating batch {batch_num}: {current_batch_size} samples")
            
            # Generate batch
            batch_samples = self.style_generator.generate_batch(
                sample_count=current_batch_size,
                ood_ratio=ood_ratio,
                industry_distribution=industry_distribution,
                complexity_distribution=complexity_distribution
            )
            
            # Filter by coherence and save samples with progress bar
            batch_generated = 0
            batch_failed = 0
            batch_ood = 0
            
            sample_progress = tqdm(batch_samples, desc=f"Processing batch {batch_num}", unit="sample") if TQDM_AVAILABLE else batch_samples
            
            for sample_idx, sample in enumerate(sample_progress):
                # Generate proper sample ID
                sample_id = f"sample_{(batch_num-1)*batch_size + sample_idx:06d}"
                
                # Check coherence threshold
                coherence = sample.get('validation', {}).get('semantic_coherence', 0)
                
                if coherence < coherence_threshold:
                    self.logger.debug(f"Sample {sample_id} rejected for low coherence: {coherence:.3f}")
                    batch_failed += 1
                    if TQDM_AVAILABLE:
                        sample_progress.set_description(f"Batch {batch_num}: {batch_generated} saved, {batch_failed} rejected")
                    continue
                
                # Validate all business rules
                validation = sample.get('validation', {})
                business_valid = validation.get('business_ok', False)
                temporal_valid = validation.get('temporal_ok', False)
                overall_valid = validation.get('overall_valid', False)
                
                # Only persist samples passing ALL validations as specified
                if not (business_valid and temporal_valid and overall_valid):
                    self.logger.debug(f"Sample {sample_id} rejected for validation failure: business={business_valid}, temporal={temporal_valid}, overall={overall_valid}")
                    batch_failed += 1
                    if TQDM_AVAILABLE:
                        sample_progress.set_description(f"Batch {batch_num}: {batch_generated} saved, {batch_failed} rejected")
                    continue
                
                # Format sample according to requirements
                formatted_sample = self._format_sample_output(sample, sample_id)
                
                # Generate filename: sample_XXX_[complexity]_[industry]_[doc_type].json
                classification = formatted_sample.get('classification', {})
                complexity = classification.get('complexity', 'medium')
                industry = classification.get('industry', 'other') 
                doc_type = classification.get('document_type', 'INFLUENCER_AGREEMENT')
                
                # Clean names for filename
                complexity_clean = complexity.lower().replace(' ', '_')
                industry_clean = industry.lower().replace(' ', '_')
                doc_type_clean = doc_type.replace('_', '').replace(' ', '').lower()
                
                sample_filename = f"{sample_id}_{complexity_clean}_{industry_clean}_{doc_type_clean}.json"
                sample_file = batch_dir / sample_filename
                
                # Save sample
                with open(sample_file, 'w', encoding='utf-8') as f:
                    json.dump(formatted_sample, f, ensure_ascii=False, indent=2)
                
                batch_generated += 1
                quality_scores.append(coherence)
                
                if sample.get('is_ood', False):
                    batch_ood += 1
                
                if TQDM_AVAILABLE:
                    sample_progress.set_description(f"Batch {batch_num}: {batch_generated} saved, {batch_failed} rejected")
            
            total_generated += batch_generated
            total_failed += batch_failed
            total_ood += batch_ood
            
            self.logger.info(f"Batch {batch_num} complete: {batch_generated} saved, {batch_failed} rejected")
            
            # Create batch metadata
            batch_metadata = {
                'batch_number': batch_num,
                'batch_size': current_batch_size,
                'samples_generated': batch_generated,
                'samples_failed': batch_failed,
                'ood_samples': batch_ood,
                'average_coherence': sum(quality_scores[-batch_generated:]) / max(batch_generated, 1),
                'style_profiles_used': list(self.style_profiles.keys())
            }
            
            metadata_file = batch_dir / 'batch_metadata.json'
            with open(metadata_file, 'w', encoding='utf-8') as f:
                json.dump(batch_metadata, f, ensure_ascii=False, indent=2)
            
            remaining_samples -= current_batch_size
            batch_num += 1
        
        # Update statistics
        self.stats['end_time'] = time.time()
        self.stats['processing_time'] = self.stats['end_time'] - self.stats['start_time']
        self.stats['samples_generated'] = total_generated
        self.stats['samples_failed'] = total_failed
        self.stats['ood_samples'] = total_ood
        
        if quality_scores:
            self.stats['quality_metrics'] = {
                'average_coherence': sum(quality_scores) / len(quality_scores),
                'min_coherence': min(quality_scores),
                'max_coherence': max(quality_scores),
                'coherence_threshold': coherence_threshold
            }
        
        self.logger.info(f"Dataset generation complete: {total_generated} samples in {self.stats['processing_time']:.2f}s")
        
        return self.stats
    
    def _format_sample_output(self, sample: Dict[str, Any], sample_id: str) -> Dict[str, Any]:
        """
        Format sample according to required output structure.
        
        Required format:
        - raw_input text
        - extracted_fields
        - classification + confidence_target
        - validation scores (semantic_coherence, business_logic, temporal_logic)
        - style_profile_used
        """
        # Extract data from sample
        raw_input = sample.get('raw_input', sample.get('text', ''))
        extracted_fields = sample.get('extracted_fields', sample.get('fields', {}))
        classification = sample.get('classification', {})
        validation = sample.get('validation', {})
        style_metadata = sample.get('style_metadata', {})
        
        # Build formatted sample
        formatted_sample = {
            "sample_id": sample_id,
            "raw_input": raw_input,
            "extracted_fields": extracted_fields,
            "classification": {
                "document_type": classification.get('document_type', 'INFLUENCER_AGREEMENT'),
                "complexity": classification.get('complexity', 'medium'),
                "industry": classification.get('industry', 'other'),
                "confidence_target": classification.get('confidence_target', 0.85)
            },
            "validation": {
                "semantic_coherence": validation.get('semantic_coherence', 0.0),
                "business_logic": validation.get('business_ok', False),
                "temporal_logic": validation.get('temporal_ok', False),
                "deliverable_unique": validation.get('deliverable_unique', True),
                "platform_aligned": validation.get('platform_aligned', True),
                "overall_valid": validation.get('overall_valid', False)
            },
            "style_profile_used": style_metadata.get('style_profile_id', 'default'),
            "generation_metadata": {
                "formality_score": style_metadata.get('formality_score', 0.5),
                "tone": style_metadata.get('tone', 'neutral'),
                "is_ood": sample.get('is_ood', False),
                "ood_type": sample.get('ood_type', None),
                "ood_subtype": sample.get('ood_subtype', None),
                "generation_timestamp": time.strftime('%Y-%m-%d %H:%M:%S')
            }
        }
        
        # Add detailed validation info if available
        if validation.get('business_details'):
            formatted_sample["validation"]["business_details"] = validation['business_details']
        if validation.get('temporal_details'):
            formatted_sample["validation"]["temporal_details"] = validation['temporal_details']
        if validation.get('deliverable_details'):
            formatted_sample["validation"]["deliverable_details"] = validation['deliverable_details']
        if validation.get('platform_details'):
            formatted_sample["validation"]["platform_details"] = validation['platform_details']
        
        return formatted_sample
    
    def save_dataset_metadata(self):
        """Save comprehensive dataset metadata."""
        metadata = {
            'generation_info': {
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                'templates_dir': str(self.templates_dir),
                'output_dir': str(self.output_dir),
                'generator_version': 'v1_style_influenced'
            },
            'style_profiles': {},
            'statistics': self.stats
        }
        
        # Add style profile information
        if self.style_profiles:
            for profile_id, profile in self.style_profiles.items():
                metadata['style_profiles'][profile_id] = {
                    'template_count': profile.template_count,
                    'formality_score': profile.formality_score,
                    'dominant_tone': profile.tone_markers.get('dominant_tone', 'unknown'),
                    'industry_indicators': list(profile.industry_indicators)[:10],
                    'phrase_count': len(profile.phrase_vocabulary)
                }
        
        # Add template ingestor summary if available
        if self.template_ingestor:
            summary = self.template_ingestor.get_profile_summary()
            metadata['template_analysis'] = summary
        
        # Save metadata
        metadata_file = self.output_dir / 'dataset_metadata.json'
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        
        self.logger.info(f"Saved dataset metadata to {metadata_file}")
    
    def generate_quality_report(self) -> Dict[str, Any]:
        """Generate a quality assessment report."""
        self.logger.info("Generating quality report...")
        
        samples_dir = self.output_dir / 'samples'
        if not samples_dir.exists():
            return {}
        
        # Analyze generated samples
        all_samples = []
        
        # Collect all sample files
        all_sample_files = []
        for batch_dir in samples_dir.glob('batch_*'):
            all_sample_files.extend(batch_dir.glob('*.json'))
        
        # Add progress bar for analysis
        analysis_progress = tqdm(all_sample_files, desc="Analyzing samples", unit="file") if TQDM_AVAILABLE else all_sample_files
        
        for sample_file in analysis_progress:
            try:
                with open(sample_file, 'r', encoding='utf-8') as f:
                    sample = json.load(f)
                all_samples.append(sample)
            except Exception as e:
                self.logger.warning(f"Failed to load sample {sample_file}: {e}")
        
        if not all_samples:
            return {}
        
        # Calculate quality metrics
        coherence_scores = []
        business_validation_count = 0
        temporal_validation_count = 0
        style_distribution = {}
        industry_distribution = {}
        complexity_distribution = {}
        ood_count = 0
        
        # Preamble analysis
        preamble_lengths = []
        preamble_token_counts = []
        preamble_coherence_scores = []
        samples_with_preambles = 0
        missing_field_violations = 0
        
        for sample in all_samples:
            validation = sample.get('validation', {})
            classification = sample.get('classification', {})
            style_meta = sample.get('style_metadata', {})
            
            # Coherence
            coherence = validation.get('semantic_coherence', 0)
            coherence_scores.append(coherence)
            
            # Business validation
            if validation.get('business_ok', False):
                business_validation_count += 1
            
            # Temporal validation
            if validation.get('temporal_ok', False):
                temporal_validation_count += 1
            
            # Style distribution
            style_profile = style_meta.get('style_profile_id', 'unknown')
            style_distribution[style_profile] = style_distribution.get(style_profile, 0) + 1
            
            # Industry distribution
            industry = classification.get('industry', 'unknown')
            industry_distribution[industry] = industry_distribution.get(industry, 0) + 1
            
            # Complexity distribution
            complexity = classification.get('complexity', 'unknown')
            complexity_distribution[complexity] = complexity_distribution.get(complexity, 0) + 1
            
            # OOD count
            if sample.get('is_ood', False):
                ood_count += 1
            
            # Preamble analysis
            raw_input = sample.get('raw_input', {})
            if 'text' in raw_input and raw_input['text']:
                samples_with_preambles += 1
                
                # Track preamble length and tokens
                preamble_text = raw_input['text']
                word_count = len(preamble_text.split())
                preamble_lengths.append(word_count)
                
                token_count = raw_input.get('token_count', 0)
                if token_count > 0:
                    preamble_token_counts.append(token_count)
                
                # Check for missing field violations (basic check)
                extracted_fields = sample.get('extracted_fields', {})
                required_fields = ['client', 'campaign', 'fee']
                missing_fields = [f for f in required_fields if not extracted_fields.get(f)]
                if missing_fields:
                    missing_field_violations += 1
        
        # Compile report
        total_samples = len(all_samples)
        
        quality_report = {
            'sample_analysis': {
                'total_samples': total_samples,
                'ood_samples': ood_count,
                'ood_ratio': ood_count / total_samples if total_samples > 0 else 0
            },
            'quality_scores': {
                'average_coherence': sum(coherence_scores) / len(coherence_scores) if coherence_scores else 0,
                'min_coherence': min(coherence_scores) if coherence_scores else 0,
                'max_coherence': max(coherence_scores) if coherence_scores else 0,
                'business_validation_rate': business_validation_count / total_samples if total_samples > 0 else 0,
                'temporal_validation_rate': temporal_validation_count / total_samples if total_samples > 0 else 0
            },
            'distributions': {
                'style_profiles': style_distribution,
                'industries': industry_distribution,
                'complexities': complexity_distribution
            },
            'eda_score_estimate': self._calculate_eda_score(coherence_scores, business_validation_count, 
                                                          temporal_validation_count, total_samples)
        }
        
        # Add preamble statistics if enabled
        if self.with_preambles and self.style_generator:
            preamble_stats = self.style_generator.get_preamble_stats()
            if preamble_stats:
                quality_report['preamble_analysis'] = {
                    'samples_with_preambles': samples_with_preambles,
                    'preamble_coverage_rate': samples_with_preambles / total_samples if total_samples > 0 else 0,
                    'missing_field_violations': missing_field_violations,
                    'missing_field_violation_rate': missing_field_violations / total_samples if total_samples > 0 else 0,
                    'preamble_length_stats': {
                        'mean': sum(preamble_lengths) / len(preamble_lengths) if preamble_lengths else 0,
                        'min': min(preamble_lengths) if preamble_lengths else 0,
                        'max': max(preamble_lengths) if preamble_lengths else 0,
                        'histogram': self._create_histogram(preamble_lengths, bins=5)
                    },
                    'token_count_stats': {
                        'mean': sum(preamble_token_counts) / len(preamble_token_counts) if preamble_token_counts else 0,
                        'min': min(preamble_token_counts) if preamble_token_counts else 0,
                        'max': max(preamble_token_counts) if preamble_token_counts else 0,
                        'histogram': self._create_histogram(preamble_token_counts, bins=5)
                    },
                    'generation_stats': preamble_stats.get('generation_stats', {}),
                    'quality_metrics': preamble_stats.get('quality_metrics', {})
                }
        
        
        # Save quality report
        report_file = self.output_dir / 'quality_report.json'
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(quality_report, f, ensure_ascii=False, indent=2)
        
        self.logger.info(f"Quality report saved to {report_file}")
        
        return quality_report
    
    def _calculate_eda_score(self, coherence_scores: List[float], 
                           business_valid: int, temporal_valid: int, total: int) -> float:
        """Calculate estimated EDA score (0-10 scale)."""
        if not coherence_scores or total == 0:
            return 0.0
        
        # Coherence component (0-4 points)
        avg_coherence = sum(coherence_scores) / len(coherence_scores)
        coherence_score = min(avg_coherence * 4, 4.0)
        
        # Business validation component (0-3 points)
        business_rate = business_valid / total
        business_score = business_rate * 3
        
        # Temporal validation component (0-2 points)
        temporal_rate = temporal_valid / total
        temporal_score = temporal_rate * 2
        
        # Distribution balance component (0-1 points)
        # Simple heuristic: if we have samples, assume reasonable distribution
        balance_score = 1.0 if total > 10 else total / 10
        
        total_score = coherence_score + business_score + temporal_score + balance_score
        return min(total_score, 10.0)
    
    def _create_histogram(self, values: List[float], bins: int = 5) -> Dict[str, int]:
        """Create a simple histogram for numeric values."""
        if not values:
            return {}
        
        min_val = min(values)
        max_val = max(values)
        
        if min_val == max_val:
            return {f"{min_val:.1f}": len(values)}
        
        bin_width = (max_val - min_val) / bins
        histogram = {}
        
        for i in range(bins):
            bin_start = min_val + i * bin_width
            bin_end = min_val + (i + 1) * bin_width
            
            if i == bins - 1:  # Last bin includes max value
                count = sum(1 for v in values if bin_start <= v <= bin_end)
            else:
                count = sum(1 for v in values if bin_start <= v < bin_end)
            
            bin_label = f"{bin_start:.1f}-{bin_end:.1f}"
            histogram[bin_label] = count
        
        return histogram
    
    def print_summary(self, quality_report: Optional[Dict[str, Any]] = None):
        """Print a summary of the generation process."""
        print("\n" + "🎯" * 20 + " GENERATION SUMMARY " + "🎯" * 20)
        
        # Basic statistics
        print(f"Templates processed: {self.stats['templates_loaded']}")
        print(f"Style profiles created: {self.stats['style_profiles_created']}")
        print(f"Samples generated: {self.stats['samples_generated']}")
        print(f"Samples failed: {self.stats['samples_failed']}")
        print(f"OOD samples: {self.stats['ood_samples']}")
        print(f"Processing time: {self.stats['processing_time']:.2f} seconds")
        
        # Quality metrics
        if self.stats.get('quality_metrics'):
            metrics = self.stats['quality_metrics']
            print(f"\nQuality Metrics:")
            print(f"  Average coherence: {metrics['average_coherence']:.3f}")
            print(f"  Coherence range: {metrics['min_coherence']:.3f} - {metrics['max_coherence']:.3f}")
        
        # EDA score
        if quality_report:
            eda_score = quality_report.get('eda_score_estimate', 0)
            print(f"  Estimated EDA score: {eda_score:.1f}/10.0")
            
            # Distribution summary
            distributions = quality_report.get('distributions', {})
            if distributions.get('style_profiles'):
                print(f"\nStyle Profile Usage:")
                for profile, count in distributions['style_profiles'].items():
                    print(f"  {profile}: {count} samples")
            
            # Preamble analysis summary
            preamble_analysis = quality_report.get('preamble_analysis')
            if preamble_analysis:
                print(f"\nPreamble Analysis:")
                print(f"  Samples with preambles: {preamble_analysis['samples_with_preambles']}")
                print(f"  Preamble coverage rate: {preamble_analysis['preamble_coverage_rate']:.1%}")
                print(f"  Missing field violations: {preamble_analysis['missing_field_violations']}")
                print(f"  Missing field violation rate: {preamble_analysis['missing_field_violation_rate']:.1%}")
                
                # Length stats
                length_stats = preamble_analysis.get('preamble_length_stats', {})
                if length_stats:
                    print(f"  Average preamble length: {length_stats['mean']:.1f} words")
                    print(f"  Length range: {length_stats['min']}-{length_stats['max']} words")
                
                # Token stats
                token_stats = preamble_analysis.get('token_count_stats', {})
                if token_stats:
                    print(f"  Average token count: {token_stats['mean']:.1f}")
                    print(f"  Token range: {token_stats['min']}-{token_stats['max']}")
                
                # Generation stats
                gen_stats = preamble_analysis.get('generation_stats', {})
                if gen_stats:
                    success_rate = gen_stats.get('success_rate', 0)
                    print(f"  Preamble generation success rate: {success_rate:.1%}")
                    
                    # Quality metrics
                    quality_metrics = preamble_analysis.get('quality_metrics', {})
                    if quality_metrics.get('coherence'):
                        coherence = quality_metrics['coherence']
                        print(f"  Preamble coherence mean/σ: {coherence['mean']:.3f}±{coherence['std']:.3f}")
        
        # Mapping diagnostics summary
        if hasattr(self, 'template_ingestor') and self.template_ingestor and hasattr(self.template_ingestor, 'mapping_diagnostics'):
            mapping_summary = self.template_ingestor.mapping_diagnostics.get_failure_summary()
            print(f"\nMapping Diagnostics:")
            print(f"  Template mapping success rate: {mapping_summary['success_rate']:.1f}%")
            print(f"  Total mapping failures: {mapping_summary['total_failures']}")
            
            if mapping_summary['total_failures'] > 0:
                print(f"  Unknown industries: {mapping_summary['failure_breakdown']['unknown_industries']}")
                print(f"  Unknown complexities: {mapping_summary['failure_breakdown']['unknown_complexities']}")
                print(f"  Profile selection failures: {mapping_summary['failure_breakdown']['profile_selection_failures']}")
        
        if hasattr(self, 'style_generator') and self.style_generator and hasattr(self.style_generator, 'mapping_diagnostics'):
            generator_summary = self.style_generator.mapping_diagnostics.get_failure_summary()
            if generator_summary['total_failures'] > 0:
                print(f"  Generation mapping issues: {generator_summary['total_failures']}")
                print(f"  Generation success rate: {generator_summary['success_rate']:.1f}%")
        
        print("🎯" * 66)


def parse_distribution(dist_str: str) -> Dict[str, float]:
    """Parse distribution string like 'fashion:0.4,food:0.3,tech:0.2,home:0.1'"""
    if not dist_str:
        return {}
    
    distribution = {}
    for item in dist_str.split(','):
        if ':' in item:
            key, value = item.split(':', 1)
            try:
                distribution[key.strip()] = float(value.strip())
            except ValueError:
                continue
    
    return distribution


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Unified Style-Influenced Synthetic Dataset Generator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    # Required arguments
    parser.add_argument(
        '--samples', type=int, required=True,
        help='Number of samples to generate'
    )
    
    # Optional arguments
    parser.add_argument(
        '--templates-dir', type=str, 
        default='./Thinkerbell_template_pipeline/thinkerbell/data',
        help='Directory containing real template files (default: ./Thinkerbell_template_pipeline/thinkerbell/data)'
    )
    parser.add_argument(
        '--output-dir', type=str,
        default='./synthetic_dataset',
        help='Output directory for generated dataset (default: ./synthetic_dataset)'
    )
    parser.add_argument(
        '--batch-size', type=int, default=100,
        help='Number of samples per batch directory (default: 100)'
    )
    parser.add_argument(
        '--ood-ratio', type=float, default=0.2,
        help='Ratio of OOD samples (default: 0.2)'
    )
    parser.add_argument(
        '--coherence-threshold', type=float, default=0.4,
        help='Minimum coherence score to accept samples (default: 0.4)'
    )
    parser.add_argument(
        '--industry-dist', type=str,
        help='Industry distribution as "industry:weight,..." (e.g., "fashion:0.4,food:0.3")'
    )
    parser.add_argument(
        '--complexity-dist', type=str,
        help='Complexity distribution as "complexity:weight,..." (e.g., "simple:0.5,medium:0.3")'
    )
    parser.add_argument(
        '--force-rebuild-profiles', action='store_true',
        help='Force rebuilding style profiles even if cached versions exist'
    )
    parser.add_argument(
        '--cache-dir', type=str,
        help='Directory for caching style profiles (default: output_dir/cache)'
    )
    parser.add_argument(
        '--verbose', '-v', action='store_true',
        help='Enable verbose logging'
    )
    parser.add_argument(
        '--quiet', '-q', action='store_true',
        help='Suppress non-essential output'
    )
    parser.add_argument(
        '--offline', action='store_true',
        help='Force offline mode (prevent model downloads)'
    )
    
    # Preamble generation options
    parser.add_argument(
        '--with-preambles', action='store_true', default=True,
        help='Generate preambles for samples (default: True)'
    )
    parser.add_argument(
        '--no-preambles', dest='with_preambles', action='store_false',
        help='Disable preamble generation'
    )
    parser.add_argument(
        '--min-coherence', type=float, default=0.72,
        help='Minimum coherence threshold for preambles (default: 0.72)'
    )
    parser.add_argument(
        '--max-rewrites', type=int, default=2,
        help='Maximum preamble rewrite attempts (default: 2)'
    )
    
    args = parser.parse_args()
    
    # Setup offline environment if requested or if no internet
    if args.offline:
        setup_offline_environment()
    
    # Setup logging
    setup_logging(args.verbose and not args.quiet)
    logger = logging.getLogger(__name__)
    
    # Try to setup offline mode automatically if connection fails
    try:
        import requests
        requests.get('https://huggingface.co', timeout=5)
    except:
        logger.warning("No internet connection detected, enabling offline mode")
        setup_offline_environment()
    
    # Validate arguments
    if args.samples <= 0:
        logger.error("Sample count must be positive")
        return 1
    
    if not (0.0 <= args.ood_ratio <= 1.0):
        logger.error("OOD ratio must be between 0.0 and 1.0")
        return 1
    
    # Parse distributions
    industry_dist = parse_distribution(args.industry_dist) if args.industry_dist else None
    complexity_dist = parse_distribution(args.complexity_dist) if args.complexity_dist else None
    
    # Validate distributions
    if industry_dist and abs(sum(industry_dist.values()) - 1.0) > 0.01:
        logger.warning("Industry distribution weights don't sum to 1.0, normalizing...")
        total = sum(industry_dist.values())
        industry_dist = {k: v/total for k, v in industry_dist.items()}
    
    if complexity_dist and abs(sum(complexity_dist.values()) - 1.0) > 0.01:
        logger.warning("Complexity distribution weights don't sum to 1.0, normalizing...")
        total = sum(complexity_dist.values())
        complexity_dist = {k: v/total for k, v in complexity_dist.items()}
    
    # Create orchestrator
    templates_dir = Path(args.templates_dir)
    output_dir = Path(args.output_dir)
    cache_dir = Path(args.cache_dir) if args.cache_dir else None
    
    orchestrator = DatasetOrchestrator(
        templates_dir=templates_dir,
        output_dir=output_dir,
        cache_dir=cache_dir,
        offline_mode=args.offline,
        with_preambles=args.with_preambles,
        min_coherence=args.min_coherence,
        max_rewrites=args.max_rewrites
    )
    
    try:
        if not args.quiet:
            print("🚀 Starting Unified Style-Influenced Dataset Generation")
            print(f"Templates: {templates_dir}")
            print(f"Output: {output_dir}")
            print(f"Samples: {args.samples}")
            print(f"Batch size: {args.batch_size}")
            print(f"OOD ratio: {args.ood_ratio}")
            print(f"Offline mode: {'✅ Enabled' if args.offline else '❌ Disabled'}")
            print(f"Preambles: {'✅ Enabled' if args.with_preambles else '❌ Disabled'}")
            if args.with_preambles:
                print(f"Min coherence: {args.min_coherence}")
                print(f"Max rewrites: {args.max_rewrites}")
        
        # Log model availability at startup
        from tb_dataset.utils import check_model_availability
        st_available = check_model_availability("all-MiniLM-L6-v2", "sentence_transformer")
        tok_available = check_model_availability("sentence-transformers/all-mpnet-base-v2", "tokenizer")
        
        if not args.quiet:
            print(f"SentenceTransformer availability: {'✅' if st_available else '❌'}")
            print(f"Tokenizer availability: {'✅' if tok_available else '❌'}")
            if not st_available or not tok_available:
                print("💡 Download models with: python -c \"from sentence_transformers import SentenceTransformer; from transformers import AutoTokenizer; SentenceTransformer('all-MiniLM-L6-v2'); AutoTokenizer.from_pretrained('sentence-transformers/all-mpnet-base-v2')\"")
        
        # Step 1: Load or create style profiles
        if not args.quiet:
            print("\n📋 Step 1: Loading/Creating Style Profiles")
        
        style_profiles = orchestrator.load_or_create_style_profiles(
            force_rebuild=args.force_rebuild_profiles
        )
        
        if not style_profiles:
            logger.error("Failed to load or create style profiles")
            return 1
        
        # Step 2: Generate dataset
        if not args.quiet:
            print("\n🎯 Step 2: Generating Style-Influenced Dataset")
        
        stats = orchestrator.generate_dataset(
            sample_count=args.samples,
            batch_size=args.batch_size,
            ood_ratio=args.ood_ratio,
            industry_distribution=industry_dist,
            complexity_distribution=complexity_dist,
            coherence_threshold=args.coherence_threshold
        )
        
        # Step 3: Save metadata and generate quality report
        if not args.quiet:
            print("\n📊 Step 3: Finalizing Dataset")
        
        orchestrator.save_dataset_metadata()
        quality_report = orchestrator.generate_quality_report()
        
        # Print summary
        if not args.quiet:
            orchestrator.print_summary(quality_report)
            
            # Success criteria check
            eda_score = quality_report.get('eda_score_estimate', 0)
            if eda_score >= 8.5:
                print(f"\n✅ SUCCESS: EDA score {eda_score:.1f}/10 meets target (≥8.5)")
            else:
                print(f"\n⚠️  WARNING: EDA score {eda_score:.1f}/10 below target (≥8.5)")
                print("Consider adjusting generation parameters or increasing coherence threshold")
        
        return 0
        
    except Exception as e:
        logger.error(f"Dataset generation failed: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main()) 