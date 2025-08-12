#!/usr/bin/env python3
"""
Thinkerbell Dataset Augmentation Script

Multiplies the current synthetic dataset by a configurable factor using controlled 
mutations while preserving the exact schema and maintaining logical consistency.

Usage:
    python augment_dataset.py --multiplier 10 --seed 42
"""

import json
import argparse
import random
import numpy as np
import re
import os
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from copy import deepcopy
import glob

# Set up logging
def setup_logging(input_dir: str) -> logging.Logger:
    """Set up logging for augmentation process."""
    log_dir = Path(input_dir) / "logs"
    log_dir.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = log_dir / f"augmentation_{timestamp}.log"
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ]
    )
    
    return logging.getLogger(__name__)

# Entity pools by industry for controlled mutations
ENTITY_POOLS = {
    "food": {
        "brands": [
            "ALDI", "Woolworths", "Coles", "IGA", "Foodland", "Harris Farm Markets",
            "Organic Food Co", "Fresh Direct", "Food Connect", "Market Fresh",
            "Gourmet Garden", "Farm Fresh", "Green Grocer", "Village Foods",
            "Premium Pantry", "Natural Tucker", "Aussie Bites", "Food Hub"
        ],
        "clients": [
            "ALDI", "Woolworths", "Coles", "IGA", "Foodland", "Harris Farm Markets",
            "Organic Food Co", "Fresh Direct", "Food Connect", "Market Fresh"
        ],
        "agencies": [
            "DDB Sydney", "Ogilvy Melbourne", "Leo Burnett", "TBWA Sydney",
            "Publicis", "Saatchi & Saatchi", "McCann Melbourne", "Clemenger BBDO"
        ],
        "campaigns": [
            "{} Fresh Campaign 2025", "{} Seasonal Campaign 2025", "{} Foodie Campaign 2025",
            "{} Harvest Campaign 2025", "{} Natural Campaign 2025", "{} Organic Campaign 2025",
            "{} Farm Fresh Campaign 2025", "{} Gourmet Campaign 2025"
        ],
        "deliverable_swaps": {
            "Instagram posts": ["Instagram reels", "Instagram stories", "TikTok videos"],
            "Instagram stories": ["Instagram posts", "Instagram reels", "Facebook stories"],
            "TikTok videos": ["Instagram reels", "YouTube shorts", "Instagram posts"],
            "Media interviews": ["Podcast appearances", "Radio interviews", "TV appearances"]
        }
    },
    "tech": {
        "brands": [
            "JB Hi-Fi", "Harvey Norman", "Officeworks", "Apple", "Samsung",
            "Microsoft", "Dell", "HP", "Lenovo", "ASUS", "Telstra", "Optus",
            "Vodafone", "TPG", "iiNet", "TechWorld", "Digital Plus", "Innovation Hub"
        ],
        "clients": [
            "JB Hi-Fi", "Harvey Norman", "Officeworks", "Apple", "Samsung",
            "Microsoft", "Dell", "HP", "Lenovo", "ASUS", "Telstra", "Optus"
        ],
        "agencies": [
            "Ogilvy Sydney", "DDB Melbourne", "TBWA Sydney", "Leo Burnett",
            "McCann Sydney", "Publicis Melbourne", "Saatchi & Saatchi", "Clemenger BBDO"
        ],
        "campaigns": [
            "{} Tech Campaign 2025", "{} Innovation Campaign 2025", "{} Digital Campaign 2025",
            "{} Connected Campaign 2025", "{} Elite Campaign 2025", "{} Smart Campaign 2025",
            "{} Advanced Campaign 2025", "{} Future Campaign 2025"
        ],
        "deliverable_swaps": {
            "Instagram posts": ["LinkedIn posts", "Twitter posts", "Instagram reels"],
            "Instagram stories": ["Instagram posts", "Instagram reels", "Twitter threads"],
            "TikTok videos": ["YouTube shorts", "Instagram reels", "LinkedIn videos"],
            "YouTube videos": ["TikTok videos", "Instagram reels", "LinkedIn videos"]
        }
    },
    "entertainment": {
        "brands": [
            "Virgin Australia", "Qantas", "Netflix", "Stan", "Disney+", "Amazon Prime",
            "Event Cinemas", "Village Cinemas", "Hoyts", "Palace Cinemas",
            "Festival Australia", "Music World", "Entertainment Plus", "Show Time"
        ],
        "clients": [
            "Virgin Australia", "Qantas", "Netflix", "Stan", "Disney+", "Amazon Prime",
            "Event Cinemas", "Village Cinemas", "Hoyts", "Palace Cinemas"
        ],
        "agencies": [
            "Clemenger BBDO", "Ogilvy Sydney", "DDB Melbourne", "TBWA Sydney",
            "Leo Burnett", "McCann Melbourne", "Publicis Sydney", "Saatchi & Saatchi"
        ],
        "campaigns": [
            "{} Entertainment Campaign 2025", "{} Lifestyle Campaign 2025", "{} Experience Campaign 2025",
            "{} Adventure Campaign 2025", "{} Discovery Campaign 2025", "{} Journey Campaign 2025",
            "{} Escape Campaign 2025", "{} Freedom Campaign 2025"
        ],
        "deliverable_swaps": {
            "Instagram posts": ["Instagram reels", "TikTok videos", "YouTube shorts"],
            "Instagram stories": ["Instagram posts", "Instagram reels", "Snapchat stories"],
            "TikTok videos": ["Instagram reels", "YouTube shorts", "Instagram posts"],
            "YouTube videos": ["TikTok videos", "Instagram reels", "Instagram posts"]
        }
    },
    "fashion": {
        "brands": [
            "Myer", "David Jones", "Cotton On", "Country Road", "Witchery",
            "Seed Heritage", "Sportsgirl", "Cue", "Zimmermann", "Camilla",
            "Fashion Forward", "Style Studio", "Trend House", "Chic Boutique"
        ],
        "clients": [
            "Myer", "David Jones", "Cotton On", "Country Road", "Witchery",
            "Seed Heritage", "Sportsgirl", "Cue", "Zimmermann", "Camilla"
        ],
        "agencies": [
            "DDB Sydney", "Ogilvy Melbourne", "TBWA Sydney", "Leo Burnett",
            "McCann Sydney", "Publicis Melbourne", "Saatchi & Saatchi", "Clemenger BBDO"
        ],
        "campaigns": [
            "{} Style Campaign 2025", "{} Fashion Campaign 2025", "{} Trend Campaign 2025",
            "{} Chic Campaign 2025", "{} Elegance Campaign 2025", "{} Modern Campaign 2025",
            "{} Classic Campaign 2025", "{} Contemporary Campaign 2025"
        ],
        "deliverable_swaps": {
            "Instagram posts": ["Instagram reels", "Pinterest posts", "TikTok videos"],
            "Instagram stories": ["Instagram posts", "Instagram reels", "Pinterest stories"],
            "TikTok videos": ["Instagram reels", "YouTube shorts", "Pinterest videos"],
            "Pinterest posts": ["Instagram posts", "TikTok videos", "Instagram reels"]
        }
    }
}

