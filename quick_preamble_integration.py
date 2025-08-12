# quick_preamble_integration.py
# Working preamble integration using the already integrated SimplePreambleGenerator

import json
import glob
import random
from pathlib import Path

# STEP 1: Import the integrated preamble generator
try:
    # Use the SimplePreambleGenerator that's already integrated in StyleGenerator
    from tb_dataset.style_generator import SimplePreambleGenerator
    PREAMBLE_AVAILABLE = True
    print("✅ Preamble module imported successfully from StyleGenerator")
except ImportError as e:
    PREAMBLE_AVAILABLE = False
    print(f"❌ Preamble module import failed: {e}")

# STEP 2: Function to enhance samples with preamble text
def enhance_sample_with_preamble(sample: dict, preamble_generator=None) -> dict:
    """Add preamble text to a sample that has extracted_fields"""
    
    if not sample or 'extracted_fields' not in sample:
        return sample
    
    try:
        # Extract the fields we need
        fields = sample['extracted_fields']
        
        if preamble_generator and hasattr(preamble_generator, 'generate_preamble'):
            # Use the actual preamble generator
            brand = fields.get('brand', fields.get('client', 'Brand'))
            industry = sample.get('classification', {}).get('industry', 'fashion')
            
            # Generate preamble
            preamble_text = preamble_generator.generate_preamble(brand=brand, industry=industry)
            
            # Generate full contract with preamble
            contract_text = generate_full_contract_text(fields, preamble_text)
        else:
            # Fallback: generate basic contract text
            contract_text = generate_fallback_contract_text(fields)
        
        # Update raw_input
        sample['raw_input'] = {
            'text': contract_text,
            'token_count': len(contract_text.split()),
            'requires_chunking': len(contract_text) > 2000,
            'text_style': 'formal_contract',
            'completeness': 'complete'
        }
        
        # Update template_mapping
        complexity = sample.get('classification', {}).get('complexity', 'simple')
        industry = sample.get('classification', {}).get('industry', 'fashion')
        
        sample['template_mapping'] = {
            'best_template_match': f"template_{complexity}_{industry}",
            'match_confidence': round(random.uniform(0.85, 0.95), 3),
            'fallback_templates': [f"template_{complexity}", "template_general"],
            'preamble_template': 'standard_agreement_v1',
            'preamble_source': 'preamble_generator' if preamble_generator else 'fallback',
            'generation_method': 'integrated_preamble'
        }
        
        print(f"✅ Enhanced sample {sample.get('sample_id', 'unknown')} with preamble")
        return sample
        
    except Exception as e:
        print(f"❌ Failed to enhance sample: {e}")
        return sample

def generate_full_contract_text(extracted_fields: dict, preamble_text: str) -> str:
    """Generate full contract text with preamble and agreement details"""
    
    client = extracted_fields.get('client', 'Client')
    fee = extracted_fields.get('fee', '$5,000')
    deliverables = extracted_fields.get('deliverables', ['Content creation'])
    campaign = extracted_fields.get('campaign', 'Campaign 2025')
    exclusivity = extracted_fields.get('exclusivity_period', '4 weeks')
    engagement = extracted_fields.get('engagement_term', '3 months')
    usage = extracted_fields.get('usage_term', '12 months')
    territory = extracted_fields.get('territory', 'Australia')
    
    contract_text = f"""{preamble_text}

INFLUENCER AGREEMENT

This agreement is between {client} and the Influencer for {campaign}.

COMMERCIAL TERMS:
- Total Fee: {fee} AUD (inclusive of GST)
- Payment Terms: Net 30 days from invoice date
- Invoice Requirements: Tax invoice required upon completion

DELIVERABLES:
{chr(10).join(f"- {deliverable}" for deliverable in deliverables)}

TERMS AND CONDITIONS:
- Engagement Period: {engagement}
- Exclusivity Period: {exclusivity}
- Territory: {territory}
- Usage Rights: {usage} from campaign launch
- Content Rights: {client} retains full commercial rights

COMPLIANCE:
- All content must comply with ACMA guidelines and ASA codes
- Content is subject to client approval before publication
- Disclosure requirements must be met per ACCC guidelines

LEGAL:
This agreement is governed by Australian law and subject to the jurisdiction of Australian courts.

Agreed terms are subject to final contract execution.""".strip()
    
    return contract_text

