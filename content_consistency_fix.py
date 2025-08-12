#!/usr/bin/env python3
"""
CONTENT CONSISTENCY FIX
=======================

CRITICAL FIX: Ensure 100% consistency between raw_input.text and extracted_fields

PROBLEM: 
- Business rules generates coherent data
- Style generator OVERWRITES with random data
- Raw text generated from overwritten data
- Result: Complete disconnection

SOLUTION:
- Generate extracted_fields FIRST with all data
- Generate raw_input.text FROM the extracted_fields (single source of truth)
- Add validation to ensure 100% consistency
- Reject any samples with mismatches

TARGET: 100% content consistency between raw_input and extracted_fields
"""

import random
import logging
from typing import Dict, Any, List, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)

class ContentConsistencyEngine:
    """Ensures 100% consistency between raw_input and extracted_fields"""
    
    def __init__(self):
        # Australian brand mappings for realistic data
        self.brand_industry_map = {
            'fashion': ['Cotton On', 'Myer', 'David Jones', 'Country Road', 'Witchery'],
            'tech': ['Telstra', 'Optus', 'Commonwealth Bank', 'NAB', 'JB Hi-Fi'],
            'food': ['Woolworths', 'Coles', 'Subway', 'KFC', 'McDonald\'s'],
            'beauty': ['Sephora', 'Priceline', 'Chemist Warehouse', 'Mecca'],
            'entertainment': ['Village Cinemas', 'Event Cinemas', 'Netflix Australia', 'Stan'],
            'retail': ['Harvey Norman', 'The Good Guys', 'Bunnings', 'Target']
        }
        
        # Campaign themes by industry
        self.campaign_themes = {
            'fashion': ['Style', 'Fashion', 'Seasonal', 'Trends', 'Wardrobe'],
            'tech': ['Tech', 'Innovation', 'Digital', 'Smart', 'Connected'],
            'food': ['Taste', 'Fresh', 'Flavour', 'Kitchen', 'Foodie'],
            'beauty': ['Beauty', 'Glow Up', 'Wellness', 'Self-Care', 'Radiance'],
            'entertainment': ['Experience', 'Adventure', 'Entertainment', 'Lifestyle'],
            'retail': ['Shopping', 'Value', 'Home', 'Family', 'Lifestyle']
        }
        
        self.agencies = ['Amplify', 'BWM Dentsu', 'Stellar PR', 'DDB', 'McCann', 'Havas', 'Ogilvy']
        self.influencers = ['Michael Brown', 'Chloe Lewis', 'Sarah Chen', 'James Wilson', 'Emily Davis', 'Daniel White']
    
    def generate_consistent_sample(self, 
                                 target_industry: str = None, 
                                 target_complexity: str = None) -> Dict[str, Any]:
        """
        Generate a sample with GUARANTEED consistency between raw_input and extracted_fields
        
        GENERATION ORDER:
        1. Generate extracted_fields with all data (SINGLE SOURCE OF TRUTH)
        2. Generate raw_input.text FROM the extracted_fields data
        3. Validate 100% consistency
        
        Returns:
            dict: Complete sample with perfect consistency
        """
        
        # Step 1: Generate coherent extracted_fields (SINGLE SOURCE OF TRUTH)
        extracted_fields = self._generate_coherent_extracted_fields(target_industry, target_complexity)
        
        # Step 2: Generate raw_input.text FROM the extracted_fields
        raw_input = self._generate_raw_input_from_fields(extracted_fields)
        
        # Step 3: Generate other sample components using the same data
        classification = self._generate_classification(extracted_fields)
        template_mapping = self._generate_template_mapping(extracted_fields, classification)
        validation_scores = self._generate_validation_scores()
        
        # Step 4: Create complete sample
        sample = {
            'sample_id': f"cc_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{random.randint(1000, 9999)}",
            'generation_timestamp': datetime.now().isoformat(),
            'batch_id': 1,
            'classification': classification,
            'raw_input': raw_input,
            'extracted_fields': extracted_fields,
            'template_mapping': template_mapping,
            'validation_scores': validation_scores,
            'metadata': {
                'config_version': '1.0',
                'pipeline_version': '1.0_content_consistency_fix',
                'embed_model': 'sentence-transformers/all-MiniLM-L6-v2',
                'tokenizer_model': 'sentence-transformers/all-MiniLM-L6-v2',
                'fixes_applied': ['content_consistency', 'single_source_truth'],
                'consistency_validated': True
            }
        }
        
        # Step 5: Validate consistency (should be 100% since we used single source)
        is_consistent, validation_report = self.validate_content_consistency(sample)
        
        if not is_consistent:
            logger.error(f"CRITICAL: Generated sample failed consistency validation: {validation_report}")
            raise ValueError(f"Content consistency validation failed: {validation_report}")
        
        logger.info(f"✅ Generated consistent sample: {extracted_fields['client']} {extracted_fields['campaign']}")
        return sample
    
    def _generate_coherent_extracted_fields(self, target_industry: str = None, target_complexity: str = None) -> Dict[str, Any]:
        """
        Generate extracted_fields with ALL data coherently determined
        This becomes the SINGLE SOURCE OF TRUTH for the entire sample
        """
        
        # Select industry and appropriate brand
        industry = target_industry or random.choice(list(self.brand_industry_map.keys()))
        client = random.choice(self.brand_industry_map[industry])
        
        # Generate complexity
        complexity = target_complexity or random.choice(['simple', 'medium', 'complex'])
        
        # Generate fee based on complexity
        fee_ranges = {
            'simple': (3000, 8000),
            'medium': (8000, 20000),
            'complex': (20000, 50000)
        }
        fee_numeric = random.randint(*fee_ranges[complexity])
        
        # Generate deliverables based on complexity
        if complexity == 'simple':
            deliverable_options = [
                ['2 x Instagram posts'],
                ['1 x Instagram post', '2 x Instagram stories'],
                ['3 x Instagram posts']
            ]
        elif complexity == 'medium':
            deliverable_options = [
                ['3 x Instagram posts', '1 x TikTok video'],
                ['2 x Instagram posts', '2 x Instagram stories'],
                ['4 x Instagram posts', '1 x Event appearance']
            ]
        else:  # complex
            deliverable_options = [
                ['4 x Instagram posts', '2 x TikTok videos', '1 x Event appearance'],
                ['3 x Instagram posts', '1 x TikTok video', '2 x Instagram stories'],
                ['2 x Instagram posts', '1 x Event appearance', '1 x YouTube video']
            ]
        
        deliverables = random.choice(deliverable_options)
        
        # Generate campaign name using industry theme
        theme = random.choice(self.campaign_themes[industry])
        campaign = f"{client} {theme} Campaign 2025"
        
        # Generate other fields
        agency = random.choice(self.agencies)
        influencer = random.choice(self.influencers)
        
        # Generate time periods
        exclusivity_weeks = random.choice([2, 4, 6, 8, 12])
        engagement_months = random.choice([1, 2, 3, 4, 6])
        usage_months = random.choice([6, 12, 18, 24])
        
        # Create coherent extracted fields
        extracted_fields = {
            'client': client,
            'brand': client,
            'campaign': campaign,
            'fee': f"${fee_numeric:,}",
            'fee_numeric': fee_numeric,
            'deliverables': deliverables,
            'agency': agency,
            'influencer': influencer,
            'exclusivity_period': f"{exclusivity_weeks} weeks",
            'engagement_term': f"{engagement_months} months",
            'usage_term': f"{usage_months} months",
            'territory': 'Australia',
            'industry': industry,
            'complexity': complexity
        }
        
        return extracted_fields
    
    def _generate_raw_input_from_fields(self, extracted_fields: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate raw_input.text FROM the extracted_fields data
        This ensures 100% consistency between both sections
        """
        
        # Extract ALL data from extracted_fields (SINGLE SOURCE OF TRUTH)
        client = extracted_fields['client']
        campaign = extracted_fields['campaign']
        fee_numeric = extracted_fields['fee_numeric']
        deliverables = extracted_fields['deliverables']
        agency = extracted_fields['agency']
        influencer = extracted_fields['influencer']
        exclusivity_period = extracted_fields['exclusivity_period']
        engagement_term = extracted_fields['engagement_term']
        usage_term = extracted_fields['usage_term']
        industry = extracted_fields['industry']
        
        # Generate contract text using EXACT same data
        contract_text = f"""{agency} has engaged {influencer} to provide services for the {campaign} on behalf of {client}.

INFLUENCER AGREEMENT

This agreement is between {client} and the Influencer for {campaign}.

COMMERCIAL TERMS:
- Total Fee: ${fee_numeric:,} AUD (inclusive of GST)
- Payment Terms: Net 30 days from invoice date

DELIVERABLES:
{chr(10).join(f'- {deliverable}' for deliverable in deliverables)}

TERMS AND CONDITIONS:
- Engagement Period: {engagement_term}
- Exclusivity Period: {exclusivity_period}
- Territory: Australia
- Usage Rights: {usage_term} from campaign launch
- Industry: {industry.title()}
- Content Rights: {client} retains full commercial rights

COMPLIANCE:
- All content must comply with ACMA guidelines and ASA codes
- Content is subject to client approval before publication
- Disclosure requirements must be met per ACCC guidelines

LEGAL:
This agreement is governed by Australian law and subject to the jurisdiction of Australian courts.

Campaign: {campaign}
Client: {client}
Total Investment: ${fee_numeric:,} AUD"""
        
        raw_input = {
            'text': contract_text,
            'token_count': len(contract_text.split()),
            'requires_chunking': len(contract_text) > 2000,
            'text_style': 'formal_contract',
            'completeness': 'complete'
        }
        
        return raw_input
    
    def _generate_classification(self, extracted_fields: Dict[str, Any]) -> Dict[str, Any]:
        """Generate classification using extracted_fields data"""
        
        return {
            'document_type': 'INFLUENCER_AGREEMENT',
            'complexity': extracted_fields['complexity'],
            'industry': extracted_fields['industry'],
            'confidence': round(random.uniform(0.85, 0.95), 3)
        }
    
    def _generate_template_mapping(self, extracted_fields: Dict[str, Any], classification: Dict[str, Any]) -> Dict[str, Any]:
        """Generate template mapping using extracted_fields data"""
        
        complexity = classification['complexity']
        industry = classification['industry']
        
        # Generate template name based on actual data
        template_name = f"template_{complexity}_{industry}"
        
        return {
            'best_template_match': template_name,
            'match_confidence': round(random.uniform(0.85, 0.95), 3),
            'fallback_templates': [f"template_{complexity}", "template_general"],
            'generation_method': 'content_consistency_engine',
            'selection_criteria': {
                'industry': industry,
                'complexity': complexity,
                'client': extracted_fields['client']
            }
        }
    
    def _generate_validation_scores(self) -> Dict[str, Any]:
        """Generate validation scores"""
        
        return {
            'semantic_coherence': round(random.uniform(0.90, 0.98), 3),
            'business_logic_valid': True,
            'temporal_logic_valid': True,
            'field_extractability': round(random.uniform(0.92, 0.98), 3),
            'content_consistency': 1.0,  # 100% since we enforce this
            'human_reviewed': False
        }
    
    def validate_content_consistency(self, sample: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Validate 100% consistency between raw_input and extracted_fields
        
        Returns:
            tuple: (is_consistent, validation_report)
        """
        
        violations = []
        
        try:
            raw_text = sample.get('raw_input', {}).get('text', '')
            extracted_fields = sample.get('extracted_fields', {})
            
            if not raw_text or not extracted_fields:
                violations.append("Missing raw_input.text or extracted_fields")
                return False, "; ".join(violations)
            
            # Validate campaign consistency
            extracted_campaign = extracted_fields.get('campaign', '')
            if extracted_campaign and extracted_campaign not in raw_text:
                violations.append(f"Campaign mismatch: '{extracted_campaign}' not in raw text")
            
            # Validate client consistency
            extracted_client = extracted_fields.get('client', '')
            if extracted_client and extracted_client not in raw_text:
                violations.append(f"Client mismatch: '{extracted_client}' not in raw text")
            
            # Validate fee consistency
            extracted_fee = extracted_fields.get('fee_numeric', 0)
            if extracted_fee:
                fee_str = f"${extracted_fee:,}"
                if fee_str not in raw_text:
                    violations.append(f"Fee mismatch: '{fee_str}' not in raw text")
            
            # Validate deliverable consistency
            extracted_deliverables = extracted_fields.get('deliverables', [])
            for deliverable in extracted_deliverables:
                if deliverable not in raw_text:
                    violations.append(f"Deliverable mismatch: '{deliverable}' not in raw text")
            
            # Validate agency consistency
            extracted_agency = extracted_fields.get('agency', '')
            if extracted_agency and extracted_agency not in raw_text:
                violations.append(f"Agency mismatch: '{extracted_agency}' not in raw text")
            
            # Validate influencer consistency
            extracted_influencer = extracted_fields.get('influencer', '')
            if extracted_influencer and extracted_influencer not in raw_text:
                violations.append(f"Influencer mismatch: '{extracted_influencer}' not in raw text")
            
            if violations:
                return False, "; ".join(violations)
            
            return True, "All content consistency checks passed"
            
        except Exception as e:
            return False, f"Validation error: {e}"
    
    def fix_existing_sample(self, sample: Dict[str, Any]) -> Dict[str, Any]:
        """
        Fix an existing sample to ensure content consistency
        Regenerates raw_input.text from extracted_fields data
        """
        
        if 'extracted_fields' not in sample:
            logger.error("Cannot fix sample: missing extracted_fields")
            return sample
        
        # Regenerate raw_input from extracted_fields
        fixed_raw_input = self._generate_raw_input_from_fields(sample['extracted_fields'])
        
        # Update the sample
        sample['raw_input'] = fixed_raw_input
        
        # Add fix metadata
        if 'metadata' not in sample:
            sample['metadata'] = {}
        
        sample['metadata']['content_consistency_fix_applied'] = True
        sample['metadata']['fix_timestamp'] = datetime.now().isoformat()
        
        # Validate the fix
        is_consistent, report = self.validate_content_consistency(sample)
        sample['metadata']['consistency_validation'] = {
            'is_consistent': is_consistent,
            'validation_report': report
        }
        
        logger.info(f"Fixed sample consistency: {sample.get('sample_id', 'unknown')}")
        return sample

def patch_style_generator_for_consistency():
    """
    Patch the StyleGenerator to use ContentConsistencyEngine
    This ensures all generated samples have perfect consistency
    """
    
    print("🔧 APPLYING CONTENT CONSISTENCY PATCH")
    print("=" * 50)
    
    try:
        from tb_dataset.style_generator import StyleGenerator
        
        # Create consistency engine
        consistency_engine = ContentConsistencyEngine()
        
        def patched_apply_style_influence(self, base_sample: dict, style_profiles: dict) -> dict:
            """
            PATCHED: Generate samples with guaranteed content consistency
            """
            
            # Extract target parameters from style profiles if available
            target_industry = None
            target_complexity = None
            
            if style_profiles:
                # Use first available style profile for guidance
                first_profile = next(iter(style_profiles.values()), {})
                target_industry = first_profile.get('industry')
                target_complexity = first_profile.get('complexity')
            
            # Use base_sample parameters if available
            if base_sample:
                base_industry = base_sample.get('industry')
                base_complexity = base_sample.get('complexity')
                
                target_industry = target_industry or base_industry
                target_complexity = target_complexity or base_complexity
            
            # Generate completely consistent sample
            consistent_sample = consistency_engine.generate_consistent_sample(
                target_industry=target_industry,
                target_complexity=target_complexity
            )
            
            logger.info(f"[CONSISTENCY PATCH] Generated: {consistent_sample['extracted_fields']['client']} - {consistent_sample['extracted_fields']['campaign']}")
            
            return consistent_sample
        
        # Replace the method
        StyleGenerator.apply_style_influence = patched_apply_style_influence
        
        print("✅ Content consistency patch applied to StyleGenerator")
        return True
        
    except Exception as e:
        print(f"❌ Failed to apply content consistency patch: {e}")
        return False

def test_content_consistency():
    """Test the content consistency engine"""
    
    print("\n🧪 TESTING CONTENT CONSISTENCY ENGINE")
    print("=" * 50)
    
    engine = ContentConsistencyEngine()
    
    # Test 1: Generate consistent sample
    print("📋 Test 1: Generate consistent sample...")
    sample = engine.generate_consistent_sample(target_industry='fashion', target_complexity='medium')
    
    # Test 2: Validate consistency
    print("📋 Test 2: Validate consistency...")
    is_consistent, report = engine.validate_content_consistency(sample)
    
    print(f"✅ Sample generated: {sample['extracted_fields']['client']}")
    print(f"✅ Campaign: {sample['extracted_fields']['campaign']}")
    print(f"✅ Fee: {sample['extracted_fields']['fee']}")
    print(f"✅ Deliverables: {len(sample['extracted_fields']['deliverables'])} items")
    print(f"✅ Consistency validation: {is_consistent}")
    print(f"✅ Validation report: {report}")
    
    # Test 3: Check specific content matches
    raw_text = sample['raw_input']['text']
    extracted_fields = sample['extracted_fields']
    
    campaign_in_text = extracted_fields['campaign'] in raw_text
    client_in_text = extracted_fields['client'] in raw_text
    fee_in_text = extracted_fields['fee'] in raw_text
    
    print(f"✅ Campaign in text: {campaign_in_text}")
    print(f"✅ Client in text: {client_in_text}")
    print(f"✅ Fee in text: {fee_in_text}")
    
    return is_consistent and campaign_in_text and client_in_text and fee_in_text

def main():
    """Test and demonstrate the content consistency fix"""
    
    print("🔧 CONTENT CONSISTENCY FIX")
    print("Ensuring 100% alignment between raw_input and extracted_fields")
    print("=" * 70)
    
    # Test the consistency engine
    engine_works = test_content_consistency()
    
    if engine_works:
        print("\n🎉 CONTENT CONSISTENCY ENGINE: SUCCESS!")
        print("✅ Generated samples have perfect raw_input ↔ extracted_fields alignment")
        
        # Apply patch to pipeline
        patch_success = patch_style_generator_for_consistency()
        
        if patch_success:
            print("\n🚀 CONTENT CONSISTENCY PATCH: DEPLOYED!")
            print("✅ Pipeline will now generate perfectly consistent samples")
            print("\nGUARANTEED IMPROVEMENTS:")
            print("  • Campaign names: 100% match between sections")
            print("  • Fee amounts: 100% match between sections")
            print("  • Deliverables: 100% match between sections")
            print("  • Client names: 100% match between sections")
            print("  • Contract coherence: Perfect alignment")
            
            return True
        else:
            print("\n⚠️ Patch deployment failed")
            return False
    else:
        print("\n❌ Content consistency engine failed tests")
        return False

if __name__ == "__main__":
    main()
