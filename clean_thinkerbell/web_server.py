#!/usr/bin/env python3
"""
Thinkerbell Document Generator Web Server
FastAPI server with semantic search and document generation capabilities.
"""

import os
import json
import logging
import asyncio
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, BackgroundTasks, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class HealthResponse(BaseModel):
    status: str
    main_index_size: int = 0
    bones_index_size: int = 0
    device: str = "cpu"
    ml_available: bool = False
    timestamp: str

class SearchRequest(BaseModel):
    text: str = Field(..., description="Search query text")
    k: int = Field(5, ge=1, le=100, description="Number of results to return")
    filters: Optional[Dict[str, Any]] = None

class SearchResult(BaseModel):
    sample_id: str
    template: str
    score: float
    path: str
    metadata: Dict[str, Any]

class SearchResponse(BaseModel):
    hits: List[SearchResult]
    total_results: int
    timing: Dict[str, float]
    used: Dict[str, Any]

class DocumentGenerationRequest(BaseModel):
    client: str = Field(..., description="Client name")
    brand: str = Field(..., description="Brand name")
    campaign: str = Field(..., description="Campaign name")
    fee: str = Field(..., description="Fee amount")
    deliverables: List[str] = Field(..., description="List of deliverables")
    exclusivity_period: str = Field(..., description="Exclusivity period")
    usage_term: str = Field(..., description="Usage term")
    engagement_term: str = Field(..., description="Engagement term")
    territory: str = Field(..., description="Territory")
    payment_terms: str = Field("Net 30", description="Payment terms")
    invoice_requirements: str = Field("Tax invoice on completion", description="Invoice requirements")
    preamble: str = Field(..., description="Business context paragraph")
    document_type: str = Field("INFLUENCER_AGREEMENT", description="Document type")

class DocumentGenerationResponse(BaseModel):
    id: str
    template: Dict[str, Any]
    files: Dict[str, Optional[str]]
    preview_html: str
    style_profile: Dict[str, Any]

# Initialize FastAPI app
app = FastAPI(
    title="Thinkerbell Document Generator API",
    description="🎭 Semantic search and document generation for contracts",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "http://localhost:5173", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global components
semantic_brain = None
template_index = None
document_generator = None

@app.on_event("startup")
async def startup_event():
    """Initialize components on startup"""
    global semantic_brain, template_index, document_generator
    
    logger.info("🚀 Starting Thinkerbell Document Generator...")
    
    try:
        # Try to load existing FAISS components
        from api.document_generator import DocumentGenerator
        document_generator = DocumentGenerator()
        await document_generator.initialize()
        logger.info("✅ Document generator ready")
    except Exception as e:
        logger.warning(f"⚠️ Document generator initialization failed: {e}")
        logger.info("📄 Server ready with basic functionality")

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    global document_generator
    
    main_size = 0
    bones_size = 0
    ml_available = False
    
    if document_generator:
        try:
            health_data = document_generator.get_health()
            main_size = health_data.get("main_index_size", 0)
            bones_size = health_data.get("bones_index_size", 0)
            ml_available = health_data.get("ml_available", False)
        except Exception as e:
            logger.warning(f"Health check failed: {e}")
    
    return HealthResponse(
        status="ok" if document_generator else "degraded",
        main_index_size=main_size,
        bones_index_size=bones_size,
        device="cpu",
        ml_available=ml_available,
        timestamp=datetime.now().isoformat()
    )

@app.post("/search", response_model=SearchResponse)
async def search_templates(request: SearchRequest):
    """Search templates using semantic similarity"""
    global document_generator
    
    if not document_generator:
        raise HTTPException(
            status_code=503, 
            detail="Template index not ready. Please check server logs."
        )
    
    try:
        logger.info(f"Searching for: {request.text[:100]}...")
        
        start_time = datetime.now()
        results = await document_generator.search_templates(
            query_text=request.text,
            k=request.k,
            filters=request.filters
        )
        end_time = datetime.now()
        
        search_time = (end_time - start_time).total_seconds() * 1000
        
        return SearchResponse(
            hits=[
                SearchResult(
                    sample_id=hit.get("sample_id", "unknown"),
                    template=hit.get("template", "unknown"),
                    score=hit.get("score", 0.0),
                    path=hit.get("path", ""),
                    metadata=hit.get("metadata", {})
                ) for hit in results
            ],
            total_results=len(results),
            timing={"total_ms": search_time},
            used={"efSearch": 64, "fallback": len(results) == 0}
        )
        
    except Exception as e:
        logger.error(f"Search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/generate_document", response_model=DocumentGenerationResponse)
async def generate_document(request: DocumentGenerationRequest):
    """Generate a contract document based on form data"""
    global document_generator
    
    if not document_generator:
        raise HTTPException(
            status_code=503,
            detail="Document generator not ready. Please check server logs."
        )
    
    try:
        logger.info(f"Generating document for {request.client} - {request.brand}")
        
        # Generate the document
        result = await document_generator.generate_document(request.dict())
        
        return DocumentGenerationResponse(**result)
        
    except Exception as e:
        logger.error(f"Document generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/generated/{filename}")
async def serve_generated_file(filename: str):
    """Serve generated document files"""
    artifacts_dir = Path("artifacts/generated")
    file_path = artifacts_dir / filename
    
    # Security check - ensure file is within artifacts directory
    if not file_path.resolve().is_relative_to(artifacts_dir.resolve()):
        raise HTTPException(status_code=403, detail="Access denied")
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    # Determine media type
    if filename.endswith('.docx'):
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif filename.endswith('.pdf'):
        media_type = "application/pdf"
    else:
        media_type = "application/octet-stream"
    
    return FileResponse(
        path=file_path,
        media_type=media_type,
        filename=filename
    )

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "service": "Thinkerbell Document Generator",
        "version": "1.0.0",
        "description": "🎭 Semantic search and document generation",
        "endpoints": {
            "/health": "Health check and system status",
            "/search": "Semantic template search",
            "/generate_document": "Generate contract documents",
            "/generated/{file}": "Download generated files",
            "/docs": "Interactive API documentation"
        },
        "status": "ready",
        "features": {
            "semantic_search": document_generator is not None,
            "document_generation": document_generator is not None,
            "template_matching": document_generator is not None
        }
    }

def main(port: int = 8000, host: str = "0.0.0.0"):
    """Run the server"""
    logger.info("🎭 Thinkerbell Document Generator Server")
    logger.info(f"📡 Starting on http://{host}:{port}")
    
    # Create artifacts directory
    artifacts_dir = Path("artifacts/generated")
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    
    uvicorn.run(
        "web_server:app",
        host=host,
        port=port,
        reload=True,
        log_level="info"
    )

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Thinkerbell Document Generator Server")
    parser.add_argument("--port", type=int, default=8000, help="Port to run on")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host to run on")
    args = parser.parse_args()
    
    main(port=args.port, host=args.host)