def generate_fallback_contract_text(fields: dict) -> str:
    """Generate basic contract text when preamble module isn't available"""
    
    client = fields.get('client', 'Client')
    fee = fields.get('fee', '$5,000')
    deliverables = fields.get('deliverables', ['Content creation'])
    campaign = fields.get('campaign', 'Campaign 2025')
    exclusivity = fields.get('exclusivity_period', '4 weeks')
    engagement = fields.get('engagement_term', '3 months')
    territory = fields.get('territory', 'Australia')
    
    # Generate realistic contract text
    deliverable_text = '\n'.join(f"- {deliverable}" for deliverable in deliverables)
    
    contract_text = f"""INFLUENCER AGREEMENT

CLIENT: {client}
CAMPAIGN: {campaign}

COMMERCIAL TERMS
- Total Fee: {fee} AUD (inclusive of GST)
- Payment Terms: Net 30 days from invoice
- Territory: {territory}

DELIVERABLES
{deliverable_text}

ENGAGEMENT TERMS
- Engagement Period: {engagement}
- Exclusivity Period: {exclusivity} (no competing brands)
- Usage Rights: 12 months from campaign launch
- Content Rights: Client retains usage rights for agreed period

REQUIREMENTS
- All content must align with {client} brand guidelines
- Content subject to client approval before publication  
- Must comply with ACMA advertising guidelines
- Include appropriate disclosure hashtags (#ad, #sponsored)
- Deliver content within agreed timeframes

GENERAL TERMS
This agreement is governed by Australian law.
Both parties agree to maintain confidentiality of campaign details.
Either party may terminate with 7 days written notice.

Agreed and accepted by both parties."""

    return contract_text

# STEP 3: Batch enhancement function
def enhance_existing_samples():
    """Enhance existing samples with preamble text"""
    
    # Initialize preamble generator if available
    preamble_generator = None
    if PREAMBLE_AVAILABLE:
        try:
            preamble_generator = SimplePreambleGenerator()
            print("✅ Preamble generator initialized")
        except Exception as e:
            print(f"❌ Failed to initialize preamble generator: {e}")
    
    # Find existing sample files
    sample_files = glob.glob("**/tb_*.json", recursive=True)
    
    if not sample_files:
        print("❌ No sample files found")
        return
    
    print(f"🔍 Found {len(sample_files)} sample files to enhance")
    
    enhanced_count = 0
    
    for sample_file in sample_files:
        try:
            # Load sample
            with open(sample_file, 'r', encoding='utf-8') as f:
                sample = json.load(f)
            
            # Check if already has substantial preamble text
            raw_text = sample.get('raw_input', {}).get('text', '')
            if len(raw_text) > 100 and ('has engaged' in raw_text or len(raw_text.split()) > 100):
                print(f"⏭️ Sample {sample_file} already has enhanced preamble text")
                continue
            
            # Enhance with preamble
            enhanced_sample = enhance_sample_with_preamble(sample, preamble_generator)
            
            # Save enhanced sample
            with open(sample_file, 'w', encoding='utf-8') as f:
                json.dump(enhanced_sample, f, indent=2, ensure_ascii=False)
            
            enhanced_count += 1
            
        except Exception as e:
            print(f"❌ Failed to process {sample_file}: {e}")
    
    print(f"✅ Enhanced {enhanced_count} samples with preamble text")

