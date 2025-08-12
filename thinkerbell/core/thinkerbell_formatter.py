"""
Core Thinkerbell formatter for document processing.
"""

import json
import logging
from typing import Dict, List, Optional, Any
from pathlib import Path

from ..config.settings import Settings
from ..utils.text_preprocessor import TextPreprocessor

logger = logging.getLogger(__name__)


class ThinkerbellFormatter:
    """
    Main formatter class for processing and formatting documents.
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize the Thinkerbell formatter.
        
        Args:
            config_path: Optional path to configuration file
        """
        self.settings = Settings()
        self.text_preprocessor = TextPreprocessor()
        self.templates = self._load_templates()
        
        if config_path:
            self._load_config(config_path)
    
    def _load_templates(self) -> Dict[str, Any]:
        """Load available templates."""
        templates_dir = self.settings.TEMPLATES_DIR
        templates = {}
        
        if templates_dir.exists():
            for template_file in templates_dir.glob("*.json"):
                try:
                    with open(template_file, 'r') as f:
                        template_data = json.load(f)
                        template_name = template_file.stem
                        templates[template_name] = template_data
                except Exception as e:
                    logger.warning(f"Failed to load template {template_file}: {e}")
        
        return templates
    
    def _load_config(self, config_path: str):
        """Load configuration from file."""
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
                # Apply configuration
                for key, value in config.items():
                    if hasattr(self.settings, key):
                        setattr(self.settings, key, value)
        except Exception as e:
            logger.error(f"Failed to load config from {config_path}: {e}")
    
    def format_document(self, text: str, template_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Format a document using the specified template.
        
        Args:
            text: Raw document text
            template_name: Name of template to use (optional)
            
        Returns:
            Formatted document as dictionary
        """
        # Preprocess text
        processed_text = self.text_preprocessor.preprocess(text)
        
        # Extract information
        extracted_info = self._extract_information(processed_text)
        
        # Select template
        if template_name and template_name in self.templates:
            template = self.templates[template_name]
        else:
            template = self._select_best_template(extracted_info)
        
        # Format document
        formatted_doc = self._apply_template(extracted_info, template)
        
        return formatted_doc
    
    def _extract_information(self, text: str) -> Dict[str, Any]:
        """
        Extract key information from text.
        
        Args:
            text: Preprocessed text
            
        Returns:
            Extracted information dictionary
        """
        # Basic extraction logic
        extracted = {
            "raw_text": text,
            "influencer": self._extract_influencer(text),
            "client": self._extract_client(text),
            "fee": self._extract_fee(text),
            "deliverables": self._extract_deliverables(text),
            "campaign": self._extract_campaign(text),
            "dates": self._extract_dates(text)
        }
        
        return extracted
    
    def _extract_influencer(self, text: str) -> Optional[str]:
        """Extract influencer name from text."""
        # Basic extraction logic - would be enhanced with NLP
        import re
        patterns = [
            r"for\s+([A-Z][a-z]+\s+[A-Z][a-z]+)",
            r"([A-Z][a-z]+\s+[A-Z][a-z]+)\s+for",
            r"influencer\s+([A-Z][a-z]+\s+[A-Z][a-z]+)"
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1)
        
        return None
    
    def _extract_client(self, text: str) -> Optional[str]:
        """Extract client/brand name from text."""
        # Basic extraction logic
        import re
        patterns = [
            r"for\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)",
            r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+campaign"
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1)
        
        return None
    
    def _extract_fee(self, text: str) -> Optional[str]:
        """Extract fee information from text."""
        import re
        patterns = [
            r"\$([0-9,]+)",
            r"([0-9,]+)\s*dollars",
            r"fee.*?([0-9,]+)"
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1)
        
        return None
    
    def _extract_deliverables(self, text: str) -> List[str]:
        """Extract deliverables from text."""
        deliverables = []
        
        # Basic keyword matching
        deliverable_keywords = [
            "posts", "stories", "videos", "photos", "interviews",
            "events", "shoots", "content", "reels", "tiktok"
        ]
        
        for keyword in deliverable_keywords:
            if keyword in text.lower():
                deliverables.append(keyword)
        
        return deliverables
    
    def _extract_campaign(self, text: str) -> Optional[str]:
        """Extract campaign information from text."""
        import re
        patterns = [
            r"([A-Z][a-z]+\s+campaign)",
            r"campaign.*?([A-Z][a-z]+)",
            r"([A-Z][a-z]+\s+launch)"
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1)
        
        return None
    
    def _extract_dates(self, text: str) -> List[str]:
        """Extract dates from text."""
        import re
        patterns = [
            r"\d{1,2}/\d{1,2}/\d{4}",
            r"\d{1,2}-\d{1,2}-\d{4}",
            r"[A-Z][a-z]+\s+\d{4}"
        ]
        
        dates = []
        for pattern in patterns:
            matches = re.findall(pattern, text)
            dates.extend(matches)
        
        return dates
    
    def _select_best_template(self, extracted_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Select the best template based on extracted information.
        
        Args:
            extracted_info: Extracted information dictionary
            
        Returns:
            Selected template
        """
        # Simple template selection logic
        if extracted_info.get("fee"):
            fee = int(extracted_info["fee"].replace(",", ""))
            if fee > 15000:
                return self.templates.get("premium", {})
            elif fee > 5000:
                return self.templates.get("medium", {})
            else:
                return self.templates.get("simple", {})
        
        # Default to simple template
        return self.templates.get("simple", {})
    
    def _apply_template(self, extracted_info: Dict[str, Any], template: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apply template to extracted information.
        
        Args:
            extracted_info: Extracted information
            template: Template to apply
            
        Returns:
            Formatted document
        """
        formatted_doc = {
            "template_used": template.get("name", "unknown"),
            "formatted_content": {},
            "extracted_info": extracted_info,
            "confidence_score": 0.8  # Placeholder
        }
        
        # Apply template formatting
        if "format" in template:
            for field, format_spec in template["format"].items():
                if field in extracted_info:
                    formatted_doc["formatted_content"][field] = format_spec.format(
                        value=extracted_info[field]
                    )
        
        return formatted_doc
    
    def get_available_templates(self) -> List[str]:
        """Get list of available template names."""
        return list(self.templates.keys())
    
    def add_template(self, name: str, template_data: Dict[str, Any]):
        """Add a new template."""
        self.templates[name] = template_data
    
    def save_template(self, name: str, template_data: Dict[str, Any]):
        """Save template to file."""
        template_path = self.settings.TEMPLATES_DIR / f"{name}.json"
        template_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(template_path, 'w') as f:
            json.dump(template_data, f, indent=2)
        
        self.templates[name] = template_data 