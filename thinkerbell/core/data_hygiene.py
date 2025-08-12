#!/usr/bin/env python3
"""
Data Hygiene and Manifest System
================================

Production-grade data quality assurance and lineage tracking for ThinkerBell ML pipeline.

Features:
- Near-duplicate detection with similarity thresholds
- Comprehensive dataset manifests with content hashing
- Content validation and schema enforcement
- Model training lineage tracking
- FAISS index build verification
- Canary test set generation
- Continuous validation across pipeline stages

Usage:
    from core.data_hygiene import (
        DataHygieneManager, create_dataset_manifest,
        validate_sample_schema, detect_near_duplicates
    )
"""

import hashlib
import json
import logging
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any, Set
from collections import Counter, defaultdict
import numpy as np

logger = logging.getLogger(__name__)

# Schema validation constants
REQUIRED_FIELDS = {
    'sample_id': str,
    'raw_input': dict,
    'template_mapping': dict,
    'extracted_fields': dict
}

REQUIRED_RAW_INPUT_FIELDS = {
    'text': str
}

REQUIRED_TEMPLATE_MAPPING_FIELDS = {
    'best_template_match': str
}

# Data quality thresholds
QUALITY_THRESHOLDS = {
    'min_text_length': 50,
    'max_text_length': 10000,
    'min_fee_amount': 0.0,
    'max_fee_amount': 1000000.0,
    'near_duplicate_threshold': 0.95,
    'template_diversity_min': 0.85,
    'success_rate_min': 0.95,
    'validation_rate_min': 0.98
}


