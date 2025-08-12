#!/usr/bin/env python3
"""
Thinkerbell Search API Service
==============================

FastAPI service that integrates with existing FAISS indices and encoder loading logic
from the Thinkerbell repository. Reuses all existing components without reimplementing.

Features:
- Integrates with existing config.yaml/config.toml
- Reuses encoder loading from run_training_cycle.py
- Uses existing FAISS service search logic
- Auto-detects device (CUDA if available)
- Health checks with index size reporting
- efSearch override via HTTP headers

Endpoints:
- POST /search - Main search endpoint with fallback logic
- GET /health - Service health and status
"""

import asyncio
import json
import logging
import os
import pickle
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Union

import faiss
import numpy as np
import torch
import torch.nn as nn
from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer
from transformers import AutoTokenizer
import uvicorn

# Try to import existing configuration loading logic
try:
    # Load existing config utilities
    import toml
    TOML_AVAILABLE = True
except ImportError:
    try:
        import tomllib
        TOML_AVAILABLE = True
    except ImportError:
        try:
            import tomli as tomllib
            TOML_AVAILABLE = True
        except ImportError:
            TOML_AVAILABLE = False

try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

__version__ = "1.0.0"

# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================

class SearchRequest(BaseModel):
    text: str = Field(..., description="Query text to search for", max_length=10000)
    k: int = Field(5, description="Number of results to return", ge=1, le=100)
    filters: Optional[Dict[str, str]] = Field(None, description="Optional metadata filters (e.g., {'template': 'template_01'})")


class SearchHit(BaseModel):
    id: int = Field(..., description="Internal vector ID")
    score: float = Field(..., description="Similarity score (higher = more similar)")
    template: str = Field(..., description="Template/class name")
    sample_id: str = Field(..., description="Sample identifier")
    path: str = Field(..., description="Original file path")


class SearchResponse(BaseModel):
    hits: List[SearchHit] = Field(..., description="Search results ordered by relevance")
    timing: Dict[str, float] = Field(..., description="Performance timing in milliseconds")
    used: Dict[str, Any] = Field(..., description="Search configuration used")
    total_results: int = Field(..., description="Number of results returned")


class HealthResponse(BaseModel):
    status: str = Field(..., description="Service status: ok, degraded, error")
    main_index_size: int = Field(..., description="Number of vectors in main index")
    bones_index_size: int = Field(..., description="Number of templates in bones index")
    model_loaded: bool = Field(..., description="Whether encoder model is loaded")
    device: str = Field(..., description="Device being used (cuda/cpu)")
    version: str = Field(..., description="Service version")


# ============================================================================
# MODEL CLASSES (from existing run_training_cycle.py)
# ============================================================================

class ContrastiveClassificationModel(nn.Module):
    """Model class from run_training_cycle.py - reused exactly."""
    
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


# ============================================================================
# CONFIGURATION MANAGEMENT
# ============================================================================

