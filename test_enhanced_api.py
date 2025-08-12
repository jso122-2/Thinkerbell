#!/usr/bin/env python3
"""
Test script for the enhanced ThinkerBell API
Tests the new FAISS-based API service locally before Docker deployment
"""

import sys
import os
import subprocess
import time
import requests
import json
from pathlib import Path

def check_dependencies():
    """Check if required dependencies are available"""
    try:
        import fastapi
        import uvicorn
        import sentence_transformers
        import faiss
        import redis
        import numpy as np
        print("✅ All required dependencies available")
        return True
    except ImportError as e:
        print(f"❌ Missing dependency: {e}")
        print("Run: pip install -r clean_thinkerbell/requirements.txt")
        return False

def check_models():
    """Check if required model files exist"""
    model_paths = [
        "clean_thinkerbell/models/indices/main.index",
        "models/indices/main.index",
        "faiss_indices/main.index"
    ]
    
    for path in model_paths:
        if Path(path).exists():
            print(f"✅ Found FAISS index at: {path}")
            return True
    
    print("❌ No FAISS index found. Please ensure model files are available.")
    return False

def start_api_server():
    """Start the API server in a subprocess"""
    print("🚀 Starting ThinkerBell Enhanced API...")
    
    # Set environment variables for testing
    env = os.environ.copy()
    env.update({
        "FAISS_THREADS": "4",
        "MAX_BATCH_SIZE": "16", 
        "MODEL_CACHE_TTL": "1800",
        "EMBEDDING_CACHE_TTL": "900",
        "SEMANTIC_MODEL_NAME": "sentence-transformers/all-MiniLM-L6-v2"
    })
    
    # Start the server
    cmd = [
        sys.executable, "-m", "uvicorn",
        "clean_thinkerbell.api.main:app",
        "--host", "0.0.0.0",
        "--port", "8000",
        "--reload"
    ]
    
    try:
        process = subprocess.Popen(cmd, env=env)
        print(f"📡 API server started with PID: {process.pid}")
        print("🌐 Server should be available at: http://localhost:8000")
        
        # Wait a moment for startup
        time.sleep(3)
        
        return process
    except Exception as e:
        print(f"❌ Failed to start server: {e}")
        return None

def test_api_endpoints():
    """Test the API endpoints"""
    base_url = "http://localhost:8000"
    
    tests = [
        ("Health Check", "GET", "/health"),
        ("Root Page", "GET", "/"),
        ("Stats", "GET", "/api/stats"),
    ]
    
    print("\n🧪 Testing API endpoints...")
    
    for test_name, method, endpoint in tests:
        try:
            url = f"{base_url}{endpoint}"
            if method == "GET":
                response = requests.get(url, timeout=10)
            else:
                response = requests.post(url, timeout=10)
            
            if response.status_code == 200:
                print(f"✅ {test_name}: {response.status_code}")
                if "json" in response.headers.get("content-type", ""):
                    data = response.json()
                    if "status" in data:
                        print(f"   Status: {data['status']}")
            else:
                print(f"⚠️ {test_name}: {response.status_code}")
                
        except requests.exceptions.RequestException as e:
            print(f"❌ {test_name}: Connection failed - {e}")
    
    # Test search endpoint if models are available
    try:
        search_data = {"text": "This is a test document for template matching"}
        response = requests.post(
            f"{base_url}/api/search",
            params=search_data,
            timeout=15
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Search Test: Found {len(result.get('matches', []))} matches")
            print(f"   Cache Hit: {result.get('cache_hit', False)}")
            print(f"   Total Time: {result.get('total_time_ms', 0):.2f}ms")
        else:
            print(f"⚠️ Search Test: {response.status_code}")
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Search Test: {e}")

def main():
    """Main test function"""
    print("🧠✨ ThinkerBell Enhanced API Test")
    print("=" * 50)
    
    # Check prerequisites
    if not check_dependencies():
        return False
    
    if not check_models():
        print("⚠️ Continuing without models - some features may not work")
    
    # Start server
    server_process = start_api_server()
    if not server_process:
        return False
    
    try:
        # Wait for server to fully start
        print("⏳ Waiting for server to initialize...")
        time.sleep(5)
        
        # Test endpoints
        test_api_endpoints()
        
        print("\n✅ Testing complete!")
        print("🌐 You can now access the API at: http://localhost:8000")
        print("📚 API Documentation: http://localhost:8000/docs")
        print("\nPress Ctrl+C to stop the server...")
        
        # Keep server running
        server_process.wait()
        
    except KeyboardInterrupt:
        print("\n🛑 Stopping server...")
        server_process.terminate()
        server_process.wait()
        print("👋 Server stopped")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

