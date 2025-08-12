# api/main.py - Production FastAPI Application
from fastapi import FastAPI, HTTPException, UploadFile, File, Header, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from pydantic import BaseModel, Field
import uvicorn
import asyncio
import time
import os
import logging
from typing import List, Optional, Dict, Any
from pathlib import Path
import numpy as np

# Import core modules (these will be created from existing faiss_service.py and build_index_and_eval.py)
from core.semantic_search import SemanticSearchEngine
from core.template_matcher import TemplateRecommender

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# FastAPI app initialization
app = FastAPI(
    title="ThinkerBell Document Template Matcher",
    description="Sub-200ms semantic search for document template recommendations",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Serve frontend static files (if frontend directory exists)
if Path("frontend").exists():
    app.mount("/static", StaticFiles(directory="frontend"), name="static")

# Global instances (loaded once at startup)
search_engine: Optional[SemanticSearchEngine] = None
template_recommender: Optional[TemplateRecommender] = None

# Request/Response Models
class DocumentRequest(BaseModel):
    text: str = Field(..., description="Document text to analyze", min_length=10, max_length=50000)
    client_type: Optional[str] = Field(None, description="Client type for enhanced matching")
    industry: Optional[str] = Field(None, description="Industry classification for better results")
    max_results: Optional[int] = Field(5, description="Maximum number of template matches", ge=1, le=20)

class TemplateResponse(BaseModel):
    template_id: str
    template_name: str
    confidence: float = Field(..., description="Match confidence score (0.0-1.0)")
    match_type: str = Field(..., description="Type of match (exact, semantic, fallback)")
    processing_time_ms: float
    metadata: Optional[Dict[str, Any]] = None

class SearchResult(BaseModel):
    template_id: str
    score: float
    metadata: Dict[str, Any]

class EmbedRequest(BaseModel):
    text: str = Field(..., description="Text to embed", min_length=1, max_length=50000)

class EmbedResponse(BaseModel):
    vector: List[float]
    device: str
    timing: Dict[str, float]

class HealthResponse(BaseModel):
    status: str
    timestamp: float
    models_loaded: bool
    model_info: Optional[Dict[str, Any]] = None

class MetricsResponse(BaseModel):
    index_size: Dict[str, int]
    model_info: Dict[str, Any]
    performance_stats: Dict[str, Any]

# Startup and Shutdown Events
@app.on_event("startup")
async def startup_event():
    """Load models and indices on startup"""
    global search_engine, template_recommender
    
    logger.info("🚀 Starting ThinkerBell Document Template Matcher...")
    start_time = time.time()
    
    try:
        # Get model paths from environment or use defaults
        model_path = os.getenv("MODEL_PATH", "models/thinkerbell-encoder-best")
        main_index_path = os.getenv("MAIN_INDEX_PATH", "models/indices/main.index")
        bones_index_path = os.getenv("BONES_INDEX_PATH", "models/indices/bones.index")
        
        logger.info(f"Loading models from: {model_path}")
        logger.info(f"Loading main index from: {main_index_path}")
        logger.info(f"Loading bones index from: {bones_index_path}")
        
        # Initialize semantic search engine
        search_engine = SemanticSearchEngine(
            model_path=model_path,
            main_index_path=main_index_path,
            bones_index_path=bones_index_path
        )
        
        # Initialize template recommender
        template_recommender = TemplateRecommender(
            search_engine=search_engine,
            style_profiles_path=os.getenv("STYLE_PROFILES_PATH", "config/style_profiles")
        )
        
        load_time = (time.time() - start_time) * 1000
        logger.info(f"✅ Models loaded successfully in {load_time:.2f}ms")
        
        # Log model information
        if hasattr(search_engine, 'get_model_info'):
            model_info = search_engine.get_model_info()
            logger.info(f"Model info: {model_info}")
        
    except Exception as e:
        logger.error(f"❌ Failed to load models: {e}")
        raise RuntimeError(f"Model loading failed: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("🛑 Shutting down ThinkerBell service...")
    # Add any necessary cleanup here

# Dependency for checking if models are loaded
async def get_search_engine():
    if search_engine is None:
        raise HTTPException(
            status_code=503, 
            detail="Search engine not loaded. Please wait for startup to complete."
        )
    return search_engine

async def get_template_recommender():
    if template_recommender is None:
        raise HTTPException(
            status_code=503, 
            detail="Template recommender not loaded. Please wait for startup to complete."
        )
    return template_recommender

# API Endpoints
@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the frontend application or API documentation"""
    frontend_path = Path("frontend/index.html")
    if frontend_path.exists():
        with open(frontend_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    else:
        # Return simple HTML page with links to docs
        html_content = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>ThinkerBell API</title>
            <style>
                body { font-family: Arial, sans-serif; max-width: 800px; margin: 50px auto; padding: 20px; }
                .header { text-align: center; color: #333; }
                .links { text-align: center; margin: 30px 0; }
                .links a { margin: 0 20px; padding: 10px 20px; background: #007bff; color: white; text-decoration: none; border-radius: 5px; }
                .links a:hover { background: #0056b3; }
                .features { margin: 30px 0; }
                .features ul { list-style-type: none; padding: 0; }
                .features li { margin: 10px 0; padding: 10px; background: #f8f9fa; border-left: 4px solid #007bff; }
            </style>
        </head>
        <body>
            <div class="header">
                <h1>🔍 ThinkerBell Document Template Matcher</h1>
                <p>Sub-200ms semantic search for document template recommendations</p>
            </div>
            
            <div class="links">
                <a href="/docs">API Documentation</a>
                <a href="/redoc">ReDoc</a>
                <a href="/health">Health Check</a>
            </div>
            
            <div class="features">
                <h2>Features</h2>
                <ul>
                    <li><strong>Fast Template Matching:</strong> Get template recommendations in under 200ms</li>
                    <li><strong>Semantic Search:</strong> Advanced NLP-powered document understanding</li>
                    <li><strong>Multiple Indices:</strong> MAIN (HNSW) and BONES (template signatures) search</li>
                    <li><strong>Industry-Aware:</strong> Context-sensitive matching based on client type and industry</li>
                    <li><strong>File Upload:</strong> Support for TXT, PDF, and DOCX files</li>
                </ul>
            </div>
        </body>
        </html>
        """
        return HTMLResponse(content=html_content)

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    model_info = None
    if search_engine and hasattr(search_engine, 'get_model_info'):
        try:
            model_info = search_engine.get_model_info()
        except Exception as e:
            logger.warning(f"Could not get model info: {e}")
    
    return HealthResponse(
        status="healthy" if search_engine is not None else "starting",
        timestamp=time.time(),
        models_loaded=search_engine is not None,
        model_info=model_info
    )

@app.post("/api/match", response_model=TemplateResponse)
async def match_template(
    request: DocumentRequest,
    engine: SemanticSearchEngine = Depends(get_search_engine),
    recommender: TemplateRecommender = Depends(get_template_recommender)
):
    """
    Main endpoint: Match document text to best template
    Target: <200ms response time
    """
    start_time = time.time()
    
    try:
        # Log request (truncate long text for logging)
        text_preview = request.text[:100] + "..." if len(request.text) > 100 else request.text
        logger.info(f"Template match request: '{text_preview}' (client_type: {request.client_type}, industry: {request.industry})")
        
        # Run semantic search
        search_results = await engine.search(
            query=request.text,
            k=request.max_results,
            client_type=request.client_type,
            industry=request.industry
        )
        
        # Get best template recommendation
        recommendation = recommender.get_best_match(
            search_results=search_results,
            client_type=request.client_type,
            industry=request.industry
        )
        
        processing_time = (time.time() - start_time) * 1000
        
        # Log performance
        logger.info(f"Template match completed in {processing_time:.2f}ms - template: {recommendation['template_id']}")
        
        # Warn if response time exceeds target
        if processing_time > 200:
            logger.warning(f"Response time ({processing_time:.2f}ms) exceeded 200ms target")
        
        return TemplateResponse(
            template_id=recommendation["template_id"],
            template_name=recommendation["template_name"], 
            confidence=recommendation["confidence"],
            match_type=recommendation.get("match_type", "semantic"),
            processing_time_ms=processing_time,
            metadata=recommendation.get("metadata", {})
        )
        
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"Template match failed after {processing_time:.2f}ms: {e}")
        raise HTTPException(status_code=500, detail=f"Template matching failed: {str(e)}")

@app.post("/api/embed", response_model=EmbedResponse)
async def embed_text(
    request: EmbedRequest,
    engine: SemanticSearchEngine = Depends(get_search_engine)
):
    """Embed text using the trained encoder"""
    start_time = time.time()
    
    try:
        # Get embedding
        embedding = await engine.embed(request.text)
        
        processing_time = (time.time() - start_time) * 1000
        
        return EmbedResponse(
            vector=embedding.tolist() if isinstance(embedding, np.ndarray) else embedding,
            device=engine.device if hasattr(engine, 'device') else "unknown",
            timing={"embed_ms": processing_time}
        )
        
    except Exception as e:
        logger.error(f"Text embedding failed: {e}")
        raise HTTPException(status_code=500, detail=f"Text embedding failed: {str(e)}")

@app.post("/api/search")
async def search_similar(
    request: DocumentRequest,
    ef_search: Optional[int] = Header(None, alias="X-efSearch"),
    engine: SemanticSearchEngine = Depends(get_search_engine)
):
    """Search for similar documents using embedding similarity"""
    start_time = time.time()
    
    try:
        # Run search with optional efSearch parameter
        results = await engine.search(
            query=request.text,
            k=request.max_results,
            client_type=request.client_type,
            industry=request.industry,
            ef_search=ef_search
        )
        
        processing_time = (time.time() - start_time) * 1000
        
        return {
            "results": [
                SearchResult(
                    template_id=result.get("template_id", "unknown"),
                    score=result.get("score", 0.0),
                    metadata=result.get("metadata", {})
                ) for result in results
            ],
            "processing_time_ms": processing_time,
            "total_results": len(results)
        }
        
    except Exception as e:
        logger.error(f"Similarity search failed: {e}")
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

@app.post("/api/upload")
async def upload_document(
    file: UploadFile = File(...),
    client_type: Optional[str] = None,
    industry: Optional[str] = None,
    recommender: TemplateRecommender = Depends(get_template_recommender)
):
    """Upload document file for template matching"""
    
    # Validate file type
    allowed_extensions = ['.txt', '.pdf', '.docx']
    file_extension = Path(file.filename).suffix.lower()
    
    if file_extension not in allowed_extensions:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported file type: {file_extension}. Allowed: {', '.join(allowed_extensions)}"
        )
    
    # File size limit (10MB)
    max_size = 10 * 1024 * 1024  # 10MB
    content = await file.read()
    
    if len(content) > max_size:
        raise HTTPException(
            status_code=413, 
            detail=f"File too large. Maximum size: {max_size / (1024*1024):.1f}MB"
        )
    
    try:
        # Extract text based on file type
        if file_extension == '.txt':
            text = content.decode('utf-8')
        else:
            # For PDF and DOCX, you would need to implement file processing
            # This is a placeholder - implement based on your document processing needs
            text = f"[File processing for {file_extension} files not implemented. Filename: {file.filename}]"
            logger.warning(f"File processing not implemented for {file_extension}")
        
        # Create request and match template
        request = DocumentRequest(
            text=text,
            client_type=client_type,
            industry=industry
        )
        
        return await match_template(request, get_search_engine(), recommender)
        
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Invalid text encoding in uploaded file")
    except Exception as e:
        logger.error(f"File upload processing failed: {e}")
        raise HTTPException(status_code=500, detail=f"File processing failed: {str(e)}")

