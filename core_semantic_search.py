# core/semantic_search.py - Semantic Search Engine
"""
ThinkerBell Semantic Search Engine
=================================

Extracted and refactored from faiss_service.py for production deployment.
Provides high-performance semantic search using trained sentence transformer
and FAISS indices.

Key optimizations for sub-200ms response:
- Pre-loaded models and indices
- Async/await support
- Efficient memory management
- Device-agnostic code
"""

import asyncio
import logging
import time
import os
from pathlib import Path
from typing import List, Dict, Any, Optional, Union, Tuple
import json

import numpy as np
import torch
import torch.nn.functional as F
from sentence_transformers import SentenceTransformer
import faiss

logger = logging.getLogger(__name__)

class SemanticSearchEngine:
    """
    High-performance semantic search engine for document template matching.
    
    Features:
    - Trained sentence transformer for embeddings
    - FAISS HNSW index for fast similarity search
    - BONES index for template signature matching
    - Metadata filtering and fallback mechanisms
    - Performance monitoring and metrics
    """
    
    def __init__(
        self,
        model_path: str,
        main_index_path: str,
        bones_index_path: str,
        device: Optional[str] = None
    ):
        """
        Initialize the semantic search engine.
        
        Args:
            model_path: Path to trained sentence transformer model
            main_index_path: Path to main FAISS HNSW index
            bones_index_path: Path to BONES FAISS index
            device: Device to use ('cuda', 'cpu', or None for auto-detect)
        """
        self.model_path = Path(model_path)
        self.main_index_path = Path(main_index_path)
        self.bones_index_path = Path(bones_index_path)
        
        # Setup device
        if device is None:
            self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        else:
            self.device = torch.device(device)
        
        logger.info(f"Initializing SemanticSearchEngine on device: {self.device}")
        
        # Initialize components
        self.model = None
        self.main_index = None
        self.bones_index = None
        self.metadata = {}
        self.performance_stats = {
            "total_searches": 0,
            "avg_search_time_ms": 0.0,
            "avg_embed_time_ms": 0.0,
            "cache_hits": 0
        }
        
        # Load all components
        self._load_model()
        self._load_indices()
        self._load_metadata()
        
        logger.info("✅ SemanticSearchEngine initialized successfully")
    
    def _load_model(self):
        """Load the trained sentence transformer model."""
        try:
            logger.info(f"Loading model from: {self.model_path}")
            start_time = time.time()
            
            self.model = SentenceTransformer(str(self.model_path))
            self.model.to(self.device)
            self.model.eval()
            
            load_time = (time.time() - start_time) * 1000
            logger.info(f"✅ Model loaded in {load_time:.2f}ms")
            
        except Exception as e:
            logger.error(f"❌ Failed to load model: {e}")
            raise RuntimeError(f"Model loading failed: {e}")
    
    def _load_indices(self):
        """Load FAISS indices."""
        try:
            # Load main HNSW index
            logger.info(f"Loading main index from: {self.main_index_path}")
            start_time = time.time()
            
            self.main_index = faiss.read_index(str(self.main_index_path))
            
            load_time = (time.time() - start_time) * 1000
            logger.info(f"✅ Main index loaded in {load_time:.2f}ms - size: {self.main_index.ntotal}")
            
            # Load BONES index
            logger.info(f"Loading bones index from: {self.bones_index_path}")
            start_time = time.time()
            
            self.bones_index = faiss.read_index(str(self.bones_index_path))
            
            load_time = (time.time() - start_time) * 1000
            logger.info(f"✅ BONES index loaded in {load_time:.2f}ms - size: {self.bones_index.ntotal}")
            
        except Exception as e:
            logger.error(f"❌ Failed to load indices: {e}")
            raise RuntimeError(f"Index loading failed: {e}")
    
    def _load_metadata(self):
        """Load metadata for search results."""
        try:
            # Try to load metadata pickle file (from build_index_and_eval.py)
            metadata_path = self.main_index_path.parent / "metadata.pkl"
            if metadata_path.exists():
                import pickle
                with open(metadata_path, 'rb') as f:
                    self.metadata = pickle.load(f)
                logger.info(f"✅ Loaded metadata: {len(self.metadata)} entries")
            
            # Try to load BONES metadata
            bones_meta_path = self.bones_index_path.parent / "bones_meta.json"
            if bones_meta_path.exists():
                with open(bones_meta_path, 'r') as f:
                    bones_meta = json.load(f)
                self.bones_metadata = bones_meta
                logger.info(f"✅ Loaded BONES metadata: {len(bones_meta)} entries")
            
        except Exception as e:
            logger.warning(f"⚠️ Could not load metadata: {e}")
            self.metadata = {}
            self.bones_metadata = {}
    
    async def embed(self, text: str) -> np.ndarray:
        """
        Generate embedding for input text.
        
        Args:
            text: Input text to embed
            
        Returns:
            Embedding vector as numpy array
        """
        start_time = time.time()
        
        try:
            # Run in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            embedding = await loop.run_in_executor(
                None, 
                self._embed_sync, 
                text
            )
            
            embed_time = (time.time() - start_time) * 1000
            
            # Update performance stats
            self.performance_stats["avg_embed_time_ms"] = (
                self.performance_stats["avg_embed_time_ms"] * 0.9 + embed_time * 0.1
            )
            
            return embedding
            
        except Exception as e:
            logger.error(f"Embedding failed: {e}")
            raise RuntimeError(f"Embedding failed: {e}")
    
    def _embed_sync(self, text: str) -> np.ndarray:
        """Synchronous embedding function."""
        with torch.no_grad():
            embedding = self.model.encode(
                text, 
                convert_to_tensor=True,
                show_progress_bar=False
            )
            return embedding.cpu().numpy()
    
    async def search(
        self,
        query: str,
        k: int = 5,
        client_type: Optional[str] = None,
        industry: Optional[str] = None,
        ef_search: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar documents using semantic similarity.
        
        Args:
            query: Query text
            k: Number of results to return
            client_type: Optional client type for filtering
            industry: Optional industry for filtering
            ef_search: Optional efSearch parameter for HNSW
            
        Returns:
            List of search results with scores and metadata
        """
        start_time = time.time()
        
        try:
            # Generate query embedding
            query_embedding = await self.embed(query)
            
            # Set efSearch parameter if provided
            if ef_search and hasattr(self.main_index, 'hnsw'):
                original_ef = self.main_index.hnsw.efSearch
                self.main_index.hnsw.efSearch = ef_search
            
            # Run search in thread pool
            loop = asyncio.get_event_loop()
            results = await loop.run_in_executor(
                None,
                self._search_sync,
                query_embedding,
                k,
                client_type,
                industry
            )
            
            # Restore original efSearch
            if ef_search and hasattr(self.main_index, 'hnsw'):
                self.main_index.hnsw.efSearch = original_ef
            
            search_time = (time.time() - start_time) * 1000
            
            # Update performance stats
            self.performance_stats["total_searches"] += 1
            self.performance_stats["avg_search_time_ms"] = (
                self.performance_stats["avg_search_time_ms"] * 0.9 + search_time * 0.1
            )
            
            logger.debug(f"Search completed in {search_time:.2f}ms - {len(results)} results")
            
            return results
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            raise RuntimeError(f"Search failed: {e}")
    
    def _search_sync(
        self,
        query_embedding: np.ndarray,
        k: int,
        client_type: Optional[str] = None,
        industry: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Synchronous search function."""
        
        # Prepare query vector for FAISS
        query_vector = query_embedding.reshape(1, -1).astype(np.float32)
        
        # Search main index
        scores, indices = self.main_index.search(query_vector, k)
        
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:  # Invalid index
                continue
                
            result = {
                "score": float(score),
                "index": int(idx),
                "template_id": f"template_{idx:03d}",
                "metadata": {}
            }
            
            # Add metadata if available
            if str(idx) in self.metadata:
                result["metadata"] = self.metadata[str(idx)]
                result["template_id"] = result["metadata"].get("template_id", result["template_id"])
            
            # Apply filters if specified
            if client_type or industry:
                metadata = result["metadata"]
                
                # Filter by client type
                if client_type and metadata.get("client_type") != client_type:
                    continue
                
                # Filter by industry
                if industry and metadata.get("industry") != industry:
                    continue
            
            results.append(result)
        
        # If no results after filtering, try BONES index as fallback
        if not results and self.bones_index:
            try:
                bones_scores, bones_indices = self.bones_index.search(query_vector, k)
                for score, idx in zip(bones_scores[0], bones_indices[0]):
                    if idx == -1:
                        continue
                    
                    result = {
                        "score": float(score),
                        "index": int(idx),
                        "template_id": f"bones_template_{idx:03d}",
                        "metadata": {"match_type": "bones_fallback"}
                    }
                    
                    if hasattr(self, 'bones_metadata') and str(idx) in self.bones_metadata:
                        result["metadata"].update(self.bones_metadata[str(idx)])
                    
                    results.append(result)
                    
            except Exception as e:
                logger.warning(f"BONES fallback search failed: {e}")
        
        return results
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the loaded model."""
        if not self.model:
            return {}
        
        return {
            "model_name": self.model._modules.get("0", {}).auto_model.config.name_or_path if hasattr(self.model, "_modules") else "unknown",
            "embedding_dimension": self.model.get_sentence_embedding_dimension(),
            "device": str(self.device),
            "model_path": str(self.model_path)
        }
    
    def get_index_size(self) -> Dict[str, int]:
        """Get size information about loaded indices."""
        return {
            "main_index_size": self.main_index.ntotal if self.main_index else 0,
            "bones_index_size": self.bones_index.ntotal if self.bones_index else 0,
            "metadata_entries": len(self.metadata)
        }
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics."""
        return self.performance_stats.copy()
    
    def warmup(self, num_warmup: int = 5):
        """
        Warm up the search engine with dummy queries for consistent performance.
        
        Args:
            num_warmup: Number of warmup queries to run
        """
        logger.info(f"Warming up search engine with {num_warmup} queries...")
        
        warmup_queries = [
            "This is a sample business document for template matching.",
            "Customer service inquiry regarding product returns and refunds.",
            "Marketing proposal for new product launch campaign strategy.",
            "Financial report quarterly earnings and budget analysis.",
            "Technical documentation for software implementation guide."
        ]
        
        for i in range(num_warmup):
            query = warmup_queries[i % len(warmup_queries)]
            try:
                # Run synchronous version for warmup
                embedding = self._embed_sync(query)
                self._search_sync(embedding, k=3)
            except Exception as e:
                logger.warning(f"Warmup query {i} failed: {e}")
        
        logger.info("✅ Search engine warmup completed")


class TemplateRecommender:
    """
    Template recommendation engine that uses semantic search results
    to provide the best template match with confidence scoring.
    """
    
    def __init__(
        self,
        search_engine: SemanticSearchEngine,
        style_profiles_path: Optional[str] = None
    ):
        """
        Initialize template recommender.
        
        Args:
            search_engine: Initialized semantic search engine
            style_profiles_path: Path to style profiles directory
        """
        self.search_engine = search_engine
        self.style_profiles_path = Path(style_profiles_path) if style_profiles_path else None
        self.style_profiles = {}
        
        if self.style_profiles_path and self.style_profiles_path.exists():
            self._load_style_profiles()
        
        logger.info("✅ TemplateRecommender initialized")
    
    def _load_style_profiles(self):
        """Load style profiles for enhanced template matching."""
        try:
            for profile_file in self.style_profiles_path.glob("*.json"):
                with open(profile_file, 'r') as f:
                    profile_data = json.load(f)
                    profile_name = profile_file.stem
                    self.style_profiles[profile_name] = profile_data
            
            logger.info(f"✅ Loaded {len(self.style_profiles)} style profiles")
            
        except Exception as e:
            logger.warning(f"⚠️ Could not load style profiles: {e}")
    
    def get_best_match(
        self,
        search_results: List[Dict[str, Any]],
        client_type: Optional[str] = None,
        industry: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get the best template match from search results.
        
        Args:
            search_results: Results from semantic search
            client_type: Optional client type for enhanced scoring
            industry: Optional industry for enhanced scoring
            
        Returns:
            Best template recommendation with confidence score
        """
        if not search_results:
            return self._get_fallback_template()
        
        best_result = search_results[0]
        
        # Calculate confidence based on score and metadata
        confidence = self._calculate_confidence(
            best_result,
            client_type=client_type,
            industry=industry
        )
        
        # Get template name
        template_name = self._get_template_name(best_result)
        
        # Determine match type
        match_type = best_result.get("metadata", {}).get("match_type", "semantic")
        
        return {
            "template_id": best_result["template_id"],
            "template_name": template_name,
            "confidence": confidence,
            "match_type": match_type,
            "metadata": best_result.get("metadata", {})
        }
    
    def _calculate_confidence(
        self,
        result: Dict[str, Any],
        client_type: Optional[str] = None,
        industry: Optional[str] = None
    ) -> float:
        """Calculate confidence score for a template match."""
        
        base_score = result.get("score", 0.0)
        
        # Normalize FAISS similarity score to 0-1 range
        # Assuming scores are cosine similarity or similar
        confidence = max(0.0, min(1.0, (base_score + 1.0) / 2.0))
        
        # Boost confidence for exact metadata matches
        metadata = result.get("metadata", {})
        
        if client_type and metadata.get("client_type") == client_type:
            confidence = min(1.0, confidence * 1.1)
        
        if industry and metadata.get("industry") == industry:
            confidence = min(1.0, confidence * 1.1)
        
        # Apply style profile boost if available
        template_id = result.get("template_id", "")
        if template_id in self.style_profiles:
            profile = self.style_profiles[template_id]
            if self._matches_style_profile(profile, client_type, industry):
                confidence = min(1.0, confidence * 1.05)
        
        return round(confidence, 3)
    
    def _matches_style_profile(
        self,
        profile: Dict[str, Any],
        client_type: Optional[str],
        industry: Optional[str]
    ) -> bool:
        """Check if client type and industry match style profile."""
        
        if client_type and "client_types" in profile:
            if client_type not in profile["client_types"]:
                return False
        
        if industry and "industries" in profile:
            if industry not in profile["industries"]:
                return False
        
        return True
    
    def _get_template_name(self, result: Dict[str, Any]) -> str:
        """Get human-readable template name."""
        
        metadata = result.get("metadata", {})
        
        # Try to get name from metadata
        if "template_name" in metadata:
            return metadata["template_name"]
        
        if "name" in metadata:
            return metadata["name"]
        
        # Generate name from template ID
        template_id = result.get("template_id", "unknown")
        
        # Convert template_001_simple_fashion to "Simple Fashion Template"
        if "_" in template_id:
            parts = template_id.split("_")
            if len(parts) >= 3:
                style = parts[2].replace("_", " ").title()
                return f"{style} Template"
        
        return template_id.replace("_", " ").title()
    
    def _get_fallback_template(self) -> Dict[str, Any]:
        """Get fallback template when no matches found."""
        return {
            "template_id": "template_default",
            "template_name": "Default Template",
            "confidence": 0.1,
            "match_type": "fallback",
            "metadata": {"fallback": True}
        }
    
    def get_available_templates(self) -> List[Dict[str, Any]]:
        """Get list of all available templates."""
        
        templates = []
        
        # Get templates from metadata
        if hasattr(self.search_engine, 'metadata'):
            for idx, metadata in self.search_engine.metadata.items():
                template = {
                    "template_id": metadata.get("template_id", f"template_{idx}"),
                    "template_name": self._get_template_name({"metadata": metadata}),
                    "metadata": metadata
                }
                templates.append(template)
        
        # Add style profiles as templates
        for profile_name, profile_data in self.style_profiles.items():
            template = {
                "template_id": profile_name,
                "template_name": profile_data.get("name", profile_name.replace("_", " ").title()),
                "metadata": profile_data
            }
            templates.append(template)
        
        # Sort by template_id for consistent ordering
        templates.sort(key=lambda x: x["template_id"])
        
        return templates
