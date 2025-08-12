"""
Semantic Thinkerbell pipeline with enhanced semantic processing capabilities.
"""

import logging
from typing import Dict, List, Optional, Any, Union

from .thinkerbell_pipeline import ThinkerbellPipeline
from ..core.enhanced_thinkerbell_formatter import EnhancedThinkerbellFormatter
from ..utils.semantic_smoother import SemanticSmoother
from ..config.settings import Settings

logger = logging.getLogger(__name__)


class SemanticThinkerbellPipeline(ThinkerbellPipeline):
    """
    Enhanced pipeline with semantic processing and business logic validation.
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize semantic Thinkerbell pipeline.
        
        Args:
            config_path: Optional path to configuration file
        """
        super().__init__(config_path)
        
        # Replace formatter with enhanced version
        self.formatter = EnhancedThinkerbellFormatter(config_path)
        self.semantic_smoother = SemanticSmoother()
        
        logger.info("Semantic Thinkerbell pipeline initialized")
    
    def process_document_with_semantic_validation(
        self, 
        text: str, 
        template_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Process document with semantic validation.
        
        Args:
            text: Raw document text
            template_name: Optional template name
            
        Returns:
            Processing results with semantic validation
        """
        try:
            # Step 1: Basic processing
            basic_result = self.process_document(text, template_name)
            
            # Step 2: Enhanced formatting with semantic validation
            enhanced_formatted = self.formatter.format_document_with_semantic_validation(text, template_name)
            
            # Step 3: Business logic validation
            extracted_info = enhanced_formatted.get("extracted_info", {})
            business_validation = self._validate_business_logic(extracted_info)
            
            # Step 4: Combine results
            result = {
                **basic_result,
                "semantic_validation": enhanced_formatted.get("semantic_validation", {}),
                "business_logic_score": enhanced_formatted.get("business_logic_score", 0.0),
                "business_validation": business_validation,
                "suggestions": self._generate_suggestions(extracted_info, business_validation)
            }
            
            logger.info(f"Document processed with semantic validation. Business logic score: {result['business_logic_score']}")
            return result
            
        except Exception as e:
            logger.error(f"Error in semantic processing: {e}")
            return {
                "error": str(e),
                "input_text": text,
                "processing_metadata": {
                    "pipeline_version": "1.0.0",
                    "processing_timestamp": self._get_timestamp(),
                    "error": True
                }
            }
    
    def _validate_business_logic(self, extracted_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate business logic of extracted information.
        
        Args:
            extracted_info: Extracted information
            
        Returns:
            Business logic validation results
        """
        validation = {
            "fee_deliverable_coherence": self._validate_fee_deliverable_coherence(extracted_info),
            "industry_brand_alignment": self._validate_industry_brand_alignment(extracted_info),
            "temporal_logic": self._validate_temporal_logic(extracted_info),
            "semantic_coherence": self._validate_semantic_coherence(extracted_info)
        }
        
        # Calculate overall business logic score
        scores = [result.get("score", 0.0) for result in validation.values() if isinstance(result, dict)]
        validation["overall_score"] = sum(scores) / len(scores) if scores else 0.0
        
        return validation
    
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
        
        # Check against business logic rules
        from ..config.constants import FEE_LOGIC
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
        
        # Check against industry coherence rules
        from ..config.constants import INDUSTRY_COHERENCE
        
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
        """Validate temporal logic."""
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
    
    def _validate_semantic_coherence(self, extracted_info: Dict[str, Any]) -> Dict[str, Any]:
        """Validate semantic coherence."""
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
    
    def _generate_suggestions(self, extracted_info: Dict[str, Any], business_validation: Dict[str, Any]) -> List[str]:
        """
        Generate suggestions for improving business logic.
        
        Args:
            extracted_info: Extracted information
            business_validation: Business validation results
            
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
                
                from ..config.constants import FEE_LOGIC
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
            from ..config.constants import INDUSTRY_COHERENCE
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
        
        # Business logic suggestions
        overall_score = business_validation.get("overall_score", 0.0)
        if overall_score < 0.7:
            suggestions.append("Consider reviewing business logic coherence")
        
        return suggestions
    
    def get_semantic_analysis(self, text: str) -> Dict[str, Any]:
        """
        Get detailed semantic analysis of document.
        
        Args:
            text: Document text
            
        Returns:
            Semantic analysis results
        """
        # Process with semantic validation
        result = self.process_document_with_semantic_validation(text)
        
        # Extract semantic analysis
        analysis = {
            "business_logic_score": result.get("business_logic_score", 0.0),
            "semantic_validation": result.get("semantic_validation", {}),
            "business_validation": result.get("business_validation", {}),
            "suggestions": result.get("suggestions", []),
            "classification": result.get("classification", {}),
            "extracted_info": result.get("formatted_document", {}).get("extracted_info", {})
        }
        
        return analysis
    
    def get_pipeline_info(self) -> Dict[str, Any]:
        """
        Get information about the semantic pipeline.
        
        Returns:
            Pipeline information
        """
        base_info = super().get_pipeline_info()
        
        # Add semantic-specific information
        base_info.update({
            "pipeline_type": "semantic",
            "components": {
                **base_info["components"],
                "enhanced_formatter": "EnhancedThinkerbellFormatter",
                "semantic_smoother": "SemanticSmoother"
            },
            "capabilities": [
                *base_info["capabilities"],
                "Semantic validation",
                "Business logic validation",
                "Semantic coherence checking",
                "Business rule suggestions"
            ]
        })
        
        return base_info 