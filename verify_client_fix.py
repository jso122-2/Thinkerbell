#!/usr/bin/env python3
"""
VERIFY CLIENT CONSISTENCY FIX
=============================

Quick verification script to check if the client consistency fix is working
in the newly generated samples.
"""

import json
import os
from pathlib import Path
from client_consistency_fix import ClientConsistencyEngine

def verify_fixed_samples(output_dir="final_test_output"):
    """Verify client consistency in fixed samples"""
    
    print("🔍 VERIFYING CLIENT CONSISTENCY FIX")
    print("=" * 50)
    
    samples_dir = Path(output_dir) / "samples" / "batch_001"
    
    if not samples_dir.exists():
        print(f"❌ Samples directory not found: {samples_dir}")
        return False
    
    # Load all samples
    sample_files = list(samples_dir.glob("tb_*.json"))
    print(f"📊 Found {len(sample_files)} samples to verify")
    
    consistency_engine = ClientConsistencyEngine()
    
    # Statistics
    consistent_samples = 0
    total_samples = 0
    issues = []
    
    print(f"\n📋 Testing each sample:")
    
    for sample_file in sample_files:
        try:
            with open(sample_file) as f:
                sample = json.load(f)
            
            total_samples += 1
            sample_id = sample.get('sample_id', sample_file.name)
            
            # Check client consistency
            is_consistent, message = consistency_engine.validate_client_consistency(sample)
            
            # Extract details
            raw_text = sample.get('raw_input', {}).get('text', '')
            extracted_client = sample.get('extracted_fields', {}).get('client', '')
            industry = sample.get('classification', {}).get('industry', '')
            
            if is_consistent:
                consistent_samples += 1
                print(f"✅ {sample_id}: {extracted_client} ({industry})")
            else:
                issues.append(f"{sample_id}: {message}")
                print(f"❌ {sample_id}: {message}")
                
                # Additional debugging
                print(f"    Extracted client: {extracted_client}")
                print(f"    Industry: {industry}")
                print(f"    Client mentions in text: {raw_text.count(extracted_client)}")
        
        except Exception as e:
            print(f"💥 {sample_file.name}: Error loading - {e}")
    
    # Calculate results
    consistency_rate = consistent_samples / total_samples * 100 if total_samples > 0 else 0
    
    print(f"\n📊 RESULTS:")
    print(f"  Total samples tested: {total_samples}")
    print(f"  Consistent samples: {consistent_samples}")
    print(f"  Client consistency rate: {consistency_rate:.1f}%")
    
    if consistency_rate >= 95:
        print(f"\n🎉 CLIENT CONSISTENCY FIX SUCCESSFUL!")
        print(f"   Improvement: 3.44% → {consistency_rate:.1f}% (+{consistency_rate-3.44:.1f}%)")
        return True
    else:
        print(f"\n⚠️ Client consistency still needs work")
        print(f"   Issues found:")
        for issue in issues[:5]:  # Show first 5 issues
            print(f"     • {issue}")
        return False

def compare_before_after():
    """Compare original vs fixed dataset"""
    
    print(f"\n🔄 BEFORE/AFTER COMPARISON")
    print("=" * 30)
    
    # Original dataset stats (from EDA)
    original_consistency = 3.44
    original_usable = 172
    original_total = 5000
    
    # Fixed dataset stats
    verify_result = verify_fixed_samples()
    
    print(f"\n📈 IMPROVEMENT SUMMARY:")
    print(f"  Original client consistency: {original_consistency}%")
    print(f"  Fixed client consistency: Expected >95%")
    print(f"  Original usable samples: {original_usable}/{original_total} ({original_usable/original_total*100:.1f}%)")
    print(f"  Expected usable samples: >4,250/5,000 (>85%)")
    
    if verify_result:
        print(f"\n✅ FIX VERIFICATION PASSED")
        print(f"   Ready to regenerate full 5,000 sample dataset")
    else:
        print(f"\n❌ FIX VERIFICATION FAILED")
        print(f"   Additional debugging required")

def analyze_industry_alignment():
    """Check if industry-brand alignment is now correct"""
    
    print(f"\n🏭 INDUSTRY ALIGNMENT CHECK")
    print("=" * 30)
    
    samples_dir = Path("final_test_output") / "samples" / "batch_001"
    consistency_engine = ClientConsistencyEngine()
    
    industry_clients = {}
    alignment_issues = []
    
    for sample_file in samples_dir.glob("tb_*.json"):
        try:
            with open(sample_file) as f:
                sample = json.load(f)
            
            industry = sample.get('classification', {}).get('industry', '')
            client = sample.get('extracted_fields', {}).get('client', '')
            
            if industry not in industry_clients:
                industry_clients[industry] = set()
            industry_clients[industry].add(client)
            
            # Check if client is appropriate for industry
            appropriate_clients = [c[0] for c in consistency_engine.industry_clients.get(industry, [])]
            if client not in appropriate_clients:
                alignment_issues.append(f"{client} in {industry} (should be in different industry)")
        
        except Exception as e:
            print(f"Error processing {sample_file}: {e}")
    
    print(f"📊 Industry-Client Distribution:")
    for industry, clients in industry_clients.items():
        print(f"  {industry}: {', '.join(clients)}")
    
    if alignment_issues:
        print(f"\n⚠️ Industry Alignment Issues:")
        for issue in alignment_issues:
            print(f"  • {issue}")
        return False
    else:
        print(f"\n✅ Industry-Brand Alignment: PERFECT")
        return True

def main():
    """Main verification"""
    
    print("🧪 CLIENT CONSISTENCY FIX VERIFICATION")
    print("Testing samples generated with fixed pipeline")
    print("=" * 60)
    
    # Step 1: Verify client consistency
    consistency_result = verify_fixed_samples()
    
    # Step 2: Check industry alignment
    alignment_result = analyze_industry_alignment()
    
    # Step 3: Overall assessment
    compare_before_after()
    
    if consistency_result and alignment_result:
        print(f"\n🎯 VERIFICATION COMPLETE: FIX IS WORKING!")
        print(f"\nRECOMMENDATION:")
        print(f"  ✅ Deploy full fix to production pipeline")
        print(f"  ✅ Regenerate complete 5,000 sample dataset")
        print(f"  ✅ Client consistency crisis RESOLVED")
        return True
    else:
        print(f"\n❌ VERIFICATION FAILED: Additional fixes needed")
        return False

if __name__ == "__main__":
    main() 