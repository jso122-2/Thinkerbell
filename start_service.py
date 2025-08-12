#!/usr/bin/env python3
"""
Convenience script to start the Thinkerbell FAISS Service
"""

import argparse
import os
import sys
from pathlib import Path


def check_prerequisites():
    """Check if required files exist."""
    required_files = [
        "faiss_service.py",
        "config.toml"
    ]
    
    optional_files = [
        "models/thinkerbell-encoder-best/config.json",
        "faiss_indices/main.index",
        "faiss_indices/bones.index"
    ]
    
    print("🔍 Checking prerequisites...")
    
    # Check required files
    for file_path in required_files:
        if not os.path.exists(file_path):
            print(f"❌ Required file missing: {file_path}")
            return False
        print(f"✅ {file_path}")
    
    # Check optional files
    missing_optional = []
    for file_path in optional_files:
        if os.path.exists(file_path):
            print(f"✅ {file_path}")
        else:
            print(f"⚠️  {file_path} (optional, service will have limited functionality)")
            missing_optional.append(file_path)
    
    if missing_optional:
        print(f"\n💡 To create missing artifacts:")
        if any("models/" in f for f in missing_optional):
            print("   1. Run: python train_pipeline.py")
        if any("faiss_indices/" in f for f in missing_optional):
            print("   2. Run: python build_index_and_eval.py")
    
    return True


def main():
    parser = argparse.ArgumentParser(description="Start Thinkerbell FAISS Service")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind to")
    parser.add_argument("--config", default="config.toml", help="Configuration file")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload for development")
    parser.add_argument("--check-only", action="store_true", help="Only check prerequisites")
    parser.add_argument("--workers", type=int, default=1, help="Number of worker processes")
    
    args = parser.parse_args()
    
    # Check prerequisites
    if not check_prerequisites():
        sys.exit(1)
    
    if args.check_only:
        print("\n✅ Prerequisites check passed!")
        return
    
    # Import and start
    try:
        import uvicorn
    except ImportError:
        print("❌ uvicorn not installed. Run: pip install uvicorn[standard]")
        sys.exit(1)
    
    print(f"\n🚀 Starting Thinkerbell FAISS Service on {args.host}:{args.port}")
    print(f"   Config: {args.config}")
    print(f"   Reload: {args.reload}")
    print(f"   Workers: {args.workers}")
    print("\n📖 API Documentation will be available at:")
    print(f"   http://{args.host}:{args.port}/docs")
    print(f"   http://{args.host}:{args.port}/redoc")
    print("\n🧪 Test the service:")
    print(f"   python test_faiss_service.py --url http://{args.host}:{args.port}")
    print("\n" + "="*60)
    
    # Start the service
    uvicorn.run(
        "faiss_service:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        workers=args.workers if not args.reload else 1,
        access_log=True,
        log_level="info"
    )


if __name__ == "__main__":
    main()
