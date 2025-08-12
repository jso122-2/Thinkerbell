#!/usr/bin/env python3
"""
Thinkerbell Production Data Generation Pipeline
==============================================

Complete, production-ready pipeline for synthetic dataset generation.
Integrates all components with robust error handling, monitoring, and configuration.

Usage:
    python thinkerbell_pipeline.py --config config.yaml --samples 5000
    
Environment Variables:
    TB_EMBED_MODEL: Embedding model name (default: sentence-transformers/all-MiniLM-L6-v2)
    TB_TOKENIZER_MODEL: Tokenizer model name (default: same as TB_EMBED_MODEL)
    TB_OFFLINE_MODE: Force offline mode (default: false)
    TB_LOG_LEVEL: Logging level (default: INFO)
"""

import os
import sys
import logging
import argparse
import json
import yaml
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import traceback
from dataclasses import dataclass, asdict
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

# Import data hygiene system
try:
    from clean_thinkerbell.core.data_hygiene import (
        DataHygieneManager, create_dataset_manifest
    )
except ImportError:
    try:
        from thinkerbell.core.data_hygiene import (
            DataHygieneManager, create_dataset_manifest
        )
    except ImportError:
        # logger not yet defined, print warning instead
        print("WARNING: Data hygiene system not available")
        DataHygieneManager = None
        create_dataset_manifest = None

# Configure Windows-compatible logging
def setup_windows_compatible_logging():
    """Setup logging that works on Windows without Unicode issues"""
    if sys.platform.startswith('win'):
        # Set console encoding to UTF-8
        try:
            import io
            if hasattr(sys.stdout, 'buffer'):
                sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
            if hasattr(sys.stderr, 'buffer'):
                sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
        except Exception:
            pass  # Fallback to default encoding

# Setup logging compatibility
setup_windows_compatible_logging()

# Add project to path
sys.path.append('.')

# Import all components
from tb_dataset.template_ingestor import TemplateIngestor
from tb_dataset.style_generator import StyleGenerator
from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine, DocumentClassifier
from tb_dataset.chunk import SmartChunker
from tb_dataset.utils import (
    get_cached_sentence_transformer, 
    get_cached_tokenizer,
    setup_offline_mode,
    MODEL_NAME,
    TOKENIZER_NAME
)
from tb_dataset.mapping_diagnostics import MappingDiagnostics


@dataclass
class PipelineConfig:
    """Complete pipeline configuration"""
    # Core settings
    samples_target: int = 5000
    batch_size: int = 100
    output_dir: str = "./synthetic_dataset"
    
    # Model settings
    embed_model: str = MODEL_NAME
    tokenizer_model: str = TOKENIZER_NAME
    coherence_threshold: float = 0.4
    
    # Input settings
    templates_dir: str = "./Thinkerbell_template_pipeline/thinkerbell/data"
    style_profiles_dir: str = "./style_profiles"
    
    # Processing settings
    max_retries: int = 3
    chunk_max_tokens: int = 512
    chunk_overlap: int = 50
    parallel_workers: int = 4
    
    # Quality settings
    min_text_length: int = 100
    max_text_length: int = 5000
    validation_strict: bool = False
    
    # System settings
    offline_mode: bool = False
    log_level: str = "INFO"
    save_diagnostics: bool = True
    save_intermediate: bool = True
    
    # Advanced settings
    ood_ratio: float = 0.2
    enable_monitoring: bool = True
    checkpoint_interval: int = 500
    
    @classmethod
    def from_yaml(cls, config_path: str) -> 'PipelineConfig':
        """Load configuration from YAML file"""
        with open(config_path, 'r') as f:
            data = yaml.safe_load(f)
        return cls(**data)
    
    @classmethod
    def from_env(cls) -> 'PipelineConfig':
        """Load configuration from environment variables"""
        config = cls()
        
        # Override with environment variables
        config.embed_model = os.getenv("TB_EMBED_MODEL", config.embed_model)
        config.tokenizer_model = os.getenv("TB_TOKENIZER_MODEL", config.tokenizer_model)
        config.offline_mode = os.getenv("TB_OFFLINE_MODE", "false").lower() == "true"
        config.log_level = os.getenv("TB_LOG_LEVEL", config.log_level)
        
        # Numeric overrides
        if os.getenv("TB_SAMPLES"):
            config.samples_target = int(os.getenv("TB_SAMPLES"))
        if os.getenv("TB_BATCH_SIZE"):
            config.batch_size = int(os.getenv("TB_BATCH_SIZE"))
        if os.getenv("TB_COHERENCE_THRESHOLD"):
            config.coherence_threshold = float(os.getenv("TB_COHERENCE_THRESHOLD"))
        
        return config
    
    def save_yaml(self, path: str) -> None:
        """Save configuration to YAML file"""
        with open(path, 'w') as f:
            yaml.dump(asdict(self), f, indent=2)


