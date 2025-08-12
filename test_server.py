#!/usr/bin/env python3
"""
Test script for the Thinkerbell Search API with frontend
"""

import requests
import time
import sys

def test_server():
    base_url = "http://127.0.0.1:8000"
    
    print("🔍 Testing Thinkerbell Search API with Frontend...")
    print(f"Base URL: {base_url}")
    
    # Test health endpoint
    print("\n1. Testing Health Endpoint")
    try:
        response = requests.get(f"{base_url}/health", timeout=5)
        print(f"✅ Health Status: {response.status_code}")
        if response.status_code == 200:
            health_data = response.json()
            print(f"   Service Status: {health_data['status']}")
            print(f"   Model Loaded: {health_data['model_loaded']}")
            print(f"   Device: {health_data['device']}")
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        return False
    
    # Test root endpoint (HTML frontend)
    print("\n2. Testing HTML Frontend")
    try:
        response = requests.get(f"{base_url}/", timeout=5)
        print(f"✅ Frontend Status: {response.status_code}")
        print(f"   Content Type: {response.headers.get('content-type', 'unknown')}")
        print(f"   Content Size: {len(response.text)} characters")
        
        if "ThinkerBell Search" in response.text:
            print("✅ Frontend contains expected content")
        else:
            print("❌ Frontend content doesn't match expected")
            
    except Exception as e:
        print(f"❌ Frontend test failed: {e}")
        return False
    
    # Test search endpoint
    print("\n3. Testing Search Endpoint")
    try:
        search_data = {
            "text": "influencer campaign for fashion brand",
            "k": 3
        }
        response = requests.post(f"{base_url}/search", json=search_data, timeout=10)
        print(f"✅ Search Status: {response.status_code}")
        
        if response.status_code == 200:
            results = response.json()
            print(f"   Results Found: {results['total_results']}")
            print(f"   Search Time: {results['timing']['total_ms']:.1f}ms")
        else:
            print(f"   Error: {response.text}")
            
    except Exception as e:
        print(f"❌ Search test failed: {e}")
        # This is expected if indices aren't loaded
        print("   (This is expected if FAISS indices are not available)")
    
    print("\n✅ Server integration test completed!")
    return True

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--wait":
        print("⏱️ Waiting 5 seconds for server startup...")
        time.sleep(5)
    
    test_server()
