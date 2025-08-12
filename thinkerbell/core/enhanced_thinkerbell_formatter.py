"""
Enhanced Thinkerbell formatter with semantic processing capabilities.
"""

import logging
from typing import Dict, List, Optional, Any, Tuple

from .thinkerbell_formatter import ThinkerbellFormatter
from ..utils.semantic_smoother import SemanticSmoother
from ..config.constants import FEE_LOGIC, INDUSTRY_COHERENCE

logger = logging.getLogger(__name__)


class EnhancedThinkerbellFormatter(ThinkerbellFormatter):
    """
    Enhanced formatter with semantic processing and business logic validation.
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize enhanced formatter."""
        super().__init__(config_path)
        self.semantic_smoother = SemanticSmoother()
        
    def format_document_with_semantic_validation(
        self, 
        text: str, 
        template_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Format document with semantic validation.
        
        Args:
            text: Raw document text
            template_name: Optional template name
            
        Returns:
            Formatted document with validation results
        """
        # Basic formatting
        formatted_doc = self.format_document(text, template_name)
        
        # Extract information for validation
        extracted_info = formatted_doc.get("extracted_info", {})
        
        # Perform semantic validation
        validation_results = self._validate_semantic_coherence(extracted_info)
        
        # Add validation results to formatted document
        formatted_doc["semantic_validation"] = validation_results
        formatted_doc["business_logic_score"] = validation_results.get("overall_score", 0.0)
        
        return formatted_doc
    
    def _validate_semantic_coherence(self, extracted_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate semantic coherence of extracted information.
        
        Args:
            extracted_info: Extracted information dictionary
            
        Returns:
            Validation results
        """
        validation_results = {
            "fee_deliverable_coherence": self._validate_fee_deliverable_coherence(extracted_info),
            "industry_brand_alignment": self._validate_industry_brand_alignment(extracted_info),
            "temporal_logic": self._validate_temporal_logic(extracted_info),
            "semantic_coherence": self._validate_semantic_coherence_score(extracted_info)
        }
        
        # Calculate overall score
        scores = [result.get("score", 0.0) for result in validation_results.values() if isinstance(result, dict)]
        validation_results["overall_score"] = sum(scores) / len(scores) if scores else 0.0
        
        return validation_results
    
    def _validate_fee_deliverable_coherence(self, extracted_info: Dict[str, Any]) -> Dict[str, Any]:
        """Validate fee-deliverable coherence."""
        fee = extracted_info.get("fee")
        deliverables = extracted_info.get("deliverables", [])
        
        if not fee or not deliverables:
            return {"valid": False, "score": 0.0, "reason": "Missing fee or deliverables"}
        
        try:
            fee_numeric = int(fee.replace(",", "").replace("$", ""))
        except ValueError:
            return {"valid": False, "score": 0.0, "reason": "Invalid fee format"}
        
        # Determine complexity based on deliverables
        complexity = self._determine_complexity(deliverables)
        
        # Check against fee logic
        if complexity in FEE_LOGIC:
            fee_range = FEE_LOGIC[complexity]["fee_range"]
            if fee_numeric < fee_range[0] or fee_numeric > fee_range[1]:
                return {
                    "valid": False,
                    "score": 0.3,
                    "reason": f"Fee ${fee_numeric} outside expected range for {complexity} complexity"
                }
            else:
                return {"valid": True, "score": 1.0, "reason": "Fee within expected range"}
        
        return {"valid": True, "score": 0.7, "reason": "Complexity not determined"}
    
    def _validate_industry_brand_alignment(self, extracted_info: Dict[str, Any]) -> Dict[str, Any]:
        """Validate industry-brand alignment."""
        client = extracted_info.get("client")
        campaign = extracted_info.get("campaign", "")
        
        if not client:
            return {"valid": False, "score": 0.0, "reason": "Missing client information"}
        
        # Find matching industry
        matching_industry = None
        for industry, data in INDUSTRY_COHERENCE.items():
            if client in data.get("brands", []):
                matching_industry = industry
                break
        
        if not matching_industry:
            return {"valid": True, "score": 0.5, "reason": "Client not in known industries"}
        
        # Check campaign alignment
        industry_data = INDUSTRY_COHERENCE[matching_industry]
        campaign_types = industry_data.get("campaign_types", [])
        
        campaign_aligned = any(campaign_type.lower() in campaign.lower() 
                             for campaign_type in campaign_types)
        
        if campaign_aligned:
            return {"valid": True, "score": 1.0, "reason": "Campaign aligns with industry"}
        else:
            return {"valid": True, "score": 0.6, "reason": "Campaign type not specified"}
    
    def _validate_temporal_logic(self, extracted_info: Dict[str, Any]) -> Dict[str, Any]:
        """Validate temporal logic (dates, periods, etc.)."""
        dates = extracted_info.get("dates", [])
        
        if not dates:
            return {"valid": True, "score": 0.5, "reason": "No dates to validate"}
        
        # Basic temporal validation
        try:
            from datetime import datetime
            valid_dates = []
            for date_str in dates:
                # Try different date formats
                for fmt in ["%m/%d/%Y", "%m-%d-%Y", "%B %Y"]:
                    try:
                        datetime.strptime(date_str, fmt)
                        valid_dates.append(date_str)
                        break
                    except ValueError:
                        continue
            
            if len(valid_dates) == len(dates):
                return {"valid": True, "score": 1.0, "reason": "All dates are valid"}
            else:
                return {"valid": False, "score": 0.3, "reason": "Some dates are invalid"}
                
        except Exception as e:
            return {"valid": True, "score": 0.5, "reason": f"Date validation error: {e}"}
    
    def _validate_semantic_coherence_score(self, extracted_info: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate semantic coherence score."""
        # Create scenario description
        scenario_parts = []
        
        if extracted_info.get("client"):
            scenario_parts.append(f"client: {extracted_info['client']}")
        
        if extracted_info.get("campaign"):
            scenario_parts.append(f"campaign: {extracted_info['campaign']}")
        
        if extracted_info.get("deliverables"):
            scenario_parts.append(f"deliverables: {', '.join(extracted_info['deliverables'])}")
        
        if extracted_info.get("fee"):
            scenario_parts.append(f"fee: ${extracted_info['fee']}")
        
        scenario = " | ".join(scenario_parts)
        
        # Use semantic smoother to validate
        try:
            coherent, score = self.semantic_smoother.validate_business_logic(scenario)
            return {
                "valid": coherent,
                "score": score,
                "reason": "Semantic coherence validation"
            }
        except Exception as e:
            logger.warning(f"Semantic validation error: {e}")
            return {"valid": True, "score": 0.5, "reason": "Semantic validation failed"}
    
    def _determine_complexity(self, deliverables: List[str]) -> str:
        """Determine complexity based on deliverables."""
        simple_keywords = ["posts", "stories", "basic"]
        medium_keywords = ["videos", "interviews", "events", "multi-platform"]
        premium_keywords = ["shoots", "TV", "ambassador", "exclusive"]
        
        deliverable_text = " ".join(deliverables).lower()
        
        if any(keyword in deliverable_text for keyword in premium_keywords):
            return "premium"
        elif any(keyword in deliverable_text for keyword in medium_keywords):
            return "medium"
        else:
            return "simple"
    
    def get_business_logic_suggestions(self, extracted_info: Dict[str, Any]) -> List[str]:
        """
        Get suggestions for improving business logic coherence.
        
        Args:
            extracted_info: Extracted information
            
        Returns:
            List of improvement suggestions
        """
        suggestions = []
        
        # Fee suggestions
        fee = extracted_info.get("fee")
        deliverables = extracted_info.get("deliverables", [])
        
        if fee and deliverables:
            try:
                fee_numeric = int(fee.replace(",", "").replace("$", ""))
                complexity = self._determine_complexity(deliverables)
                
                if complexity in FEE_LOGIC:
                    fee_range = FEE_LOGIC[complexity]["fee_range"]
                    if fee_numeric < fee_range[0]:
                        suggestions.append(f"Consider increasing fee to at least ${fee_range[0]} for {complexity} complexity")
                    elif fee_numeric > fee_range[1]:
                        suggestions.append(f"Consider reducing fee to maximum ${fee_range[1]} for {complexity} complexity")
            except ValueError:
                suggestions.append("Fee format should be numeric (e.g., $5000)")
        
        # Industry suggestions
        client = extracted_info.get("client")
        if client:
            matching_industry = None
            for industry, data in INDUSTRY_COHERENCE.items():
                if client in data.get("brands", []):
                    matching_industry = industry
                    break
            
            if matching_industry:
                industry_data = INDUSTRY_COHERENCE[matching_industry]
                campaign_types = industry_data.get("campaign_types", [])
                if campaign_types:
                    suggestions.append(f"Consider campaign types: {', '.join(campaign_types[:3])}")
        
        return suggestions 