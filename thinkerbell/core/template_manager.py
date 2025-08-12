"""
Template manager for handling document templates.
"""

import json
import logging
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path

from ..config.settings import Settings

logger = logging.getLogger(__name__)


class TemplateManager:
    """
    Manager for document templates.
    """
    
    def __init__(self, templates_dir: Optional[str] = None):
        """
        Initialize template manager.
        
        Args:
            templates_dir: Directory containing templates
        """
        self.settings = Settings()
        self.templates_dir = Path(templates_dir) if templates_dir else self.settings.TEMPLATES_DIR
        self.templates = {}
        self.template_metadata = {}
        
        self._load_templates()
    
    def _load_templates(self):
        """Load all available templates."""
        if not self.templates_dir.exists():
            logger.warning(f"Templates directory does not exist: {self.templates_dir}")
            return
        
        for template_file in self.templates_dir.glob("*.json"):
            try:
                with open(template_file, 'r') as f:
                    template_data = json.load(f)
                    template_name = template_file.stem
                    self.templates[template_name] = template_data
                    
                    # Extract metadata
                    self.template_metadata[template_name] = {
                        "name": template_name,
                        "description": template_data.get("description", ""),
                        "category": template_data.get("category", "general"),
                        "complexity": template_data.get("complexity", "medium"),
                        "fields": list(template_data.get("fields", {}).keys()),
                        "file_path": str(template_file)
                    }
                    
            except Exception as e:
                logger.error(f"Failed to load template {template_file}: {e}")
    
    def get_template(self, template_name: str) -> Optional[Dict[str, Any]]:
        """
        Get template by name.
        
        Args:
            template_name: Name of template
            
        Returns:
            Template data or None if not found
        """
        return self.templates.get(template_name)
    
    def get_template_metadata(self, template_name: str) -> Optional[Dict[str, Any]]:
        """
        Get template metadata.
        
        Args:
            template_name: Name of template
            
        Returns:
            Template metadata or None if not found
        """
        return self.template_metadata.get(template_name)
    
    def list_templates(self) -> List[str]:
        """Get list of available template names."""
        return list(self.templates.keys())
    
    def list_templates_by_category(self, category: str) -> List[str]:
        """
        Get templates by category.
        
        Args:
            category: Template category
            
        Returns:
            List of template names in category
        """
        return [
            name for name, metadata in self.template_metadata.items()
            if metadata.get("category") == category
        ]
    
    def list_templates_by_complexity(self, complexity: str) -> List[str]:
        """
        Get templates by complexity.
        
        Args:
            complexity: Template complexity (simple, medium, complex)
            
        Returns:
            List of template names with specified complexity
        """
        return [
            name for name, metadata in self.template_metadata.items()
            if metadata.get("complexity") == complexity
        ]
    
    def find_best_template(self, extracted_info: Dict[str, Any]) -> Tuple[str, float]:
        """
        Find best matching template for extracted information.
        
        Args:
            extracted_info: Extracted information from document
            
        Returns:
            Tuple of (template_name, confidence_score)
        """
        best_template = None
        best_score = 0.0
        
        for template_name, template_data in self.templates.items():
            score = self._calculate_template_match_score(extracted_info, template_data)
            if score > best_score:
                best_score = score
                best_template = template_name
        
        return best_template, best_score
    
    def _calculate_template_match_score(self, extracted_info: Dict[str, Any], template_data: Dict[str, Any]) -> float:
        """
        Calculate how well template matches extracted information.
        
        Args:
            extracted_info: Extracted information
            template_data: Template data
            
        Returns:
            Match score (0.0 to 1.0)
        """
        score = 0.0
        total_fields = 0
        
        # Check field coverage
        template_fields = template_data.get("fields", {})
        for field_name, field_config in template_fields.items():
            total_fields += 1
            
            if field_name in extracted_info:
                # Field exists in extracted info
                score += 1.0
                
                # Check if field value matches expected type/format
                if "type" in field_config:
                    expected_type = field_config["type"]
                    actual_value = extracted_info[field_name]
                    
                    if self._validate_field_type(actual_value, expected_type):
                        score += 0.5
        
        # Normalize score
        if total_fields > 0:
            score = score / (total_fields * 1.5)  # Max score per field is 1.5
        
        # Consider template complexity
        template_complexity = template_data.get("complexity", "medium")
        if template_complexity == "simple" and len(extracted_info) < 3:
            score += 0.2
        elif template_complexity == "complex" and len(extracted_info) > 5:
            score += 0.2
        
        return min(score, 1.0)
    
    def _validate_field_type(self, value: Any, expected_type: str) -> bool:
        """
        Validate if value matches expected type.
        
        Args:
            value: Value to validate
            expected_type: Expected type string
            
        Returns:
            True if value matches expected type
        """
        if expected_type == "string":
            return isinstance(value, str)
        elif expected_type == "number":
            return isinstance(value, (int, float)) or (isinstance(value, str) and value.replace(",", "").replace("$", "").isdigit())
        elif expected_type == "list":
            return isinstance(value, list)
        elif expected_type == "date":
            # Basic date validation
            if isinstance(value, str):
                import re
                date_patterns = [
                    r"\d{1,2}/\d{1,2}/\d{4}",
                    r"\d{1,2}-\d{1,2}-\d{4}",
                    r"[A-Z][a-z]+\s+\d{4}"
                ]
                return any(re.match(pattern, value) for pattern in date_patterns)
        elif expected_type == "boolean":
            return isinstance(value, bool) or (isinstance(value, str) and value.lower() in ["true", "false", "yes", "no"])
        
        return True  # Unknown type, assume valid
    
    def create_template(self, name: str, template_data: Dict[str, Any]) -> bool:
        """
        Create a new template.
        
        Args:
            name: Template name
            template_data: Template data
            
        Returns:
            True if template created successfully
        """
        try:
            # Validate template data
            if not self._validate_template_data(template_data):
                logger.error(f"Invalid template data for {name}")
                return False
            
            # Save template
            template_path = self.templates_dir / f"{name}.json"
            template_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(template_path, 'w') as f:
                json.dump(template_data, f, indent=2)
            
            # Update internal state
            self.templates[name] = template_data
            self.template_metadata[name] = {
                "name": name,
                "description": template_data.get("description", ""),
                "category": template_data.get("category", "general"),
                "complexity": template_data.get("complexity", "medium"),
                "fields": list(template_data.get("fields", {}).keys()),
                "file_path": str(template_path)
            }
            
            logger.info(f"Created template: {name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create template {name}: {e}")
            return False
    
    def _validate_template_data(self, template_data: Dict[str, Any]) -> bool:
        """
        Validate template data structure.
        
        Args:
            template_data: Template data to validate
            
        Returns:
            True if template data is valid
        """
        required_fields = ["name", "fields"]
        
        for field in required_fields:
            if field not in template_data:
                logger.error(f"Missing required field: {field}")
                return False
        
        # Validate fields structure
        fields = template_data.get("fields", {})
        for field_name, field_config in fields.items():
            if not isinstance(field_config, dict):
                logger.error(f"Field config must be dictionary: {field_name}")
                return False
            
            if "type" not in field_config:
                logger.error(f"Field missing type: {field_name}")
                return False
        
        return True
    
    def update_template(self, name: str, template_data: Dict[str, Any]) -> bool:
        """
        Update existing template.
        
        Args:
            name: Template name
            template_data: Updated template data
            
        Returns:
            True if template updated successfully
        """
        if name not in self.templates:
            logger.error(f"Template not found: {name}")
            return False
        
        return self.create_template(name, template_data)
    
    def delete_template(self, name: str) -> bool:
        """
        Delete template.
        
        Args:
            name: Template name
            
        Returns:
            True if template deleted successfully
        """
        try:
            template_path = self.templates_dir / f"{name}.json"
            
            if template_path.exists():
                template_path.unlink()
            
            # Remove from internal state
            self.templates.pop(name, None)
            self.template_metadata.pop(name, None)
            
            logger.info(f"Deleted template: {name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete template {name}: {e}")
            return False
    
    def get_template_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about templates.
        
        Returns:
            Template statistics
        """
        stats = {
            "total_templates": len(self.templates),
            "categories": {},
            "complexities": {},
            "field_coverage": {}
        }
        
        # Count by category
        for metadata in self.template_metadata.values():
            category = metadata.get("category", "unknown")
            stats["categories"][category] = stats["categories"].get(category, 0) + 1
        
        # Count by complexity
        for metadata in self.template_metadata.values():
            complexity = metadata.get("complexity", "unknown")
            stats["complexities"][complexity] = stats["complexities"].get(complexity, 0) + 1
        
        # Field coverage analysis
        all_fields = set()
        for metadata in self.template_metadata.values():
            all_fields.update(metadata.get("fields", []))
        
        for field in all_fields:
            count = sum(1 for metadata in self.template_metadata.values() 
                       if field in metadata.get("fields", []))
            stats["field_coverage"][field] = count
        
        return stats
    
    def export_template(self, name: str, export_path: str) -> bool:
        """
        Export template to file.
        
        Args:
            name: Template name
            export_path: Export file path
            
        Returns:
            True if export successful
        """
        if name not in self.templates:
            logger.error(f"Template not found: {name}")
            return False
        
        try:
            with open(export_path, 'w') as f:
                json.dump(self.templates[name], f, indent=2)
            
            logger.info(f"Exported template {name} to {export_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to export template {name}: {e}")
            return False
    
    def import_template(self, import_path: str, name: Optional[str] = None) -> bool:
        """
        Import template from file.
        
        Args:
            import_path: Import file path
            name: Template name (optional, uses filename if not provided)
            
        Returns:
            True if import successful
        """
        try:
            with open(import_path, 'r') as f:
                template_data = json.load(f)
            
            if not name:
                name = Path(import_path).stem
            
            return self.create_template(name, template_data)
            
        except Exception as e:
            logger.error(f"Failed to import template from {import_path}: {e}")
            return False 