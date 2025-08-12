"""
Unit tests for preamble_schema module.

Tests the Preamble dataclass and render_preamble function to ensure
compliance with all specified requirements.
"""

import unittest
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from preamble_schema import (
    Preamble, 
    render_preamble, 
    validate_preamble_content,
    _convert_number_to_words,
    _format_fee_with_words
)


class TestPreambleSchema(unittest.TestCase):
    """Test suite for Preamble dataclass and rendering functions."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.sample_preamble = Preamble(
            purpose="enhancing brand awareness and driving engagement",
            brand_voice="authentic, innovative, and community-focused messaging",
            campaign_context="This strategic initiative leverages seasonal trends and consumer insights to maximize brand impact.",
            deliverables_block=[
                "Instagram content series",
                "Brand storytelling videos",
                "Community engagement posts"
            ],
            timelines_block={
                "engagement_term": "6 weeks",
                "delivery_phases": "3 strategic phases",
                "content_schedule": "weekly content drops"
            },
            constraints_block=[
                "brand style guidelines",
                "platform compliance requirements",
                "content approval workflows"
            ],
            money_block={
                "total_fee": 15000,
                "payment_structure": "milestone-based",
                "currency": "AUD"
            },
            exclusivity_block={
                "terms": "within the fitness and wellness category",
                "period": "3 months post-campaign",
                "scope": "competitive brand restrictions"
            }
        )
        
        self.sample_fields = {
            "client": "FitLife Australia",
            "campaign": "Summer Wellness Journey",
            "brand": "FitLife",
            "fee": 15000,
            "currency": "AUD",
            "deliverables": ["Instagram content", "videos", "community posts"],
            "engagement_period": "6 weeks"
        }
        
        self.formal_style_profile = {
            "tone_markers": {
                "dominant_tone": "formal",
                "formal_ratio": 0.8
            },
            "style_keywords": ["strategic", "professional", "comprehensive"]
        }
        
        self.casual_style_profile = {
            "tone_markers": {
                "dominant_tone": "casual",
                "formal_ratio": 0.3
            },
            "style_keywords": ["collaborative", "dynamic", "engaging"]
        }
    
    def test_preamble_dataclass_creation(self):
        """Test that Preamble dataclass can be created with all fields."""
        preamble = self.sample_preamble
        
        self.assertEqual(preamble.purpose, "enhancing brand awareness and driving engagement")
        self.assertEqual(len(preamble.deliverables_block), 3)
        self.assertIn("engagement_term", preamble.timelines_block)
        self.assertIn("total_fee", preamble.money_block)
        self.assertIn("terms", preamble.exclusivity_block)
    
    def test_render_preamble_basic_functionality(self):
        """Test basic preamble rendering with required elements."""
        result = render_preamble(self.sample_preamble, self.sample_fields)
        
        # Check it's a string
        self.assertIsInstance(result, str)
        
        # Check word count is within range (120-220 words)
        word_count = len(result.split())
        self.assertGreaterEqual(word_count, 120, f"Word count {word_count} below minimum 120")
        self.assertLessEqual(word_count, 220, f"Word count {word_count} above maximum 220")
    
    def test_render_preamble_contains_required_elements(self):
        """Test that rendered preamble contains all required elements."""
        result = render_preamble(self.sample_preamble, self.sample_fields)
        
        # Must contain client + campaign in first sentence
        first_sentence = result.split('.')[0]
        self.assertIn("FitLife Australia", first_sentence)
        self.assertIn("Summer Wellness Journey", first_sentence)
        
        # Must contain client
        self.assertIn("FitLife Australia", result)
        
        # Must contain campaign
        self.assertIn("Summer Wellness Journey", result)
        
        # Must contain fee with words and numerals
        self.assertIn("fifteen thousand dollars (AUD $15,000)", result)
        
        # Must contain at least one deliverable reference
        deliverable_found = any(deliverable.lower() in result.lower() 
                              for deliverable in self.sample_fields["deliverables"])
        generic_deliverable_found = any(term in result.lower() 
                                      for term in ['deliverable', 'content', 'campaign'])
        self.assertTrue(deliverable_found or generic_deliverable_found)
        
        # Must contain at least one timebox term
        timebox_terms = ['period', 'term', 'timeframe', 'duration', 'engagement', 'phase', 'milestone']
        timebox_found = any(term in result.lower() for term in timebox_terms)
        self.assertTrue(timebox_found, f"No timebox terms found in: {result}")
    
    def test_render_preamble_missing_required_fields(self):
        """Test that missing required fields raise ValueError."""
        incomplete_fields = {"client": "Test Client"}  # Missing campaign and fee
        
        with self.assertRaises(ValueError) as context:
            render_preamble(self.sample_preamble, incomplete_fields)
        
        self.assertIn("Missing required fields", str(context.exception))
    
    def test_render_preamble_with_formal_style_profile(self):
        """Test preamble rendering with formal style profile."""
        result = render_preamble(self.sample_preamble, self.sample_fields, self.formal_style_profile)
        
        # Should contain professional tone modifiers
        self.assertIn("strategic", result.lower())
        
        # Check structure and content quality
        self.assertIn("FitLife Australia", result)
        self.assertIn("fifteen thousand dollars", result)
    
    def test_render_preamble_with_casual_style_profile(self):
        """Test preamble rendering with casual style profile."""
        result = render_preamble(self.sample_preamble, self.sample_fields, self.casual_style_profile)
        
        # Should contain casual tone modifiers  
        casual_terms = ['collaborative', 'dynamic', 'engaging']
        casual_found = any(term in result.lower() for term in casual_terms)
        self.assertTrue(casual_found)
        
        # Still must meet core requirements
        self.assertIn("FitLife Australia", result)
        self.assertIn("fifteen thousand dollars", result)
    
    def test_render_preamble_no_legalese_tone(self):
        """Test that rendered preamble avoids legalese and maintains agency brief tone."""
        result = render_preamble(self.sample_preamble, self.sample_fields)
        
        # Should NOT contain legalese terms
        legalese_terms = [
            'whereas', 'heretofore', 'aforementioned', 'notwithstanding',
            'pursuant to', 'in consideration of', 'party of the first part'
        ]
        for term in legalese_terms:
            self.assertNotIn(term.lower(), result.lower(), 
                           f"Found legalese term '{term}' in preamble")
        
        # Should maintain agency brief tone (professional but accessible)
        agency_terms = ['campaign', 'engagement', 'deliverable', 'strategic', 'brand']
        agency_found = any(term in result.lower() for term in agency_terms)
        self.assertTrue(agency_found, "No agency brief terms found")
    
    def test_convert_number_to_words(self):
        """Test number to words conversion function."""
        test_cases = [
            (0, "zero"),
            (15, "fifteen"),
            (91, "ninety one"),
            (6091, "six thousand ninety one"),
            (15000, "fifteen thousand"),
            (25750, "twenty five thousand seven hundred fifty")
        ]
        
        for number, expected in test_cases:
            result = _convert_number_to_words(number)
            self.assertEqual(result, expected, f"Failed for {number}: got '{result}', expected '{expected}'")
    
    def test_format_fee_with_words(self):
        """Test fee formatting with words and numerals."""
        result = _format_fee_with_words(6091, "AUD")
        expected = "six thousand ninety one dollars (AUD $6,091)"
        self.assertEqual(result, expected)
        
        # Test with different currency
        result_usd = _format_fee_with_words(15000, "USD")
        expected_usd = "fifteen thousand dollars (USD $15,000)"
        self.assertEqual(result_usd, expected_usd)
    
    def test_validate_preamble_content(self):
        """Test preamble content validation function."""
        # Generate a valid preamble
        preamble_text = render_preamble(self.sample_preamble, self.sample_fields)
        
        # Validate it
        validation_results = validate_preamble_content(preamble_text, self.sample_fields)
        
        # All validations should pass
        self.assertTrue(validation_results['has_client'])
        self.assertTrue(validation_results['has_campaign'])
        self.assertTrue(validation_results['has_fee'])
        self.assertTrue(validation_results['has_deliverable'])
        self.assertTrue(validation_results['has_timebox'])
    
    def test_validate_preamble_content_failures(self):
        """Test validation function correctly identifies missing elements."""
        incomplete_text = "This is a basic text without required elements."
        
        validation_results = validate_preamble_content(incomplete_text, self.sample_fields)
        
        # Should fail most validations
        self.assertFalse(validation_results['has_client'])
        self.assertFalse(validation_results['has_campaign'])
        self.assertFalse(validation_results['has_fee'])
    
    def test_word_count_validation(self):
        """Test that word count validation works correctly."""
        # Create minimal schema that might produce short content
        minimal_schema = Preamble(
            purpose="test",
            brand_voice="test",
            campaign_context="",
            deliverables_block=["test"],
            timelines_block={"engagement_term": "1 week"},
            constraints_block=[],
            money_block={},
            exclusivity_block={}
        )
        
        # Should still produce valid word count due to built-in content
        try:
            result = render_preamble(minimal_schema, self.sample_fields)
            word_count = len(result.split())
            self.assertGreaterEqual(word_count, 120)
            self.assertLessEqual(word_count, 220)
        except ValueError as e:
            if "word count" in str(e):
                # This is acceptable - the function should enforce word count limits
                pass
            else:
                raise
    
    def test_edge_cases(self):
        """Test edge cases and error conditions."""
        # Test with minimal fields
        minimal_fields = {
            "client": "Client A",
            "campaign": "Campaign B", 
            "fee": 5000
        }
        
        result = render_preamble(self.sample_preamble, minimal_fields)
        self.assertIsInstance(result, str)
        
        # Test with empty exclusivity block
        empty_exclusivity_schema = Preamble(
            purpose="test purpose",
            brand_voice="test voice",
            campaign_context="test context",
            deliverables_block=["test deliverable"],
            timelines_block={"engagement_term": "4 weeks"},
            constraints_block=["test constraint"],
            money_block={"total_fee": 10000},
            exclusivity_block={}  # Empty
        )
        
        result = render_preamble(empty_exclusivity_schema, minimal_fields)
        self.assertIsInstance(result, str)
        
        # Validate word count
        word_count = len(result.split())
        self.assertGreaterEqual(word_count, 120)
        self.assertLessEqual(word_count, 220)


if __name__ == '__main__':
    unittest.main() 