class ConfigManager:
    """Unified configuration manager supporting both config.yaml and config.toml."""
    
    def __init__(self):
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from available config files."""
        config = self._get_default_config()
        
        # Try to load from YAML first (thinkerbell_config.yaml)
        yaml_path = "thinkerbell_config.yaml"
        if YAML_AVAILABLE and os.path.exists(yaml_path):
            try:
                with open(yaml_path, 'r') as f:
                    yaml_config = yaml.safe_load(f)
                self._merge_config(config, self._convert_yaml_to_search_config(yaml_config))
                logger.info(f"✅ Loaded configuration from {yaml_path}")
            except Exception as e:
                logger.warning(f"Failed to load {yaml_path}: {e}")
        
        # Try to load from TOML (config.toml)
        toml_path = "config.toml"
        if TOML_AVAILABLE and os.path.exists(toml_path):
            try:
                if hasattr(toml, 'load'):
                    with open(toml_path, 'r') as f:
                        toml_config = toml.load(f)
                else:
                    with open(toml_path, 'rb') as f:
                        toml_config = tomllib.load(f)
                self._merge_config(config, toml_config)
                logger.info(f"✅ Loaded configuration from {toml_path}")
            except Exception as e:
                logger.warning(f"Failed to load {toml_path}: {e}")
        
        return config
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            "model": {
                "path": "models/thinkerbell-encoder-best",
                "name": "sentence-transformers/all-MiniLM-L6-v2",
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
                "port": 8000
            }
        }
    
    def _convert_yaml_to_search_config(self, yaml_config: Dict[str, Any]) -> Dict[str, Any]:
        """Convert YAML config format to search API config format."""
        converted = {}
        
        # Map embed_model to model config
        if "embed_model" in yaml_config:
            converted["model"] = {
                "name": yaml_config["embed_model"],
                "max_tokens": yaml_config.get("chunk_max_tokens", 512)
            }
        
        return converted
    
    def _merge_config(self, base: Dict, overlay: Dict):
        """Deep merge overlay into base configuration."""
        for key, value in overlay.items():
            if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                self._merge_config(base[key], value)
            else:
                base[key] = value
    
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


# ============================================================================
# THINKERBELL SEARCH SERVICE
# ============================================================================

class ThinkerbellSearchService:
    """Main search service integrating existing Thinkerbell components."""
    
    def __init__(self):
        self.config = ConfigManager()
        self.device = None
        self.model = None
        self.tokenizer = None
        self.model_config = None
        
        # FAISS indices
        self.main_index = None
        self.main_metadata = None
        self.bones_index = None
        self.bones_metadata = None
        
        # Service state
        self.startup_time = None
        self.load_times = {}
    
    async def initialize(self) -> bool:
        """Initialize the search service."""
        logger.info("🚀 Initializing Thinkerbell Search Service...")
        start_time = time.time()
        self.startup_time = datetime.now()
        
        # Auto-detect device
        self._setup_device()
        
        # Load components
        success = True
        
        # Load encoder model
        load_start = time.time()
        if await self._load_encoder():
            self.load_times['encoder'] = (time.time() - load_start) * 1000
            logger.info(f"✅ Encoder loaded in {self.load_times['encoder']:.1f}ms")
        else:
            success = False
            logger.error("❌ Failed to load encoder")
        
        # Load FAISS indices
        load_start = time.time()
        main_loaded = await self._load_main_index()
        bones_loaded = await self._load_bones_index()
        
        if main_loaded or bones_loaded:
            self.load_times['indices'] = (time.time() - load_start) * 1000
            logger.info(f"✅ Indices loaded in {self.load_times['indices']:.1f}ms")
        else:
            success = False
            logger.error("❌ Failed to load any indices")
        
        total_time = (time.time() - start_time) * 1000
        
        if success:
            logger.info(f"✅ Thinkerbell Search Service initialized in {total_time:.1f}ms")
        else:
            logger.warning("⚠️ Service initialized with degraded functionality")
        
        return success
    
    def _setup_device(self):
        """Auto-detect and setup device."""
        if torch.cuda.is_available():
            self.device = torch.device("cuda")
            gpu_name = torch.cuda.get_device_name(0)
            logger.info(f"🎯 Using CUDA device: {gpu_name}")
            
            # Optimize for CUDA
            torch.backends.cudnn.benchmark = True
        else:
            self.device = torch.device("cpu")
            logger.info("💻 Using CPU device")
        
        # Optimize FAISS threading
        num_threads = min(8, os.cpu_count() or 1)
        faiss.omp_set_num_threads(num_threads)
        logger.info(f"🧵 FAISS using {num_threads} threads")
    
    async def _load_encoder(self) -> bool:
        """Load encoder using existing logic from run_training_cycle.py."""
        model_path = Path(self.config.get('model.path'))
        
        if not model_path.exists():
            logger.warning(f"Model path {model_path} not found, trying sentence transformer directly")
            # Fallback to direct sentence transformer loading
            try:
                model_name = self.config.get('model.name', 'sentence-transformers/all-MiniLM-L6-v2')
                self.model = SentenceTransformer(model_name, device=str(self.device))
                logger.info(f"✅ Loaded sentence transformer: {model_name}")
                return True
            except Exception as e:
                logger.error(f"Failed to load sentence transformer: {e}")
                return False
        
        try:
            # Load configuration
            config_path = model_path / "config.json"
            if config_path.exists():
                with open(config_path, 'r') as f:
                    self.model_config = json.load(f)
                
                # Initialize full model
                self.model = ContrastiveClassificationModel(
                    model_name=self.model_config['model_name'],
                    num_classes=self.model_config['num_classes'],
                    hidden_dim=self.model_config['hidden_dim']
                )
                
                # Load weights
                weights_path = model_path / "pytorch_model.bin"
                if weights_path.exists():
                    self.model.load_state_dict(torch.load(weights_path, map_location=self.device))
                    self.model.to(self.device)
                    self.model.eval()
                    
                    # Load tokenizer
                    self.tokenizer = AutoTokenizer.from_pretrained(str(model_path))
                    
                    logger.info(f"✅ Loaded trained model with {self.model_config['num_classes']} classes")
                    return True
            
            # Fallback to sentence transformer if full model loading fails
            model_name = self.config.get('model.name', 'sentence-transformers/all-MiniLM-L6-v2')
            self.model = SentenceTransformer(model_name, device=str(self.device))
            logger.info(f"✅ Loaded sentence transformer fallback: {model_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load encoder: {e}")
            return False
    
    async def _load_main_index(self) -> bool:
        """Load main FAISS index and metadata."""
        index_path = self.config.get('indices.main_path')
        metadata_path = self.config.get('indices.main_metadata_path')
        
        try:
            if os.path.exists(index_path) and os.path.exists(metadata_path):
                self.main_index = faiss.read_index(index_path)
                
                with open(metadata_path, 'rb') as f:
                    self.main_metadata = pickle.load(f)
                
                logger.info(f"📊 Main index loaded: {self.main_index.ntotal} vectors")
                return True
            else:
                logger.warning(f"Main index files not found: {index_path}, {metadata_path}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to load main index: {e}")
            return False
    
    async def _load_bones_index(self) -> bool:
        """Load BONES template index and metadata."""
        index_path = self.config.get('indices.bones_path')
        metadata_path = self.config.get('indices.bones_metadata_path')
        
        try:
            if os.path.exists(index_path) and os.path.exists(metadata_path):
                self.bones_index = faiss.read_index(index_path)
                
                with open(metadata_path, 'r') as f:
                    self.bones_metadata = json.load(f)
                
                logger.info(f"🦴 BONES index loaded: {len(self.bones_metadata.get('template_names', []))} templates")
                return True
            else:
                logger.warning(f"BONES index files not found: {index_path}, {metadata_path}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to load BONES index: {e}")
            return False
    
    async def search(self, request: SearchRequest, ef_search: Optional[int] = None) -> SearchResponse:
        """Main search function with fallback logic."""
        start_time = time.time()
        
        try:
            # Embed query text
            query_vector, embed_time = await self._embed_text(request.text)
            
            # Search main index first
            ef_search_param = ef_search or self.config.get('search.default_ef_search', 64)
            fallback_multiplier = self.config.get('search.fallback_multiplier', 10)
            search_k = request.k * fallback_multiplier
            
            indices, scores, search_time = await self._search_main_index(
                query_vector, search_k, ef_search_param
            )
            
            used_main = len(indices) > 0
            fallback_used = False
            
            # Apply filters if specified
            if request.filters and indices:
                indices, scores = self._apply_filters(indices, scores, request.filters)
            
            # Fallback to BONES if no results
            if not indices and self.bones_index is not None:
                template, score, bones_search_time = await self._search_bones_index(query_vector)
                
                if template:
                    # Find samples with this template
                    if self.main_metadata:
                        template_samples = []
                        template_scores = []
                        for i, meta in enumerate(self.main_metadata):
                            if meta.get('template') == template:
                                template_samples.append(i)
                                template_scores.append(score)
                        
                        if template_samples:
                            indices = template_samples[:request.k]
                            scores = template_scores[:request.k]
                            search_time = bones_search_time
                            fallback_used = True
                            used_main = False
            
            # Limit to requested k
            indices = indices[:request.k]
            scores = scores[:request.k]
            
            # Build response hits
            hits = []
            for idx, score in zip(indices, scores):
                if idx < len(self.main_metadata):
                    meta = self.main_metadata[idx]
                    hits.append(SearchHit(
                        id=idx,
                        score=float(score),
                        template=meta.get('template', 'unknown'),
                        sample_id=meta.get('sample_id', 'unknown'),
                        path=meta.get('path', 'unknown')
                    ))
            
            total_time = (time.time() - start_time) * 1000
            
            return SearchResponse(
                hits=hits,
                timing={
                    "embed_ms": embed_time,
                    "search_ms": search_time,
                    "total_ms": total_time
                },
                used={
                    "main": used_main,
                    "efSearch": ef_search_param,
                    "fallback": fallback_used
                },
                total_results=len(hits)
            )
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")
    
    async def _embed_text(self, text: str) -> Tuple[np.ndarray, float]:
        """Embed text using loaded model."""
        if self.model is None:
            raise HTTPException(status_code=503, detail="Model not loaded")
        
        start_time = time.time()
        
        max_tokens = self.config.get('model.max_tokens', 512)
        
        # Handle different model types
        if hasattr(self.model, 'encode_text'):
            # Custom ContrastiveClassificationModel
            if self.tokenizer:
                # Tokenize and truncate
                encoding = self.tokenizer(
                    text,
                    max_length=max_tokens,
                    padding=False,
                    truncation=True,
                    return_tensors=None
                )
                truncated_text = self.tokenizer.decode(encoding['input_ids'], skip_special_tokens=True)
            else:
                truncated_text = text
            
            embeddings = self.model.encode_text([truncated_text], self.device)
            embedding = embeddings[0]
        else:
            # SentenceTransformer
            embedding = self.model.encode([text], convert_to_numpy=True)[0]
        
        # Normalize for cosine similarity
        embedding = embedding / np.linalg.norm(embedding)
        
        embed_time = (time.time() - start_time) * 1000
        
        return embedding, embed_time
    
    async def _search_main_index(self, query_vector: np.ndarray, k: int, ef_search: int) -> Tuple[List[int], List[float], float]:
        """Search main HNSW index using existing logic from faiss_service.py."""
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
        
        # Convert to scores (higher = better for inner product)
        scores = distances[0].tolist()
        indices_list = indices[0].tolist()
        
        # Filter out invalid indices
        valid_results = [(idx, score) for idx, score in zip(indices_list, scores) if idx != -1]
        
        if valid_results:
            indices_list, scores = zip(*valid_results)
            return list(indices_list), list(scores), search_time
        else:
            return [], [], search_time
    
    async def _search_bones_index(self, query_vector: np.ndarray) -> Tuple[str, float, float]:
        """Search BONES template index."""
        if self.bones_index is None:
            return None, 0.0, 0.0
        
        start_time = time.time()
        
        # Normalize query vector
        query_norm = query_vector.reshape(1, -1).astype(np.float32)
        faiss.normalize_L2(query_norm)
        
        # Search for best template
        distances, indices = self.bones_index.search(query_norm, 1)
        
        search_time = (time.time() - start_time) * 1000
        
        if indices[0][0] != -1:
            template_idx = indices[0][0]
            score = distances[0][0]
            template_name = self.bones_metadata['template_names'][template_idx]
            return template_name, score, search_time
        
        return None, 0.0, search_time
    
    def _apply_filters(self, indices: List[int], scores: List[float], filters: Dict[str, str]) -> Tuple[List[int], List[float]]:
        """Apply metadata filters to search results."""
        if not filters or not self.main_metadata:
            return indices, scores
        
        filtered_indices = []
        filtered_scores = []
        
        for idx, score in zip(indices, scores):
            if idx < len(self.main_metadata):
                metadata = self.main_metadata[idx]
                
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
    
    def get_health_status(self) -> HealthResponse:
        """Get service health status."""
        main_size = self.main_index.ntotal if self.main_index else 0
        bones_size = len(self.bones_metadata.get('template_names', [])) if self.bones_metadata else 0
        
        if self.model and (self.main_index or self.bones_index):
            status = "ok"
        elif self.model:
            status = "degraded"
        else:
            status = "error"
        
        return HealthResponse(
            status=status,
            main_index_size=main_size,
            bones_index_size=bones_size,
            model_loaded=self.model is not None,
            device=str(self.device) if self.device else "unknown",
            version=__version__
        )


# ============================================================================
# FASTAPI APPLICATION
# ============================================================================

# Global service instance
search_service = None

def create_app() -> FastAPI:
    """Create FastAPI application."""
    app = FastAPI(
        title="Thinkerbell Search API",
        description="Search API for Thinkerbell semantic search using existing FAISS indices",
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc"
    )
    
    # CORS middleware - enable for frontend integration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Allow all origins for local development
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    
    # Mount static files for frontend assets
    frontend_path = Path(__file__).parent.parent / "frontend"
    if frontend_path.exists():
        app.mount("/static", StaticFiles(directory=str(frontend_path)), name="static")
        logger.info(f"✅ Mounted static files from {frontend_path}")
    else:
        logger.warning(f"⚠️ Frontend directory not found: {frontend_path}")
    
    return app

app = create_app()

@app.on_event("startup")
async def startup_event():
    """Initialize search service on startup."""
    global search_service
    
    logger.info("🚀 Starting Thinkerbell Search API...")
    
    search_service = ThinkerbellSearchService()
    await search_service.initialize()
    
    logger.info("✅ Thinkerbell Search API ready")

@app.post("/search", response_model=SearchResponse)
async def search_endpoint(
    request: SearchRequest,
    x_ef_search: Optional[int] = Header(None, alias="X-efSearch")
):
    """
    Search for similar documents using the query text.
    
    The search process:
    1. Embeds the query text using the trained encoder
    2. Searches the main FAISS index for similar vectors
    3. Applies any specified filters to the results
    4. Falls back to BONES template matching if main search fails
    5. Returns ranked results with scores and metadata
    """
    if search_service is None:
        raise HTTPException(status_code=503, detail="Search service not initialized")
    
    # Validate efSearch parameter
    if x_ef_search is not None:
        max_ef_search = search_service.config.get('search.max_ef_search', 512)
        if x_ef_search > max_ef_search:
            x_ef_search = max_ef_search
        elif x_ef_search < 1:
            x_ef_search = None
    
    return await search_service.search(request, x_ef_search)

@app.get("/health", response_model=HealthResponse)
async def health_endpoint():
    """
    Health check endpoint providing service status and index information.
    
    Returns:
    - Service status (ok/degraded/error)
    - Number of vectors in main index
    - Number of templates in bones index  
    - Whether the encoder model is loaded
    - Device being used (cuda/cpu)
    - Service version
    """
    if search_service is None:
        raise HTTPException(status_code=503, detail="Search service not initialized")
    
    return search_service.get_health_status()

@app.get("/", response_class=HTMLResponse)
async def root():
    """
    Serve the main frontend HTML page.
    """
    frontend_path = Path(__file__).parent.parent / "frontend" / "index.html"
    
    if not frontend_path.exists():
        raise HTTPException(status_code=404, detail="Frontend not found")
    
    try:
        with open(frontend_path, 'r', encoding='utf-8') as f:
            content = f.read()
        return HTMLResponse(content=content)
    except Exception as e:
        logger.error(f"Failed to serve frontend: {e}")
        raise HTTPException(status_code=500, detail="Failed to load frontend")

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Thinkerbell Search API")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind to")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload for development")
    
    args = parser.parse_args()
    
    logger.info(f"🚀 Starting Thinkerbell Search API on {args.host}:{args.port}")
    
    # Run server
    uvicorn.run(
        "service.search_api:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        access_log=True
    )