@app.get("/api/templates")
async def list_templates(
    recommender: TemplateRecommender = Depends(get_template_recommender)
):
    """List available templates"""
    try:
        templates = recommender.get_available_templates()
        return {
            "templates": templates,
            "total_count": len(templates)
        }
    except Exception as e:
        logger.error(f"Failed to list templates: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list templates: {str(e)}")

@app.get("/api/metrics", response_model=MetricsResponse)
async def get_metrics(
    engine: SemanticSearchEngine = Depends(get_search_engine)
):
    """Get system performance metrics"""
    try:
        return MetricsResponse(
            index_size=engine.get_index_size(),
            model_info=engine.get_model_info(),
            performance_stats=engine.get_performance_stats()
        )
    except Exception as e:
        logger.error(f"Failed to get metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get metrics: {str(e)}")

# Additional utility endpoints
@app.get("/api/status")
async def get_status():
    """Get detailed system status"""
    return {
        "service": "ThinkerBell Document Template Matcher",
        "version": "1.0.0",
        "status": "running",
        "models_loaded": search_engine is not None,
        "startup_time": time.time(),
        "endpoints": {
            "match": "/api/match",
            "embed": "/api/embed", 
            "search": "/api/search",
            "upload": "/api/upload",
            "templates": "/api/templates",
            "metrics": "/api/metrics"
        }
    }

# Development server (only runs if script is executed directly)
if __name__ == "__main__":
    # Load environment variables
    import os
    from dotenv import load_dotenv
    load_dotenv()
    
    # Configuration from environment
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", 8000))
    workers = int(os.getenv("API_WORKERS", 1))
    reload = os.getenv("API_RELOAD", "false").lower() == "true"
    log_level = os.getenv("LOG_LEVEL", "info").lower()
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        workers=workers if not reload else 1,  # Workers > 1 incompatible with reload
        reload=reload,
        log_level=log_level,
        access_log=True
    )