class DataHygieneManager:
    """Manages data quality and manifest generation across the ML pipeline."""
    
    def __init__(self, base_path: str = ".", encoder_model: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.base_path = Path(base_path)
        self.encoder_model = encoder_model
        self.encoder = None
        self.quality_issues = defaultdict(list)
        self.near_duplicates = []
        self.manifests = {}
        
        # Initialize logging
        self._setup_logging()
        
    def _setup_logging(self):
        """Configure logging for data hygiene operations."""
        log_dir = self.base_path / "logs" / "data_hygiene"
        log_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = log_dir / f"hygiene_{timestamp}.log"
        
        # Create file handler
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.INFO)
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(formatter)
        
        logger.addHandler(file_handler)
        logger.setLevel(logging.INFO)
        
    def _load_encoder(self):
        """Lazy load the sentence transformer for duplicate detection."""
        if self.encoder is None:
            try:
                from sentence_transformers import SentenceTransformer
                self.encoder = SentenceTransformer(self.encoder_model)
                logger.info(f"Loaded encoder: {self.encoder_model}")
            except ImportError:
                logger.error("sentence-transformers not available, skipping duplicate detection")
                self.encoder = None
    
    def detect_near_duplicates(self, samples: List[Dict], threshold: float = 0.95) -> Tuple[List[Dict], List[Dict]]:
        """
        Detect and filter near-duplicate samples based on text similarity.
        
        Args:
            samples: List of sample dictionaries
            threshold: Cosine similarity threshold for near-duplicates
            
        Returns:
            clean_samples: Samples without near-duplicates
            duplicate_samples: Detected duplicate samples
        """
        
        logger.info(f"Detecting near-duplicates with threshold {threshold}")
        
        self._load_encoder()
        if self.encoder is None:
            logger.warning("Encoder not available, skipping duplicate detection")
            return samples, []
        
        # Extract texts and encode them
        texts = []
        valid_samples = []
        
        for sample in samples:
            try:
                text = sample.get('raw_input', {}).get('text', '')
                if text and len(text.strip()) > 0:
                    texts.append(text.strip())
                    valid_samples.append(sample)
            except Exception as e:
                logger.warning(f"Error extracting text from sample {sample.get('sample_id', 'unknown')}: {e}")
        
        if not texts:
            logger.warning("No valid texts found for duplicate detection")
            return samples, []
        
        # Encode all texts
        try:
            embeddings = self.encoder.encode(texts, convert_to_tensor=False, show_progress_bar=True)
            embeddings = np.array(embeddings)
            
            # Normalize for cosine similarity
            embeddings = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)
            
        except Exception as e:
            logger.error(f"Error encoding texts: {e}")
            return samples, []
        
        # Find near-duplicates
        duplicate_indices = set()
        duplicate_pairs = []
        
        # Compute pairwise similarities
        similarity_matrix = np.dot(embeddings, embeddings.T)
        
        for i in range(len(embeddings)):
            for j in range(i + 1, len(embeddings)):
                similarity = similarity_matrix[i, j]
                
                if similarity > threshold:
                    # Mark the later sample as duplicate
                    duplicate_indices.add(j)
                    duplicate_pairs.append({
                        'sample_1': valid_samples[i]['sample_id'],
                        'sample_2': valid_samples[j]['sample_id'],
                        'similarity': float(similarity),
                        'text_1_preview': texts[i][:100] + '...',
                        'text_2_preview': texts[j][:100] + '...'
                    })
        
        # Separate clean and duplicate samples
        clean_samples = []
        duplicate_samples = []
        
        for idx, sample in enumerate(valid_samples):
            if idx in duplicate_indices:
                duplicate_samples.append(sample)
            else:
                clean_samples.append(sample)
        
        # Log results
        logger.info(f"Near-duplicate detection complete:")
        logger.info(f"  Original samples: {len(samples)}")
        logger.info(f"  Valid samples: {len(valid_samples)}")
        logger.info(f"  Clean samples: {len(clean_samples)}")
        logger.info(f"  Duplicates removed: {len(duplicate_samples)}")
        logger.info(f"  Duplicate pairs found: {len(duplicate_pairs)}")
        
        # Store duplicate information
        self.near_duplicates = duplicate_pairs
        self.quality_issues['near_duplicates'] = duplicate_samples
        
        return clean_samples, duplicate_samples
    
    def validate_sample_schema(self, sample: Dict) -> Tuple[bool, List[str]]:
        """
        Validate sample against required schema and data quality rules.
        
        Args:
            sample: Sample dictionary to validate
            
        Returns:
            is_valid: True if sample passes all validation checks
            issues: List of validation issues found
        """
        
        issues = []
        
        # Check required top-level fields
        for field, expected_type in REQUIRED_FIELDS.items():
            if field not in sample:
                issues.append(f"Missing required field: {field}")
            elif not isinstance(sample[field], expected_type):
                issues.append(f"Field {field} should be {expected_type.__name__}, got {type(sample[field]).__name__}")
        
        # Check raw_input fields
        if 'raw_input' in sample and isinstance(sample['raw_input'], dict):
            for field, expected_type in REQUIRED_RAW_INPUT_FIELDS.items():
                if field not in sample['raw_input']:
                    issues.append(f"Missing required raw_input field: {field}")
                elif not isinstance(sample['raw_input'][field], expected_type):
                    issues.append(f"raw_input.{field} should be {expected_type.__name__}")
        
        # Check template_mapping fields
        if 'template_mapping' in sample and isinstance(sample['template_mapping'], dict):
            for field, expected_type in REQUIRED_TEMPLATE_MAPPING_FIELDS.items():
                if field not in sample['template_mapping']:
                    issues.append(f"Missing required template_mapping field: {field}")
                elif not isinstance(sample['template_mapping'][field], expected_type):
                    issues.append(f"template_mapping.{field} should be {expected_type.__name__}")
        
        # Data quality checks
        if 'raw_input' in sample and 'text' in sample['raw_input']:
            text = sample['raw_input']['text']
            text_length = len(text) if text else 0
            
            if text_length < QUALITY_THRESHOLDS['min_text_length']:
                issues.append(f"Text too short: {text_length} < {QUALITY_THRESHOLDS['min_text_length']}")
            
            if text_length > QUALITY_THRESHOLDS['max_text_length']:
                issues.append(f"Text too long: {text_length} > {QUALITY_THRESHOLDS['max_text_length']}")
            
            # Check for placeholder text
            placeholder_indicators = [
                '[placeholder]', '[insert', '[fill in', 'lorem ipsum', 'todo:',
                'tbd', 'to be determined', '{{', '}}', '<insert>', '<fill>'
            ]
            
            text_lower = text.lower() if text else ''
            for indicator in placeholder_indicators:
                if indicator in text_lower:
                    issues.append(f"Contains placeholder text: {indicator}")
        
        # Check for suspicious fee amounts
        if 'extracted_fields' in sample:
            fields = sample['extracted_fields']
            for field_name, field_value in fields.items():
                if 'fee' in field_name.lower() or 'amount' in field_name.lower():
                    try:
                        # Try to extract numeric value
                        if isinstance(field_value, str):
                            # Remove currency symbols and commas
                            clean_value = field_value.replace('$', '').replace(',', '').replace(' ', '')
                            if clean_value.replace('.', '').isdigit():
                                amount = float(clean_value)
                                
                                if amount < QUALITY_THRESHOLDS['min_fee_amount']:
                                    issues.append(f"Fee amount too low: {amount}")
                                
                                if amount > QUALITY_THRESHOLDS['max_fee_amount']:
                                    issues.append(f"Fee amount too high: {amount}")
                    except (ValueError, TypeError):
                        # Not a numeric value, skip validation
                        pass
        
        is_valid = len(issues) == 0
        return is_valid, issues
    
    def create_content_hash(self, file_paths: List[str]) -> str:
        """
        Create SHA256 hash of all file contents for integrity verification.
        
        Args:
            file_paths: List of file paths to hash
            
        Returns:
            content_hash: SHA256 hex digest of all file contents
        """
        
        hasher = hashlib.sha256()
        
        # Sort paths for consistent ordering
        sorted_paths = sorted(file_paths)
        
        for file_path in sorted_paths:
            try:
                with open(file_path, 'rb') as f:
                    # Hash filename first
                    hasher.update(Path(file_path).name.encode('utf-8'))
                    # Then hash file contents
                    for chunk in iter(lambda: f.read(4096), b""):
                        hasher.update(chunk)
            except Exception as e:
                logger.warning(f"Error hashing file {file_path}: {e}")
        
        return hasher.hexdigest()
    
    def create_file_list_hash(self, file_paths: List[str]) -> str:
        """
        Create SHA256 hash of sorted filenames.
        
        Args:
            file_paths: List of file paths
            
        Returns:
            file_list_hash: SHA256 hex digest of filename list
        """
        
        # Extract just the filenames and sort
        filenames = sorted([Path(path).name for path in file_paths])
        filenames_str = '\n'.join(filenames)
        
        return hashlib.sha256(filenames_str.encode('utf-8')).hexdigest()
    
    def get_git_commit_hash(self) -> str:
        """Get current git commit hash for reproducibility."""
        try:
            result = subprocess.run(
                ['git', 'rev-parse', 'HEAD'],
                capture_output=True,
                text=True,
                cwd=self.base_path
            )
            
            if result.returncode == 0:
                return result.stdout.strip()
            else:
                logger.warning("Failed to get git commit hash")
                return "unknown"
        except Exception as e:
            logger.warning(f"Error getting git commit hash: {e}")
            return "unknown"
    
    def extract_distributions(self, samples: List[Dict]) -> Dict[str, Dict[str, int]]:
        """
        Extract template and brand distributions from samples.
        
        Args:
            samples: List of sample dictionaries
            
        Returns:
            distributions: Dict with template and brand distributions
        """
        
        template_counts = Counter()
        brand_counts = Counter()
        industry_counts = Counter()
        
        for sample in samples:
            # Template distribution
            template = sample.get('template_mapping', {}).get('best_template_match', 'unknown')
            template_counts[template] += 1
            
            # Brand distribution (try to extract from various fields)
            brand = None
            extracted_fields = sample.get('extracted_fields', {})
            
            for field_name, field_value in extracted_fields.items():
                if 'brand' in field_name.lower() or 'company' in field_name.lower() or 'client' in field_name.lower():
                    brand = str(field_value).strip()
                    break
            
            if brand:
                brand_counts[brand] += 1
            else:
                brand_counts['unknown'] += 1
            
            # Industry distribution (try to extract from template or fields)
            industry = 'unknown'
            if 'fashion' in template.lower():
                industry = 'fashion'
            elif 'food' in template.lower():
                industry = 'food'
            elif 'tech' in template.lower():
                industry = 'technology'
            
            industry_counts[industry] += 1
        
        return {
            'template_distribution': dict(template_counts),
            'brand_distribution': dict(brand_counts),
            'industry_distribution': dict(industry_counts)
        }
    
    def create_canary_set(self, samples: List[Dict], n_canaries: int = 20) -> List[Dict]:
        """
        Create a representative canary test set for production validation.
        
        Args:
            samples: All available samples
            n_canaries: Number of canary samples to select
            
        Returns:
            canary_samples: Selected canary samples with expected outputs
        """
        
        logger.info(f"Creating canary set with {n_canaries} samples")
        
        # Group samples by template
        template_groups = defaultdict(list)
        for sample in samples:
            template = sample.get('template_mapping', {}).get('best_template_match', 'unknown')
            template_groups[template].append(sample)
        
        canary_samples = []
        templates = list(template_groups.keys())
        
        # Ensure we have at least one sample per template
        for template in templates:
            if len(canary_samples) < n_canaries and template_groups[template]:
                # Select a representative sample (middle length)
                template_samples = template_groups[template]
                template_samples.sort(key=lambda x: len(x.get('raw_input', {}).get('text', '')))
                
                middle_idx = len(template_samples) // 2
                selected_sample = template_samples[middle_idx]
                
                canary = {
                    'query': selected_sample.get('raw_input', {}).get('text', '')[:500],  # Truncate for testing
                    'expected': template,
                    'sample_id': selected_sample.get('sample_id', ''),
                    'category': 'template_coverage',
                    'text_length': len(selected_sample.get('raw_input', {}).get('text', ''))
                }
                
                canary_samples.append(canary)
        
        # Fill remaining slots with edge cases
        remaining_slots = n_canaries - len(canary_samples)
        
        if remaining_slots > 0:
            # Add short text samples
            short_samples = [s for s in samples 
                           if len(s.get('raw_input', {}).get('text', '')) < 200]
            if short_samples and remaining_slots > 0:
                sample = short_samples[0]
                canary = {
                    'query': sample.get('raw_input', {}).get('text', ''),
                    'expected': sample.get('template_mapping', {}).get('best_template_match', 'unknown'),
                    'sample_id': sample.get('sample_id', ''),
                    'category': 'short_text',
                    'text_length': len(sample.get('raw_input', {}).get('text', ''))
                }
                canary_samples.append(canary)
                remaining_slots -= 1
            
            # Add long text samples
            long_samples = [s for s in samples 
                          if len(s.get('raw_input', {}).get('text', '')) > 1000]
            if long_samples and remaining_slots > 0:
                sample = long_samples[0]
                canary = {
                    'query': sample.get('raw_input', {}).get('text', '')[:1000],  # Truncate for testing
                    'expected': sample.get('template_mapping', {}).get('best_template_match', 'unknown'),
                    'sample_id': sample.get('sample_id', ''),
                    'category': 'long_text',
                    'text_length': len(sample.get('raw_input', {}).get('text', ''))
                }
                canary_samples.append(canary)
                remaining_slots -= 1
        
        logger.info(f"Created {len(canary_samples)} canary samples")
        logger.info(f"Categories: {Counter(c['category'] for c in canary_samples)}")
        
        return canary_samples
    
    def save_manifest(self, manifest_data: Dict, file_path: str):
        """
        Save manifest with validation and timestamp.
        
        Args:
            manifest_data: Manifest dictionary to save
            file_path: Path to save manifest file
        """
        
        # Add generation metadata
        manifest_data['_metadata'] = {
            'generated_by': 'ThinkerBell DataHygieneManager',
            'generation_timestamp': datetime.utcnow().isoformat() + 'Z',
            'git_commit': self.get_git_commit_hash(),
            'python_version': f"{os.sys.version_info.major}.{os.sys.version_info.minor}.{os.sys.version_info.micro}"
        }
        
        # Create directory if needed
        Path(file_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Save manifest
        with open(file_path, 'w') as f:
            json.dump(manifest_data, f, indent=2, sort_keys=True)
        
        logger.info(f"Saved manifest to {file_path}")
        
        # Store in manager for validation
        self.manifests[Path(file_path).name] = manifest_data


def create_dataset_manifest(samples: List[Dict], file_paths: List[str], 
                          output_dir: str, version: str = "1.0.0") -> Dict[str, Any]:
    """
    Create comprehensive dataset manifest with quality metrics and hashing.
    
    Args:
        samples: List of dataset samples
        file_paths: List of file paths in the dataset
        output_dir: Output directory for manifest
        version: Dataset version string
        
    Returns:
        manifest: Complete dataset manifest
    """
    
    hygiene_manager = DataHygieneManager()
    
    # Clean samples and detect duplicates
    clean_samples, duplicate_samples = hygiene_manager.detect_near_duplicates(samples)
    
    # Validate all samples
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
    
    # Calculate quality metrics
    total_samples = len(samples)
    valid_count = len(valid_samples)
    duplicate_count = len(duplicate_samples)
    
    success_rate = valid_count / total_samples if total_samples > 0 else 0.0
    validation_rate = len([r for r in validation_results if r['is_valid']]) / len(validation_results) if validation_results else 0.0
    
    # Calculate template diversity (entropy)
    distributions = hygiene_manager.extract_distributions(valid_samples)
    template_counts = list(distributions['template_distribution'].values())
    if template_counts:
        total_count = sum(template_counts)
        probabilities = [count / total_count for count in template_counts]
        template_entropy = -sum(p * np.log(p) for p in probabilities if p > 0)
        max_entropy = np.log(len(template_counts))
        template_diversity = template_entropy / max_entropy if max_entropy > 0 else 0.0
    else:
        template_diversity = 0.0
    
    # Create content and file hashes
    content_hash = hygiene_manager.create_content_hash(file_paths)
    file_list_hash = hygiene_manager.create_file_list_hash(file_paths)
    
    # Split analysis (if sample_id contains split info)
    split_counts = defaultdict(int)
    for sample in valid_samples:
        # Try to infer split from sample_id or use 'unknown'
        sample_id = sample.get('sample_id', '')
        if 'train' in sample_id:
            split_counts['train'] += 1
        elif 'val' in sample_id:
            split_counts['val'] += 1
        elif 'test' in sample_id:
            split_counts['test'] += 1
        else:
            split_counts['train'] += 1  # Default to train
    
    # Create canary set
    canary_samples = hygiene_manager.create_canary_set(valid_samples)
    
    # Build manifest
    manifest = {
        'dataset_version': version,
        'generator_version': 'thinkerbell_pipeline_v2.1',
        'generation_timestamp': datetime.utcnow().isoformat() + 'Z',
        'total_samples': total_samples,
        'valid_samples': valid_count,
        'split_counts': dict(split_counts),
        'file_list_hash': f"sha256:{file_list_hash}",
        'content_hash': f"sha256:{content_hash}",
        'quality_metrics': {
            'success_rate': success_rate,
            'validation_rate': validation_rate,
            'template_diversity': template_diversity,
            'near_dups_removed': duplicate_count,
            'validation_issues': len([r for r in validation_results if not r['is_valid']])
        },
        'template_distribution': distributions['template_distribution'],
        'brand_distribution': distributions['brand_distribution'],
        'industry_distribution': distributions['industry_distribution'],
        'canary_samples': canary_samples,
        'validation_summary': {
            'total_validated': len(validation_results),
            'valid_samples': len([r for r in validation_results if r['is_valid']]),
            'invalid_samples': len([r for r in validation_results if not r['is_valid']]),
            'common_issues': hygiene_manager._get_common_issues(validation_results)
        }
    }
    
    # Save manifest
    manifest_path = Path(output_dir) / "dataset_manifest.json"
    hygiene_manager.save_manifest(manifest, str(manifest_path))
    
    # Save canaries separately for easy access
    canary_path = Path(output_dir) / "artifacts" / "eval" / "canaries.json"
    canary_path.parent.mkdir(parents=True, exist_ok=True)
    with open(canary_path, 'w') as f:
        json.dump(canary_samples, f, indent=2)
    
    logger.info(f"Dataset manifest created: {len(valid_samples)}/{total_samples} samples valid")
    
    return manifest


def create_model_manifest(model_path: str, dataset_manifest_path: str,
                         training_config: Dict, final_metrics: Dict,
                         version: str = "1.0.0") -> Dict[str, Any]:
    """
    Create model training manifest with lineage tracking.
    
    Args:
        model_path: Path to trained model
        dataset_manifest_path: Path to dataset manifest for lineage
        training_config: Training configuration dictionary
        final_metrics: Final training metrics
        version: Model version string
        
    Returns:
        manifest: Complete model manifest
    """
    
    hygiene_manager = DataHygieneManager()
    
    # Load dataset manifest for lineage
    dataset_hash = "unknown"
    try:
        with open(dataset_manifest_path, 'r') as f:
            dataset_manifest = json.load(f)
        dataset_hash = dataset_manifest.get('content_hash', 'unknown')
    except Exception as e:
        logger.warning(f"Could not load dataset manifest: {e}")
    
    # Get model file hashes
    model_path = Path(model_path)
    model_files = []
    
    for file_path in model_path.rglob('*'):
        if file_path.is_file():
            model_files.append(str(file_path))
    
    # Create manifest
    manifest = {
        'model_version': f"thinkerbell-encoder-{version}",
        'base_model': training_config.get('model_name', 'sentence-transformers/all-MiniLM-L6-v2'),
        'training_timestamp': datetime.utcnow().isoformat() + 'Z',
        'code_commit_hash': hygiene_manager.get_git_commit_hash(),
        'dataset_hash': dataset_hash,
        'training_config': training_config,
        'final_metrics': final_metrics,
        'artifacts': {
            'model_path': str(model_path),
            'model_files': len(model_files),
            'model_size_mb': sum(Path(f).stat().st_size for f in model_files) / (1024 * 1024),
            'model_hash': f"sha256:{hygiene_manager.create_content_hash(model_files)}"
        }
    }
    
    # Save manifest
    manifest_path = model_path / "model_manifest.json"
    hygiene_manager.save_manifest(manifest, str(manifest_path))
    
    logger.info(f"Model manifest created: {manifest['model_version']}")
    
    return manifest


def create_index_manifest(index_dir: str, model_manifest_path: str,
                         index_config: Dict, performance_metrics: Dict,
                         policy_config: Dict = None, version: str = "1.0.0") -> Dict[str, Any]:
    """
    Create FAISS index manifest with performance metrics.
    
    Args:
        index_dir: Directory containing FAISS indices
        model_manifest_path: Path to model manifest for lineage
        index_config: Index configuration parameters
        performance_metrics: Index performance metrics
        policy_config: Policy configuration (optional)
        version: Index version string
        
    Returns:
        manifest: Complete index manifest
    """
    
    hygiene_manager = DataHygieneManager()
    
    # Load model manifest for lineage
    model_hash = "unknown"
    dataset_hash = "unknown"
    
    try:
        with open(model_manifest_path, 'r') as f:
            model_manifest = json.load(f)
        model_hash = model_manifest.get('artifacts', {}).get('model_hash', 'unknown')
        dataset_hash = model_manifest.get('dataset_hash', 'unknown')
    except Exception as e:
        logger.warning(f"Could not load model manifest: {e}")
    
    # Get index file information
    index_path = Path(index_dir)
    index_files = []
    total_size = 0
    
    for file_path in index_path.rglob('*'):
        if file_path.is_file():
            index_files.append(str(file_path))
            total_size += file_path.stat().st_size
    
    # Create manifest
    manifest = {
        'index_version': f"faiss-{version}",
        'build_timestamp': datetime.utcnow().isoformat() + 'Z',
        'model_hash': model_hash,
        'dataset_hash': dataset_hash,
        'index_config': index_config,
        'performance_metrics': performance_metrics,
        'policy_config': policy_config or {},
        'artifacts': {
            'index_directory': str(index_path),
            'index_files': len(index_files),
            'total_size_mb': total_size / (1024 * 1024),
            'index_hash': f"sha256:{hygiene_manager.create_content_hash(index_files)}"
        }
    }
    
    # Save manifest
    manifest_path = index_path / "index_manifest.json"
    hygiene_manager.save_manifest(manifest, str(manifest_path))
    
    logger.info(f"Index manifest created: {manifest['index_version']}")
    
    return manifest


# Helper function for DataHygieneManager
def _get_common_issues(self, validation_results: List[Dict]) -> Dict[str, int]:
    """Get most common validation issues."""
    issue_counts = Counter()
    
    for result in validation_results:
        for issue in result.get('issues', []):
            # Normalize issue text
            if 'Missing required field' in issue:
                issue_counts['missing_required_field'] += 1
            elif 'Text too short' in issue:
                issue_counts['text_too_short'] += 1
            elif 'Text too long' in issue:
                issue_counts['text_too_long'] += 1
            elif 'placeholder' in issue.lower():
                issue_counts['placeholder_text'] += 1
            else:
                issue_counts['other'] += 1
    
    return dict(issue_counts.most_common(10))

# Attach method to class
DataHygieneManager._get_common_issues = _get_common_issues


# Example usage and testing
if __name__ == "__main__":
    print("Data Hygiene and Manifest System - Example Usage")
    print("=" * 60)
    
    # Initialize manager
    manager = DataHygieneManager()
    
    # Example sample validation
    sample = {
        'sample_id': 'test_001',
        'raw_input': {'text': 'This is a test contract with sufficient length for validation purposes.'},
        'template_mapping': {'best_template_match': 'simple_service'},
        'extracted_fields': {'client_fee': '$1,500.00'}
    }
    
    is_valid, issues = manager.validate_sample_schema(sample)
    print(f"Sample validation: {'PASS' if is_valid else 'FAIL'}")
    if issues:
        print(f"Issues: {issues}")
    
    print("\nData hygiene system ready for production pipeline integration!")
