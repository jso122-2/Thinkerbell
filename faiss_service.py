#!/usr/bin/env python3
"""
Thinkerbell FAISS Service
=========================

A FastAPI service that exposes trained Thinkerbell encoder and FAISS indices for 
similarity search and text embedding.

Features:
- Text embedding using trained sentence transformer model
- Similarity search with MAIN (HNSW) and BONES (template signatures) indices
- Metadata filtering and fallback mechanisms
- Health monitoring and performance metrics
- Configurable search parameters

API Endpoints:
--------------

POST /embed
    Embed text using the trained encoder.
    
    Request:
        {
            "text": "Sample business document text..."
        }
    
    Response:
        {
            "vector": [0.123, -0.456, ...],  // 384 float values
            "device": "cuda",                // or "cpu"
            "timing": {"embed_ms": 12.5}
        }

POST /search
    Search for similar documents using embedding similarity.
    
    Request:
        {
            "text": "Sample query text...",
            "k": 5,                          // number of results
            "filters": {                     // optional
                "template": "template_01_simple"
            }
        }
    
    Headers:
        X-efSearch: 128                      // optional, override default efSearch
    
    Response:
        {
            "hits": [
                {
                    "id": 42,
                    "score": 0.8765,
                    "template": "template_01_simple",
                    "sample_id": "emergency_001",
                    "path": "/path/to/file.json"
                }
            ],
            "timing": {
                "embed_ms": 12.5,
                "search_ms": 3.2
            },
            "used": {
                "main": true,                // or false if BONES fallback
                "efSearch": 64,
                "fallback": false            // true if BONES was used
            },
            "total_results": 5
        }

GET /health
    Health check and service status.
    
    Response:
        {
            "status": "healthy",
            "model": {
                "loaded": true,
                "device": "cuda",
                "classes": 3
            },
            "indices": {
                "main": {
                    "loaded": true,
                    "vectors": 1234,
                    "last_modified": "2024-01-15T10:30:00Z"
                },
                "bones": {
                    "loaded": true,
                    "templates": 3,
                    "last_modified": "2024-01-15T10:30:00Z"
                }
            },
            "version": "1.0.0"
        }

Usage Examples:
--------------

# Start the service
uvicorn faiss_service:app --host 0.0.0.0 --port 8000

# Embed text
curl -X POST "http://localhost:8000/embed" \
  -H "Content-Type: application/json" \
  -d '{"text": "Need influencer for campaign"}'

# Search similar documents
curl -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -H "X-efSearch: 128" \
  -d '{"text": "influencer campaign", "k": 3, "filters": {"template": "template_01_simple"}}'

# Health check
curl "http://localhost:8000/health"

Configuration:
-------------
Modify config.toml to customize paths and HNSW parameters.
"""

import asyncio
import json
import logging
import os
import pickle
import time
try:
    import tomllib  # Python 3.11+
except ImportError:
    import tomli as tomllib  # Fallback for older Python
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

import faiss
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer
from transformers import AutoTokenizer
import uvicorn


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Version
__version__ = "1.0.0"


# Pydantic models for request/response
class EmbedRequest(BaseModel):
    text: str = Field(..., description="Text to embed", max_length=10000)


class EmbedResponse(BaseModel):
    vector: List[float] = Field(..., description="384-dimensional embedding vector")
    device: str = Field(..., description="Device used for inference")
    timing: Dict[str, float] = Field(..., description="Performance timing")


class SearchRequest(BaseModel):
    text: str = Field(..., description="Query text", max_length=10000)
    k: int = Field(5, description="Number of results to return", ge=1, le=100)
    filters: Optional[Dict[str, str]] = Field(None, description="Metadata filters")


class SearchHit(BaseModel):
    id: int = Field(..., description="Internal ID")
    score: float = Field(..., description="Similarity score (0-1)")
    template: str = Field(..., description="Template class")
    sample_id: str = Field(..., description="Sample identifier")
    path: str = Field(..., description="Original file path")


class SearchResponse(BaseModel):
    hits: List[SearchHit] = Field(..., description="Search results")
    timing: Dict[str, float] = Field(..., description="Performance timing")
    used: Dict[str, Any] = Field(..., description="Search configuration used")
    total_results: int = Field(..., description="Number of results returned")


class HealthResponse(BaseModel):
    status: str = Field(..., description="Service status")
    model: Dict[str, Any] = Field(..., description="Model status")
    indices: Dict[str, Any] = Field(..., description="Index status")
    version: str = Field(..., description="Service version")