# Preamble template variations
PREAMBLE_TEMPLATES = [
    "standard_agreement_v1",
    "standard_agreement_v2", 
    "enhanced_agreement_v1",
    "enhanced_agreement_v2",
    "professional_agreement_v1",
    "professional_agreement_v2",
    "comprehensive_agreement_v1",
    "comprehensive_agreement_v2"
]

# Influencer name pools
INFLUENCER_NAMES = [
    "Sarah Chen", "Emma Wilson", "Jake Thompson", "Chloe Lewis", "Alex Rodriguez",
    "Maya Patel", "Liam O'Connor", "Sophie Taylor", "Marcus Johnson", "Isabella Martinez",
    "Ethan Davis", "Olivia Brown", "Noah Wilson", "Ava Thompson", "Lucas Anderson",
    "Mia Garcia", "Jackson White", "Charlotte Miller", "Aiden Jones", "Amelia Clark",
    "Mason Rodriguez", "Harper Lewis", "Logan Martinez", "Evelyn Walker", "Sebastian Hall"
]

# Synonym pools for text variation
SYNONYM_POOLS = {
    "provide": ["deliver", "offer", "supply", "present"],
    "services": ["solutions", "expertise", "support", "assistance"],
    "campaign": ["initiative", "project", "program", "activation"],
    "key messages": ["core messaging", "brand messaging", "key communications", "primary content"],
    "across": ["through", "via", "using", "on"],
    "reinforces": ["strengthens", "enhances", "builds", "supports"],
    "leadership": ["position", "presence", "authority", "dominance"],
    "seeking": ["looking for", "searching for", "pursuing", "wanting"],
    "better": ["improved", "superior", "enhanced", "advanced"],
    "solutions": ["options", "alternatives", "choices", "products"]
}