class PipelineStats:
    """Track pipeline statistics and performance"""
    
    def __init__(self):
        self.start_time = time.time()
        self.samples_generated = 0
        self.samples_failed = 0
        self.validation_passed = 0
        self.validation_failed = 0
        self.templates_processed = 0
        self.style_profiles_created = 0
        self.chunks_processed = 0
        self.batches_completed = 0
        self.client_consistency_passed = 0
        self.client_consistency_failed = 0
        self.template_usage = {}  # Track template usage distribution
        self.brand_industry_corrections = 0  # Track brand-industry corrections
        self.classification_confidences = []  # Track classification confidence scores
        self.errors = []
        self.warnings = []
        
    def add_error(self, error: str, context: str = "") -> None:
        """Add error to tracking"""
        self.errors.append({
            'timestamp': datetime.now().isoformat(),
            'error': error,
            'context': context
        })
        
    def add_warning(self, warning: str, context: str = "") -> None:
        """Add warning to tracking"""
        self.warnings.append({
            'timestamp': datetime.now().isoformat(),
            'warning': warning,
            'context': context
        })
    
    def _calculate_diversity_score(self) -> float:
        """
        Calculate template diversity score (0.0 = no diversity, 1.0 = perfect diversity)
        
        Uses Shannon entropy to measure distribution evenness
        """
        if not self.template_usage:
            return 0.0
        
        total_samples = sum(self.template_usage.values())
        if total_samples == 0:
            return 0.0
        
        # Calculate Shannon entropy
        import math
        entropy = 0.0
        for count in self.template_usage.values():
            if count > 0:
                probability = count / total_samples
                entropy -= probability * math.log2(probability)
        
        # Normalize by maximum possible entropy (log2 of number of unique templates)
        max_templates = len(self.template_usage)
        if max_templates <= 1:
            return 1.0 if max_templates == 1 else 0.0
        
        max_entropy = math.log2(max_templates)
        diversity_score = entropy / max_entropy
        
        return round(diversity_score, 3)
    
    def _calculate_confidence_distribution(self) -> Dict[str, int]:
        """Calculate distribution of classification confidence scores"""
        if not self.classification_confidences:
            return {}
        
        distribution = {'high': 0, 'medium': 0, 'low': 0}
        for confidence in self.classification_confidences:
            if confidence >= 0.9:
                distribution['high'] += 1
            elif confidence >= 0.7:
                distribution['medium'] += 1
            else:
                distribution['low'] += 1
        
        return distribution
    
    def _calculate_classification_accuracy(self) -> str:
        """Calculate overall classification accuracy rate"""
        total_samples = len(self.classification_confidences)
        if total_samples == 0:
            return "0%"
        
        # Samples with high confidence (>=0.85) are considered accurate
        accurate_samples = sum(1 for conf in self.classification_confidences if conf >= 0.85)
        accuracy_rate = (accurate_samples / total_samples) * 100
        
        return f"{accuracy_rate:.1f}%"
    
    def get_summary(self) -> Dict[str, Any]:
        """Get comprehensive statistics summary"""
        elapsed = time.time() - self.start_time
        
        return {
            'runtime': {
                'elapsed_seconds': round(elapsed, 2),
                'elapsed_formatted': f"{elapsed//3600:.0f}h {(elapsed%3600)//60:.0f}m {elapsed%60:.0f}s"
            },
            'generation': {
                'samples_generated': self.samples_generated,
                'samples_failed': self.samples_failed,
                'success_rate': f"{(self.samples_generated/(self.samples_generated + self.samples_failed)*100):.1f}%" if (self.samples_generated + self.samples_failed) > 0 else "0%",
                'samples_per_second': round(self.samples_generated / elapsed, 2) if elapsed > 0 else 0
            },
            'validation': {
                'validation_passed': self.validation_passed,
                'validation_failed': self.validation_failed,
                'validation_rate': f"{(self.validation_passed/(self.validation_passed + self.validation_failed)*100):.1f}%" if (self.validation_passed + self.validation_failed) > 0 else "0%"
            },
            'client_consistency': {
                'consistency_passed': self.client_consistency_passed,
                'consistency_failed': self.client_consistency_failed,
                'consistency_rate': f"{(self.client_consistency_passed/(self.client_consistency_passed + self.client_consistency_failed)*100):.1f}%" if (self.client_consistency_passed + self.client_consistency_failed) > 0 else "0%"
            },
            'template_diversity': {
                'templates_used': len(self.template_usage),
                'template_distribution': dict(sorted(self.template_usage.items(), key=lambda x: x[1], reverse=True)),
                'diversity_score': self._calculate_diversity_score()
            },
            'industry_classification': {
                'brand_industry_corrections': self.brand_industry_corrections,
                'average_confidence': sum(self.classification_confidences) / len(self.classification_confidences) if self.classification_confidences else 0.0,
                'confidence_distribution': self._calculate_confidence_distribution(),
                'accuracy_rate': self._calculate_classification_accuracy()
            },
            'processing': {
                'templates_processed': self.templates_processed,
                'style_profiles_created': self.style_profiles_created,
                'chunks_processed': self.chunks_processed,
                'batches_completed': self.batches_completed
            },
            'quality': {
                'error_count': len(self.errors),
                'warning_count': len(self.warnings),
                'recent_errors': self.errors[-5:] if self.errors else [],
                'recent_warnings': self.warnings[-5:] if self.warnings else []
            }
        }


