"""
Main Thinkerbell pipeline for document processing.
"""

import logging
from typing import Dict, List, Optional, Any, Union

from ..core.thinkerbell_formatter import ThinkerbellFormatter
from ..core.semantic_classifier import SemanticClassifier
from ..core.template_manager import TemplateManager
from ..config.settings import Settings

logger = logging.getLogger(__name__)


class ThinkerbellPipeline:
    """
    Main pipeline for document processing and formatting.
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize Thinkerbell pipeline.
        
        Args:
            config_path: Optional path to configuration file
        """
        self.settings = Settings()
        self.formatter = ThinkerbellFormatter(config_path)
        self.classifier = SemanticClassifier()
        self.template_manager = TemplateManager()
        
        logger.info("Thinkerbell pipeline initialized")
    
    def process_document(self, text: str, template_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Process a document through the complete pipeline.
        
        Args:
            text: Raw document text
            template_name: Optional template name to use
            
        Returns:
            Complete processing results
        """
        try:
            # Step 1: Classify document
            classification = self.classifier.classify_document(text)
            
            # Step 2: Format document
            formatted_doc = self.formatter.format_document(text, template_name)
            
            # Step 3: Find best template if not specified
            if not template_name:
                best_template, confidence = self.template_manager.find_best_template(
                    formatted_doc.get("extracted_info", {})
                )
                formatted_doc["selected_template"] = best_template
                formatted_doc["template_confidence"] = confidence
            
            # Step 4: Combine results
            result = {
                "input_text": text,
                "classification": classification,
                "formatted_document": formatted_doc,
                "processing_metadata": {
                    "pipeline_version": "1.0.0",
                    "processing_timestamp": self._get_timestamp(),
                    "template_used": formatted_doc.get("template_used", "unknown")
                }
            }
            
            logger.info(f"Document processed successfully. Classification: {classification['category']}")
            return result
            
        except Exception as e:
            logger.error(f"Error processing document: {e}")
            return {
                "error": str(e),
                "input_text": text,
                "processing_metadata": {
                    "pipeline_version": "1.0.0",
                    "processing_timestamp": self._get_timestamp(),
                    "error": True
                }
            }
    
    def process_batch(self, texts: List[str], template_names: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Process multiple documents.
        
        Args:
            texts: List of document texts
            template_names: Optional list of template names
            
        Returns:
            List of processing results
        """
        results = []
        
        for i, text in enumerate(texts):
            template_name = template_names[i] if template_names and i < len(template_names) else None
            result = self.process_document(text, template_name)
            results.append(result)
        
        return results
    
    def classify_and_format(self, text: str) -> Dict[str, Any]:
        """
        Classify document and format with appropriate template.
        
        Args:
            text: Document text
            
        Returns:
            Classification and formatting results
        """
        # Classify document
        classification = self.classifier.classify_document(text)
        
        # Select template based on classification
        template_name = self._select_template_by_classification(classification)
        
        # Format document
        formatted_doc = self.formatter.format_document(text, template_name)
        
        return {
            "classification": classification,
            "selected_template": template_name,
            "formatted_document": formatted_doc
        }
    
    def _select_template_by_classification(self, classification: Dict[str, Any]) -> Optional[str]:
        """
        Select template based on classification results.
        
        Args:
            classification: Classification results
            
        Returns:
            Template name or None
        """
        category = classification.get("category", "")
        confidence = classification.get("confidence", 0.0)
        
        # Only use classification if confidence is high enough
        if confidence < 0.6:
            return None
        
        # Map categories to template types
        category_template_map = {
            "influencer_agreement": "influencer_agreement",
            "talent_contract": "talent_contract", 
            "brand_partnership": "brand_partnership"
        }
        
        template_type = category_template_map.get(category)
        if template_type:
            # Find template with matching type
            templates = self.template_manager.list_templates()
            for template in templates:
                metadata = self.template_manager.get_template_metadata(template)
                if metadata and metadata.get("category") == template_type:
                    return template
        
        return None
    
    def get_processing_statistics(self) -> Dict[str, Any]:
        """
        Get processing statistics.
        
        Returns:
            Processing statistics
        """
        stats = {
            "templates": self.template_manager.get_template_statistics(),
            "classifier_categories": self.classifier.get_available_categories(),
            "available_templates": self.formatter.get_available_templates()
        }
        
        return stats
    
    def validate_document(self, text: str) -> Dict[str, Any]:
        """
        Validate document without full processing.
        
        Args:
            text: Document text
            
        Returns:
            Validation results
        """
        validation = {
            "text_length": len(text),
            "has_influencer_terms": self._check_influencer_terms(text),
            "has_business_terms": self._check_business_terms(text),
            "classification_confidence": None,
            "suggestions": []
        }
        
        # Get classification confidence
        classification = self.classifier.classify_document(text)
        validation["classification_confidence"] = classification.get("confidence", 0.0)
        
        # Generate suggestions
        if validation["classification_confidence"] < 0.5:
            validation["suggestions"].append("Consider adding more specific terms to improve classification")
        
        if not validation["has_influencer_terms"]:
            validation["suggestions"].append("Document may not be an influencer agreement")
        
        if not validation["has_business_terms"]:
            validation["suggestions"].append("Document may be missing key business terms")
        
        return validation
    
    def _check_influencer_terms(self, text: str) -> bool:
        """Check if text contains influencer-related terms."""
        influencer_terms = [
            "influencer", "content creator", "brand ambassador", "social media",
            "instagram", "tiktok", "youtube", "posts", "stories", "reels"
        ]
        
        text_lower = text.lower()
        return any(term in text_lower for term in influencer_terms)
    
    def _check_business_terms(self, text: str) -> bool:
        """Check if text contains business-related terms."""
        business_terms = [
            "contract", "agreement", "deal", "partnership", "campaign",
            "fee", "payment", "deliverables", "terms", "conditions"
        ]
        
        text_lower = text.lower()
        return any(term in text_lower for term in business_terms)
    
    def _get_timestamp(self) -> str:
        """Get current timestamp string."""
        from datetime import datetime
        return datetime.now().isoformat()
    
    def get_pipeline_info(self) -> Dict[str, Any]:
        """
        Get information about the pipeline components.
        
        Returns:
            Pipeline information
        """
        return {
            "pipeline_version": "1.0.0",
            "components": {
                "formatter": "ThinkerbellFormatter",
                "classifier": "SemanticClassifier", 
                "template_manager": "TemplateManager"
            },
            "settings": {
                "api_host": self.settings.API_HOST,
                "api_port": self.settings.API_PORT,
                "semantic_model": self.settings.SEMANTIC_MODEL_NAME
            },
            "capabilities": [
                "Document classification",
                "Information extraction", 
                "Template matching",
                "Document formatting",
                "Batch processing"
            ]
        } 