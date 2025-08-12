#!/usr/bin/env python3
"""
Client Consistency Validation Script for ThinkerBell Datasets
=============================================================

Analyzes client consistency between raw_input.text and extracted_fields.client
in ThinkerBell generated datasets.

Usage:
    python validate_client_consistency.py --dataset_dir path/to/dataset
    python validate_client_consistency.py --dataset_dir thinkerbell_output --fix-samples
"""

import os
import json
import argparse
import re
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s')
logger = logging.getLogger(__name__)


class ClientConsistencyValidator:
    """Validates and reports client consistency in ThinkerBell datasets"""
    
    def __init__(self):
        self.total_samples = 0
        self.consistent_samples = 0
        self.inconsistent_samples = 0
        self.inconsistent_details = []
        
    def normalize_client_name(self, client_name: str) -> str:
        """Normalize client name for comparison"""
        if not client_name:
            return ""
        
        # Remove common suffixes and normalize
        normalized = client_name.lower().strip()
        suffixes = ['pty ltd', 'limited', 'ltd', 'inc', 'corporation', 'corp', 'australia']
        
        for suffix in suffixes:
            if normalized.endswith(f' {suffix}'):
                normalized = normalized[:-len(suffix)-1]
        
        return normalized.strip()
    
    def get_client_variations(self, client_name: str) -> List[str]:
        """Get common variations of a client name"""
        if not client_name:
            return []
        
        variations = [client_name]
        
        # Add normalized version
        normalized = self.normalize_client_name(client_name)
        if normalized != client_name.lower():
            variations.append(normalized)
        
        # Add common business variations
        common_variations = {
            'jb hi-fi': ['jb hifi', 'jb', 'jb hi fi'],
            'david jones': ['david jones pty ltd', 'dj', 'david jones limited'],
            'commonwealth bank': ['commbank', 'cba', 'commonwealth bank of australia'],
            'hungry jack\'s': ['hungry jacks', 'hj', 'hungry jack'],
            'chemist warehouse': ['chemist warehouse ltd', 'cw'],
            'country road': ['country road pty ltd', 'cr']
        }
        
        normalized_input = normalized
        if normalized_input in common_variations:
            variations.extend(common_variations[normalized_input])
        
        return variations
    
    def extract_client_names_from_text(self, text: str) -> List[str]:
        """Extract potential client names from text"""
        if not text:
            return []
        
        # Common client patterns
        patterns = [
            r"on behalf of ([A-Z][a-zA-Z\s]+)\.",
            r"for the ([A-Z][a-zA-Z\s]+) on behalf",
            r"between ([A-Z][a-zA-Z\s]+) and",
            r"CLIENT:\s*([A-Z][a-zA-Z\s]+)",
            r"This agreement is between ([A-Z][a-zA-Z\s]+) and",
            r"([A-Z][a-zA-Z\s]+) has engaged",
            r"services for the ([A-Z][a-zA-Z\s]+) Campaign"
        ]
        
        found_clients = []
        for pattern in patterns:
            matches = re.findall(pattern, text)
            found_clients.extend([match.strip() for match in matches])
        
        return list(set(found_clients))  # Remove duplicates
    
    def clients_match(self, extracted_client: str, raw_text: str) -> bool:
        """Check if extracted client matches client references in raw text with fuzzy matching"""
        if not extracted_client or not raw_text:
            return False
        
        # Normalize client name for comparison
        normalized_client = self.normalize_client_name(extracted_client)
        normalized_text = raw_text.lower()
        
        # Direct match
        if normalized_client in normalized_text:
            return True
        
        # Check for common variations
        variations = self.get_client_variations(extracted_client)
        for variation in variations:
            if variation.lower() in normalized_text:
                return True
        
        return False
    
    def validate_sample(self, sample: Dict) -> Tuple[bool, Dict]:
        """Validate a single sample for client consistency"""
        sample_id = sample.get('sample_id', 'unknown')
        
        try:
            raw_text = sample.get('raw_input', {}).get('text', '')
            extracted_client = sample.get('extracted_fields', {}).get('client', '')
            
            if not raw_text or not extracted_client:
                return True, {'reason': 'missing_data', 'sample_id': sample_id}
            
            is_consistent = self.clients_match(extracted_client, raw_text)
            
            if not is_consistent:
                # Extract clients from raw text for debugging
                raw_clients = self.extract_client_names_from_text(raw_text)
                
                return False, {
                    'sample_id': sample_id,
                    'extracted_client': extracted_client,
                    'raw_clients_found': raw_clients,
                    'raw_text_preview': raw_text[:200] + '...' if len(raw_text) > 200 else raw_text
                }
            
            return True, {'sample_id': sample_id}
            
        except Exception as e:
            logger.error(f"Error validating sample {sample_id}: {e}")
            return True, {'reason': 'validation_error', 'error': str(e), 'sample_id': sample_id}
    
    def validate_dataset(self, dataset_dir: str) -> Dict:
        """Validate all samples in a dataset directory"""
        dataset_path = Path(dataset_dir)
        
        if not dataset_path.exists():
            raise FileNotFoundError(f"Dataset directory not found: {dataset_dir}")
        
        logger.info(f"Validating dataset: {dataset_dir}")
        
        # Find all sample files
        sample_files = []
        samples_dir = dataset_path / "samples"
        
        if samples_dir.exists():
            # Look for batch directories
            for batch_dir in samples_dir.iterdir():
                if batch_dir.is_dir() and batch_dir.name.startswith('batch_'):
                    for sample_file in batch_dir.glob('*.json'):
                        if sample_file.name != 'batch_metadata.json':
                            sample_files.append(sample_file)
        else:
            # Look for sample files directly in dataset directory
            for sample_file in dataset_path.glob('*.json'):
                if 'sample' in sample_file.name or sample_file.name.startswith('tb_'):
                    sample_files.append(sample_file)
        
        if not sample_files:
            logger.warning(f"No sample files found in {dataset_dir}")
            return self.get_summary()
        
        logger.info(f"Found {len(sample_files)} sample files")
        
        # Validate each sample
        for sample_file in sample_files:
            try:
                with open(sample_file, 'r', encoding='utf-8') as f:
                    sample = json.load(f)
                
                self.total_samples += 1
                is_consistent, details = self.validate_sample(sample)
                
                if is_consistent:
                    self.consistent_samples += 1
                else:
                    self.inconsistent_samples += 1
                    self.inconsistent_details.append(details)
                    
            except Exception as e:
                logger.error(f"Error processing sample file {sample_file}: {e}")
                self.total_samples += 1
                self.inconsistent_samples += 1
                self.inconsistent_details.append({
                    'sample_id': str(sample_file),
                    'error': str(e),
                    'reason': 'file_processing_error'
                })
        
        return self.get_summary()
    
    def get_summary(self) -> Dict:
        """Get validation summary"""
        consistency_rate = (self.consistent_samples / self.total_samples * 100) if self.total_samples > 0 else 0
        
        return {
            'total_samples': self.total_samples,
            'consistent_samples': self.consistent_samples,
            'inconsistent_samples': self.inconsistent_samples,
            'consistency_rate': f"{consistency_rate:.2f}%",
            'inconsistent_details': self.inconsistent_details
        }
    
    def print_summary(self):
        """Print validation summary to console"""
        summary = self.get_summary()
        
        print("\n" + "="*60)
        print("CLIENT CONSISTENCY VALIDATION REPORT")
        print("="*60)
        print(f"Total Samples:      {summary['total_samples']}")
        print(f"Consistent:         {summary['consistent_samples']}")
        print(f"Inconsistent:       {summary['inconsistent_samples']}")
        print(f"Consistency Rate:   {summary['consistency_rate']}")
        print("="*60)
        
        if summary['inconsistent_samples'] > 0:
            print(f"\nINCONSISTENT SAMPLES ({len(summary['inconsistent_details'])}):")
            print("-" * 60)
            
            for i, details in enumerate(summary['inconsistent_details'][:10], 1):  # Show first 10
                print(f"\n{i}. Sample: {details.get('sample_id', 'unknown')}")
                print(f"   Extracted Client: {details.get('extracted_client', 'N/A')}")
                print(f"   Raw Text Clients: {details.get('raw_clients_found', 'N/A')}")
                if 'raw_text_preview' in details:
                    print(f"   Text Preview: {details['raw_text_preview']}")
            
            if len(summary['inconsistent_details']) > 10:
                print(f"\n... and {len(summary['inconsistent_details']) - 10} more inconsistent samples")