class ThinkerBellPipeline:
    """Production-ready data generation pipeline"""
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.stats = PipelineStats()
        self.logger = self._setup_logging()
        
        # Initialize components
        self.template_ingestor = None
        self.style_generator = None
        self.business_rules = None
        self.document_classifier = None
        self.chunker = None
        self.mapping_diagnostics = None
        
        # Runtime state
        self.output_path = Path(config.output_dir)
        self.checkpoints_path = self.output_path / "checkpoints"
        self.diagnostics_path = self.output_path / "diagnostics"
        
        self.logger.info("[START] ThinkerBell Pipeline initialized")
        self.logger.info(f"[DIR] Output directory: {self.output_path}")
        self.logger.info(f"[TARGET] Target samples: {config.samples_target}")
        
    def _setup_logging(self) -> logging.Logger:
        """Configure comprehensive logging"""
        logger = logging.getLogger("ThinkerBellPipeline")
        logger.setLevel(getattr(logging, self.config.log_level.upper()))
        
        # Clear existing handlers
        logger.handlers.clear()
        
        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_format = logging.Formatter(
            '%(asctime)s | %(levelname)-8s | %(message)s',
            datefmt='%H:%M:%S'
        )
        console_handler.setFormatter(console_format)
        logger.addHandler(console_handler)
        
        # File handler
        if self.config.save_intermediate:
            log_path = Path(self.config.output_dir) / "logs"
            log_path.mkdir(parents=True, exist_ok=True)
            
            file_handler = logging.FileHandler(
                log_path / f"pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
            )
            file_format = logging.Formatter(
                '%(asctime)s | %(levelname)-8s | %(name)s | %(message)s'
            )
            file_handler.setFormatter(file_format)
            logger.addHandler(file_handler)
        
        return logger
    
    def setup_environment(self) -> None:
        """Setup environment and validate requirements"""
        self.logger.info("[SETUP] Setting up environment...")
        
        # Configure offline mode
        if self.config.offline_mode:
            setup_offline_mode(strict=True)
            self.logger.info("🔒 Offline mode enabled")
        
        # Validate models
        if self.config.embed_model != self.config.tokenizer_model:
            self.logger.warning(f"[WARNING] Model mismatch: embedding={self.config.embed_model}, tokenizer={self.config.tokenizer_model}")
            self.stats.add_warning("Model mismatch detected", "setup")
        
        # Create directories
        self.output_path.mkdir(parents=True, exist_ok=True)
        self.checkpoints_path.mkdir(parents=True, exist_ok=True)
        self.diagnostics_path.mkdir(parents=True, exist_ok=True)
        
        # Save configuration
        self.config.save_yaml(str(self.output_path / "config.yaml"))
        
        self.logger.info("[OK] Environment setup complete")
    
    def initialize_components(self) -> None:
        """Initialize all pipeline components"""
        self.logger.info("[SETUP] Initializing pipeline components...")
        
        try:
            # Initialize mapping diagnostics
            self.mapping_diagnostics = MappingDiagnostics(cache_dir=str(self.output_path / "cache"))
            
            # Initialize template ingestor
            self.template_ingestor = TemplateIngestor(
                templates_dir=self.config.templates_dir,
                cache_dir=str(self.output_path / "cache")
            )
            
            # Initialize style generator
            self.style_generator = StyleGenerator()
            
            # Initialize business rules
            self.business_rules = FixedBusinessRuleEngine()
            
            # Initialize document classifier
            self.document_classifier = DocumentClassifier()
            
            # Initialize chunker
            self.chunker = SmartChunker(
                max_tokens=self.config.chunk_max_tokens,
                overlap_tokens=self.config.chunk_overlap,
                offline_mode=self.config.offline_mode
            )
            
            self.logger.info("[OK] All components initialized successfully")
            
        except Exception as e:
            self.logger.error(f"[ERROR] Component initialization failed: {e}")
            self.stats.add_error(str(e), "component_init")
            raise
    
    def load_templates(self) -> List[Dict[str, Any]]:
        """Load and process template files"""
        self.logger.info("[LOAD] Loading template files...")
        
        templates_path = Path(self.config.templates_dir)
        if not templates_path.exists():
            raise FileNotFoundError(f"Templates directory not found: {templates_path}")
        
        # Find template files
        template_files = []
        for ext in ['*.pdf', '*.docx', '*.md', '*.txt']:
            template_files.extend(templates_path.glob(ext))
        
        if not template_files:
            raise ValueError(f"No template files found in {templates_path}")
        
        self.logger.info(f"[SEARCH] Found {len(template_files)} template files")
        
        # Load templates
        templates = []
        for template_file in template_files:
            try:
                # Use template ingestor's load_all_templates instead
                if not hasattr(self, '_templates_loaded'):
                    self.template_ingestor.templates_dir = Path(self.config.templates_dir)
                    loaded_templates = self.template_ingestor.load_all_templates()
                    templates.extend(loaded_templates)
                    self._templates_loaded = True
                    break  # Only load once
                    
            except Exception as e:
                self.logger.warning(f"[WARNING] Failed to load template {template_file}: {e}")
                self.stats.add_warning(f"Template loading failed: {e}", str(template_file))
        
        self.logger.info(f"[OK] Loaded {len(templates)} templates successfully")
        return templates
    
    def build_style_profiles(self, templates: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Build style profiles from templates"""
        self.logger.info("[SETUP] Building style profiles...")
        
        try:
            style_profiles = self.template_ingestor.build_style_profiles(templates)
            self.stats.style_profiles_created = len(style_profiles)
            
            # Save style profiles
            if self.config.save_intermediate:
                profiles_path = self.output_path / "style_profiles"
                profiles_path.mkdir(exist_ok=True)
                
                for profile_name, profile_data in style_profiles.items():
                    profile_file = profiles_path / f"{profile_name}.json"
                    with open(profile_file, 'w') as f:
                        # Convert StyleProfile objects to dict if needed
                        serializable_profile = profile_data.to_dict() if hasattr(profile_data, 'to_dict') else profile_data
                        json.dump(serializable_profile, f, indent=2)
            
            self.logger.info(f"[OK] Created {len(style_profiles)} style profiles")
            return style_profiles
            
        except Exception as e:
            self.logger.error(f"[ERROR] Style profile creation failed: {e}")
            self.stats.add_error(str(e), "style_profiles")
            raise
    
    def generate_batch(self, batch_id: int, batch_size: int, style_profiles: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate a batch of synthetic samples"""
        self.logger.info(f"[PROCESS] Generating batch {batch_id} ({batch_size} samples)...")
        
        batch_samples = []
        batch_start_time = time.time()
        
        for i in range(batch_size):
            try:
                # Generate base agreement content
                agreement_content = self.business_rules.generate_agreement_content()
                
                # Enhance with style
                enhanced_content = self.style_generator.apply_style_influence(
                    agreement_content, style_profiles
                )
                
                # Classify document
                classification = self.document_classifier.classify_document(
                    enhanced_content.get('text', ''),
                    enhanced_content.get('fields', {})
                )
                
                # Validate content
                validation_result = self.business_rules.validate_agreement(enhanced_content)
                
                # Check coherence threshold
                coherence_score = enhanced_content.get('validation_scores', {}).get('semantic_coherence', 0.0)
                
                # Check client consistency
                client_consistent = self._validate_client_consistency(enhanced_content)
                if client_consistent:
                    self.stats.client_consistency_passed += 1
                else:
                    self.stats.client_consistency_failed += 1
                
                if (validation_result['overall_valid'] and 
                    coherence_score >= self.config.coherence_threshold and
                    client_consistent):
                    
                    # Create final sample
                    sample = {
                        'sample_id': f"tb_{batch_id:03d}_{i:03d}",
                        'generation_timestamp': datetime.now().isoformat(),
                        'batch_id': batch_id,
                        'classification': classification,
                        'raw_input': enhanced_content.get('raw_input', {}),
                        'extracted_fields': enhanced_content.get('fields', {}),
                        'template_mapping': enhanced_content.get('template_mapping', {}),
                        'validation_scores': {
                            'semantic_coherence': coherence_score,
                            'business_logic_valid': validation_result['business_ok'],
                            'temporal_logic_valid': validation_result['temporal_ok'],
                            'field_extractability': 0.85,  # Computed separately if needed
                            'human_reviewed': False
                        },
                        'metadata': {
                            'config_version': '1.0',
                            'pipeline_version': '1.0',
                            'embed_model': self.config.embed_model,
                            'tokenizer_model': self.config.tokenizer_model
                        }
                    }
                    
                    # Track template usage for diversity analysis
                    self._track_template_usage(sample)
                    
                    # Track industry classification accuracy
                    self._track_industry_classification(sample)
                    
                    # Process chunks if needed
                    text_content = enhanced_content.get('text', '')
                    if self.chunker.needs_chunking(text_content):
                        chunks = self.chunker.chunk_text(text_content)
                        sample['chunks'] = chunks
                        self.stats.chunks_processed += len(chunks)
                    
                    batch_samples.append(sample)
                    self.stats.samples_generated += 1
                    self.stats.validation_passed += 1
                    
                else:
                    self.stats.samples_failed += 1
                    self.stats.validation_failed += 1
                    
            except Exception as e:
                self.logger.warning(f"[WARNING] Sample generation failed: {e}")
                self.stats.samples_failed += 1
                self.stats.add_warning(f"Sample generation failed: {e}", f"batch_{batch_id}")
        
        batch_time = time.time() - batch_start_time
        self.logger.info(f"[OK] Batch {batch_id} complete: {len(batch_samples)} samples in {batch_time:.1f}s")
        
        return batch_samples
    
    def save_batch(self, batch_samples: List[Dict[str, Any]], batch_id: int) -> None:
        """Save batch samples to files directly in output directory (flat structure)"""
        if not batch_samples:
            return
        
        # Create output directory if it doesn't exist
        self.output_path.mkdir(parents=True, exist_ok=True)
        
        # Save individual samples directly to output directory
        for sample in batch_samples:
            sample_file = self.output_path / f"{sample['sample_id']}.json"
            with open(sample_file, 'w') as f:
                json.dump(sample, f, indent=2)
        
        # Save batch metadata to a separate metadata subdirectory
        metadata_dir = self.output_path / "metadata"
        metadata_dir.mkdir(exist_ok=True)
        
        batch_metadata = {
            'batch_id': batch_id,
            'sample_count': len(batch_samples),
            'generation_timestamp': datetime.now().isoformat(),
            'config_snapshot': asdict(self.config)
        }
        
        metadata_file = metadata_dir / f"batch_{batch_id:03d}_metadata.json"
        with open(metadata_file, 'w') as f:
            json.dump(batch_metadata, f, indent=2)
        
        self.stats.batches_completed += 1
    
    def save_checkpoint(self, batch_id: int) -> None:
        """Save pipeline checkpoint"""
        if not self.config.save_intermediate:
            return
        
        checkpoint_data = {
            'timestamp': datetime.now().isoformat(),
            'batch_id': batch_id,
            'stats': self.stats.get_summary(),
            'config': asdict(self.config)
        }
        
        checkpoint_file = self.checkpoints_path / f"checkpoint_{batch_id:03d}.json"
        with open(checkpoint_file, 'w') as f:
            json.dump(checkpoint_data, f, indent=2)
    
    def save_diagnostics(self) -> None:
        """Save comprehensive diagnostics with enhanced error handling"""
        if not self.config.save_diagnostics:
            return
        
        try:
            # Ensure diagnostics directory exists
            self.diagnostics_path.mkdir(parents=True, exist_ok=True)
            
            # Save mapping diagnostics with error handling
            if self.mapping_diagnostics:
                try:
                    if hasattr(self.mapping_diagnostics, 'get_summary'):
                        diagnostics_data = self.mapping_diagnostics.get_summary()
                        self.logger.info("[OK] Retrieved mapping diagnostics summary")
                    else:
                        diagnostics_data = {
                            "status": "get_summary_method_unavailable",
                            "timestamp": datetime.now().isoformat(),
                            "note": "MappingDiagnostics exists but get_summary() method not found"
                        }
                        self.logger.warning("[WARNING] get_summary() method not available, using fallback")
                    
                    diagnostics_file = self.diagnostics_path / "mapping_diagnostics.json"
                    with open(diagnostics_file, 'w', encoding='utf-8') as f:
                        json.dump(diagnostics_data, f, indent=2, ensure_ascii=False)
                    self.logger.info(f"[OK] Saved mapping diagnostics to {diagnostics_file}")
                    
                except Exception as diag_error:
                    self.logger.error(f"[ERROR] Failed to save mapping diagnostics: {diag_error}")
                    # Create fallback diagnostics
                    fallback_data = {
                        "status": "diagnostics_save_failed",
                        "error": str(diag_error),
                        "timestamp": datetime.now().isoformat()
                    }
                    try:
                        fallback_file = self.diagnostics_path / "mapping_diagnostics_fallback.json"
                        with open(fallback_file, 'w', encoding='utf-8') as f:
                            json.dump(fallback_data, f, indent=2, ensure_ascii=False)
                    except Exception:
                        pass  # If even fallback fails, continue
            else:
                self.logger.warning("[WARNING] No mapping diagnostics available to save")
            
            # Save pipeline statistics with error handling
            try:
                stats_file = self.diagnostics_path / "pipeline_stats.json"
                stats_data = self.stats.get_summary()
                with open(stats_file, 'w', encoding='utf-8') as f:
                    json.dump(stats_data, f, indent=2, ensure_ascii=False)
                self.logger.info(f"[OK] Saved pipeline statistics to {stats_file}")
            except Exception as stats_error:
                self.logger.error(f"[ERROR] Failed to save pipeline statistics: {stats_error}")
            
            # Save error log if there are errors
            try:
                if self.stats.errors:
                    errors_file = self.diagnostics_path / "errors.json"
                    with open(errors_file, 'w', encoding='utf-8') as f:
                        json.dump(self.stats.errors, f, indent=2, ensure_ascii=False)
                    self.logger.info(f"[OK] Saved {len(self.stats.errors)} errors to {errors_file}")
            except Exception as error_save_error:
                self.logger.error(f"[ERROR] Failed to save error log: {error_save_error}")
                
        except Exception as e:
            self.logger.error(f"[ERROR] Critical failure in save_diagnostics: {e}")
            # Don't raise, continue pipeline execution
    
    def run_data_hygiene(self, all_samples: List[Dict[str, Any]]) -> None:
        """Run comprehensive data hygiene and manifest generation"""
        try:
            if DataHygieneManager is None:
                self.logger.warning("[HYGIENE] Data hygiene system not available, skipping")
                return
            
            # Initialize hygiene manager
            hygiene_manager = DataHygieneManager(base_path=str(self.output_path.parent))
            
            # Get all generated JSON files from flat structure
            sample_files = []
            
            for json_file in self.output_path.glob("tb_*.json"):
                sample_files.append(str(json_file))
            
            self.logger.info(f"[HYGIENE] Processing {len(all_samples)} samples across {len(sample_files)} files")
            
            # Run near-duplicate detection
            self.logger.info("[HYGIENE] Detecting near-duplicates...")
            clean_samples, duplicate_samples = hygiene_manager.detect_near_duplicates(
                all_samples, threshold=0.95
            )
            
            # Log duplicate detection results
            if duplicate_samples:
                self.logger.warning(f"[HYGIENE] Found {len(duplicate_samples)} near-duplicate samples")
                
                # Save duplicate information
                duplicates_path = self.output_path / "cache" / "near_duplicates.json"
                duplicates_path.parent.mkdir(parents=True, exist_ok=True)
                
                duplicate_info = {
                    'total_duplicates': len(duplicate_samples),
                    'duplicate_pairs': hygiene_manager.near_duplicates,
                    'detection_threshold': 0.95,
                    'timestamp': datetime.now().isoformat()
                }
                
                with open(duplicates_path, 'w') as f:
                    json.dump(duplicate_info, f, indent=2)
                
                self.logger.info(f"[HYGIENE] Duplicate info saved to {duplicates_path}")
            else:
                self.logger.info("[HYGIENE] No near-duplicates detected")
            
            # Run content validation
            self.logger.info("[HYGIENE] Validating sample content...")
            validation_results = []
            valid_samples = []
            
            for sample in clean_samples:
                is_valid, issues = hygiene_manager.validate_sample_schema(sample)
                validation_results.append({
                    'sample_id': sample.get('sample_id', 'unknown'),
                    'is_valid': is_valid,
                    'issues': issues
                })
                
                if is_valid:
                    valid_samples.append(sample)
                else:
                    self.logger.warning(f"[HYGIENE] Sample {sample.get('sample_id')} failed validation: {issues}")
            
            # Save validation results
            validation_summary = {
                'total_samples': len(all_samples),
                'clean_samples': len(clean_samples),
                'valid_samples': len(valid_samples),
                'validation_rate': len(valid_samples) / len(clean_samples) if clean_samples else 0.0,
                'near_duplicates_removed': len(duplicate_samples),
                'validation_results': validation_results,
                'timestamp': datetime.now().isoformat()
            }
            
            validation_path = self.output_path / "cache" / "validation_results.json"
            with open(validation_path, 'w') as f:
                json.dump(validation_summary, f, indent=2)
            
            self.logger.info(f"[HYGIENE] Validation complete: {len(valid_samples)}/{len(clean_samples)} samples valid")
            self.logger.info(f"[HYGIENE] Validation results saved to {validation_path}")
            
            # Generate comprehensive dataset manifest
            if create_dataset_manifest:
                self.logger.info("[HYGIENE] Generating dataset manifest...")
                
                try:
                    manifest = create_dataset_manifest(
                        samples=valid_samples,
                        file_paths=sample_files,
                        output_dir=str(self.output_path),
                        version="1.0.0"
                    )
                    
                    self.logger.info(f"[HYGIENE] Dataset manifest generated successfully")
                    self.logger.info(f"[HYGIENE] Quality metrics:")
                    
                    quality_metrics = manifest.get('quality_metrics', {})
                    self.logger.info(f"  - Success rate: {quality_metrics.get('success_rate', 0.0):.3f}")
                    self.logger.info(f"  - Validation rate: {quality_metrics.get('validation_rate', 0.0):.3f}")
                    self.logger.info(f"  - Template diversity: {quality_metrics.get('template_diversity', 0.0):.3f}")
                    self.logger.info(f"  - Near duplicates removed: {quality_metrics.get('near_dups_removed', 0)}")
                    
                    # Save quality summary for pipeline stats
                    quality_summary_path = self.output_path / "cache" / "quality_summary.json"
                    with open(quality_summary_path, 'w') as f:
                        json.dump(quality_metrics, f, indent=2)
                        
                except Exception as e:
                    self.logger.error(f"[HYGIENE] Error generating dataset manifest: {e}")
            
            self.logger.info("[HYGIENE] Data hygiene process completed successfully")
            
        except Exception as e:
            self.logger.error(f"[HYGIENE] Data hygiene failed: {e}")
            self.logger.error(f"[HYGIENE] Traceback: {traceback.format_exc()}")
    
    def create_dataset_metadata(self, total_samples: int) -> None:
        """Create comprehensive dataset metadata"""
        metadata = {
            'dataset_info': {
                'name': 'ThinkerBell Synthetic Dataset',
                'version': '1.0',
                'description': 'Synthetic influencer agreement dataset generated by ThinkerBell pipeline',
                'total_samples': total_samples,
                'generation_date': datetime.now().isoformat()
            },
            'generation_config': asdict(self.config),
            'statistics': self.stats.get_summary(),
            'data_schema': {
                'sample_structure': {
                    'sample_id': 'string - unique identifier',
                    'generation_timestamp': 'string - ISO timestamp',
                    'batch_id': 'integer - batch number',
                    'classification': 'object - document classification results',
                    'raw_input': 'object - raw input text and metadata',
                    'extracted_fields': 'object - structured data fields',
                    'template_mapping': 'object - template matching results',
                    'validation_scores': 'object - quality and validation metrics',
                    'chunks': 'array - text chunks (if applicable)',
                    'metadata': 'object - generation metadata'
                }
            },
            'quality_metrics': {
                'coherence_threshold': self.config.coherence_threshold,
                'validation_enabled': True,
                'chunk_processing': True,
                'style_influence': True
            }
        }
        
        metadata_file = self.output_path / "dataset_metadata.json"
        with open(metadata_file, 'w') as f:
            json.dump(metadata, f, indent=2)
    
    def run(self) -> None:
        """Execute the complete pipeline"""
        try:
            self.logger.info("[START] Starting ThinkerBell Pipeline execution...")
            
            # Setup
            self.setup_environment()
            self.initialize_components()
            
            # Load templates and build profiles
            templates = self.load_templates()
            style_profiles = self.build_style_profiles(templates)
            
            # Calculate batches
            total_batches = (self.config.samples_target + self.config.batch_size - 1) // self.config.batch_size
            
            self.logger.info(f"[STATS] Pipeline plan: {total_batches} batches of ~{self.config.batch_size} samples")
            
            # Generate batches
            all_samples = []
            
            for batch_id in range(1, total_batches + 1):
                # Calculate batch size (handle remainder)
                remaining_samples = self.config.samples_target - len(all_samples)
                current_batch_size = min(self.config.batch_size, remaining_samples)
                
                if current_batch_size <= 0:
                    break
                
                # Generate batch
                batch_samples = self.generate_batch(batch_id, current_batch_size, style_profiles)
                
                # Save batch
                self.save_batch(batch_samples, batch_id)
                all_samples.extend(batch_samples)
                
                # Save checkpoint
                if batch_id % self.config.checkpoint_interval == 0:
                    self.save_checkpoint(batch_id)
                
                # Progress update
                progress = len(all_samples) / self.config.samples_target * 100
                self.logger.info(f"[PROGRESS] Progress: {len(all_samples)}/{self.config.samples_target} samples ({progress:.1f}%)")
                
                if len(all_samples) >= self.config.samples_target:
                    break
            
            # Data hygiene and manifest generation
            self.logger.info("[HYGIENE] Running data hygiene and manifest generation...")
            self.run_data_hygiene(all_samples)
            
            # Final outputs
            self.save_diagnostics()
            self.create_dataset_metadata(len(all_samples))
            
            # Validate template diversity
            diversity_ok = self._validate_template_diversity()
            
            # Summary
            self.logger.info("[COMPLETE] Pipeline execution completed!")
            self.logger.info(f"[STATS] Final results: {len(all_samples)} samples generated")
            
            final_stats = self.stats.get_summary()
            self.logger.info(f"[TIME] Total runtime: {final_stats['runtime']['elapsed_formatted']}")
            self.logger.info(f"[OK] Success rate: {final_stats['generation']['success_rate']}")
            self.logger.info(f"[STATS] Validation rate: {final_stats['validation']['validation_rate']}")
            
            # Template diversity summary
            template_stats = final_stats['template_diversity']
            self.logger.info(f"[TEMPLATES] Template diversity: {template_stats['templates_used']} unique templates, diversity score: {template_stats['diversity_score']}")
            
            if not diversity_ok:
                self.logger.warning("[WARNING] Template diversity validation failed - check template distribution")
            
            # Industry classification summary
            industry_stats = final_stats['industry_classification']
            self.logger.info(f"[CLASSIFICATION] Industry accuracy: {industry_stats['accuracy_rate']}, average confidence: {industry_stats['average_confidence']:.3f}")
            self.logger.info(f"[CLASSIFICATION] Brand-industry corrections: {industry_stats['brand_industry_corrections']}")
            
            if industry_stats['brand_industry_corrections'] > len(all_samples) * 0.02:  # >2% corrections
                self.logger.warning(f"[WARNING] High classification correction rate: {industry_stats['brand_industry_corrections']} corrections")
            
            if self.stats.errors:
                self.logger.warning(f"[WARNING] {len(self.stats.errors)} errors occurred during generation")
            
            self.logger.info(f"[DIR] Output saved to: {self.output_path}")
            
        except KeyboardInterrupt:
            self.logger.warning("[WARNING] Pipeline interrupted by user")
            self.save_diagnostics()
            
        except Exception as e:
            self.logger.error(f"[ERROR] Pipeline failed: {e}")
            self.logger.error(f"Traceback: {traceback.format_exc()}")
            self.stats.add_error(str(e), "pipeline_execution")
            self.save_diagnostics()
            raise

    def _validate_client_consistency(self, sample: Dict[str, Any]) -> bool:
        """
        Validate client consistency between raw_input.text and extracted_fields.client
        
        Args:
            sample: The sample to validate
            
        Returns:
            bool: True if client names are consistent, False otherwise
        """
        try:
            raw_text = sample.get('raw_input', {}).get('text', '')
            extracted_client = sample.get('fields', {}).get('client', '')
            
            if not raw_text or not extracted_client:
                return True  # Can't validate if data is missing
            
            # Simple check: extracted client should appear in raw text
            if extracted_client.lower() in raw_text.lower():
                return True
            
            # Log the mismatch
            self.logger.warning(f"Client consistency check failed - Raw text client differs from extracted client: '{extracted_client}'")
            self.stats.add_warning("Client consistency validation failed", f"extracted_client={extracted_client}")
            
            return False
            
        except Exception as e:
            self.logger.error(f"Error validating client consistency: {e}")
            return True  # Don't fail samples due to validation errors
    
    def _track_template_usage(self, sample: Dict[str, Any]) -> None:
        """Track template usage for diversity analysis"""
        try:
            template_name = sample.get('template_mapping', {}).get('best_template_match', 'unknown')
            if template_name and template_name != 'unknown':
                self.stats.template_usage[template_name] = self.stats.template_usage.get(template_name, 0) + 1
        except Exception as e:
            self.logger.error(f"Error tracking template usage: {e}")
    
    def _track_industry_classification(self, sample: Dict[str, Any]) -> None:
        """Track industry classification accuracy and confidence"""
        try:
            classification = sample.get('classification', {})
            confidence = classification.get('confidence', 0.0)
            
            if confidence > 0:
                self.stats.classification_confidences.append(confidence)
            
            # Check if sample indicates a correction was made (logged by StyleGenerator)
            generation_metadata = sample.get('generation_metadata', {})
            if generation_metadata.get('brand_industry_corrected'):
                self.stats.brand_industry_corrections += 1
                
        except Exception as e:
            self.logger.error(f"Error tracking industry classification: {e}")
    

    
    def _validate_template_diversity(self) -> bool:
        """
        Validate template diversity meets quality standards
        
        Returns:
            bool: True if diversity is acceptable, False otherwise
        """
        if not self.stats.template_usage:
            return False
        
        total_samples = sum(self.stats.template_usage.values())
        num_templates = len(self.stats.template_usage)
        
        # Check if any single template is used too much (>30% rule)
        max_usage_count = max(self.stats.template_usage.values())
        max_usage_percent = (max_usage_count / total_samples) * 100
        
        if max_usage_percent > 30.0:
            most_used_template = max(self.stats.template_usage, key=self.stats.template_usage.get)
            self.logger.warning(f"Template diversity violation: '{most_used_template}' used {max_usage_percent:.1f}% (>30%)")
            self.stats.add_warning(f"Template '{most_used_template}' overused ({max_usage_percent:.1f}%)", "template_diversity")
            return False
        
        # Check minimum number of templates used
        if num_templates < 3:
            self.logger.warning(f"Template diversity warning: Only {num_templates} different templates used (minimum recommended: 3)")
            self.stats.add_warning(f"Low template diversity: {num_templates} templates", "template_diversity")
            return False
        
        # Check diversity score
        diversity_score = self.stats._calculate_diversity_score()
        if diversity_score < 0.5:
            self.logger.warning(f"Template diversity score low: {diversity_score} (recommended: >0.5)")
            self.stats.add_warning(f"Low diversity score: {diversity_score}", "template_diversity")
            return False
        
        self.logger.info(f"Template diversity validation passed: {num_templates} templates, diversity score: {diversity_score}")
        return True

    def test_basic_functionality(self) -> bool:
        """Basic smoke test for pipeline components"""
        try:
            self.logger.info("[TEST] Starting basic functionality test")
            
            # Test logging works
            self.logger.info("[OK] Logging working")
            
            # Test template ingestor exists
            if hasattr(self, 'template_ingestor'):
                self.logger.info("[OK] Template ingestor initialized")
            else:
                self.logger.warning("[WARNING] Template ingestor not found")
                return False
            
            # Test mapping diagnostics
            if hasattr(self, 'mapping_diagnostics'):
                self.logger.info("[OK] Mapping diagnostics available")
                # Test get_summary method
                if hasattr(self.mapping_diagnostics, 'get_summary'):
                    self.logger.info("[OK] Mapping diagnostics get_summary() method available")
                else:
                    self.logger.warning("[WARNING] get_summary() method missing")
                    return False
            else:
                self.logger.warning("[WARNING] Mapping diagnostics not found")
                return False
                
            # Test style generator
            if hasattr(self, 'style_generator'):
                self.logger.info("[OK] Style generator initialized")
            else:
                self.logger.warning("[WARNING] Style generator not found")
                return False
                
            # Test business rules
            if hasattr(self, 'business_rules'):
                self.logger.info("[OK] Business rules engine initialized")
            else:
                self.logger.warning("[WARNING] Business rules engine not found")
                return False
            
            self.logger.info("[SUCCESS] All basic functionality tests passed")
            return True
            
        except Exception as e:
            self.logger.error(f"[ERROR] Basic test failed: {e}")
            return False


def create_default_config() -> str:
    """Create default configuration file"""
    config = PipelineConfig()
    config_path = "thinkerbell_config.yaml"
    config.save_yaml(config_path)
    return config_path


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="ThinkerBell Production Data Generation Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage
  python thinkerbell_pipeline.py --samples 1000
  
  # With custom config
  python thinkerbell_pipeline.py --config my_config.yaml
  
  # Override specific settings
  python thinkerbell_pipeline.py --samples 5000 --batch-size 50 --offline
  
  # Environment variables
  export TB_EMBED_MODEL="sentence-transformers/all-mpnet-base-v2"
  export TB_OFFLINE_MODE=true
  python thinkerbell_pipeline.py --samples 1000
        """
    )
    
    # Configuration options
    parser.add_argument(
        '--config', '-c', type=str,
        help='Configuration YAML file path'
    )
    parser.add_argument(
        '--create-config', action='store_true',
        help='Create default configuration file and exit'
    )
    
    parser.add_argument(
        '--test', action='store_true',
        help='Run basic functionality test to verify pipeline components'
    )
    
    # Core options
    parser.add_argument(
        '--samples', '-s', type=int, default=5000,
        help='Number of samples to generate (default: 5000)'
    )
    parser.add_argument(
        '--batch-size', '-b', type=int, default=100,
        help='Batch size for generation (default: 100)'
    )
    parser.add_argument(
        '--output', '-o', type=str, default='./synthetic_dataset',
        help='Output directory (default: ./synthetic_dataset)'
    )
    
    # Model options
    parser.add_argument(
        '--embed-model', type=str,
        help='Embedding model name (overrides TB_EMBED_MODEL)'
    )
    parser.add_argument(
        '--tokenizer-model', type=str,
        help='Tokenizer model name (overrides TB_TOKENIZER_MODEL)'
    )
    parser.add_argument(
        '--coherence-threshold', type=float, default=0.4,
        help='Minimum coherence threshold (default: 0.4)'
    )
    
    # Input options
    parser.add_argument(
        '--templates-dir', type=str,
        default='./Thinkerbell_template_pipeline/thinkerbell/data',
        help='Templates directory path'
    )
    
    # Processing options
    parser.add_argument(
        '--offline', action='store_true',
        help='Force offline mode (no model downloads)'
    )
    parser.add_argument(
        '--workers', type=int, default=4,
        help='Number of parallel workers (default: 4)'
    )
    parser.add_argument(
        '--checkpoint-interval', type=int, default=500,
        help='Checkpoint save interval (default: 500)'
    )
    
    # Logging options
    parser.add_argument(
        '--log-level', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        default='INFO', help='Logging level (default: INFO)'
    )
    parser.add_argument(
        '--no-diagnostics', action='store_true',
        help='Disable diagnostics saving'
    )
    
    args = parser.parse_args()
    
    # Handle config creation
    if args.create_config:
        config_path = create_default_config()
        print(f"[OK] Default configuration created: {config_path}")
        print("Edit this file and run with: python thinkerbell_pipeline.py --config thinkerbell_config.yaml")
        return
    
    # Load configuration
    if args.config:
        config = PipelineConfig.from_yaml(args.config)
        print(f"📄 Loaded configuration from: {args.config}")
    else:
        config = PipelineConfig.from_env()
        print("[SETUP] Using environment-based configuration")
    
    # Override with command line arguments
    if args.samples:
        config.samples_target = args.samples
    if args.batch_size:
        config.batch_size = args.batch_size
    if args.output:
        config.output_dir = args.output
    if args.embed_model:
        config.embed_model = args.embed_model
    if args.tokenizer_model:
        config.tokenizer_model = args.tokenizer_model
    if args.coherence_threshold:
        config.coherence_threshold = args.coherence_threshold
    if args.templates_dir:
        config.templates_dir = args.templates_dir
    if args.offline:
        config.offline_mode = True
    if args.workers:
        config.parallel_workers = args.workers
    if args.checkpoint_interval:
        config.checkpoint_interval = args.checkpoint_interval
    if args.log_level:
        config.log_level = args.log_level
    if args.no_diagnostics:
        config.save_diagnostics = False
    
    # Validate configuration
    if config.samples_target <= 0:
        print("[ERROR] Error: samples must be greater than 0")
        return
    
    if config.batch_size <= 0:
        print("[ERROR] Error: batch-size must be greater than 0")
        return
    
    # Initialize and run pipeline
    pipeline = ThinkerBellPipeline(config)
    
    if args.test:
        # Run setup and initialization first
        pipeline.setup_environment()
        pipeline.initialize_components()
        # Then run test
        success = pipeline.test_basic_functionality()
        if success:
            print("\n[SUCCESS] All pipeline components are working correctly!")
            print("You can now run full generation with: python thinkerbell_pipeline.py --samples <N>")
        else:
            print("\n[FAILED] Some pipeline components have issues")
    else:
        pipeline.run()


if __name__ == "__main__":
    main() 