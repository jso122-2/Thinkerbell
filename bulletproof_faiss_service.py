#!/usr/bin/env python3
"""
Bulletproof FAISS Service with Confidence Gates
==============================================

Production-ready ML service with K-kerneling, confidence gates, and OOD detection.

Features:
- K-kerneling with exponential weighting (α=8.0)
- Temperature calibration for proper uncertainty quantification
- Confidence gates with abstention routing to BONES
- Mahalanobis OOD detection
- Auto-tuning efSearch for optimal latency/accuracy tradeoff
- Canary health checks and quality monitoring
- Comprehensive performance metrics

API Enhancements:
- Enhanced response format with confidence, decision routing, and metrics
- Backward compatibility with existing endpoints
- New /enhanced-search endpoint with confidence gates
- Detailed health checks with canary testing
"""

import asyncio
import json
import logging
import math
import os
import pickle
import time
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Union
import statistics

import faiss
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from fastapi import FastAPI, HTTPException, Header, Request, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer
from transformers import AutoTokenizer
import uvicorn

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

__version__ = "2.0.0-bulletproof"

# ============================================================================
# K-KERNELING FUNCTIONS
# ============================================================================

def kernel_probabilities(hits: List[Tuple[float, str]], alpha: float = 8.0) -> Tuple[List[Tuple[str, float]], Dict[str, float], float, float]:
    """Convert FAISS hits to kernel-weighted probabilities."""
    per_class = {}
    
    for score, template_id in hits:
        weight = math.exp(alpha * float(score))
        per_class[template_id] = per_class.get(template_id, 0.0) + weight
    
    total_weight = sum(per_class.values()) or 1.0
    probs = {tpl: w/total_weight for tpl, w in per_class.items()}
    ranked = sorted(probs.items(), key=lambda x: x[1], reverse=True)
    
    # Calculate confidence metrics
    prob_values = sorted(probs.values(), reverse=True)
    entropy = -sum(p * math.log(p) for p in prob_values if p > 0)
    margin = prob_values[0] - prob_values[1] if len(prob_values) > 1 else 1.0
    
    return ranked, probs, entropy, margin


def mahalanobis_distance(embedding: np.ndarray, centroid: np.ndarray, cov_diag_inv: np.ndarray) -> float:
    """Compute Mahalanobis distance to template centroid."""
    diff = embedding - centroid
    return np.sqrt(np.sum(diff**2 * cov_diag_inv))


def evaluate_confidence_gates(prob_top: float, margin: float, entropy: float, 
                             confidence_threshold: float = 0.55,
                             margin_threshold: float = 0.15,
                             entropy_threshold: float = 1.2) -> bool:
    """Evaluate confidence gates policy."""
    return (prob_top >= confidence_threshold and 
            margin >= margin_threshold and 
            entropy <= entropy_threshold)


# ============================================================================
# ENHANCED REQUEST/RESPONSE MODELS
# ============================================================================

class EnhancedSearchRequest(BaseModel):
    text: str = Field(..., description="Query text", max_length=10000)
    k: int = Field(5, description="Number of results to return", ge=1, le=100)
    filters: Optional[Dict[str, str]] = Field(None, description="Metadata filters")
    return_confidence: bool = Field(True, description="Include confidence analysis")
    enable_fallback: bool = Field(True, description="Enable BONES fallback routing")


class ConfidenceMetrics(BaseModel):
    entropy: float = Field(..., description="Probability distribution entropy")
    margin: float = Field(..., description="Margin between top two probabilities")
    mahalanobis_distance: float = Field(..., description="Distance to nearest template centroid")
    processing_time_ms: float = Field(..., description="Total processing time")


class EnhancedSearchHit(BaseModel):
    id: int = Field(..., description="Internal ID")
    score: float = Field(..., description="Raw similarity score")
    probability: float = Field(..., description="Kernel-weighted probability")
    template: str = Field(..., description="Template class")
    sample_id: str = Field(..., description="Sample identifier")
    path: str = Field(..., description="Original file path")


class EnhancedSearchResponse(BaseModel):
    template_id: str = Field(..., description="Best matching template ID")
    template_name: str = Field(..., description="Best matching template name")
    confidence: float = Field(..., description="Top probability after kerneling")
    decision: str = Field(..., description="Decision: commit, abstain_fallback, or ood_fallback")
    decision_reason: str = Field(..., description="Human-readable reason for decision")
    probabilities: Dict[str, float] = Field(..., description="Template probabilities")
    metrics: ConfidenceMetrics = Field(..., description="Confidence analysis metrics")
    neighbors: List[EnhancedSearchHit] = Field(..., description="Nearest neighbors")
    fallback_used: bool = Field(..., description="Whether BONES fallback was used")
    timing: Dict[str, float] = Field(..., description="Performance timing breakdown")