class ThinkerBellAugmentor:
    """Augments Thinkerbell synthetic dataset with controlled mutations."""
    
    def __init__(self, input_dir: str, seed: int = 42):
        """Initialize the augmentor with input directory and random seed."""
        self.input_dir = Path(input_dir)
        self.seed = seed
        self.logger = setup_logging(input_dir)
        
        # Set random seeds for reproducibility
        random.seed(seed)
        np.random.seed(seed)
        
        # Load existing samples
        self.original_samples = self._load_samples()
        self.logger.info(f"Loaded {len(self.original_samples)} original samples")
        
        # Initialize tokenizer for token count updates
        self.tokenizer = None
        try:
            from transformers import AutoTokenizer
            self.tokenizer = AutoTokenizer.from_pretrained("sentence-transformers/all-MiniLM-L6-v2")
            self.logger.info("Loaded tokenizer for token count calculation")
        except ImportError:
            self.logger.warning("Transformers not available, will estimate token counts")
    
    def _load_samples(self) -> List[Dict]:
        """Load all tb_*.json files from input directory."""
        pattern = str(self.input_dir / "tb_*.json")
        files = glob.glob(pattern)
        samples = []
        
        for file_path in sorted(files):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    sample = json.load(f)
                    samples.append(sample)
            except Exception as e:
                self.logger.error(f"Failed to load {file_path}: {e}")
        
        return samples
    
    def _get_next_sample_id(self, current_count: int) -> str:
        """Generate next sample ID in tb_XXX_YYY format."""
        batch_num = 6 + (current_count // 100)  # Start from batch 6
        sample_num = current_count % 100
        return f"tb_{batch_num:03d}_{sample_num:03d}"
    
    def _calculate_token_count(self, text: str) -> int:
        """Calculate token count for text."""
        if self.tokenizer:
            try:
                tokens = self.tokenizer.encode(text, add_special_tokens=True)
                return len(tokens)
            except Exception:
                pass
        
        # Fallback: estimate based on words (rough approximation)
        words = text.split()
        return int(len(words) * 1.3)  # Typical tokens/word ratio
    
    def _mutate_entities(self, sample: Dict) -> Dict:
        """Apply entity mutations based on industry."""
        mutated = deepcopy(sample)
        industry = sample["classification"]["industry"]
        
        if industry not in ENTITY_POOLS:
            return mutated
        
        pools = ENTITY_POOLS[industry]
        
        # Mutate brand/client
        if random.random() < 0.7:  # 70% chance to change brand
            new_brand = random.choice(pools["brands"])
            old_brand = sample["extracted_fields"]["brand"]
            
            # Update extracted fields
            mutated["extracted_fields"]["brand"] = new_brand
            mutated["extracted_fields"]["client"] = new_brand
            
            # Update campaign name
            campaign_template = random.choice(pools["campaigns"])
            mutated["extracted_fields"]["campaign"] = campaign_template.format(new_brand)
            
            # Update raw text
            mutated["raw_input"]["text"] = mutated["raw_input"]["text"].replace(old_brand, new_brand)
            
            # Update agency
            if random.random() < 0.5:  # 50% chance to change agency
                new_agency = random.choice(pools["agencies"])
                # Find agency pattern in text and replace
                agency_pattern = r'(DDB Sydney|Ogilvy Melbourne|Leo Burnett|TBWA Sydney|Publicis|Saatchi & Saatchi|McCann Melbourne|Clemenger BBDO|Ogilvy Sydney|DDB Melbourne|McCann Sydney|Publicis Melbourne)'
                mutated["raw_input"]["text"] = re.sub(agency_pattern, new_agency, mutated["raw_input"]["text"])
        
        return mutated
    
    def _mutate_influencer(self, sample: Dict) -> Dict:
        """Change influencer name in the sample."""
        mutated = deepcopy(sample)
        
        if random.random() < 0.8:  # 80% chance to change influencer
            new_influencer = random.choice(INFLUENCER_NAMES)
            
            # Find and replace influencer name in text
            # Pattern to match "engaged [Name] to provide"
            pattern = r'engaged ([A-Z][a-z]+ [A-Z][a-z]+) to provide'
            match = re.search(pattern, mutated["raw_input"]["text"])
            
            if match:
                old_influencer = match.group(1)
                mutated["raw_input"]["text"] = mutated["raw_input"]["text"].replace(old_influencer, new_influencer)
        
        return mutated
    
    def _mutate_values(self, sample: Dict) -> Dict:
        """Apply value perturbations to numeric fields."""
        mutated = deepcopy(sample)
        
        # Mutate fee (±5-20%)
        if random.random() < 0.6:  # 60% chance to change fee
            current_fee = sample["extracted_fields"]["fee_numeric"]
            variation = random.uniform(0.85, 1.20)  # ±15-20% variation
            new_fee = int(current_fee * variation)
            
            mutated["extracted_fields"]["fee_numeric"] = new_fee
            mutated["extracted_fields"]["fee"] = f"${new_fee:,}"
            
            # Update fee in raw text
            fee_pattern = r'\$(\d{1,3}(?:,\d{3})*)'
            mutated["raw_input"]["text"] = re.sub(fee_pattern, f"${new_fee:,}", mutated["raw_input"]["text"], count=1)
        
        # Mutate engagement term
        if random.random() < 0.4:  # 40% chance to change engagement term
            terms = ["1 months", "2 months", "3 months", "4 months", "6 months"]
            new_term = random.choice(terms)
            mutated["extracted_fields"]["engagement_term"] = new_term
            
            # Update in raw text
            term_pattern = r'Engagement Period: (\d+ months)'
            mutated["raw_input"]["text"] = re.sub(term_pattern, f'Engagement Period: {new_term}', mutated["raw_input"]["text"])
        
        # Mutate exclusivity period
        if random.random() < 0.4:  # 40% chance to change exclusivity
            periods = ["2 weeks", "4 weeks", "6 weeks", "8 weeks", "12 weeks"]
            new_period = random.choice(periods)
            mutated["extracted_fields"]["exclusivity_period"] = new_period
            
            # Update in raw text
            excl_pattern = r'Exclusivity Period: (\d+ weeks)'
            mutated["raw_input"]["text"] = re.sub(excl_pattern, f'Exclusivity Period: {new_period}', mutated["raw_input"]["text"])
        
        # Mutate usage term
        if random.random() < 0.4:  # 40% chance to change usage term
            usage_terms = ["6 months", "12 months", "18 months", "24 months"]
            new_usage = random.choice(usage_terms)
            mutated["extracted_fields"]["usage_term"] = new_usage
            
            # Update in raw text
            usage_pattern = r'Usage Rights: (\d+ months) from campaign launch'
            mutated["raw_input"]["text"] = re.sub(usage_pattern, f'Usage Rights: {new_usage} from campaign launch', mutated["raw_input"]["text"])
        
        return mutated
    
    def _mutate_deliverables(self, sample: Dict) -> Dict:
        """Apply deliverable variations based on industry."""
        mutated = deepcopy(sample)
        industry = sample["classification"]["industry"]
        
        if industry not in ENTITY_POOLS or random.random() > 0.5:  # 50% chance
            return mutated
        
        swaps = ENTITY_POOLS[industry]["deliverable_swaps"]
        current_deliverables = sample["extracted_fields"]["deliverables"]
        new_deliverables = []
        
        for deliverable in current_deliverables:
            # Find the base deliverable type
            base_type = None
            for key in swaps.keys():
                if key.lower() in deliverable.lower():
                    base_type = key
                    break
            
            if base_type and random.random() < 0.3:  # 30% chance to swap
                alternatives = swaps[base_type]
                new_type = random.choice(alternatives)
                
                # Extract count and replace type
                count_match = re.search(r'(\d+)\s*x?\s*', deliverable)
                if count_match:
                    count = count_match.group(1)
                    new_deliverable = f"{count} x {new_type}"
                else:
                    new_deliverable = new_type
                
                new_deliverables.append(new_deliverable)
            else:
                new_deliverables.append(deliverable)
        
        mutated["extracted_fields"]["deliverables"] = new_deliverables
        return mutated
    
    def _apply_synonym_substitution(self, sample: Dict) -> Dict:
        """Apply synonym substitutions to raw text."""
        mutated = deepcopy(sample)
        text = mutated["raw_input"]["text"]
        
        # Apply 1-3 synonym substitutions per sample
        num_substitutions = random.randint(1, 3)
        applied_substitutions = 0
        
        for original, synonyms in SYNONYM_POOLS.items():
            if applied_substitutions >= num_substitutions:
                break
                
            if original in text.lower() and random.random() < 0.3:  # 30% chance per word
                synonym = random.choice(synonyms)
                # Use word boundaries to avoid partial matches
                pattern = r'\b' + re.escape(original) + r'\b'
                text = re.sub(pattern, synonym, text, flags=re.IGNORECASE, count=1)
                applied_substitutions += 1
        
        mutated["raw_input"]["text"] = text
        return mutated
    
    def _vary_preamble_template(self, sample: Dict) -> Dict:
        """Vary the preamble template used."""
        mutated = deepcopy(sample)
        
        if random.random() < 0.3:  # 30% chance to change template
            new_template = random.choice(PREAMBLE_TEMPLATES)
            mutated["template_mapping"]["preamble_template"] = new_template
        
        return mutated
    
    def _shift_dates(self, sample: Dict) -> Dict:
        """Shift any dates in the text by ±30-90 days."""
        mutated = deepcopy(sample)
        text = mutated["raw_input"]["text"]
        
        # Look for campaign year and potentially shift it
        year_pattern = r'Campaign (\d{4})'
        match = re.search(year_pattern, text)
        
        if match and random.random() < 0.2:  # 20% chance to shift year
            current_year = int(match.group(1))
            # Small chance to shift to adjacent year
            if random.random() < 0.5:
                new_year = current_year + random.choice([-1, 1])
                text = re.sub(year_pattern, f'Campaign {new_year}', text)
                mutated["raw_input"]["text"] = text
                
                # Update campaign name in extracted fields
                if "campaign" in mutated["extracted_fields"]:
                    campaign = mutated["extracted_fields"]["campaign"]
                    mutated["extracted_fields"]["campaign"] = re.sub(r'\d{4}', str(new_year), campaign)
        
        return mutated
    
    def _update_metadata(self, sample: Dict, new_sample_id: str) -> Dict:
        """Update sample metadata for augmented sample."""
        mutated = deepcopy(sample)
        
        # Update core identifiers
        mutated["sample_id"] = new_sample_id
        mutated["generation_timestamp"] = datetime.now().isoformat()
        
        # Update batch_id based on new sample_id
        batch_num = int(new_sample_id.split('_')[1])
        mutated["batch_id"] = batch_num
        
        # Recalculate token count after text mutations
        mutated["raw_input"]["token_count"] = self._calculate_token_count(mutated["raw_input"]["text"])
        
        # Slightly vary validation scores to simulate natural variation
        scores = mutated["validation_scores"]
        for key in ["semantic_coherence", "field_extractability"]:
            if key in scores:
                current_score = scores[key]
                # Small variation ±0.01-0.03
                variation = random.uniform(-0.03, 0.03)
                new_score = max(0.0, min(1.0, current_score + variation))
                scores[key] = round(new_score, 3)
        
        # Update match confidence with small variation
        if "template_mapping" in mutated and "match_confidence" in mutated["template_mapping"]:
            current_conf = mutated["template_mapping"]["match_confidence"]
            variation = random.uniform(-0.02, 0.02)
            new_conf = max(0.0, min(1.0, current_conf + variation))
            mutated["template_mapping"]["match_confidence"] = round(new_conf, 3)
        
        return mutated
    
    def augment_sample(self, sample: Dict, augmentation_index: int) -> Dict:
        """Apply all augmentation techniques to create a new variant."""
        self.logger.debug(f"Augmenting sample {sample['sample_id']} (variant {augmentation_index})")
        
        # Start with the original sample
        augmented = deepcopy(sample)
        
        # Apply mutations in sequence
        augmented = self._mutate_entities(augmented)
        augmented = self._mutate_influencer(augmented)
        augmented = self._mutate_values(augmented)
        augmented = self._mutate_deliverables(augmented)
        augmented = self._apply_synonym_substitution(augmented)
        augmented = self._vary_preamble_template(augmented)
        augmented = self._shift_dates(augmented)
        
        # Generate new sample ID and update metadata
        new_sample_id = self._get_next_sample_id(augmentation_index)
        augmented = self._update_metadata(augmented, new_sample_id)
        
        return augmented
    
    def augment_dataset(self, multiplier: int = 10) -> List[Dict]:
        """Augment the entire dataset by the specified multiplier."""
        self.logger.info(f"Starting dataset augmentation with multiplier {multiplier}")
        
        augmented_samples = []
        total_original = len(self.original_samples)
        
        # Calculate how many variants we need per original sample
        variants_per_sample = multiplier - 1  # Subtract 1 because original is included
        
        augmentation_count = 0
        
        for sample_idx, original_sample in enumerate(self.original_samples):
            self.logger.info(f"Processing sample {sample_idx + 1}/{total_original}: {original_sample['sample_id']}")
            
            # Create the specified number of variants
            for variant_idx in range(variants_per_sample):
                try:
                    augmented = self.augment_sample(original_sample, augmentation_count)
                    augmented_samples.append(augmented)
                    augmentation_count += 1
                    
                    if augmentation_count % 100 == 0:
                        self.logger.info(f"Generated {augmentation_count} augmented samples")
                
                except Exception as e:
                    self.logger.error(f"Failed to augment sample {original_sample['sample_id']} variant {variant_idx}: {e}")
        
        self.logger.info(f"Generated {len(augmented_samples)} new augmented samples")
        return augmented_samples
    
    def save_augmented_samples(self, augmented_samples: List[Dict]) -> None:
        """Save augmented samples to the input directory."""
        self.logger.info(f"Saving {len(augmented_samples)} augmented samples")
        
        saved_count = 0
        for sample in augmented_samples:
            try:
                sample_id = sample["sample_id"]
                output_path = self.input_dir / f"{sample_id}.json"
                
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(sample, f, indent=2, ensure_ascii=False)
                
                saved_count += 1
                
                if saved_count % 100 == 0:
                    self.logger.info(f"Saved {saved_count}/{len(augmented_samples)} files")
            
            except Exception as e:
                self.logger.error(f"Failed to save sample {sample.get('sample_id', 'unknown')}: {e}")
        
        self.logger.info(f"Successfully saved {saved_count} augmented samples")


def main():
    """Main entry point for the augmentation script."""
    parser = argparse.ArgumentParser(description="Augment Thinkerbell synthetic dataset")
    parser.add_argument("--input-dir", default="synthetic_dataset", 
                       help="Input directory containing tb_*.json files")
    parser.add_argument("--multiplier", type=int, default=10,
                       help="Multiplication factor for dataset size")
    parser.add_argument("--seed", type=int, default=42,
                       help="Random seed for reproducibility")
    
    args = parser.parse_args()
    
    # Initialize augmentor
    augmentor = ThinkerBellAugmentor(args.input_dir, args.seed)
    
    # Print initial statistics
    original_count = len(augmentor.original_samples)
    print(f"\n=== Thinkerbell Dataset Augmentation ===")
    print(f"Original samples: {original_count}")
    print(f"Augmented per sample: {args.multiplier - 1}")
    print(f"Total new samples: {original_count * (args.multiplier - 1)}")
    print(f"Total dataset size: {original_count * args.multiplier}")
    print(f"Random seed: {args.seed}")
    print("=" * 45)
    
    # Perform augmentation
    start_time = datetime.now()
    augmented_samples = augmentor.augment_dataset(args.multiplier)
    
    # Save results
    augmentor.save_augmented_samples(augmented_samples)
    
    # Print final summary
    end_time = datetime.now()
    duration = end_time - start_time
    
    print(f"\n=== Augmentation Complete ===")
    print(f"Processing time: {duration}")
    print(f"New samples created: {len(augmented_samples)}")
    print(f"Final dataset size: {original_count + len(augmented_samples)}")
    print(f"Augmentation logs saved to: {args.input_dir}/logs/")
    print("=" * 32)


if __name__ == "__main__":
    main()
