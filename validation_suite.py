#!/usr/bin/env python3
"""
ThinkerBell Validation Suite
===========================

Comprehensive validation and quality assurance system for the data generation pipeline.
Includes pre-flight checks, runtime validation, and post-generation quality assessment.
"""

import os
import sys
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import subprocess
import importlib.util
from datetime import datetime
import hashlib

sys.path.append('.')

# Import pipeline components
try:
    from tb_dataset.utils import (
        get_cached_sentence_transformer,
        get_cached_tokenizer,
        check_model_availability,
        MODEL_NAME,
        TOKENIZER_NAME
    )
    from tb_dataset.chunk import SmartChunker
    from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
    COMPONENTS_AVAILABLE = True
except ImportError as e:
    COMPONENTS_AVAILABLE = False
    IMPORT_ERROR = str(e)


@dataclass
class ValidationResult:
    """Results from a validation check"""
    passed: bool
    message: str
    details: Optional[Dict[str, Any]] = None
    severity: str = "ERROR"  # ERROR, WARNING, INFO
    
    def __str__(self) -> str:
        status = "✅ PASS" if self.passed else f"❌ FAIL ({self.severity})"
        return f"{status}: {self.message}"


class ValidationSuite:
    """Comprehensive validation system"""
    
    def __init__(self, verbose: bool = True):
        self.verbose = verbose
        self.logger = self._setup_logging()
        self.results: List[ValidationResult] = []
    
    def _setup_logging(self) -> logging.Logger:
        """Setup logging"""
        logger = logging.getLogger("ValidationSuite")
        logger.setLevel(logging.INFO)
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(levelname)s: %(message)s')
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        return logger
    
    def add_result(self, result: ValidationResult) -> None:
        """Add validation result"""
        self.results.append(result)
        if self.verbose:
            self.logger.info(str(result))
    
    def check_python_version(self) -> ValidationResult:
        """Check Python version compatibility"""
        min_version = (3, 8)
        current_version = sys.version_info[:2]
        
        if current_version >= min_version:
            return ValidationResult(
                passed=True,
                message=f"Python version {'.'.join(map(str, current_version))} is compatible",
                details={'current': current_version, 'minimum': min_version}
            )
        else:
            return ValidationResult(
                passed=False,
                message=f"Python version {'.'.join(map(str, current_version))} is too old (minimum: {'.'.join(map(str, min_version))})",
                details={'current': current_version, 'minimum': min_version}
            )
    
    def check_required_packages(self) -> ValidationResult:
        """Check if required packages are installed"""
        required_packages = [
            'numpy', 'pandas', 'torch', 'transformers', 
            'sentence-transformers', 'spacy', 'nltk',
            'tqdm', 'pyyaml', 'jsonlines'
        ]
        
        missing_packages = []
        installed_packages = {}
        
        for package in required_packages:
            try:
                spec = importlib.util.find_spec(package)
                if spec is not None:
                    module = importlib.import_module(package)
                    version = getattr(module, '__version__', 'unknown')
                    installed_packages[package] = version
                else:
                    missing_packages.append(package)
            except ImportError:
                missing_packages.append(package)
        
        if not missing_packages:
            return ValidationResult(
                passed=True,
                message=f"All {len(required_packages)} required packages are installed",
                details={'installed': installed_packages}
            )
        else:
            return ValidationResult(
                passed=False,
                message=f"Missing required packages: {', '.join(missing_packages)}",
                details={'missing': missing_packages, 'installed': installed_packages}
            )
    
    def check_component_imports(self) -> ValidationResult:
        """Check if ThinkerBell components can be imported"""
        if COMPONENTS_AVAILABLE:
            return ValidationResult(
                passed=True,
                message="All ThinkerBell components imported successfully"
            )
        else:
            return ValidationResult(
                passed=False,
                message=f"Failed to import ThinkerBell components: {IMPORT_ERROR}",
                details={'error': IMPORT_ERROR}
            )
    
    def check_model_availability(self) -> ValidationResult:
        """Check if required models are available"""
        if not COMPONENTS_AVAILABLE:
            return ValidationResult(
                passed=False,
                message="Cannot check models - components not available",
                severity="WARNING"
            )
        
        model_checks = {
            'embedding_model': MODEL_NAME,
            'tokenizer_model': TOKENIZER_NAME
        }
        
        available_models = {}
        unavailable_models = {}
        
        for model_type, model_name in model_checks.items():
            try:
                if model_type == 'embedding_model':
                    is_available = check_model_availability(model_name, "sentence_transformer")
                else:
                    is_available = check_model_availability(model_name, "tokenizer")
                
                if is_available:
                    available_models[model_type] = model_name
                else:
                    unavailable_models[model_type] = model_name
            except Exception as e:
                unavailable_models[model_type] = f"{model_name} (error: {e})"
        
        if not unavailable_models:
            return ValidationResult(
                passed=True,
                message="All required models are available locally",
                details={'available': available_models}
            )
        else:
            return ValidationResult(
                passed=False,
                message=f"Models not available: {', '.join(unavailable_models.keys())}",
                details={'available': available_models, 'unavailable': unavailable_models},
                severity="WARNING"
            )
    
    def check_directory_structure(self, base_path: str = ".") -> ValidationResult:
        """Check if required directories exist"""
        base_path = Path(base_path)
        
        required_dirs = [
            "tb_dataset",
            "Thinkerbell_template_pipeline/thinkerbell/data"
        ]
        
        optional_dirs = [
            "style_profiles",
            "emergency_dataset",
            "hf_cache"
        ]
        
        missing_required = []
        missing_optional = []
        existing_dirs = []
        
        for dir_path in required_dirs:
            full_path = base_path / dir_path
            if full_path.exists():
                existing_dirs.append(str(full_path))
            else:
                missing_required.append(str(full_path))
        
        for dir_path in optional_dirs:
            full_path = base_path / dir_path
            if full_path.exists():
                existing_dirs.append(str(full_path))
            else:
                missing_optional.append(str(full_path))
        
        if not missing_required:
            message = f"Directory structure is valid ({len(existing_dirs)} directories found)"
            if missing_optional:
                message += f", {len(missing_optional)} optional directories missing"
            
            return ValidationResult(
                passed=True,
                message=message,
                details={
                    'existing': existing_dirs,
                    'missing_optional': missing_optional
                }
            )
        else:
            return ValidationResult(
                passed=False,
                message=f"Missing required directories: {', '.join(missing_required)}",
                details={
                    'existing': existing_dirs,
                    'missing_required': missing_required,
                    'missing_optional': missing_optional
                }
            )
    
    def check_template_files(self, templates_dir: str) -> ValidationResult:
        """Check if template files are available"""
        templates_path = Path(templates_dir)
        
        if not templates_path.exists():
            return ValidationResult(
                passed=False,
                message=f"Templates directory does not exist: {templates_path}"
            )
        
        # Look for template files
        extensions = ['*.pdf', '*.docx', '*.md', '*.txt']
        template_files = []
        
        for ext in extensions:
            template_files.extend(templates_path.glob(ext))
        
        if template_files:
            # Check file sizes and accessibility
            valid_files = []
            invalid_files = []
            
            for file_path in template_files:
                try:
                    size = file_path.stat().st_size
                    if size > 0:
                        valid_files.append({'path': str(file_path), 'size': size})
                    else:
                        invalid_files.append({'path': str(file_path), 'issue': 'empty file'})
                except Exception as e:
                    invalid_files.append({'path': str(file_path), 'issue': str(e)})
            
            if valid_files:
                total_size = sum(f['size'] for f in valid_files)
                return ValidationResult(
                    passed=True,
                    message=f"Found {len(valid_files)} valid template files ({total_size:,} bytes total)",
                    details={'valid_files': valid_files, 'invalid_files': invalid_files}
                )
            else:
                return ValidationResult(
                    passed=False,
                    message=f"No valid template files found (found {len(invalid_files)} invalid files)",
                    details={'invalid_files': invalid_files}
                )
        else:
            return ValidationResult(
                passed=False,
                message=f"No template files found in {templates_path}"
            )
    
    def check_disk_space(self, min_space_gb: float = 5.0) -> ValidationResult:
        """Check available disk space"""
        try:
            import shutil
            
            total, used, free = shutil.disk_usage('.')
            free_gb = free / (1024**3)
            
            if free_gb >= min_space_gb:
                return ValidationResult(
                    passed=True,
                    message=f"Sufficient disk space available: {free_gb:.1f} GB free",
                    details={'free_gb': free_gb, 'required_gb': min_space_gb}
                )
            else:
                return ValidationResult(
                    passed=False,
                    message=f"Insufficient disk space: {free_gb:.1f} GB free (need {min_space_gb} GB)",
                    details={'free_gb': free_gb, 'required_gb': min_space_gb}
                )
        except Exception as e:
            return ValidationResult(
                passed=False,
                message=f"Cannot check disk space: {e}",
                severity="WARNING"
            )
    
    def check_memory_availability(self, min_memory_gb: float = 4.0) -> ValidationResult:
        """Check available memory"""
        try:
            import psutil
            
            memory = psutil.virtual_memory()
            available_gb = memory.available / (1024**3)
            
            if available_gb >= min_memory_gb:
                return ValidationResult(
                    passed=True,
                    message=f"Sufficient memory available: {available_gb:.1f} GB",
                    details={'available_gb': available_gb, 'required_gb': min_memory_gb}
                )
            else:
                return ValidationResult(
                    passed=False,
                    message=f"Low memory: {available_gb:.1f} GB available (recommended: {min_memory_gb} GB)",
                    details={'available_gb': available_gb, 'required_gb': min_memory_gb},
                    severity="WARNING"
                )
        except ImportError:
            return ValidationResult(
                passed=True,
                message="Cannot check memory (psutil not installed)",
                severity="INFO"
            )
        except Exception as e:
            return ValidationResult(
                passed=False,
                message=f"Cannot check memory: {e}",
                severity="WARNING"
            )
    
    def test_component_functionality(self) -> ValidationResult:
        """Test basic functionality of key components"""
        if not COMPONENTS_AVAILABLE:
            return ValidationResult(
                passed=False,
                message="Cannot test components - not available",
                severity="WARNING"
            )
        
        tests_passed = []
        tests_failed = []
        
        # Test business rules engine
        try:
            engine = FixedBusinessRuleEngine()
            content = engine.generate_agreement_content()
            validation = engine.validate_agreement(content)
            
            if validation['overall_valid']:
                tests_passed.append("business_rules_engine")
            else:
                tests_failed.append("business_rules_engine: validation failed")
        except Exception as e:
            tests_failed.append(f"business_rules_engine: {e}")
        
        # Test chunker
        try:
            chunker = SmartChunker(max_tokens=256, offline_mode=True)
            chunks = chunker.chunk_text("This is a test document. It has multiple sentences.")
            
            if chunks and len(chunks) > 0:
                tests_passed.append("chunker")
            else:
                tests_failed.append("chunker: no chunks produced")
        except Exception as e:
            tests_failed.append(f"chunker: {e}")
        
        # Test model loading (offline mode)
        try:
            model = get_cached_sentence_transformer(offline_mode=True)
            tokenizer = get_cached_tokenizer(offline_mode=True)
            
            if model is not None:
                tests_passed.append("sentence_transformer")
            else:
                tests_failed.append("sentence_transformer: model not available")
            
            if tokenizer is not None:
                tests_passed.append("tokenizer")
            else:
                tests_failed.append("tokenizer: not available")
        except Exception as e:
            tests_failed.append(f"model_loading: {e}")
        
        if not tests_failed:
            return ValidationResult(
                passed=True,
                message=f"All component tests passed ({len(tests_passed)} components)",
                details={'passed': tests_passed}
            )
        else:
            return ValidationResult(
                passed=False,
                message=f"Component tests failed: {len(tests_failed)} failures",
                details={'passed': tests_passed, 'failed': tests_failed},
                severity="WARNING" if tests_passed else "ERROR"
            )
    
    def check_environment_variables(self) -> ValidationResult:
        """Check environment variable configuration"""
        env_vars = {
            'TB_EMBED_MODEL': os.getenv('TB_EMBED_MODEL'),
            'TB_TOKENIZER_MODEL': os.getenv('TB_TOKENIZER_MODEL'),
            'TB_OFFLINE_MODE': os.getenv('TB_OFFLINE_MODE'),
            'TB_LOG_LEVEL': os.getenv('TB_LOG_LEVEL')
        }
        
        configured_vars = {k: v for k, v in env_vars.items() if v is not None}
        
        # Check for model consistency
        embed_model = env_vars['TB_EMBED_MODEL'] or MODEL_NAME
        tokenizer_model = env_vars['TB_TOKENIZER_MODEL'] or TOKENIZER_NAME
        
        model_consistency = embed_model == tokenizer_model
        
        message = f"Environment configuration: {len(configured_vars)} variables set"
        if not model_consistency:
            message += " (model mismatch detected)"
        
        return ValidationResult(
            passed=model_consistency,
            message=message,
            details={
                'configured': configured_vars,
                'model_consistency': model_consistency,
                'embed_model': embed_model,
                'tokenizer_model': tokenizer_model
            },
            severity="WARNING" if not model_consistency else "INFO"
        )
    
    def validate_sample_quality(self, sample_data: Dict[str, Any]) -> ValidationResult:
        """Validate quality of a generated sample"""
        required_fields = [
            'sample_id', 'generation_timestamp', 'classification',
            'extracted_fields', 'validation_scores'
        ]
        
        missing_fields = []
        field_issues = []
        
        # Check required fields
        for field in required_fields:
            if field not in sample_data:
                missing_fields.append(field)
        
        # Check field quality
        if 'extracted_fields' in sample_data:
            fields = sample_data['extracted_fields']
            
            # Check for key business fields
            business_fields = ['client', 'fee', 'deliverables']
            for bf in business_fields:
                if bf not in fields or not fields[bf]:
                    field_issues.append(f"missing or empty {bf}")
        
        if 'validation_scores' in sample_data:
            scores = sample_data['validation_scores']
            
            # Check score values
            if 'semantic_coherence' in scores:
                coherence = scores['semantic_coherence']
                if not isinstance(coherence, (int, float)) or coherence < 0 or coherence > 1:
                    field_issues.append("invalid coherence score")
        
        if not missing_fields and not field_issues:
            return ValidationResult(
                passed=True,
                message="Sample quality validation passed",
                details={'sample_id': sample_data.get('sample_id', 'unknown')}
            )
        else:
            issues = missing_fields + field_issues
            return ValidationResult(
                passed=False,
                message=f"Sample quality issues: {', '.join(issues)}",
                details={
                    'sample_id': sample_data.get('sample_id', 'unknown'),
                    'missing_fields': missing_fields,
                    'field_issues': field_issues
                }
            )
    
    def run_pre_flight_checks(self, config: Dict[str, Any] = None) -> bool:
        """Run comprehensive pre-flight validation"""
        self.logger.info("🚀 Running pre-flight validation checks...")
        
        # System checks
        self.add_result(self.check_python_version())
        self.add_result(self.check_required_packages())
        self.add_result(self.check_component_imports())
        self.add_result(self.check_disk_space())
        self.add_result(self.check_memory_availability())
        
        # Configuration checks
        self.add_result(self.check_environment_variables())
        self.add_result(self.check_directory_structure())
        
        # Template checks
        templates_dir = "./Thinkerbell_template_pipeline/thinkerbell/data"
        if config and 'templates_dir' in config:
            templates_dir = config['templates_dir']
        self.add_result(self.check_template_files(templates_dir))
        
        # Model checks
        self.add_result(self.check_model_availability())
        
        # Component functionality tests
        self.add_result(self.test_component_functionality())
        
        # Summary
        passed = sum(1 for r in self.results if r.passed)
        failed = len(self.results) - passed
        
        self.logger.info(f"📊 Pre-flight validation complete: {passed} passed, {failed} failed")
        
        return failed == 0
    
    def get_summary_report(self) -> Dict[str, Any]:
        """Get comprehensive validation summary"""
        passed = [r for r in self.results if r.passed]
        failed = [r for r in self.results if not r.passed]
        
        return {
            'timestamp': datetime.now().isoformat(),
            'total_checks': len(self.results),
            'passed': len(passed),
            'failed': len(failed),
            'success_rate': len(passed) / len(self.results) if self.results else 0,
            'passed_checks': [{'message': r.message, 'details': r.details} for r in passed],
            'failed_checks': [{'message': r.message, 'details': r.details, 'severity': r.severity} for r in failed]
        }


