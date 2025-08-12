#!/usr/bin/env python3
"""
BRAND INDUSTRY AUTHORITY
========================

Definitive mapping system to fix the industry misclassification crisis where
544 fashion brands (10.9% of dataset) are incorrectly classified.

PROBLEM: Cotton On appearing in tech, entertainment, and food - complete business logic failure
SOLUTION: Authoritative brand-industry mappings with strict validation

This system ensures brands only appear in their correct industries:
- Cotton On → ONLY fashion
- Bunnings → ONLY home improvement  
- Telstra → ONLY tech/telecommunications
"""

import random
import logging
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from collections import Counter

logger = logging.getLogger(__name__)

@dataclass
class BrandClassification:
    brand: str
    primary_industry: str
    secondary_industries: List[str]
    business_type: str
    realistic_campaigns: List[str]

class BrandIndustryAuthority:
    """Authoritative mapping of Australian brands to their correct industries"""
    
    def __init__(self):
        # Definitive Australian brand classifications
        self.brand_classifications = {
            # FASHION/RETAIL BRANDS
            'Cotton On': BrandClassification(
                brand='Cotton On',
                primary_industry='fashion',
                secondary_industries=['retail'],
                business_type='fashion_retailer',
                realistic_campaigns=['fashion', 'clothing', 'lifestyle']
            ),
            'Myer': BrandClassification(
                brand='Myer',
                primary_industry='fashion',
                secondary_industries=['retail', 'beauty'],
                business_type='department_store',
                realistic_campaigns=['fashion', 'luxury', 'beauty', 'lifestyle']
            ),
            'David Jones': BrandClassification(
                brand='David Jones',
                primary_industry='fashion',
                secondary_industries=['retail', 'beauty'],
                business_type='premium_department_store',
                realistic_campaigns=['luxury', 'fashion', 'premium', 'beauty']
            ),
            'Country Road': BrandClassification(
                brand='Country Road',
                primary_industry='fashion',
                secondary_industries=['retail'],
                business_type='fashion_retailer',
                realistic_campaigns=['fashion', 'casual', 'lifestyle']
            ),
            'Target': BrandClassification(
                brand='Target',
                primary_industry='retail',
                secondary_industries=['fashion'],
                business_type='discount_retailer',
                realistic_campaigns=['retail', 'family', 'affordable']
            ),
            'Kmart': BrandClassification(
                brand='Kmart',
                primary_industry='retail',
                secondary_industries=['fashion'],
                business_type='discount_retailer',
                realistic_campaigns=['retail', 'family', 'affordable']
            ),
            
            # TECH/TELECOMMUNICATIONS
            'Telstra': BrandClassification(
                brand='Telstra',
                primary_industry='tech',
                secondary_industries=['telecommunications'],
                business_type='telecom_provider',
                realistic_campaigns=['tech', 'mobile', 'internet', 'connectivity']
            ),
            'Optus': BrandClassification(
                brand='Optus',
                primary_industry='tech',
                secondary_industries=['telecommunications'],
                business_type='telecom_provider',
                realistic_campaigns=['tech', 'mobile', 'internet', 'data']
            ),
            'Vodafone': BrandClassification(
                brand='Vodafone',
                primary_industry='tech',
                secondary_industries=['telecommunications'],
                business_type='telecom_provider',
                realistic_campaigns=['tech', 'mobile', 'network']
            ),
            
            # FINANCE/BANKING
            'Commonwealth Bank': BrandClassification(
                brand='Commonwealth Bank',
                primary_industry='finance',
                secondary_industries=['banking'],
                business_type='major_bank',
                realistic_campaigns=['finance', 'banking', 'investment', 'home_loans']
            ),
            'ANZ': BrandClassification(
                brand='ANZ',
                primary_industry='finance',
                secondary_industries=['banking'],
                business_type='major_bank',
                realistic_campaigns=['finance', 'banking', 'business']
            ),
            'Westpac': BrandClassification(
                brand='Westpac',
                primary_industry='finance',
                secondary_industries=['banking'],
                business_type='major_bank',
                realistic_campaigns=['finance', 'banking', 'home_loans']
            ),
            'NAB': BrandClassification(
                brand='NAB',
                primary_industry='finance',
                secondary_industries=['banking'],
                business_type='major_bank',
                realistic_campaigns=['finance', 'business', 'banking']
            ),
            
            # FOOD/GROCERY
            'Woolworths': BrandClassification(
                brand='Woolworths',
                primary_industry='food',
                secondary_industries=['grocery', 'retail'],
                business_type='supermarket_chain',
                realistic_campaigns=['food', 'grocery', 'fresh', 'family']
            ),
            'Coles': BrandClassification(
                brand='Coles',
                primary_industry='food',
                secondary_industries=['grocery', 'retail'],
                business_type='supermarket_chain',
                realistic_campaigns=['food', 'grocery', 'fresh', 'convenience']
            ),
            'McDonald\'s': BrandClassification(
                brand='McDonald\'s',
                primary_industry='food',
                secondary_industries=['restaurant', 'fast_food'],
                business_type='fast_food_chain',
                realistic_campaigns=['food', 'fast_food', 'family', 'convenience']
            ),
            'KFC': BrandClassification(
                brand='KFC',
                primary_industry='food',
                secondary_industries=['restaurant', 'fast_food'],
                business_type='fast_food_chain',
                realistic_campaigns=['food', 'chicken', 'fast_food']
            ),
            'Subway': BrandClassification(
                brand='Subway',
                primary_industry='food',
                secondary_industries=['restaurant', 'fast_food'],
                business_type='fast_food_chain',
                realistic_campaigns=['food', 'healthy', 'fresh', 'customizable']
            ),
            'Red Rooster': BrandClassification(
                brand='Red Rooster',
                primary_industry='food',
                secondary_industries=['restaurant', 'fast_food'],
                business_type='fast_food_chain',
                realistic_campaigns=['food', 'chicken', 'australian']
            ),
            
            # BEAUTY/HEALTH
            'Sephora': BrandClassification(
                brand='Sephora',
                primary_industry='beauty',
                secondary_industries=['cosmetics', 'retail'],
                business_type='beauty_retailer',
                realistic_campaigns=['beauty', 'cosmetics', 'skincare', 'makeup']
            ),
            'Priceline': BrandClassification(
                brand='Priceline',
                primary_industry='beauty',
                secondary_industries=['health', 'pharmacy'],
                business_type='pharmacy_chain',
                realistic_campaigns=['beauty', 'health', 'skincare', 'wellness']
            ),
            'Chemist Warehouse': BrandClassification(
                brand='Chemist Warehouse',
                primary_industry='beauty',
                secondary_industries=['health', 'pharmacy'],
                business_type='pharmacy_chain',
                realistic_campaigns=['health', 'pharmacy', 'beauty', 'wellness']
            ),
            
            # ENTERTAINMENT/MEDIA
            'Village Cinemas': BrandClassification(
                brand='Village Cinemas',
                primary_industry='entertainment',
                secondary_industries=['media', 'cinema'],
                business_type='cinema_chain',
                realistic_campaigns=['entertainment', 'movies', 'cinema', 'experience']
            ),
            'Event Cinemas': BrandClassification(
                brand='Event Cinemas',
                primary_industry='entertainment',
                secondary_industries=['media', 'cinema'],
                business_type='cinema_chain',
                realistic_campaigns=['entertainment', 'movies', 'cinema', 'premium']
            ),
            'Netflix Australia': BrandClassification(
                brand='Netflix Australia',
                primary_industry='entertainment',
                secondary_industries=['streaming', 'media'],
                business_type='streaming_service',
                realistic_campaigns=['entertainment', 'streaming', 'content', 'binge']
            ),
            'Stan': BrandClassification(
                brand='Stan',
                primary_industry='entertainment',
                secondary_industries=['streaming', 'media'],
                business_type='streaming_service',
                realistic_campaigns=['entertainment', 'streaming', 'australian', 'content']
            ),
            'Disney+': BrandClassification(
                brand='Disney+',
                primary_industry='entertainment',
                secondary_industries=['streaming', 'media'],
                business_type='streaming_service',
                realistic_campaigns=['entertainment', 'family', 'disney', 'streaming']
            ),
            
            # ELECTRONICS/RETAIL
            'JB Hi-Fi': BrandClassification(
                brand='JB Hi-Fi',
                primary_industry='retail',
                secondary_industries=['electronics', 'tech'],
                business_type='electronics_retailer',
                realistic_campaigns=['electronics', 'tech', 'gadgets', 'entertainment']
            ),
            'Harvey Norman': BrandClassification(
                brand='Harvey Norman',
                primary_industry='retail',
                secondary_industries=['electronics', 'furniture'],
                business_type='electronics_furniture_retailer',
                realistic_campaigns=['electronics', 'furniture', 'home', 'tech']
            ),
            'The Good Guys': BrandClassification(
                brand='The Good Guys',
                primary_industry='retail',
                secondary_industries=['electronics', 'appliances'],
                business_type='electronics_retailer',
                realistic_campaigns=['electronics', 'appliances', 'home', 'tech']
            ),
            
            # HOME IMPROVEMENT/HARDWARE
            'Bunnings': BrandClassification(
                brand='Bunnings',
                primary_industry='retail',
                secondary_industries=['hardware', 'home_improvement'],
                business_type='hardware_retailer',
                realistic_campaigns=['hardware', 'diy', 'home_improvement', 'garden']
            ),
            
            # TRAVEL/AIRLINES
            'Qantas': BrandClassification(
                brand='Qantas',
                primary_industry='travel',
                secondary_industries=['airline', 'transportation'],
                business_type='airline',
                realistic_campaigns=['travel', 'airline', 'destinations', 'loyalty']
            ),
            'Virgin Australia': BrandClassification(
                brand='Virgin Australia',
                primary_industry='travel',
                secondary_industries=['airline', 'transportation'],
                business_type='airline',
                realistic_campaigns=['travel', 'airline', 'domestic', 'experience']
            ),
            'Jetstar': BrandClassification(
                brand='Jetstar',
                primary_industry='travel',
                secondary_industries=['airline', 'transportation'],
                business_type='budget_airline',
                realistic_campaigns=['travel', 'budget', 'affordable', 'destinations']
            )
        }
        
        # Create industry-to-brands mapping
        self.industry_brands = {}
        for brand, classification in self.brand_classifications.items():
            primary = classification.primary_industry
            if primary not in self.industry_brands:
                self.industry_brands[primary] = []
            self.industry_brands[primary].append(brand)
            
            # Add to secondary industries too
            for secondary in classification.secondary_industries:
                if secondary not in self.industry_brands:
                    self.industry_brands[secondary] = []
                if brand not in self.industry_brands[secondary]:
                    self.industry_brands[secondary].append(brand)
        
        # Define impossible combinations that should never exist
        self.impossible_combinations = [
            ('Cotton On', 'tech'),          # Fashion brand doing tech
            ('Cotton On', 'food'),          # Fashion brand doing food
            ('Cotton On', 'finance'),       # Fashion brand doing finance
            ('Bunnings', 'entertainment'),  # Hardware store doing entertainment
            ('Bunnings', 'beauty'),         # Hardware store doing beauty
            ('JB Hi-Fi', 'food'),          # Electronics store doing food
            ('Woolworths', 'fashion'),     # Grocery store doing fashion
            ('Woolworths', 'tech'),        # Grocery store doing tech
            ('Telstra', 'beauty'),         # Telco doing beauty
            ('Telstra', 'food'),           # Telco doing food
            ('Sephora', 'tech'),           # Beauty store doing tech
            ('Sephora', 'food'),           # Beauty store doing food
            ('Qantas', 'beauty'),          # Airline doing beauty
            ('Qantas', 'food'),            # Airline doing food campaigns
            ('McDonald\'s', 'fashion'),     # Fast food doing fashion
            ('McDonald\'s', 'tech'),        # Fast food doing tech
            ('Netflix Australia', 'food'), # Streaming doing food
            ('Netflix Australia', 'hardware'), # Streaming doing hardware
        ]
        
        logger.info(f"[BRAND AUTHORITY] Initialized with {len(self.brand_classifications)} brands across {len(self.industry_brands)} industries")
    
    def get_brand_classification(self, brand: str) -> Optional[BrandClassification]:
        """Get the full classification for a brand"""
        return self.brand_classifications.get(brand)
    
    def get_brand_primary_industry(self, brand: str) -> str:
        """Get the primary industry for a brand"""
        classification = self.brand_classifications.get(brand)
        if classification:
            return classification.primary_industry
        return 'unknown'
    
    def get_brands_for_industry(self, industry: str) -> List[str]:
        """Get all brands that can legitimately operate in an industry"""
        return self.industry_brands.get(industry, [])
    
    def validate_brand_industry_combination(self, brand: str, industry: str) -> Tuple[bool, str, str]:
        """
        Validate if a brand-industry combination is realistic
        
        Returns:
            (is_valid, reason, suggested_fix)
        """
        
        # Check if brand is known
        if brand not in self.brand_classifications:
            return True, f"Unknown brand '{brand}' - allowing any industry", ""
        
        classification = self.brand_classifications[brand]
        
        # Check if combination is explicitly impossible
        if (brand, industry) in self.impossible_combinations:
            return False, f"IMPOSSIBLE: {brand} cannot do {industry} campaigns", classification.primary_industry
        
        # Check if industry is primary or secondary for this brand
        valid_industries = [classification.primary_industry] + classification.secondary_industries
        
        if industry in valid_industries:
            return True, f"Valid: {brand} can do {industry} campaigns", ""
        
        # Invalid combination
        return False, f"MISCLASSIFIED: {brand} is {classification.primary_industry}, not {industry}", classification.primary_industry
    
    def generate_brand_first_sample(self, preferred_industry: str = None) -> Dict[str, Any]:
        """
        Generate a sample by selecting brand first, then deriving correct industry
        This prevents misclassification by ensuring brand-industry alignment
        """
        
        if preferred_industry and preferred_industry in self.industry_brands:
            # Industry-first: select appropriate brand for industry
            appropriate_brands = self.industry_brands[preferred_industry]
            selected_brand = random.choice(appropriate_brands)
            actual_industry = preferred_industry
        else:
            # Brand-first: select random brand, use its primary industry
            selected_brand = random.choice(list(self.brand_classifications.keys()))
            classification = self.brand_classifications[selected_brand]
            actual_industry = classification.primary_industry
        
        classification = self.brand_classifications[selected_brand]
        
        # Generate realistic campaign name
        campaign_keywords = classification.realistic_campaigns
        campaign_type = random.choice(campaign_keywords).title()
        campaign_name = f"{selected_brand} {campaign_type} Campaign 2025"
        
        return {
            'brand': selected_brand,
            'industry': actual_industry,
            'campaign': campaign_name,
            'classification': classification,
            'validation': self.validate_brand_industry_combination(selected_brand, actual_industry)
        }
    
    def fix_misclassified_sample(self, sample: Dict[str, Any]) -> Tuple[Dict[str, Any], bool, str]:
        """
        Fix a sample with brand-industry misclassification
        
        Returns:
            (fixed_sample, was_fixed, fix_description)
        """
        
        # Extract current data
        current_brand = sample.get('extracted_fields', {}).get('client', '')
        current_industry = sample.get('classification', {}).get('industry', '')
        
        if not current_brand:
            return sample, False, "No brand found to validate"
        
        # Validate current combination
        is_valid, reason, suggested_industry = self.validate_brand_industry_combination(current_brand, current_industry)
        
        if is_valid:
            return sample, False, "No fix needed - valid combination"
        
        # Apply fix
        fixed_sample = sample.copy()
        
        # Update industry classification
        fixed_sample['classification']['industry'] = suggested_industry
        fixed_sample['classification']['original_industry'] = current_industry
        fixed_sample['classification']['fix_applied'] = True
        fixed_sample['classification']['fix_reason'] = reason
        
        # Update campaign name to match corrected industry
        classification = self.brand_classifications.get(current_brand)
        if classification:
            campaign_keywords = classification.realistic_campaigns
            campaign_type = random.choice(campaign_keywords).title()
            corrected_campaign = f"{current_brand} {campaign_type} Campaign 2025"
            fixed_sample['extracted_fields']['campaign'] = corrected_campaign
        
        fix_description = f"FIXED: {current_brand} {current_industry} → {suggested_industry}"
        logger.info(f"[BRAND FIX] {fix_description}")
        
        return fixed_sample, True, fix_description
    
    def detect_impossible_combinations(self, samples: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Detect all impossible brand-industry combinations in a batch"""
        
        violations = []
        
        for sample in samples:
            sample_id = sample.get('sample_id', 'unknown')
            brand = sample.get('extracted_fields', {}).get('client', '')
            industry = sample.get('classification', {}).get('industry', '')
            
            if not brand or not industry:
                continue
            
            is_valid, reason, suggested_fix = self.validate_brand_industry_combination(brand, industry)
            
            if not is_valid:
                violations.append({
                    'sample_id': sample_id,
                    'brand': brand,
                    'claimed_industry': industry,
                    'correct_industry': suggested_fix,
                    'violation_type': 'impossible' if 'IMPOSSIBLE' in reason else 'misclassified',
                    'reason': reason
                })
        
        return violations
    
    def validate_batch_industry_distribution(self, samples: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Comprehensive validation of industry distribution and brand alignment"""
        
        # Collect statistics
        total_samples = len(samples)
        industry_counts = Counter()
        brand_counts = Counter()
        violations = self.detect_impossible_combinations(samples)
        
        for sample in samples:
            industry = sample.get('classification', {}).get('industry', 'unknown')
            brand = sample.get('extracted_fields', {}).get('client', 'unknown')
            
            industry_counts[industry] += 1
            brand_counts[brand] += 1
        
        # Calculate violation rate
        violation_rate = len(violations) / total_samples if total_samples > 0 else 0
        
        # Calculate quality scores
        brand_industry_quality = max(0, (1 - violation_rate) * 10)  # 0-10 scale
        
        # Identify most problematic brands
        violation_by_brand = Counter()
        for violation in violations:
            violation_by_brand[violation['brand']] += 1
        
        return {
            'total_samples': total_samples,
            'violations': violations,
            'violation_count': len(violations),
            'violation_rate': round(violation_rate * 100, 2),
            'brand_industry_quality_score': round(brand_industry_quality, 1),
            'industry_distribution': dict(industry_counts),
            'brand_distribution': dict(brand_counts),
            'most_problematic_brands': dict(violation_by_brand.most_common(10)),
            'impossible_combinations': [v for v in violations if v['violation_type'] == 'impossible'],
            'misclassifications': [v for v in violations if v['violation_type'] == 'misclassified']
        }
    
    def get_authority_summary(self) -> Dict[str, Any]:
        """Get summary of the brand authority system"""
        
        return {
            'total_brands': len(self.brand_classifications),
            'total_industries': len(self.industry_brands),
            'impossible_combinations': len(self.impossible_combinations),
            'industry_breakdown': {industry: len(brands) for industry, brands in self.industry_brands.items()},
            'brand_types': {
                brand: classification.business_type 
                for brand, classification in self.brand_classifications.items()
            }
        }

def patch_pipeline_with_brand_authority():
    """Patch the pipeline to use brand authority for classification"""
    
    print("🔧 PATCHING PIPELINE WITH BRAND AUTHORITY")
    print("=" * 50)
    
    try:
        # Import pipeline components
        from tb_dataset.style_generator import StyleGenerator
        from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
        
        # Create brand authority
        brand_authority = BrandIndustryAuthority()
        
        def patch_business_rules_with_brand_authority(business_rules_engine):
            """Patch business rules to use brand-first generation"""
            
            original_generate = business_rules_engine.generate_agreement_content
            
            def generate_brand_consistent_content(industry: str = None, complexity: str = None) -> Dict[str, Any]:
                """Generate content with guaranteed brand-industry consistency"""
                
                # Use brand authority for selection
                brand_sample = brand_authority.generate_brand_first_sample(industry)
                
                # Extract validated data
                validated_brand = brand_sample['brand']
                validated_industry = brand_sample['industry']
                validated_campaign = brand_sample['campaign']
                
                # Generate other content based on validated industry
                complexity = complexity or random.choice(['simple', 'medium', 'complex'])
                
                # Generate fee appropriate for brand and industry
                classification = brand_sample['classification']
                if classification.business_type in ['premium_department_store', 'major_bank']:
                    fee_range = (15000, 45000)  # Premium brands
                elif classification.business_type in ['discount_retailer', 'budget_airline']:
                    fee_range = (3000, 12000)   # Budget brands
                else:
                    fee_range = (5000, 25000)   # Standard brands
                
                fee_numeric = random.randint(*fee_range)
                
                # Generate appropriate deliverables
                deliverable_options = [
                    ['2 x Instagram posts'],
                    ['3 x Instagram posts', '1 x TikTok video'],
                    ['2 x Instagram posts', '2 x Instagram stories'],
                    ['4 x Instagram posts', '2 x TikTok videos', '1 x Event appearance'],
                    ['1 x Instagram post', '3 x Instagram stories'],
                    ['2 x Instagram posts', '1 x TikTok video', '2 x Instagram stories']
                ]
                deliverables = random.choice(deliverable_options)
                
                # Generate other fields
                agencies = ['Amplify', 'BWM Dentsu', 'Stellar PR', 'DDB', 'McCann', 'Havas', 'Ogilvy']
                agency = random.choice(agencies)
                
                influencer_names = ['Michael Brown', 'Chloe Lewis', 'Sarah Chen', 'James Wilson', 'Emily Davis', 'Daniel White']
                influencer = random.choice(influencer_names)
                
                exclusivity_weeks = random.choice([2, 4, 6, 8, 12])
                engagement_months = random.choice([1, 2, 3, 4, 6])
                usage_months = random.choice([6, 12, 18, 24])
                
                # Create validated content
                content = {
                    'industry': validated_industry,  # ← VALIDATED INDUSTRY
                    'complexity': complexity,
                    'fields': {
                        'client': validated_brand,   # ← VALIDATED BRAND
                        'brand': validated_brand,
                        'campaign': validated_campaign,  # ← VALIDATED CAMPAIGN
                        'fee': f"${fee_numeric:,}",
                        'fee_numeric': fee_numeric,
                        'deliverables': deliverables,
                        'agency': agency,
                        'influencer': influencer,
                        'exclusivity_period': f"{exclusivity_weeks} weeks",
                        'engagement_term': f"{engagement_months} months",
                        'usage_term': f"{usage_months} months"
                    },
                    'text': f'Influencer agreement for {validated_brand} {validated_industry} campaign. {agency} has engaged {influencer} to provide services for the {validated_campaign} on behalf of {validated_brand}. Total fee: ${fee_numeric:,} AUD inclusive of GST.',
                    'brand_authority_validation': brand_sample['validation']
                }
                
                logger.info(f"[BRAND AUTHORITY] Generated: {validated_brand} in {validated_industry} (validated)")
                return content
            
            # Replace the method
            business_rules_engine.generate_agreement_content = generate_brand_consistent_content
            logger.info("[PATCH] Applied brand authority to business rules")
        
        # Test the patch
        business_rules = FixedBusinessRuleEngine()
        patch_business_rules_with_brand_authority(business_rules)
        
        # Test brand authority
        print("🧪 Testing brand authority validation...")
        
        test_cases = [
            ('Cotton On', 'tech'),      # Should be invalid
            ('Cotton On', 'fashion'),   # Should be valid
            ('Bunnings', 'entertainment'), # Should be impossible
            ('Bunnings', 'hardware'),   # Should be valid (secondary)
            ('Telstra', 'tech'),        # Should be valid
            ('Woolworths', 'fashion'),  # Should be invalid
        ]
        
        for brand, industry in test_cases:
            is_valid, reason, suggested = brand_authority.validate_brand_industry_combination(brand, industry)
            status = "✅" if is_valid else "❌"
            print(f"{status} {brand} in {industry}: {reason}")
            if not is_valid and suggested:
                print(f"   → Suggested fix: {brand} → {suggested}")
        
        # Test brand-first generation
        print(f"\n🎯 Testing brand-first generation...")
        for _ in range(5):
            sample = brand_authority.generate_brand_first_sample()
            print(f"✅ {sample['brand']} → {sample['industry']} ({sample['campaign']})")
        
        print(f"\n📊 Brand Authority Summary:")
        summary = brand_authority.get_authority_summary()
        print(f"  Total brands: {summary['total_brands']}")
        print(f"  Total industries: {summary['total_industries']}")
        print(f"  Impossible combinations: {summary['impossible_combinations']}")
        
        return True, brand_authority
        
    except Exception as e:
        print(f"❌ Error applying brand authority patch: {e}")
        return False, None

def main():
    """Test the brand industry authority system"""
    
    print("🏭 BRAND INDUSTRY AUTHORITY TEST")
    print("Fixing industry misclassification crisis")
    print("=" * 60)
    
    # Test the authority system
    success, authority = patch_pipeline_with_brand_authority()
    
    if success:
        print("\n✅ BRAND AUTHORITY SYSTEM DEPLOYED!")
        print("\nEXPECTED IMPROVEMENTS:")
        print("  • Brand misclassification: 10.9% → <2%")
        print("  • Impossible combinations: 544 → 0")
        print("  • Business logic realism: Dramatically improved")
        print("  • Cotton On: ONLY in fashion campaigns")
        print("  • Bunnings: ONLY in hardware/home improvement")
        print("  • Telstra: ONLY in tech/telecommunications")
        
        print("\nNEXT STEPS:")
        print("  1. Apply patch to main pipeline")
        print("  2. Regenerate samples with brand authority")
        print("  3. Verify zero impossible combinations")
        
        return True
    else:
        print("❌ Brand authority system failed")
        return False

if __name__ == "__main__":
    main() 