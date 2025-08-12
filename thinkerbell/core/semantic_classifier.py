"""
Semantic classifier for document type classification.
"""

import logging
from typing import Dict, List, Optional, Any, Tuple
import numpy as np

try:
    from sentence_transformers import SentenceTransformer
    SEMANTIC_AVAILABLE = True
except ImportError:
    SEMANTIC_AVAILABLE = False
    logging.warning("Sentence transformers not available. Using fallback classifier.")

from ..config.settings import Settings

logger = logging.getLogger(__name__)


class SemanticClassifier:
    """
    Semantic classifier for document type classification.
    """
    
    def __init__(self, model_name: Optional[str] = None):
        """
        Initialize semantic classifier.
        
        Args:
            model_name: Name of sentence transformer model to use
        """
        self.settings = Settings()
        self.model_name = model_name or self.settings.SEMANTIC_MODEL_NAME
        
        # Initialize model
        if SEMANTIC_AVAILABLE:
            try:
                self.model = SentenceTransformer(self.model_name)
                self._load_classification_data()
            except Exception as e:
                logger.error(f"Failed to load semantic model: {e}")
                self.model = None
        else:
            self.model = None
        
        # Fallback classifier
        self.fallback_classifier = self._create_fallback_classifier()
    
    def _load_classification_data(self):
        """Load classification training data."""
        self.classification_examples = {
            "influencer_agreement": [
                "influencer agreement contract",
                "social media influencer deal",
                "content creator partnership",
                "brand ambassador contract",
                "influencer marketing agreement",
                "social media campaign contract",
                "content creator agreement",
                "influencer collaboration deal"
            ],
            "talent_contract": [
                "talent agreement",
                "actor contract",
                "performer agreement",
                "talent representation deal",
                "entertainment contract",
                "talent management agreement"
            ],
            "brand_partnership": [
                "brand partnership deal",
                "brand collaboration agreement",
                "marketing partnership contract",
                "brand ambassador deal",
                "sponsorship agreement"
            ],
            "other": [
                "general business contract",
                "service agreement",
                "employment contract",
                "consulting agreement",
                "vendor contract"
            ]
        }
        
        # Create embeddings for examples
        if self.model:
            self.example_embeddings = {}
            for category, examples in self.classification_examples.items():
                embeddings = self.model.encode(examples)
                self.example_embeddings[category] = embeddings
    
    def _create_fallback_classifier(self):
        """Create fallback keyword-based classifier."""
        return {
            "influencer_agreement": [
                "influencer", "social media", "content creator", "brand ambassador",
                "instagram", "tiktok", "youtube", "posts", "stories", "reels"
            ],
            "talent_contract": [
                "talent", "actor", "performer", "entertainment", "performance",
                "acting", "theatre", "film", "television"
            ],
            "brand_partnership": [
                "brand partnership", "brand collaboration", "sponsorship",
                "marketing partnership", "brand deal"
            ]
        }
    
    def classify_document(self, text: str) -> Dict[str, Any]:
        """
        Classify document type.
        
        Args:
            text: Document text to classify
            
        Returns:
            Classification results
        """
        if self.model and self.example_embeddings:
            return self._semantic_classify(text)
        else:
            return self._fallback_classify(text)
    
    def _semantic_classify(self, text: str) -> Dict[str, Any]:
        """Perform semantic classification."""
        try:
            # Encode input text
            text_embedding = self.model.encode([text])
            
            # Calculate similarities with examples
            similarities = {}
            for category, embeddings in self.example_embeddings.items():
                # Calculate cosine similarity
                similarities[category] = np.mean([
                    np.dot(text_embedding[0], emb) / (np.linalg.norm(text_embedding[0]) * np.linalg.norm(emb))
                    for emb in embeddings
                ])
            
            # Find best match
            best_category = max(similarities.items(), key=lambda x: x[1])
            
            return {
                "category": best_category[0],
                "confidence": float(best_category[1]),
                "all_scores": {k: float(v) for k, v in similarities.items()},
                "method": "semantic"
            }
            
        except Exception as e:
            logger.error(f"Semantic classification failed: {e}")
            return self._fallback_classify(text)
    
    def _fallback_classify(self, text: str) -> Dict[str, Any]:
        """Perform fallback keyword-based classification."""
        text_lower = text.lower()
        
        scores = {}
        for category, keywords in self.fallback_classifier.items():
            score = sum(1 for keyword in keywords if keyword in text_lower)
            scores[category] = score / len(keywords) if keywords else 0
        
        # Add "other" category
        scores["other"] = 0.1  # Default low score
        
        # Find best match
        best_category = max(scores.items(), key=lambda x: x[1])
        
        return {
            "category": best_category[0],
            "confidence": best_category[1],
            "all_scores": scores,
            "method": "fallback"
        }
    
    def classify_batch(self, texts: List[str]) -> List[Dict[str, Any]]:
        """
        Classify multiple documents.
        
        Args:
            texts: List of document texts
            
        Returns:
            List of classification results
        """
        results = []
        for text in texts:
            result = self.classify_document(text)
            results.append(result)
        
        return results
    
    def get_classification_confidence(self, text: str, category: str) -> float:
        """
        Get confidence score for specific category.
        
        Args:
            text: Document text
            category: Target category
            
        Returns:
            Confidence score
        """
        result = self.classify_document(text)
        return result.get("all_scores", {}).get(category, 0.0)
    
    def is_influencer_agreement(self, text: str, threshold: float = 0.5) -> bool:
        """
        Check if document is an influencer agreement.
        
        Args:
            text: Document text
            threshold: Confidence threshold
            
        Returns:
            True if classified as influencer agreement
        """
        result = self.classify_document(text)
        return (result["category"] == "influencer_agreement" and 
                result["confidence"] >= threshold)
    
    def get_classification_explanation(self, text: str) -> Dict[str, Any]:
        """
        Get detailed explanation of classification.
        
        Args:
            text: Document text
            
        Returns:
            Classification explanation
        """
        result = self.classify_document(text)
        
        explanation = {
            "classification": result,
            "key_indicators": self._extract_key_indicators(text),
            "suggestions": self._get_classification_suggestions(text, result)
        }
        
        return explanation
    
    def _extract_key_indicators(self, text: str) -> Dict[str, List[str]]:
        """Extract key indicators from text."""
        text_lower = text.lower()
        indicators = {
            "influencer_terms": [],
            "social_media_terms": [],
            "business_terms": [],
            "temporal_terms": []
        }
        
        # Influencer terms
        influencer_keywords = ["influencer", "content creator", "brand ambassador", "social media"]
        for keyword in influencer_keywords:
            if keyword in text_lower:
                indicators["influencer_terms"].append(keyword)
        
        # Social media terms
        social_keywords = ["instagram", "tiktok", "youtube", "facebook", "posts", "stories", "reels"]
        for keyword in social_keywords:
            if keyword in text_lower:
                indicators["social_media_terms"].append(keyword)
        
        # Business terms
        business_keywords = ["contract", "agreement", "deal", "partnership", "campaign", "fee", "payment"]
        for keyword in business_keywords:
            if keyword in text_lower:
                indicators["business_terms"].append(keyword)
        
        # Temporal terms
        temporal_keywords = ["date", "deadline", "timeline", "duration", "period"]
        for keyword in temporal_keywords:
            if keyword in text_lower:
                indicators["temporal_terms"].append(keyword)
        
        return indicators
    
    def _get_classification_suggestions(self, text: str, result: Dict[str, Any]) -> List[str]:
        """Get suggestions for improving classification."""
        suggestions = []
        
        if result["confidence"] < 0.7:
            suggestions.append("Consider adding more specific terms related to the document type")
        
        if result["category"] == "influencer_agreement":
            if not any(term in text.lower() for term in ["influencer", "content creator", "social media"]):
                suggestions.append("Add influencer-related terms to improve classification")
        
        if result["method"] == "fallback":
            suggestions.append("Install sentence-transformers for better semantic classification")
        
        return suggestions
    
    def add_training_example(self, text: str, category: str):
        """
        Add training example for classification.
        
        Args:
            text: Example text
            category: Correct category
        """
        if category not in self.classification_examples:
            self.classification_examples[category] = []
        
        self.classification_examples[category].append(text)
        
        # Update embeddings if model is available
        if self.model:
            try:
                embeddings = self.model.encode(self.classification_examples[category])
                self.example_embeddings[category] = embeddings
            except Exception as e:
                logger.error(f"Failed to update embeddings: {e}")
    
    def get_available_categories(self) -> List[str]:
        """Get list of available classification categories."""
        return list(self.classification_examples.keys()) 