def main():
    parser = argparse.ArgumentParser(
        description="Validate client consistency in ThinkerBell datasets",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Validate a dataset
  python validate_client_consistency.py --dataset_dir thinkerbell_output
  
  # Validate multiple datasets
  python validate_client_consistency.py --dataset_dir test_output --dataset_dir demo_output
  
  # Save report to file
  python validate_client_consistency.py --dataset_dir thinkerbell_output --output report.json
        """
    )
    
    parser.add_argument(
        '--dataset_dir', '-d', action='append', required=True,
        help='Dataset directory to validate (can be specified multiple times)'
    )
    parser.add_argument(
        '--output', '-o', type=str,
        help='Save detailed report to JSON file'
    )
    parser.add_argument(
        '--quiet', '-q', action='store_true',
        help='Suppress detailed output, only show summary'
    )
    
    args = parser.parse_args()
    
    if args.quiet:
        logging.getLogger().setLevel(logging.WARNING)
    
    overall_results = {}
    
    for dataset_dir in args.dataset_dir:
        validator = ClientConsistencyValidator()
        
        try:
            results = validator.validate_dataset(dataset_dir)
            overall_results[dataset_dir] = results
            
            if not args.quiet:
                print(f"\n{'='*20} {dataset_dir} {'='*20}")
                validator.print_summary()
                
        except Exception as e:
            logger.error(f"Failed to validate dataset {dataset_dir}: {e}")
            overall_results[dataset_dir] = {'error': str(e)}
    
    # Overall summary if multiple datasets
    if len(args.dataset_dir) > 1:
        total_samples = sum(r.get('total_samples', 0) for r in overall_results.values() if 'error' not in r)
        total_consistent = sum(r.get('consistent_samples', 0) for r in overall_results.values() if 'error' not in r)
        overall_rate = (total_consistent / total_samples * 100) if total_samples > 0 else 0
        
        print(f"\n{'='*60}")
        print("OVERALL SUMMARY")
        print(f"{'='*60}")
        print(f"Datasets Validated: {len([r for r in overall_results.values() if 'error' not in r])}")
        print(f"Total Samples:      {total_samples}")
        print(f"Total Consistent:   {total_consistent}")
        print(f"Overall Rate:       {overall_rate:.2f}%")
        print(f"{'='*60}")
    
    # Save detailed report if requested
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(overall_results, f, indent=2, ensure_ascii=False)
        print(f"\nDetailed report saved to: {args.output}")


if __name__ == "__main__":
    main() 