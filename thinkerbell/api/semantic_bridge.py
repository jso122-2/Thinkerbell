"""
Semantic bridge for API communication.
"""

import logging
from typing import Dict, List, Optional, Any
import json

from ..models.semantic_thinkerbell_pipeline import SemanticThinkerbellPipeline
from ..config.settings import Settings

logger = logging.getLogger(__name__)


class SemanticBridge:
    """
    Bridge for semantic processing API endpoints.
    """
    
    def __init__(self):
        """Initialize semantic bridge."""
        self.settings = Settings()
        self.pipeline = SemanticThinkerbellPipeline()
        
    def process_document(self, text: str, template_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Process document through semantic pipeline.
        
        Args:
            text: Document text
            template_name: Optional template name
            
        Returns:
            Processing results
        """
        try:
            result = self.pipeline.process_document_with_semantic_validation(text, template_name)
            return {
                "success": True,
                "data": result
            }
        except Exception as e:
            logger.error(f"Error processing document: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def classify_document(self, text: str) -> Dict[str, Any]:
        """
        Classify document type.
        
        Args:
            text: Document text
            
        Returns:
            Classification results
        """
        try:
            result = self.pipeline.classifier.classify_document(text)
            return {
                "success": True,
                "data": result
            }
        except Exception as e:
            logger.error(f"Error classifying document: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def get_semantic_analysis(self, text: str) -> Dict[str, Any]:
        """
        Get semantic analysis of document.
        
        Args:
            text: Document text
            
        Returns:
            Semantic analysis results
        """
        try:
            result = self.pipeline.get_semantic_analysis(text)
            return {
                "success": True,
                "data": result
            }
        except Exception as e:
            logger.error(f"Error getting semantic analysis: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def validate_business_logic(self, extracted_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate business logic of extracted information.
        
        Args:
            extracted_info: Extracted information
            
        Returns:
            Business logic validation results
        """
        try:
            result = self.pipeline._validate_business_logic(extracted_info)
            return {
                "success": True,
                "data": result
            }
        except Exception as e:
            logger.error(f"Error validating business logic: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def get_pipeline_info(self) -> Dict[str, Any]:
        """
        Get pipeline information.
        
        Returns:
            Pipeline information
        """
        try:
            result = self.pipeline.get_pipeline_info()
            return {
                "success": True,
                "data": result
            }
        except Exception as e:
            logger.error(f"Error getting pipeline info: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def get_available_templates(self) -> Dict[str, Any]:
        """
        Get available templates.
        
        Returns:
            Available templates
        """
        try:
            templates = self.pipeline.template_manager.list_templates()
            template_metadata = {}
            
            for template_name in templates:
                metadata = self.pipeline.template_manager.get_template_metadata(template_name)
                if metadata:
                    template_metadata[template_name] = metadata
            
            return {
                "success": True,
                "data": {
                    "templates": templates,
                    "metadata": template_metadata
                }
            }
        except Exception as e:
            logger.error(f"Error getting templates: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def process_batch(self, documents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Process multiple documents.
        
        Args:
            documents: List of document objects with 'text' and optional 'template_name'
            
        Returns:
            Batch processing results
        """
        try:
            results = []
            
            for doc in documents:
                text = doc.get("text", "")
                template_name = doc.get("template_name")
                
                result = self.process_document(text, template_name)
                results.append({
                    "document_id": doc.get("id", len(results)),
                    "result": result
                })
            
            return {
                "success": True,
                "data": {
                    "processed_count": len(results),
                    "results": results
                }
            }
        except Exception as e:
            logger.error(f"Error processing batch: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def health_check(self) -> Dict[str, Any]:
        """
        Perform health check.
        
        Returns:
            Health check results
        """
        try:
            # Test basic functionality
            test_text = "Test document for health check"
            classification = self.pipeline.classifier.classify_document(test_text)
            
            return {
                "success": True,
                "data": {
                    "status": "healthy",
                    "pipeline_version": "1.0.0",
                    "classification_test": classification.get("category", "unknown"),
                    "components": {
                        "formatter": "available",
                        "classifier": "available",
                        "template_manager": "available",
                        "semantic_smoother": "available"
                    }
                }
            }
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "data": {
                    "status": "unhealthy"
                }
            } 