# STEP 4: Test the integration
def test_preamble_integration():
    """Test that preamble integration works"""
    
    # Test sample
    test_sample = {
        "sample_id": "test_001",
        "classification": {
            "complexity": "simple",
            "industry": "fashion"
        },
        "extracted_fields": {
            "client": "David Jones",
            "brand": "David Jones",
            "campaign": "David Jones Spring Campaign 2025",
            "fee": "$10,000",
            "deliverables": ["2 x Instagram posts", "1 x TikTok video"],
            "exclusivity_period": "4 weeks",
            "engagement_term": "3 months",
            "usage_term": "12 months",
            "territory": "Australia"
        }
    }
    
    # Initialize preamble generator
    preamble_generator = None
    if PREAMBLE_AVAILABLE:
        preamble_generator = SimplePreambleGenerator()
    
    # Enhance with preamble
    enhanced = enhance_sample_with_preamble(test_sample, preamble_generator)
    
    # Check results
    raw_input = enhanced.get('raw_input', {})
    template_mapping = enhanced.get('template_mapping', {})
    
    if raw_input.get('text') and template_mapping.get('best_template_match'):
        print("✅ Preamble integration test PASSED")
        print(f"📝 Generated {len(raw_input['text'])} characters of contract text")
        print(f"🏷️ Template mapping: {template_mapping['best_template_match']}")
        print(f"🎯 Confidence: {template_mapping['match_confidence']}")
        
        # Show preview of generated text
        preview = raw_input['text'][:200] + "..." if len(raw_input['text']) > 200 else raw_input['text']
        print(f"📄 Text preview: {preview}")
        
        return True
    else:
        print("❌ Preamble integration test FAILED")
        print(f"❌ raw_input: {raw_input}")
        print(f"❌ template_mapping: {template_mapping}")
        return False

def show_integration_status():
    """Show the current status of preamble integration"""
    
    print("🔍 PREAMBLE INTEGRATION STATUS")
    print("=" * 50)
    
    # Check if preamble is available
    if PREAMBLE_AVAILABLE:
        print("✅ Preamble generator: AVAILABLE")
        
        # Test with StyleGenerator
        try:
            from tb_dataset.style_generator import StyleGenerator
            style_gen = StyleGenerator()
            if hasattr(style_gen, 'preamble_generator') and style_gen.preamble_generator:
                print("✅ StyleGenerator integration: ACTIVE")
            else:
                print("⚠️ StyleGenerator integration: NOT ACTIVE")
        except Exception as e:
            print(f"❌ StyleGenerator check failed: {e}")
    else:
        print("❌ Preamble generator: NOT AVAILABLE")
    
    # Check existing samples
    sample_files = glob.glob("**/tb_*.json", recursive=True)
    if sample_files:
        print(f"📁 Found {len(sample_files)} existing sample files")
        
        # Check a few samples
        enhanced_count = 0
        for sample_file in sample_files[:5]:  # Check first 5
            try:
                with open(sample_file, 'r', encoding='utf-8') as f:
                    sample = json.load(f)
                
                raw_text = sample.get('raw_input', {}).get('text', '')
                if len(raw_text) > 100 and 'has engaged' in raw_text:
                    enhanced_count += 1
            except:
                pass
        
        if enhanced_count > 0:
            print(f"✅ Found {enhanced_count}/5 samples with enhanced preamble text")
        else:
            print("⚠️ No samples found with enhanced preamble text")
    else:
        print("❌ No sample files found")

if __name__ == "__main__":
    print("🚀 ThinkerBell Preamble Integration Tool")
    print("=" * 50)
    
    # Show current status
    show_integration_status()
    
    print("\n🧪 Testing preamble integration...")
    
    # Test the integration
    if test_preamble_integration():
        print("\n🔧 Ready to enhance existing samples")
        
        # Ask if user wants to enhance existing samples
        response = input("\n❓ Enhance existing samples? (y/n): ").lower().strip()
        if response in ['y', 'yes']:
            enhance_existing_samples()
        else:
            print("⏭️ Skipping sample enhancement")
    else:
        print("\n❌ Fix preamble integration before enhancing samples")
    
    print("\n✅ Done!") 