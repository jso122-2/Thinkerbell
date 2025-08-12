#!/usr/bin/env python3
"""
ThinkerBell Dataset Exploratory Data Analysis (EDA)
Comprehensive analysis of synthetic Australian influencer agreements dataset
Focus: Data quality, patterns, and business insights for Thinkerbell creative agency
"""

import json
import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from collections import defaultdict, Counter
from pathlib import Path
import re
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Set style for visualizations
plt.style.use('seaborn-v0_8')
sns.set_palette("husl")

class ThinkerBellEDA:
    def __init__(self, dataset_path="thinkerbell_output"):
        self.dataset_path = Path(dataset_path)
        self.samples_path = self.dataset_path / "samples"
        self.metadata_path = self.dataset_path / "dataset_metadata.json"
        
        # Data containers
        self.raw_data = []
        self.df = None
        self.metadata = None
        self.analysis_results = {}
        
        # Quality flags
        self.quality_issues = defaultdict(list)
        self.red_flags = []
        
        print("🎯 ThinkerBell Dataset EDA Analysis")
        print("=" * 80)
        
    def load_dataset(self):
        """Load all samples from the dataset"""
        print("\n📊 Loading dataset...")
        
        # Load metadata
        if self.metadata_path.exists():
            with open(self.metadata_path) as f:
                self.metadata = json.load(f)
                total_samples = self.metadata['dataset_info']['total_samples']
                print(f"📈 Expected samples: {total_samples}")
        
        # Load all samples
        batch_dirs = sorted([d for d in self.samples_path.iterdir() if d.is_dir()])
        print(f"📁 Found {len(batch_dirs)} batches")
        
        sample_count = 0
        for batch_dir in batch_dirs:
            batch_files = list(batch_dir.glob("tb_*.json"))
            for sample_file in batch_files:
                try:
                    with open(sample_file) as f:
                        sample = json.load(f)
                        self.raw_data.append(sample)
                        sample_count += 1
                except Exception as e:
                    print(f"⚠️ Error loading {sample_file}: {e}")
        
        print(f"✅ Loaded {sample_count} samples successfully")
        self._create_dataframe()
        return sample_count
    
    def _create_dataframe(self):
        """Convert raw JSON data to pandas DataFrame for analysis"""
        print("🔄 Converting to DataFrame...")
        
        records = []
        for sample in self.raw_data:
            try:
                record = {
                    # Basic info
                    'sample_id': sample['sample_id'],
                    'batch_id': sample['batch_id'],
                    'generation_timestamp': sample['generation_timestamp'],
                    
                    # Classification
                    'document_type': sample['classification']['document_type'],
                    'complexity': sample['classification']['complexity'],
                    'industry': sample['classification']['industry'],
                    'confidence': sample['classification']['confidence'],
                    
                    # Raw input analysis
                    'raw_text': sample['raw_input']['text'],
                    'token_count': sample['raw_input']['token_count'],
                    'text_style': sample['raw_input']['text_style'],
                    'completeness': sample['raw_input']['completeness'],
                    
                    # Extracted fields
                    'extracted_client': sample['extracted_fields']['client'],
                    'extracted_brand': sample['extracted_fields']['brand'],
                    'extracted_campaign': sample['extracted_fields']['campaign'],
                    'fee': sample['extracted_fields']['fee'],
                    'fee_numeric': sample['extracted_fields']['fee_numeric'],
                    'deliverables_count': len(sample['extracted_fields']['deliverables']),
                    'deliverables': sample['extracted_fields']['deliverables'],
                    'exclusivity_period': sample['extracted_fields']['exclusivity_period'],
                    'engagement_term': sample['extracted_fields']['engagement_term'],
                    'usage_term': sample['extracted_fields']['usage_term'],
                    'territory': sample['extracted_fields']['territory'],
                    
                    # Template mapping
                    'template_match': sample['template_mapping']['best_template_match'],
                    'match_confidence': sample['template_mapping']['match_confidence'],
                    'generation_method': sample['template_mapping']['generation_method'],
                    
                    # Validation scores
                    'semantic_coherence': sample['validation_scores']['semantic_coherence'],
                    'business_logic_valid': sample['validation_scores']['business_logic_valid'],
                    'temporal_logic_valid': sample['validation_scores']['temporal_logic_valid'],
                    'field_extractability': sample['validation_scores']['field_extractability'],
                }
                
                # Extract agency from raw text
                record['agency'] = self._extract_agency(sample['raw_input']['text'])
                
                # Extract raw input client/brand for comparison
                record['raw_client'] = self._extract_raw_client(sample['raw_input']['text'])
                
                records.append(record)
                
            except Exception as e:
                print(f"⚠️ Error processing sample {sample.get('sample_id', 'unknown')}: {e}")
        
        self.df = pd.DataFrame(records)
        print(f"✅ Created DataFrame with {len(self.df)} records and {len(self.df.columns)} columns")
    
    def _extract_agency(self, text):
        """Extract agency name from raw text"""
        agencies = ['Amplify', 'BWM Dentsu', 'Stellar PR', 'DDB', 'McCann', 'Havas', 'Ogilvy']
        for agency in agencies:
            if agency in text:
                return agency
        return 'Unknown'
    
    def _extract_raw_client(self, text):
        """Extract client/brand from raw text"""
        # Look for brand names in the text
        brands = ['Myer', 'Cotton On', 'Country Road', 'JB Hi-Fi', 'Woolworths', 'Bunnings', 
                 'David Jones', 'Kmart', 'Target', 'Harvey Norman', 'Big W']
        for brand in brands:
            if brand in text:
                return brand
        return 'Unknown'
    
    def analyze_data_quality(self):
        """Core Analysis Area 1: Data Quality Assessment"""
        print("\n" + "="*50)
        print("🔍 1. DATA QUALITY ASSESSMENT")
        print("="*50)
        
        results = {}
        
        # Client consistency analysis
        print("\n📊 Client Consistency Analysis")
        self.df['client_match'] = self.df['raw_client'] == self.df['extracted_client']
        consistency_rate = self.df['client_match'].mean()
        results['client_consistency_rate'] = consistency_rate
        
        print(f"Client Consistency Rate: {consistency_rate:.2%}")
        
        # Identify mismatches
        mismatches = self.df[~self.df['client_match']][['sample_id', 'raw_client', 'extracted_client']].head(10)
        print(f"\nTop 10 Client Mismatches:")
        for _, row in mismatches.iterrows():
            print(f"  {row['sample_id']}: {row['raw_client']} → {row['extracted_client']}")
            self.quality_issues['client_mismatch'].append(row['sample_id'])
        
        # Field completion rates
        print(f"\n📈 Field Completion Rates:")
        completion_fields = ['extracted_client', 'fee_numeric', 'deliverables_count', 'agency']
        for field in completion_fields:
            if field == 'deliverables_count':
                rate = (self.df[field] > 0).mean()
            else:
                rate = (self.df[field] != 'Unknown').mean()
            results[f'{field}_completion'] = rate
            print(f"  {field}: {rate:.2%}")
        
        # Industry-brand alignment issues
        print(f"\n🏭 Industry-Brand Alignment Issues:")
        fashion_brands = ['Myer', 'Cotton On', 'Country Road', 'David Jones']
        tech_brands = ['JB Hi-Fi', 'Harvey Norman']
        food_brands = ['Woolworths']
        
        fashion_in_wrong_industry = self.df[
            (self.df['extracted_client'].isin(fashion_brands)) & 
            (self.df['industry'] != 'fashion')
        ]
        
        if len(fashion_in_wrong_industry) > 0:
            print(f"  Fashion brands in wrong industry: {len(fashion_in_wrong_industry)}")
            for _, row in fashion_in_wrong_industry.head(5).iterrows():
                print(f"    {row['sample_id']}: {row['extracted_client']} classified as {row['industry']}")
                self.red_flags.append(f"Fashion brand {row['extracted_client']} in {row['industry']} category")
        
        self.analysis_results['data_quality'] = results
        return results
    
    def analyze_fee_distribution(self):
        """Core Analysis Area 2: Fee Distribution Analysis"""
        print("\n" + "="*50)
        print("💰 2. FEE DISTRIBUTION ANALYSIS")
        print("="*50)
        
        results = {}
        
        # Basic fee statistics
        fee_stats = self.df['fee_numeric'].describe()
        results['fee_statistics'] = fee_stats.to_dict()
        
        print(f"Fee Statistics:")
        print(f"  Range: ${fee_stats['min']:,.0f} - ${fee_stats['max']:,.0f}")
        print(f"  Mean: ${fee_stats['mean']:,.0f}")
        print(f"  Median: ${fee_stats['50%']:,.0f}")
        print(f"  Std Dev: ${fee_stats['std']:,.0f}")
        
        # Fee by industry
        print(f"\n📊 Fee Distribution by Industry:")
        fee_by_industry = self.df.groupby('industry')['fee_numeric'].agg(['mean', 'median', 'std', 'count'])
        results['fee_by_industry'] = fee_by_industry.to_dict()
        
        for industry in fee_by_industry.index:
            row = fee_by_industry.loc[industry]
            print(f"  {industry.title()}: ${row['mean']:,.0f} avg, ${row['median']:,.0f} median ({row['count']} samples)")
        
        # Fee outliers
        Q1 = self.df['fee_numeric'].quantile(0.25)
        Q3 = self.df['fee_numeric'].quantile(0.75)
        IQR = Q3 - Q1
        lower_bound = Q1 - 1.5 * IQR
        upper_bound = Q3 + 1.5 * IQR
        
        outliers = self.df[(self.df['fee_numeric'] < lower_bound) | (self.df['fee_numeric'] > upper_bound)]
        print(f"\n🚨 Fee Outliers ({len(outliers)} samples):")
        
        if len(outliers) > 0:
            for _, row in outliers.head(5).iterrows():
                print(f"  {row['sample_id']}: ${row['fee_numeric']:,} ({row['deliverables_count']} deliverables)")
                if row['fee_numeric'] > 40000 or row['fee_numeric'] < 2000:
                    self.red_flags.append(f"Extreme fee: ${row['fee_numeric']:,} for {row['deliverables_count']} deliverables")
        
        # Price per deliverable analysis
        self.df['price_per_deliverable'] = self.df['fee_numeric'] / self.df['deliverables_count']
        ppd_stats = self.df['price_per_deliverable'].describe()
        results['price_per_deliverable'] = ppd_stats.to_dict()
        
        print(f"\n💡 Price per Deliverable:")
        print(f"  Range: ${ppd_stats['min']:,.0f} - ${ppd_stats['max']:,.0f}")
        print(f"  Average: ${ppd_stats['mean']:,.0f}")
        
        self.analysis_results['fee_distribution'] = results
        return results
    
    def analyze_brand_industry(self):
        """Core Analysis Area 3: Industry & Brand Analysis"""
        print("\n" + "="*50)
        print("🏢 3. INDUSTRY & BRAND ANALYSIS")
        print("="*50)
        
        results = {}
        
        # Brand distribution
        print(f"📊 Brand Distribution:")
        brand_counts = self.df['extracted_client'].value_counts()
        results['brand_distribution'] = brand_counts.to_dict()
        
        for brand, count in brand_counts.head(10).items():
            percentage = count / len(self.df) * 100
            print(f"  {brand}: {count} samples ({percentage:.1f}%)")
        
        # Agency distribution
        print(f"\n🏭 Agency Distribution:")
        agency_counts = self.df['agency'].value_counts()
        results['agency_distribution'] = agency_counts.to_dict()
        
        for agency, count in agency_counts.items():
            percentage = count / len(self.df) * 100
            print(f"  {agency}: {count} samples ({percentage:.1f}%)")
        
        # Industry classification accuracy
        print(f"\n🎯 Industry Classification:")
        industry_counts = self.df['industry'].value_counts()
        results['industry_distribution'] = industry_counts.to_dict()
        
        for industry, count in industry_counts.items():
            percentage = count / len(self.df) * 100
            print(f"  {industry.title()}: {count} samples ({percentage:.1f}%)")
        
        # Premium brand analysis
        premium_brands = ['Myer', 'David Jones', 'Country Road']
        premium_fees = self.df[self.df['extracted_client'].isin(premium_brands)]['fee_numeric']
        regular_fees = self.df[~self.df['extracted_client'].isin(premium_brands)]['fee_numeric']
        
        if len(premium_fees) > 0 and len(regular_fees) > 0:
            print(f"\n💎 Premium vs Regular Brand Fees:")
            print(f"  Premium brands avg: ${premium_fees.mean():,.0f}")
            print(f"  Regular brands avg: ${regular_fees.mean():,.0f}")
            print(f"  Premium premium: {((premium_fees.mean() - regular_fees.mean()) / regular_fees.mean() * 100):.1f}%")
            
            results['premium_analysis'] = {
                'premium_avg': premium_fees.mean(),
                'regular_avg': regular_fees.mean(),
                'premium_ratio': premium_fees.mean() / regular_fees.mean()
            }
        
        self.analysis_results['brand_industry'] = results
        return results
    
    def analyze_template_effectiveness(self):
        """Core Analysis Area 4: Template Effectiveness"""
        print("\n" + "="*50)
        print("📄 4. TEMPLATE EFFECTIVENESS")
        print("="*50)
        
        results = {}
        
        # Template usage distribution
        print(f"📊 Template Usage Distribution:")
        template_counts = self.df['template_match'].value_counts()
        results['template_distribution'] = template_counts.to_dict()
        
        for template, count in template_counts.items():
            percentage = count / len(self.df) * 100
            avg_confidence = self.df[self.df['template_match'] == template]['match_confidence'].mean()
            print(f"  {template}: {count} samples ({percentage:.1f}%) - Avg confidence: {avg_confidence:.3f}")
        
        # Match confidence analysis
        confidence_stats = self.df['match_confidence'].describe()
        results['confidence_statistics'] = confidence_stats.to_dict()
        
        print(f"\n🎯 Template Match Confidence:")
        print(f"  Range: {confidence_stats['min']:.3f} - {confidence_stats['max']:.3f}")
        print(f"  Average: {confidence_stats['mean']:.3f}")
        print(f"  Std Dev: {confidence_stats['std']:.3f}")
        
        # Low confidence samples
        low_confidence = self.df[self.df['match_confidence'] < 0.8]
        if len(low_confidence) > 0:
            print(f"\n⚠️ Low Confidence Matches ({len(low_confidence)} samples):")
            for _, row in low_confidence.head(5).iterrows():
                print(f"  {row['sample_id']}: {row['match_confidence']:.3f} confidence")
                self.quality_issues['low_template_confidence'].append(row['sample_id'])
        
        # Template overuse detection
        if len(template_counts) > 0 and template_counts.iloc[0] / len(self.df) > 0.8:
            dominant_template = template_counts.index[0]
            overuse_rate = template_counts.iloc[0] / len(self.df)
            print(f"\n🚨 Template Overuse Detected:")
            print(f"  {dominant_template}: {overuse_rate:.1%} of all samples")
            self.red_flags.append(f"Template overuse: {dominant_template} used in {overuse_rate:.1%} of samples")
        
        self.analysis_results['template_effectiveness'] = results
        return results
    
    def analyze_validation_patterns(self):
        """Core Analysis Area 5: Validation Score Patterns"""
        print("\n" + "="*50)
        print("✅ 5. VALIDATION SCORE PATTERNS")
        print("="*50)
        
        results = {}
        
        # Semantic coherence analysis
        coherence_stats = self.df['semantic_coherence'].describe()
        results['semantic_coherence'] = coherence_stats.to_dict()
        
        print(f"🧠 Semantic Coherence:")
        print(f"  Range: {coherence_stats['min']:.3f} - {coherence_stats['max']:.3f}")
        print(f"  Average: {coherence_stats['mean']:.3f}")
        print(f"  Std Dev: {coherence_stats['std']:.3f}")
        
        # Validation success rates
        business_valid_rate = self.df['business_logic_valid'].mean()
        temporal_valid_rate = self.df['temporal_logic_valid'].mean()
        
        print(f"\n📊 Validation Success Rates:")
        print(f"  Business Logic Valid: {business_valid_rate:.2%}")
        print(f"  Temporal Logic Valid: {temporal_valid_rate:.2%}")
        
        results['validation_rates'] = {
            'business_logic': business_valid_rate,
            'temporal_logic': temporal_valid_rate
        }
        
        # Field extractability
        extractability_stats = self.df['field_extractability'].describe()
        results['field_extractability'] = extractability_stats.to_dict()
        
        print(f"\n🔍 Field Extractability:")
        print(f"  Average: {extractability_stats['mean']:.3f}")
        print(f"  Range: {extractability_stats['min']:.3f} - {extractability_stats['max']:.3f}")
        
        # Quality correlations
        quality_cols = ['semantic_coherence', 'match_confidence', 'field_extractability']
        if len(quality_cols) > 1:
            correlations = self.df[quality_cols].corr()
            results['quality_correlations'] = correlations.to_dict()
            
            print(f"\n🔗 Quality Score Correlations:")
            for i, col1 in enumerate(quality_cols):
                for col2 in quality_cols[i+1:]:
                    corr = correlations.loc[col1, col2]
                    print(f"  {col1} ↔ {col2}: {corr:.3f}")
        
        self.analysis_results['validation_patterns'] = results
        return results
    
    def analyze_deliverables(self):
        """Core Analysis Area 6: Deliverable Analysis"""
        print("\n" + "="*50)
        print("📱 6. DELIVERABLE ANALYSIS")
        print("="*50)
        
        results = {}
        
        # Deliverable count distribution
        deliverable_stats = self.df['deliverables_count'].describe()
        results['deliverable_count_stats'] = deliverable_stats.to_dict()
        
        print(f"📊 Deliverable Count Distribution:")
        print(f"  Range: {deliverable_stats['min']:.0f} - {deliverable_stats['max']:.0f}")
        print(f"  Average: {deliverable_stats['mean']:.1f}")
        print(f"  Median: {deliverable_stats['50%']:.0f}")
        
        # Platform analysis
        platform_counts = defaultdict(int)
        for _, row in self.df.iterrows():
            for deliverable in row['deliverables']:
                if 'Instagram' in deliverable:
                    platform_counts['Instagram'] += 1
                elif 'TikTok' in deliverable:
                    platform_counts['TikTok'] += 1
                elif 'Event' in deliverable:
                    platform_counts['Events'] += 1
                elif 'Story' in deliverable or 'Stories' in deliverable:
                    platform_counts['Stories'] += 1
        
        print(f"\n📱 Platform Distribution:")
        total_deliverables = sum(platform_counts.values())
        for platform, count in sorted(platform_counts.items(), key=lambda x: x[1], reverse=True):
            percentage = count / total_deliverables * 100
            print(f"  {platform}: {count} ({percentage:.1f}%)")
        
        results['platform_distribution'] = dict(platform_counts)
        
        # Fee vs deliverable correlation
        fee_deliverable_corr = self.df['fee_numeric'].corr(self.df['deliverables_count'])
        print(f"\n💰 Fee vs Deliverable Count Correlation: {fee_deliverable_corr:.3f}")
        results['fee_deliverable_correlation'] = fee_deliverable_corr
        
        # Deliverable appropriateness by industry
        print(f"\n🎯 Deliverables by Industry:")
        for industry in self.df['industry'].unique():
            industry_data = self.df[self.df['industry'] == industry]
            avg_deliverables = industry_data['deliverables_count'].mean()
            print(f"  {industry.title()}: {avg_deliverables:.1f} avg deliverables")
        
        self.analysis_results['deliverables'] = results
        return results
    
    def analyze_temporal_patterns(self):
        """Core Analysis Area 7: Temporal Patterns"""
        print("\n" + "="*50)
        print("⏰ 7. TEMPORAL PATTERNS")
        print("="*50)
        
        results = {}
        
        # Parse temporal terms
        def parse_term(term_str):
            if pd.isna(term_str) or not isinstance(term_str, str):
                return None
            match = re.search(r'(\d+)', term_str)
            return int(match.group(1)) if match else None
        
        self.df['engagement_months'] = self.df['engagement_term'].apply(parse_term)
        self.df['usage_months'] = self.df['usage_term'].apply(parse_term)
        self.df['exclusivity_weeks'] = self.df['exclusivity_period'].apply(lambda x: parse_term(x) if 'week' in str(x) else None)
        
        # Engagement term analysis
        engagement_stats = self.df['engagement_months'].describe()
        results['engagement_statistics'] = engagement_stats.to_dict()
        
        print(f"📅 Engagement Terms:")
        print(f"  Range: {engagement_stats['min']:.0f} - {engagement_stats['max']:.0f} months")
        print(f"  Average: {engagement_stats['mean']:.1f} months")
        
        # Usage term analysis
        usage_stats = self.df['usage_months'].describe()
        results['usage_statistics'] = usage_stats.to_dict()
        
        print(f"\n📜 Usage Terms:")
        print(f"  Range: {usage_stats['min']:.0f} - {usage_stats['max']:.0f} months")
        print(f"  Average: {usage_stats['mean']:.1f} months")
        
        # Exclusivity analysis
        exclusivity_stats = self.df['exclusivity_weeks'].describe()
        results['exclusivity_statistics'] = exclusivity_stats.to_dict()
        
        print(f"\n🔒 Exclusivity Periods:")
        print(f"  Range: {exclusivity_stats['min']:.0f} - {exclusivity_stats['max']:.0f} weeks")
        print(f"  Average: {exclusivity_stats['mean']:.1f} weeks")
        
        # Temporal relationships
        if self.df['engagement_months'].notna().sum() > 0 and self.df['usage_months'].notna().sum() > 0:
            temporal_corr = self.df['engagement_months'].corr(self.df['usage_months'])
            print(f"\n🔗 Engagement vs Usage Term Correlation: {temporal_corr:.3f}")
            results['temporal_correlation'] = temporal_corr
        
        # Temporal logic issues
        temporal_issues = self.df[
            (self.df['engagement_months'].notna()) & 
            (self.df['exclusivity_weeks'].notna()) &
            (self.df['engagement_months'] * 4 < self.df['exclusivity_weeks'])
        ]
        
        if len(temporal_issues) > 0:
            print(f"\n⚠️ Temporal Logic Issues ({len(temporal_issues)} samples):")
            print("  Exclusivity period longer than engagement period")
            for _, row in temporal_issues.head(3).iterrows():
                print(f"    {row['sample_id']}: {row['engagement_months']}mo engagement, {row['exclusivity_weeks']}wk exclusivity")
                self.red_flags.append(f"Temporal logic issue: {row['engagement_months']}mo engagement vs {row['exclusivity_weeks']}wk exclusivity")
        
        self.analysis_results['temporal_patterns'] = results
        return results
    
    def analyze_batch_evolution(self):
        """Core Analysis Area 10: Batch Evolution Analysis"""
        print("\n" + "="*50)
        print("📈 10. BATCH EVOLUTION ANALYSIS")
        print("="*50)
        
        results = {}
        
        # Quality metrics by batch
        batch_metrics = self.df.groupby('batch_id').agg({
            'semantic_coherence': ['mean', 'std'],
            'match_confidence': ['mean', 'std'],
            'field_extractability': ['mean', 'std'],
            'fee_numeric': 'mean',
            'deliverables_count': 'mean'
        }).round(3)
        
        # Analyze trends
        early_batches = self.df[self.df['batch_id'] <= 10]
        late_batches = self.df[self.df['batch_id'] >= 40]
        
        if len(early_batches) > 0 and len(late_batches) > 0:
            print(f"📊 Early vs Late Batch Comparison:")
            
            metrics = ['semantic_coherence', 'match_confidence', 'field_extractability']
            for metric in metrics:
                early_avg = early_batches[metric].mean()
                late_avg = late_batches[metric].mean()
                change = ((late_avg - early_avg) / early_avg) * 100
                
                print(f"  {metric}:")
                print(f"    Early batches (1-10): {early_avg:.3f}")
                print(f"    Late batches (40+): {late_avg:.3f}")
                print(f"    Change: {change:+.1f}%")
            
            results['batch_evolution'] = {
                'early_coherence': early_batches['semantic_coherence'].mean(),
                'late_coherence': late_batches['semantic_coherence'].mean(),
                'early_confidence': early_batches['match_confidence'].mean(),
                'late_confidence': late_batches['match_confidence'].mean()
            }
        
        # Template usage evolution
        template_by_batch = self.df.groupby(['batch_id', 'template_match']).size().unstack(fill_value=0)
        if len(template_by_batch.columns) > 1:
            print(f"\n📄 Template Usage Evolution:")
            for template in template_by_batch.columns[:3]:  # Top 3 templates
                early_usage = template_by_batch.loc[template_by_batch.index <= 10, template].sum()
                late_usage = template_by_batch.loc[template_by_batch.index >= 40, template].sum()
                total_early = template_by_batch.loc[template_by_batch.index <= 10].sum().sum()
                total_late = template_by_batch.loc[template_by_batch.index >= 40].sum().sum()
                
                if total_early > 0 and total_late > 0:
                    early_pct = early_usage / total_early * 100
                    late_pct = late_usage / total_late * 100
                    print(f"  {template}: {early_pct:.1f}% → {late_pct:.1f}%")
        
        self.analysis_results['batch_evolution'] = results
        return results
    
    def generate_summary_report(self):
        """Generate comprehensive summary report"""
        print("\n" + "="*80)
        print("📋 EXECUTIVE SUMMARY REPORT")
        print("="*80)
        
        # Dataset overview
        print(f"\n📊 Dataset Overview:")
        print(f"  Total Samples: {len(self.df):,}")
        print(f"  Batches: {self.df['batch_id'].nunique()}")
        print(f"  Industries: {', '.join(self.df['industry'].unique())}")
        print(f"  Date Range: {self.df['generation_timestamp'].min()} to {self.df['generation_timestamp'].max()}")
        
        # Quality score (1-10)
        quality_components = []
        
        # Client consistency (weight: 25%)
        client_consistency = self.analysis_results.get('data_quality', {}).get('client_consistency_rate', 0)
        quality_components.append(client_consistency * 0.25)
        
        # Semantic coherence (weight: 25%)
        avg_coherence = self.df['semantic_coherence'].mean()
        coherence_score = (avg_coherence - 0.8) / 0.2  # Scale 0.8-1.0 to 0-1
        quality_components.append(max(0, min(1, coherence_score)) * 0.25)
        
        # Template confidence (weight: 20%)
        avg_confidence = self.df['match_confidence'].mean()
        confidence_score = (avg_confidence - 0.7) / 0.3  # Scale 0.7-1.0 to 0-1
        quality_components.append(max(0, min(1, confidence_score)) * 0.20)
        
        # Business logic validity (weight: 15%)
        business_valid_rate = self.df['business_logic_valid'].mean()
        quality_components.append(business_valid_rate * 0.15)
        
        # Temporal logic validity (weight: 15%)
        temporal_valid_rate = self.df['temporal_logic_valid'].mean()
        quality_components.append(temporal_valid_rate * 0.15)
        
        overall_quality = sum(quality_components) * 10
        
        print(f"\n🎯 Overall Quality Score: {overall_quality:.1f}/10")
        
        # Business realism assessment
        realistic_samples = len(self.df) - len(self.red_flags)
        realism_rate = realistic_samples / len(self.df)
        
        print(f"\n✅ Business Realism Assessment:")
        print(f"  Samples passing human review: {realism_rate:.1%}")
        print(f"  Critical issues identified: {len(self.red_flags)}")
        
        # Top 10 inconsistencies
        print(f"\n🚨 Top Critical Issues:")
        for i, issue in enumerate(self.red_flags[:10], 1):
            print(f"  {i}. {issue}")
        
        # Key statistics
        print(f"\n📈 Key Statistics:")
        print(f"  Fee Range: ${self.df['fee_numeric'].min():,} - ${self.df['fee_numeric'].max():,}")
        print(f"  Average Fee: ${self.df['fee_numeric'].mean():,.0f}")
        print(f"  Average Deliverables: {self.df['deliverables_count'].mean():.1f}")
        print(f"  Semantic Coherence: {self.df['semantic_coherence'].mean():.3f}")
        print(f"  Template Confidence: {self.df['match_confidence'].mean():.3f}")
        
        # Recommendations
        print(f"\n💡 Recommendations:")
        recommendations = []
        
        if client_consistency < 0.8:
            recommendations.append("Improve client extraction logic - high mismatch rate detected")
        
        if self.df['template_match'].value_counts().iloc[0] / len(self.df) > 0.8:
            recommendations.append("Diversify template usage - single template dominance detected")
        
        if len(self.red_flags) > len(self.df) * 0.1:
            recommendations.append("Review business logic constraints - many unrealistic combinations")
        
        if avg_coherence < 0.9:
            recommendations.append("Enhance semantic smoothing - coherence below optimal threshold")
        
        if len(recommendations) == 0:
            recommendations.append("Dataset quality is good - consider expanding sample diversity")
        
        for i, rec in enumerate(recommendations[:5], 1):
            print(f"  {i}. {rec}")
        
        return {
            'quality_score': overall_quality,
            'realism_rate': realism_rate,
            'critical_issues': len(self.red_flags),
            'recommendations': recommendations
        }
    
    def create_visualizations(self):
        """Create essential visualizations"""
        print(f"\n🎨 Creating visualizations...")
        
        # Set up the plotting
        fig, axes = plt.subplots(3, 3, figsize=(20, 15))
        fig.suptitle('ThinkerBell Dataset EDA - Key Insights', fontsize=16, fontweight='bold')
        
        # 1. Fee distribution by industry
        axes[0,0].boxplot([self.df[self.df['industry'] == ind]['fee_numeric'] for ind in self.df['industry'].unique()], 
                         labels=self.df['industry'].unique())
        axes[0,0].set_title('Fee Distribution by Industry')
        axes[0,0].set_ylabel('Fee (AUD)')
        axes[0,0].tick_params(axis='x', rotation=45)
        
        # 2. Client consistency heatmap
        client_match_by_industry = pd.crosstab(self.df['industry'], self.df['client_match'])
        sns.heatmap(client_match_by_industry, annot=True, cmap='RdYlGn', ax=axes[0,1])
        axes[0,1].set_title('Client Consistency by Industry')
        
        # 3. Template match confidence over time
        batch_confidence = self.df.groupby('batch_id')['match_confidence'].mean()
        axes[0,2].plot(batch_confidence.index, batch_confidence.values, marker='o')
        axes[0,2].set_title('Template Confidence Over Time')
        axes[0,2].set_xlabel('Batch ID')
        axes[0,2].set_ylabel('Match Confidence')
        
        # 4. Deliverable count vs fee scatter
        axes[1,0].scatter(self.df['deliverables_count'], self.df['fee_numeric'], alpha=0.6)
        axes[1,0].set_title('Fee vs Deliverable Count')
        axes[1,0].set_xlabel('Number of Deliverables')
        axes[1,0].set_ylabel('Fee (AUD)')
        
        # 5. Semantic coherence distribution
        axes[1,1].hist(self.df['semantic_coherence'], bins=30, alpha=0.7)
        axes[1,1].set_title('Semantic Coherence Distribution')
        axes[1,1].set_xlabel('Semantic Coherence Score')
        axes[1,1].set_ylabel('Frequency')
        
        # 6. Brand frequency
        top_brands = self.df['extracted_client'].value_counts().head(8)
        axes[1,2].bar(range(len(top_brands)), top_brands.values)
        axes[1,2].set_title('Top Brands by Frequency')
        axes[1,2].set_xticks(range(len(top_brands)))
        axes[1,2].set_xticklabels(top_brands.index, rotation=45)
        axes[1,2].set_ylabel('Sample Count')
        
        # 7. Agency distribution
        agency_counts = self.df['agency'].value_counts()
        axes[2,0].pie(agency_counts.values, labels=agency_counts.index, autopct='%1.1f%%')
        axes[2,0].set_title('Agency Distribution')
        
        # 8. Quality metrics correlation
        quality_cols = ['semantic_coherence', 'match_confidence', 'field_extractability']
        corr_matrix = self.df[quality_cols].corr()
        sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', center=0, ax=axes[2,1])
        axes[2,1].set_title('Quality Metrics Correlation')
        
        # 9. Fee trends by batch
        batch_fees = self.df.groupby('batch_id')['fee_numeric'].mean()
        axes[2,2].plot(batch_fees.index, batch_fees.values, marker='o')
        axes[2,2].set_title('Average Fee Trends Over Batches')
        axes[2,2].set_xlabel('Batch ID')
        axes[2,2].set_ylabel('Average Fee (AUD)')
        
        plt.tight_layout()
        plt.savefig('thinkerbell_eda_analysis.png', dpi=300, bbox_inches='tight')
        print(f"✅ Saved visualization to 'thinkerbell_eda_analysis.png'")
        
        return fig
    
    def run_complete_analysis(self):
        """Run the complete EDA analysis"""
        # Load dataset
        sample_count = self.load_dataset()
        
        if sample_count == 0:
            print("❌ No samples loaded. Exiting analysis.")
            return
        
        # Run all analysis areas
        self.analyze_data_quality()
        self.analyze_fee_distribution()
        self.analyze_brand_industry()
        self.analyze_template_effectiveness()
        self.analyze_validation_patterns()
        self.analyze_deliverables()
        self.analyze_temporal_patterns()
        self.analyze_batch_evolution()
        
        # Generate summary report
        summary = self.generate_summary_report()
        
        # Create visualizations
        self.create_visualizations()
        
        # Save detailed results
        with open('thinkerbell_eda_results.json', 'w') as f:
            json.dump(self.analysis_results, f, indent=2, default=str)
        
        print(f"\n✅ Analysis complete! Results saved to 'thinkerbell_eda_results.json'")
        print(f"📊 Quality Score: {summary['quality_score']:.1f}/10")
        print(f"📈 Business Realism: {summary['realism_rate']:.1%}")
        
        return summary

if __name__ == "__main__":
    # Run the analysis
    eda = ThinkerBellEDA()
    summary = eda.run_complete_analysis() 