class CanaryResult(BaseModel):
    query_id: str = Field(..., description="Canary query identifier")
    expected_template: str = Field(..., description="Expected template match")
    actual_template: str = Field(..., description="Actual template match")
    confidence: float = Field(..., description="Match confidence")
    success: bool = Field(..., description="Whether canary passed")
    processing_time_ms: float = Field(..., description="Processing time")


class EnhancedHealthResponse(BaseModel):
    status: str = Field(..., description="Service status")
    model: Dict[str, Any] = Field(..., description="Model status")
    indices: Dict[str, Any] = Field(..., description="Index status")
    artifacts: Dict[str, Any] = Field(..., description="K-kerneling artifacts status")
    performance: Dict[str, Any] = Field(..., description="Performance metrics")
    canaries: List[CanaryResult] = Field(..., description="Canary test results")
    version: str = Field(..., description="Service version")


# ============================================================================
# BULLETPROOF FAISS SERVICE
# ============================================================================

class BulletproofFAISSService:
    """Production-ready FAISS service with confidence gates and k-kerneling."""
    
    def __init__(self, config_path: str = "config.toml"):
        # Load configuration
        self.config = self._load_config(config_path)
        
        # Core components
        self.device = None
        self.model = None
        self.tokenizer = None
        self.model_config = None
        
        # Indices
        self.main_index = None
        self.main_metadata = None
        self.bones_index = None
        self.bones_metadata = None
        
        # K-kerneling artifacts
        self.policy = None
        self.temperature = 1.0
        self.centroids = {}
        self.cov_diag_inv = None
        self.canary_queries = []
        
        # Performance monitoring
        self.latency_history = deque(maxlen=1000)  # Store last 1000 request latencies
        self.current_ef_search = 64
        self.auto_tune_enabled = True
        self.last_tune_time = datetime.now()
        
        # Health monitoring
        self.startup_time = None
        self.total_requests = 0
        self.abstention_count = 0
        self.ood_count = 0
        self.fallback_count = 0
        
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """Load service configuration."""
        # Default bulletproof configuration
        default_config = {
            "model": {
                "path": "models/thinkerbell-encoder-best",
                "max_tokens": 512
            },
            "indices": {
                "main_path": "faiss_indices/main.index",
                "main_metadata_path": "faiss_indices/metadata.pkl",
                "bones_path": "faiss_indices/bones.index",
                "bones_metadata_path": "faiss_indices/bones_meta.json"
            },
            "k_kerneling": {
                "policy_path": "faiss_indices/policy.json",
                "calibration_path": "artifacts/eval/calibration.json",
                "centroids_path": "faiss_indices/centroids.npy",
                "centroids_meta_path": "faiss_indices/centroids_meta.json",
                "cov_diag_path": "faiss_indices/cov_diag.npy",
                "canaries_path": "artifacts/eval/canaries.json"
            },
            "search": {
                "default_ef_search": 64,
                "max_ef_search": 512,
                "min_ef_search": 16,
                "auto_tune_interval_requests": 100,
                "p95_target_ms": 200.0,
                "alpha": 8.0
            },
            "performance": {
                "max_threads": 8,
                "enable_auto_tune": True,
                "latency_window_size": 1000
            }
        }
        
        # Load from file if exists
        if os.path.exists(config_path):
            try:
                import tomllib
                with open(config_path, 'rb') as f:
                    file_config = tomllib.load(f)
                # Merge with defaults
                self._deep_merge(default_config, file_config)
            except Exception as e:
                logger.warning(f"Failed to load config from {config_path}: {e}")
        
        return default_config
    
    def _deep_merge(self, base: Dict, overlay: Dict):
        """Deep merge overlay into base dict."""
        for key, value in overlay.items():
            if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                self._deep_merge(base[key], value)
            else:
                base[key] = value
    
    async def initialize(self) -> bool:
        """Initialize the bulletproof service."""
        logger.info("🚀 Initializing Bulletproof FAISS Service...")
        self.startup_time = datetime.now()
        
        # Setup device and optimize FAISS
        self._setup_device_and_optimization()
        
        # Load core components
        success = True
        
        if not await self._load_model():
            logger.error("❌ Failed to load model")
            success = False
        
        if not await self._load_indices():
            logger.error("❌ Failed to load indices")
            success = False
        
        # Load k-kerneling artifacts
        await self._load_k_kerneling_artifacts()
        
        # Load canary queries
        await self._load_canary_queries()
        
        if success:
            logger.info("✅ Bulletproof FAISS Service initialized successfully")
        else:
            logger.warning("⚠️ Service initialized with degraded functionality")
        
        return success
    
    def _setup_device_and_optimization(self):
        """Setup compute device and FAISS optimizations."""
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        logger.info(f"📱 Using device: {self.device}")
        
        # Optimize FAISS threading
        max_threads = self.config["performance"]["max_threads"]
        num_threads = min(max_threads, os.cpu_count() or 1)
        faiss.omp_set_num_threads(num_threads)
        logger.info(f"🧵 FAISS using {num_threads} threads")
    
    async def _load_model(self) -> bool:
        """Load the trained model."""
        model_path = Path(self.config["model"]["path"])
        
        if not model_path.exists():
            logger.error(f"Model path not found: {model_path}")
            return False
        
        try:
            # Load configuration
            config_path = model_path / "config.json"
            with open(config_path, 'r') as f:
                self.model_config = json.load(f)
            
            # Initialize model (reuse existing ContrastiveClassificationModel)
            from faiss_service import ContrastiveClassificationModel
            self.model = ContrastiveClassificationModel(
                model_name=self.model_config['model_name'],
                num_classes=self.model_config['num_classes'],
                hidden_dim=self.model_config['hidden_dim']
            )
            
            # Load weights
            weights_path = model_path / "pytorch_model.bin"
            self.model.load_state_dict(torch.load(weights_path, map_location=self.device))
            self.model.to(self.device)
            self.model.eval()
            
            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(str(model_path))
            
            logger.info(f"🧠 Model loaded with {self.model_config['num_classes']} classes")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            return False
    
    async def _load_indices(self) -> bool:
        """Load FAISS indices."""
        main_loaded = await self._load_main_index()
        bones_loaded = await self._load_bones_index()
        
        return main_loaded or bones_loaded  # At least one index must load
    
    async def _load_main_index(self) -> bool:
        """Load main HNSW index."""
        index_path = self.config["indices"]["main_path"]
        metadata_path = self.config["indices"]["main_metadata_path"]
        
        try:
            if os.path.exists(index_path) and os.path.exists(metadata_path):
                self.main_index = faiss.read_index(index_path)
                
                with open(metadata_path, 'rb') as f:
                    self.main_metadata = pickle.load(f)
                
                logger.info(f"📊 Main index loaded: {self.main_index.ntotal} vectors")
                return True
            else:
                logger.warning("Main index files not found")
                return False
                
        except Exception as e:
            logger.error(f"Failed to load main index: {e}")
            return False
    
    async def _load_bones_index(self) -> bool:
        """Load BONES template index."""
        index_path = self.config["indices"]["bones_path"]
        metadata_path = self.config["indices"]["bones_metadata_path"]
        
        try:
            if os.path.exists(index_path) and os.path.exists(metadata_path):
                self.bones_index = faiss.read_index(index_path)
                
                with open(metadata_path, 'r') as f:
                    self.bones_metadata = json.load(f)
                
                logger.info(f"🦴 BONES index loaded: {len(self.bones_metadata['template_names'])} templates")
                return True
            else:
                logger.warning("BONES index files not found")
                return False
                
        except Exception as e:
            logger.error(f"Failed to load BONES index: {e}")
            return False
    
    async def _load_k_kerneling_artifacts(self):
        """Load K-kerneling artifacts for confidence gates."""
        k_config = self.config["k_kerneling"]
        
        # Load policy
        policy_path = k_config["policy_path"]
        if os.path.exists(policy_path):
            try:
                with open(policy_path, 'r') as f:
                    self.policy = json.load(f)
                logger.info("📋 Policy loaded successfully")
            except Exception as e:
                logger.warning(f"Failed to load policy: {e}")
                self._set_default_policy()
        else:
            logger.warning("Policy file not found, using defaults")
            self._set_default_policy()
        
        # Load calibration temperature
        calibration_path = k_config["calibration_path"]
        if os.path.exists(calibration_path):
            try:
                with open(calibration_path, 'r') as f:
                    calibration_data = json.load(f)
                self.temperature = calibration_data.get("temperature", 1.0)
                logger.info(f"🌡️ Temperature calibration loaded: T={self.temperature:.4f}")
            except Exception as e:
                logger.warning(f"Failed to load calibration: {e}")
        
        # Load centroids
        centroids_path = k_config["centroids_path"]
        centroids_meta_path = k_config["centroids_meta_path"]
        if os.path.exists(centroids_path) and os.path.exists(centroids_meta_path):
            try:
                centroid_array = np.load(centroids_path)
                
                with open(centroids_meta_path, 'r') as f:
                    meta = json.load(f)
                
                # Reconstruct centroids dict
                template_names = meta["template_names"]
                for i, name in enumerate(template_names):
                    self.centroids[name] = centroid_array[i]
                
                logger.info(f"🎯 Centroids loaded for {len(self.centroids)} templates")
            except Exception as e:
                logger.warning(f"Failed to load centroids: {e}")
        
        # Load covariance diagonal
        cov_path = k_config["cov_diag_path"]
        if os.path.exists(cov_path):
            try:
                cov_diag = np.load(cov_path)
                self.cov_diag_inv = 1.0 / (cov_diag + 1e-8)  # Precompute inverse
                logger.info(f"📈 Covariance diagonal loaded: shape {cov_diag.shape}")
            except Exception as e:
                logger.warning(f"Failed to load covariance: {e}")
    
    def _set_default_policy(self):
        """Set default confidence gates policy."""
        self.policy = {
            "confidence_threshold": 0.55,
            "margin_threshold": 0.15,
            "entropy_threshold": 1.2,
            "mahalanobis_threshold": 3.0,
            "alpha": 8.0
        }
    
    async def _load_canary_queries(self):
        """Load canary queries for health monitoring."""
        canaries_path = self.config["k_kerneling"]["canaries_path"]
        if os.path.exists(canaries_path):
            try:
                with open(canaries_path, 'r') as f:
                    self.canary_queries = json.load(f)
                logger.info(f"🐤 Loaded {len(self.canary_queries)} canary queries")
            except Exception as e:
                logger.warning(f"Failed to load canaries: {e}")
                self._create_default_canaries()
        else:
            logger.warning("Canaries file not found, creating defaults")
            self._create_default_canaries()
    
    def _create_default_canaries(self):
        """Create default canary queries."""
        self.canary_queries = [
            {
                "query_id": "canary_simple",
                "text": "Simple influencer post for fashion brand",
                "expected_template": "template_style_1"
            },
            {
                "query_id": "canary_medium", 
                "text": "Professional brand partnership agreement with detailed deliverables",
                "expected_template": "template_style_2"
            },
            {
                "query_id": "canary_complex",
                "text": "Comprehensive enterprise contract with legal framework and compliance requirements",
                "expected_template": "template_style_4"
            }
        ]
    
    async def enhanced_search(self, request: EnhancedSearchRequest) -> EnhancedSearchResponse:
        """Enhanced search with confidence gates and k-kerneling."""
        start_time = time.time()
        self.total_requests += 1
        
        try:
            # Embed query text
            query_vector, embed_time = await self._embed_text(request.text)
            
            # FAISS search with expanded k for kerneling
            search_k = min(20, request.k * 4)  # Get more hits for kerneling
            indices, scores, search_time = await self._search_main_index(
                query_vector, search_k, self.current_ef_search
            )
            
            # Apply k-kerneling
            if indices and request.return_confidence:
                # Convert to hits format for kerneling
                hits = []
                for idx, score in zip(indices, scores):
                    if idx < len(self.main_metadata):
                        template = self.main_metadata[idx].get('template', 'unknown')
                        hits.append((float(score), template))
                
                # Apply kernel probabilities
                alpha = self.policy.get("alpha", 8.0) if self.policy else 8.0
                ranked_probs, prob_dict, entropy, margin = kernel_probabilities(hits, alpha)
                
                # Apply temperature calibration
                if self.temperature != 1.0:
                    # Scale probabilities by temperature
                    calibrated_probs = {}
                    logits = {k: math.log(v + 1e-8) / self.temperature for k, v in prob_dict.items()}
                    max_logit = max(logits.values())
                    exp_logits = {k: math.exp(v - max_logit) for k, v in logits.items()}
                    sum_exp = sum(exp_logits.values())
                    calibrated_probs = {k: v / sum_exp for k, v in exp_logits.items()}
                    prob_dict = calibrated_probs
                    ranked_probs = sorted(prob_dict.items(), key=lambda x: x[1], reverse=True)
                
                # Get top prediction
                if ranked_probs:
                    top_template, top_prob = ranked_probs[0]
                else:
                    top_template, top_prob = "unknown", 0.0
                
                # Compute Mahalanobis distance for OOD detection
                min_mahalanobis = float('inf')
                if self.centroids and self.cov_diag_inv is not None:
                    for template, centroid in self.centroids.items():
                        maha_dist = mahalanobis_distance(query_vector, centroid, self.cov_diag_inv)
                        min_mahalanobis = min(min_mahalanobis, maha_dist)
                
                # Apply confidence gates and decision logic
                decision, decision_reason, fallback_used = await self._make_decision(
                    top_prob, margin, entropy, min_mahalanobis, request.enable_fallback
                )
                
                # Update counters
                if decision == "abstain_fallback":
                    self.abstention_count += 1
                elif decision == "ood_fallback":
                    self.ood_count += 1
                
                if fallback_used:
                    self.fallback_count += 1
                
            else:
                # Fallback to traditional top-1
                if indices:
                    top_template = self.main_metadata[indices[0]].get('template', 'unknown')
                    top_prob = scores[0] if scores else 0.0
                else:
                    top_template = "unknown"
                    top_prob = 0.0
                
                prob_dict = {top_template: top_prob}
                entropy = 0.0
                margin = 1.0
                min_mahalanobis = 0.0
                decision = "commit"
                decision_reason = "Traditional search without confidence analysis"
                fallback_used = False
            
            # Build enhanced hits
            enhanced_hits = []
            for i, (idx, score) in enumerate(zip(indices[:request.k], scores[:request.k])):
                if idx < len(self.main_metadata):
                    meta = self.main_metadata[idx]
                    template = meta.get('template', 'unknown')
                    probability = prob_dict.get(template, 0.0)
                    
                    enhanced_hits.append(EnhancedSearchHit(
                        id=idx,
                        score=float(score),
                        probability=float(probability),
                        template=template,
                        sample_id=meta.get('sample_id', 'unknown'),
                        path=meta.get('path', 'unknown')
                    ))
            
            # Calculate total processing time
            total_time = (time.time() - start_time) * 1000
            
            # Update performance monitoring
            self.latency_history.append(total_time)
            
            # Auto-tune efSearch if enabled
            if self.auto_tune_enabled:
                await self._auto_tune_ef_search()
            
            # Build response
            response = EnhancedSearchResponse(
                template_id=top_template,
                template_name=top_template,  # Could map to human-readable names
                confidence=float(top_prob),
                decision=decision,
                decision_reason=decision_reason,
                probabilities=prob_dict,
                metrics=ConfidenceMetrics(
                    entropy=float(entropy),
                    margin=float(margin),
                    mahalanobis_distance=float(min_mahalanobis),
                    processing_time_ms=total_time
                ),
                neighbors=enhanced_hits,
                fallback_used=fallback_used,
                timing={
                    "embed_ms": embed_time,
                    "search_ms": search_time,
                    "kerneling_ms": total_time - embed_time - search_time,
                    "total_ms": total_time
                }
            )
            
            return response
            
        except Exception as e:
            logger.error(f"Enhanced search failed: {e}")
            raise HTTPException(status_code=500, detail=f"Enhanced search failed: {str(e)}")
    
    async def _make_decision(self, prob_top: float, margin: float, entropy: float, 
                           maha_distance: float, enable_fallback: bool) -> Tuple[str, str, bool]:
        """Make routing decision based on confidence gates."""
        if not self.policy:
            return "commit", "No policy loaded, committing", False
        
        # Check OOD first
        maha_threshold = self.policy.get("mahalanobis_threshold", 3.0)
        if maha_distance > maha_threshold:
            if enable_fallback:
                return "ood_fallback", f"OOD detected (Mahalanobis={maha_distance:.2f} > {maha_threshold})", True
            else:
                return "ood_fallback", f"OOD detected but fallback disabled", False
        
        # Check confidence gates
        should_commit = evaluate_confidence_gates(
            prob_top, margin, entropy,
            self.policy.get("confidence_threshold", 0.55),
            self.policy.get("margin_threshold", 0.15),
            self.policy.get("entropy_threshold", 1.2)
        )
        
        if should_commit:
            return "commit", f"High confidence match (p={prob_top:.3f}, margin={margin:.3f}, entropy={entropy:.3f})", False
        else:
            reasons = []
            if prob_top < self.policy.get("confidence_threshold", 0.55):
                reasons.append(f"low confidence ({prob_top:.3f})")
            if margin < self.policy.get("margin_threshold", 0.15):
                reasons.append(f"low margin ({margin:.3f})")
            if entropy > self.policy.get("entropy_threshold", 1.2):
                reasons.append(f"high entropy ({entropy:.3f})")
            
            reason = f"Abstaining due to: {', '.join(reasons)}"
            
            if enable_fallback:
                return "abstain_fallback", reason, True
            else:
                return "abstain_fallback", f"{reason} (fallback disabled)", False
    
    async def _embed_text(self, text: str) -> Tuple[np.ndarray, float]:
        """Embed text using the loaded model."""
        if self.model is None:
            raise HTTPException(status_code=503, detail="Model not loaded")
        
        start_time = time.time()
        
        # Preprocess text
        max_tokens = self.config["model"]["max_tokens"]
        
        # Tokenize and truncate
        encoding = self.tokenizer(
            text,
            max_length=max_tokens,
            padding=False,
            truncation=True,
            return_tensors=None
        )
        
        # Decode back to get truncated text
        truncated_text = self.tokenizer.decode(encoding['input_ids'], skip_special_tokens=True)
        
        # Generate embedding
        embeddings = self.model.encode_text([truncated_text], self.device)
        embedding = embeddings[0]  # Single text
        
        # Normalize for cosine similarity
        embedding = embedding / np.linalg.norm(embedding)
        
        embed_time = (time.time() - start_time) * 1000
        
        return embedding, embed_time
    
    async def _search_main_index(self, query_vector: np.ndarray, k: int, ef_search: int) -> Tuple[List[int], List[float], float]:
        """Search the main HNSW index."""
        if self.main_index is None:
            return [], [], 0.0
        
        start_time = time.time()
        
        # Set efSearch parameter
        if hasattr(self.main_index, 'hnsw'):
            original_ef = self.main_index.hnsw.efSearch
            self.main_index.hnsw.efSearch = ef_search
        
        # Normalize query vector
        query_norm = query_vector.reshape(1, -1).astype(np.float32)
        faiss.normalize_L2(query_norm)
        
        # Search
        distances, indices = self.main_index.search(query_norm, k)
        
        # Restore original efSearch
        if hasattr(self.main_index, 'hnsw'):
            self.main_index.hnsw.efSearch = original_ef
        
        search_time = (time.time() - start_time) * 1000
        
        # Convert distances to similarity scores
        scores = distances[0].tolist()
        indices_list = indices[0].tolist()
        
        # Filter out invalid indices
        valid_results = [(idx, score) for idx, score in zip(indices_list, scores) if idx != -1]
        
        if valid_results:
            indices_list, scores = zip(*valid_results)
            return list(indices_list), list(scores), search_time
        else:
            return [], [], search_time
    
    async def _auto_tune_ef_search(self):
        """Auto-tune efSearch based on p95 latency."""
        if len(self.latency_history) < 100:  # Need sufficient data
            return
        
        # Check if it's time to tune
        requests_since_tune = self.total_requests % self.config["search"]["auto_tune_interval_requests"]
        if requests_since_tune != 0:
            return
        
        # Calculate p95 latency
        p95_latency = statistics.quantile(list(self.latency_history), 0.95)
        target_p95 = self.config["search"]["p95_target_ms"]
        
        old_ef_search = self.current_ef_search
        
        if p95_latency > target_p95 * 1.1:  # 10% tolerance
            # Too slow, reduce efSearch
            new_ef_search = max(
                self.config["search"]["min_ef_search"],
                int(self.current_ef_search * 0.75)
            )
            self.current_ef_search = new_ef_search
            logger.info(f"🔧 Auto-tuned efSearch: {old_ef_search} → {new_ef_search} (p95: {p95_latency:.1f}ms > {target_p95}ms)")
        
        elif p95_latency < target_p95 * 0.7:  # Significant headroom
            # Can afford to increase accuracy
            new_ef_search = min(
                self.config["search"]["max_ef_search"],
                int(self.current_ef_search * 1.25)
            )
            self.current_ef_search = new_ef_search
            logger.info(f"🔧 Auto-tuned efSearch: {old_ef_search} → {new_ef_search} (p95: {p95_latency:.1f}ms < {target_p95}ms)")
    
    async def run_canary_tests(self) -> List[CanaryResult]:
        """Run canary queries for health monitoring."""
        results = []
        
        for canary in self.canary_queries:
            try:
                # Create minimal search request
                request = EnhancedSearchRequest(
                    text=canary["text"],
                    k=1,
                    return_confidence=True,
                    enable_fallback=False
                )
                
                start_time = time.time()
                response = await self.enhanced_search(request)
                processing_time = (time.time() - start_time) * 1000
                
                # Check if canary passed
                expected = canary["expected_template"]
                actual = response.template_id
                success = (actual == expected and response.decision == "commit")
                
                results.append(CanaryResult(
                    query_id=canary["query_id"],
                    expected_template=expected,
                    actual_template=actual,
                    confidence=response.confidence,
                    success=success,
                    processing_time_ms=processing_time
                ))
                
            except Exception as e:
                logger.error(f"Canary test failed for {canary['query_id']}: {e}")
                results.append(CanaryResult(
                    query_id=canary["query_id"],
                    expected_template=canary["expected_template"],
                    actual_template="error",
                    confidence=0.0,
                    success=False,
                    processing_time_ms=0.0
                ))
        
        return results
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get comprehensive performance metrics."""
        if len(self.latency_history) > 0:
            latencies = list(self.latency_history)
            p50 = statistics.median(latencies)
            p95 = statistics.quantile(latencies, 0.95)
            p99 = statistics.quantile(latencies, 0.99)
            mean_latency = statistics.mean(latencies)
        else:
            p50 = p95 = p99 = mean_latency = 0.0
        
        commit_rate = (self.total_requests - self.abstention_count - self.ood_count) / max(1, self.total_requests)
        abstention_rate = self.abstention_count / max(1, self.total_requests)
        ood_rate = self.ood_count / max(1, self.total_requests)
        fallback_rate = self.fallback_count / max(1, self.total_requests)
        
        uptime = (datetime.now() - self.startup_time).total_seconds() if self.startup_time else 0.0
        
        return {
            "latency": {
                "p50_ms": p50,
                "p95_ms": p95,
                "p99_ms": p99,
                "mean_ms": mean_latency,
                "samples": len(self.latency_history)
            },
            "rates": {
                "commit_rate": commit_rate,
                "abstention_rate": abstention_rate,
                "ood_rate": ood_rate,
                "fallback_rate": fallback_rate
            },
            "counts": {
                "total_requests": self.total_requests,
                "abstentions": self.abstention_count,
                "ood_detections": self.ood_count,
                "fallbacks": self.fallback_count
            },
            "tuning": {
                "current_ef_search": self.current_ef_search,
                "auto_tune_enabled": self.auto_tune_enabled
            },
            "uptime_seconds": uptime
        }


# ============================================================================
# FASTAPI APPLICATION WITH BULLETPROOF SERVICE
# ============================================================================

# Global service instance
bulletproof_service = None


def create_bulletproof_app() -> FastAPI:
    """Create FastAPI application with bulletproof service."""
    app = FastAPI(
        title="Bulletproof FAISS Service",
        description="Production ML service with confidence gates and k-kerneling",
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc"
    )
    
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    return app


app = create_bulletproof_app()


@app.on_event("startup")
async def startup_event():
    """Initialize bulletproof service on startup."""
    global bulletproof_service
    
    logger.info("🚀 Starting Bulletproof FAISS Service...")
    
    bulletproof_service = BulletproofFAISSService()
    await bulletproof_service.initialize()


@app.post("/enhanced-search", response_model=EnhancedSearchResponse)
async def enhanced_search_endpoint(request: EnhancedSearchRequest):
    """Enhanced search with confidence gates and k-kerneling."""
    if bulletproof_service is None:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    return await bulletproof_service.enhanced_search(request)


@app.get("/health-enhanced", response_model=EnhancedHealthResponse)
async def enhanced_health_endpoint(background_tasks: BackgroundTasks):
    """Enhanced health check with canary testing."""
    if bulletproof_service is None:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    # Run canary tests
    canary_results = await bulletproof_service.run_canary_tests()
    
    # Get performance metrics
    performance = bulletproof_service.get_performance_metrics()
    
    # Model status
    model_status = {
        "loaded": bulletproof_service.model is not None,
        "device": str(bulletproof_service.device) if bulletproof_service.device else "unknown",
        "classes": bulletproof_service.model_config.get('num_classes', 0) if bulletproof_service.model_config else 0
    }
    
    # Index status
    main_status = {
        "loaded": bulletproof_service.main_index is not None,
        "vectors": bulletproof_service.main_index.ntotal if bulletproof_service.main_index else 0
    }
    
    bones_status = {
        "loaded": bulletproof_service.bones_index is not None,
        "templates": len(bulletproof_service.bones_metadata.get('template_names', [])) if bulletproof_service.bones_metadata else 0
    }
    
    # K-kerneling artifacts status
    artifacts_status = {
        "policy_loaded": bulletproof_service.policy is not None,
        "temperature": bulletproof_service.temperature,
        "centroids_count": len(bulletproof_service.centroids),
        "covariance_loaded": bulletproof_service.cov_diag_inv is not None,
        "canaries_count": len(bulletproof_service.canary_queries)
    }
    
    # Overall status
    canary_pass_rate = sum(1 for c in canary_results if c.success) / max(1, len(canary_results))
    
    if canary_pass_rate == 1.0 and model_status["loaded"] and (main_status["loaded"] or bones_status["loaded"]):
        overall_status = "healthy"
    elif canary_pass_rate >= 0.8:
        overall_status = "degraded"
    else:
        overall_status = "unhealthy"
    
    return EnhancedHealthResponse(
        status=overall_status,
        model=model_status,
        indices={
            "main": main_status,
            "bones": bones_status
        },
        artifacts=artifacts_status,
        performance=performance,
        canaries=canary_results,
        version=__version__
    )


# Backward compatibility endpoints
from faiss_service import EmbedRequest, EmbedResponse, SearchRequest, SearchResponse, HealthResponse


@app.post("/embed", response_model=EmbedResponse)
async def embed_endpoint(request: EmbedRequest):
    """Backward compatible embed endpoint."""
    if bulletproof_service is None:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    try:
        embedding, embed_time = await bulletproof_service._embed_text(request.text)
        
        return EmbedResponse(
            vector=embedding.tolist(),
            device=str(bulletproof_service.device),
            timing={"embed_ms": embed_time}
        )
        
    except Exception as e:
        logger.error(f"Embedding failed: {e}")
        raise HTTPException(status_code=500, detail=f"Embedding failed: {str(e)}")


@app.post("/search", response_model=SearchResponse)
async def search_endpoint(request: SearchRequest, x_ef_search: Optional[int] = Header(None, alias="X-efSearch")):
    """Backward compatible search endpoint."""
    if bulletproof_service is None:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    # Convert to enhanced request
    enhanced_request = EnhancedSearchRequest(
        text=request.text,
        k=request.k,
        filters=request.filters,
        return_confidence=False,  # Disable confidence for backward compatibility
        enable_fallback=True
    )
    
    enhanced_response = await bulletproof_service.enhanced_search(enhanced_request)
    
    # Convert back to legacy format
    from faiss_service import SearchHit
    
    hits = [
        SearchHit(
            id=hit.id,
            score=hit.score,
            template=hit.template,
            sample_id=hit.sample_id,
            path=hit.path
        ) for hit in enhanced_response.neighbors
    ]
    
    return SearchResponse(
        hits=hits,
        timing=enhanced_response.timing,
        used={
            "main": not enhanced_response.fallback_used,
            "efSearch": bulletproof_service.current_ef_search,
            "fallback": enhanced_response.fallback_used
        },
        total_results=len(hits)
    )


@app.get("/health", response_model=HealthResponse)
async def health_endpoint():
    """Backward compatible health endpoint."""
    if bulletproof_service is None:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    # Simple health check
    model_status = {
        "loaded": bulletproof_service.model is not None,
        "device": str(bulletproof_service.device) if bulletproof_service.device else "unknown",
        "classes": bulletproof_service.model_config.get('num_classes', 0) if bulletproof_service.model_config else 0
    }
    
    main_status = {
        "loaded": bulletproof_service.main_index is not None,
        "vectors": bulletproof_service.main_index.ntotal if bulletproof_service.main_index else 0,
        "last_modified": None  # Not tracked in bulletproof version
    }
    
    bones_status = {
        "loaded": bulletproof_service.bones_index is not None,
        "templates": len(bulletproof_service.bones_metadata.get('template_names', [])) if bulletproof_service.bones_metadata else 0,
        "last_modified": None  # Not tracked in bulletproof version
    }
    
    overall_status = "healthy"
    if not model_status["loaded"]:
        overall_status = "degraded"
    if not main_status["loaded"] and not bones_status["loaded"]:
        overall_status = "unhealthy"
    
    return HealthResponse(
        status=overall_status,
        model=model_status,
        indices={
            "main": main_status,
            "bones": bones_status
        },
        version=__version__
    )


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Bulletproof FAISS Service")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind to")
    parser.add_argument("--config", default="config.toml", help="Configuration file")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload")
    
    args = parser.parse_args()
    
    # Run server
    uvicorn.run(
        "bulletproof_faiss_service:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        access_log=True
    )