# Model classes (reused from train_pipeline.py)
class ContrastiveClassificationModel(nn.Module):
    """Model combining sentence transformer with classification head and contrastive learning."""
    
    def __init__(self, model_name: str, num_classes: int, hidden_dim: int = 384):
        super().__init__()
        
        # Load pre-trained sentence transformer
        self.encoder = SentenceTransformer(model_name)
        self.hidden_dim = hidden_dim
        
        # Classification head
        self.classifier = nn.Sequential(
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim // 2, num_classes)
        )
        
        # Projection head for contrastive learning
        self.projector = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim // 2)
        )
    
    def encode_text(self, texts: List[str], device: torch.device) -> np.ndarray:
        """Encode texts to embeddings using the sentence transformer."""
        with torch.no_grad():
            embeddings = self.encoder.encode(
                texts,
                convert_to_tensor=True,
                device=device
            )
            return embeddings.cpu().numpy()


# Configuration management
class ServiceConfig:
    """Service configuration loaded from config.toml"""
    
    def __init__(self, config_path: str = "config.toml"):
        self.config_path = config_path
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from TOML file."""
        if not os.path.exists(self.config_path):
            # Return default config
            return {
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
                "search": {
                    "default_ef_search": 64,
                    "max_ef_search": 512,
                    "fallback_multiplier": 10
                },
                "server": {
                    "host": "0.0.0.0",
                    "port": 8000,
                    "enable_cors": False
                }
            }
        
        with open(self.config_path, 'rb') as f:
            return tomllib.load(f)
    
    def get(self, path: str, default=None):
        """Get config value by dot-separated path."""
        keys = path.split('.')
        value = self.config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value


# Global service state
class ServiceState:
    """Global service state container."""
    
    def __init__(self):
        self.config = ServiceConfig()
        self.device = None
        self.model = None
        self.tokenizer = None
        self.main_index = None
        self.main_metadata = None
        self.bones_index = None
        self.bones_metadata = None
        self.startup_time = None
        self.model_config = None
    
    def setup_device(self):
        """Setup compute device."""
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        logger.info(f"Using device: {self.device}")
        
        # Optimize FAISS threading
        num_threads = min(8, os.cpu_count() or 1)
        faiss.omp_set_num_threads(num_threads)
        logger.info(f"FAISS using {num_threads} threads")
    
    def load_model(self):
        """Load the trained model."""
        model_path = Path(self.config.get('model.path'))
        
        if not model_path.exists():
            logger.error(f"Model path not found: {model_path}")
            return False
        
        try:
            # Load configuration
            config_path = model_path / "config.json"
            with open(config_path, 'r') as f:
                self.model_config = json.load(f)
            
            # Initialize model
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
            
            logger.info(f"Model loaded with {self.model_config['num_classes']} classes")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            return False
    
    def load_main_index(self):
        """Load main HNSW index and metadata."""
        index_path = self.config.get('indices.main_path')
        metadata_path = self.config.get('indices.main_metadata_path')
        
        try:
            if os.path.exists(index_path) and os.path.exists(metadata_path):
                self.main_index = faiss.read_index(index_path)
                
                with open(metadata_path, 'rb') as f:
                    self.main_metadata = pickle.load(f)
                
                logger.info(f"Main index loaded: {self.main_index.ntotal} vectors")
                return True
            else:
                logger.warning("Main index files not found")
                return False
                
        except Exception as e:
            logger.error(f"Failed to load main index: {e}")
            return False
    
    def load_bones_index(self):
        """Load BONES template index and metadata."""
        index_path = self.config.get('indices.bones_path')
        metadata_path = self.config.get('indices.bones_metadata_path')
        
        try:
            if os.path.exists(index_path) and os.path.exists(metadata_path):
                self.bones_index = faiss.read_index(index_path)
                
                with open(metadata_path, 'r') as f:
                    self.bones_metadata = json.load(f)
                
                logger.info(f"BONES index loaded: {len(self.bones_metadata['template_names'])} templates")
                return True
            else:
                logger.warning("BONES index files not found")
                return False
                
        except Exception as e:
            logger.error(f"Failed to load BONES index: {e}")
            return False


# Global state instance
state = ServiceState()


# FastAPI app initialization
def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    
    app = FastAPI(
        title="Thinkerbell FAISS Service",
        description="Text embedding and similarity search API",
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc"
    )
    
    # CORS middleware (disabled by default)
    if state.config.get('server.enable_cors', False):
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    
    return app


app = create_app()


@app.on_event("startup")
async def startup_event():
    """Initialize service on startup."""
    logger.info("Starting Thinkerbell FAISS Service...")
    state.startup_time = datetime.now()
    
    # Setup device
    state.setup_device()
    
    # Load components
    model_loaded = state.load_model()
    main_loaded = state.load_main_index()
    bones_loaded = state.load_bones_index()
    
    if not model_loaded:
        logger.error("Failed to load model - service will have limited functionality")
    
    if not main_loaded and not bones_loaded:
        logger.error("No indices loaded - search functionality unavailable")
    
    logger.info("Service startup complete")


def embed_text(text: str) -> Tuple[np.ndarray, float]:
    """Embed text using the loaded model."""
    if state.model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    start_time = time.time()
    
    # Preprocess text (same as training)
    max_tokens = state.config.get('model.max_tokens', 512)
    
    # Tokenize and truncate
    encoding = state.tokenizer(
        text,
        max_length=max_tokens,
        padding=False,
        truncation=True,
        return_tensors=None
    )
    
    # Decode back to get truncated text
    truncated_text = state.tokenizer.decode(encoding['input_ids'], skip_special_tokens=True)
    
    # Generate embedding
    embeddings = state.model.encode_text([truncated_text], state.device)
    embedding = embeddings[0]  # Single text
    
    # Normalize for cosine similarity
    embedding = embedding / np.linalg.norm(embedding)
    
    embed_time = (time.time() - start_time) * 1000  # Convert to ms
    
    return embedding, embed_time


def search_main_index(query_vector: np.ndarray, k: int, ef_search: int) -> Tuple[List[int], List[float], float]:
    """Search the main HNSW index."""
    if state.main_index is None:
        return [], [], 0.0
    
    start_time = time.time()
    
    # Set efSearch parameter
    if hasattr(state.main_index, 'hnsw'):
        original_ef = state.main_index.hnsw.efSearch
        state.main_index.hnsw.efSearch = ef_search
    
    # Normalize query vector
    query_norm = query_vector.reshape(1, -1).astype(np.float32)
    faiss.normalize_L2(query_norm)
    
    # Search
    distances, indices = state.main_index.search(query_norm, k)
    
    # Restore original efSearch
    if hasattr(state.main_index, 'hnsw'):
        state.main_index.hnsw.efSearch = original_ef
    
    search_time = (time.time() - start_time) * 1000
    
    # Convert distances to similarity scores (for inner product, higher is better)
    scores = distances[0].tolist()
    indices_list = indices[0].tolist()
    
    # Filter out invalid indices (-1)
    valid_results = [(idx, score) for idx, score in zip(indices_list, scores) if idx != -1]
    
    if valid_results:
        indices_list, scores = zip(*valid_results)
        return list(indices_list), list(scores), search_time
    else:
        return [], [], search_time


def search_bones_index(query_vector: np.ndarray) -> Tuple[str, float, float]:
    """Search the BONES template index."""
    if state.bones_index is None:
        return None, 0.0, 0.0
    
    start_time = time.time()
    
    # Normalize query vector
    query_norm = query_vector.reshape(1, -1).astype(np.float32)
    faiss.normalize_L2(query_norm)
    
    # Search for best template
    distances, indices = state.bones_index.search(query_norm, 1)
    
    search_time = (time.time() - start_time) * 1000
    
    if indices[0][0] != -1:
        template_idx = indices[0][0]
        score = distances[0][0]
        template_name = state.bones_metadata['template_names'][template_idx]
        return template_name, score, search_time
    
    return None, 0.0, search_time


def apply_filters(indices: List[int], scores: List[float], filters: Dict[str, str]) -> Tuple[List[int], List[float]]:
    """Apply metadata filters to search results."""
    if not filters or not state.main_metadata:
        return indices, scores
    
    filtered_indices = []
    filtered_scores = []
    
    for idx, score in zip(indices, scores):
        if idx < len(state.main_metadata):
            metadata = state.main_metadata[idx]
            
            # Check all filter conditions
            match = True
            for key, value in filters.items():
                if key not in metadata or metadata[key] != value:
                    match = False
                    break
            
            if match:
                filtered_indices.append(idx)
                filtered_scores.append(score)
    
    return filtered_indices, filtered_scores


@app.post("/embed", response_model=EmbedResponse)
async def embed_endpoint(request: EmbedRequest):
    """Embed text using the trained encoder."""
    
    try:
        embedding, embed_time = embed_text(request.text)
        
        return EmbedResponse(
            vector=embedding.tolist(),
            device=str(state.device),
            timing={"embed_ms": embed_time}
        )
        
    except Exception as e:
        logger.error(f"Embedding failed: {e}")
        raise HTTPException(status_code=500, detail=f"Embedding failed: {str(e)}")


@app.post("/search", response_model=SearchResponse)
async def search_endpoint(
    request: SearchRequest,
    x_ef_search: Optional[int] = Header(None, alias="X-efSearch")
):
    """Search for similar documents."""
    
    try:
        # Get efSearch parameter
        ef_search = x_ef_search or state.config.get('search.default_ef_search', 64)
        max_ef_search = state.config.get('search.max_ef_search', 512)
        ef_search = min(ef_search, max_ef_search)
        
        # Embed query text
        query_vector, embed_time = embed_text(request.text)
        
        # Search main index with expanded k
        fallback_multiplier = state.config.get('search.fallback_multiplier', 10)
        search_k = request.k * fallback_multiplier
        
        indices, scores, search_time = search_main_index(query_vector, search_k, ef_search)
        
        used_main = len(indices) > 0
        fallback_used = False
        
        # Apply filters if specified
        if request.filters and indices:
            indices, scores = apply_filters(indices, scores, request.filters)
        
        # Fallback to BONES if no results or main index unavailable
        if not indices and state.bones_index is not None:
            template, score, bones_search_time = search_bones_index(query_vector)
            
            if template:
                # Find samples with this template in metadata
                if state.main_metadata:
                    template_samples = []
                    for i, meta in enumerate(state.main_metadata):
                        if meta.get('template') == template:
                            template_samples.append(i)
                    
                    if template_samples:
                        # Return top sample from this template
                        indices = template_samples[:1]
                        scores = [score]
                        search_time = bones_search_time
                        fallback_used = True
                        used_main = False
        
        # Limit to requested k
        indices = indices[:request.k]
        scores = scores[:request.k]
        
        # Build response hits
        hits = []
        for idx, score in zip(indices, scores):
            if idx < len(state.main_metadata):
                meta = state.main_metadata[idx]
                hits.append(SearchHit(
                    id=idx,
                    score=float(score),
                    template=meta.get('template', 'unknown'),
                    sample_id=meta.get('sample_id', 'unknown'),
                    path=meta.get('path', 'unknown')
                ))
        
        return SearchResponse(
            hits=hits,
            timing={
                "embed_ms": embed_time,
                "search_ms": search_time
            },
            used={
                "main": used_main,
                "efSearch": ef_search,
                "fallback": fallback_used
            },
            total_results=len(hits)
        )
        
    except Exception as e:
        logger.error(f"Search failed: {e}")
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@app.get("/health", response_model=HealthResponse)
async def health_endpoint():
    """Health check and service status."""
    
    def get_file_mtime(path: str) -> Optional[str]:
        """Get file modification time as ISO string."""
        if os.path.exists(path):
            mtime = os.path.getmtime(path)
            return datetime.fromtimestamp(mtime).isoformat()
        return None
    
    # Model status
    model_status = {
        "loaded": state.model is not None,
        "device": str(state.device) if state.device else "unknown",
        "classes": state.model_config.get('num_classes', 0) if state.model_config else 0
    }
    
    # Index status
    main_status = {
        "loaded": state.main_index is not None,
        "vectors": state.main_index.ntotal if state.main_index else 0,
        "last_modified": get_file_mtime(state.config.get('indices.main_path'))
    }
    
    bones_status = {
        "loaded": state.bones_index is not None,
        "templates": len(state.bones_metadata.get('template_names', [])) if state.bones_metadata else 0,
        "last_modified": get_file_mtime(state.config.get('indices.bones_path'))
    }
    
    # Overall status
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
    # CLI entry point
    import argparse
    
    parser = argparse.ArgumentParser(description="Thinkerbell FAISS Service")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind to")
    parser.add_argument("--config", default="config.toml", help="Configuration file")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload")
    
    args = parser.parse_args()
    
    # Update global config
    state.config = ServiceConfig(args.config)
    
    # Run server
    uvicorn.run(
        "faiss_service:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        access_log=True
    )