def main():
    """Main validation script"""
    import argparse
    
    parser = argparse.ArgumentParser(description="ThinkerBell Validation Suite")
    parser.add_argument('--config', type=str, help='Configuration file path')
    parser.add_argument('--templates-dir', type=str, help='Templates directory path')
    parser.add_argument('--save-report', type=str, help='Save validation report to file')
    parser.add_argument('--quiet', action='store_true', help='Suppress verbose output')
    
    args = parser.parse_args()
    
    # Load configuration
    config = {}
    if args.config:
        try:
            import yaml
            with open(args.config, 'r') as f:
                config = yaml.safe_load(f)
        except Exception as e:
            print(f"❌ Failed to load config: {e}")
            return False
    
    if args.templates_dir:
        config['templates_dir'] = args.templates_dir
    
    # Run validation
    validator = ValidationSuite(verbose=not args.quiet)
    success = validator.run_pre_flight_checks(config)
    
    # Save report if requested
    if args.save_report:
        report = validator.get_summary_report()
        with open(args.save_report, 'w') as f:
            json.dump(report, f, indent=2)
        print(f"📄 Validation report saved to: {args.save_report}")
    
    # Exit with appropriate code
    if success:
        print("✅ All validation checks passed!")
        return True
    else:
        print("❌ Some validation checks failed!")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 