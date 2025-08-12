#!/usr/bin/env python3
"""
Test client for Thinkerbell FAISS Service
==========================================

Demonstrates how to interact with the FastAPI service endpoints.
"""

import json
import requests
import time
from typing import Dict, Any


class ThinkerBellClient:
    """Client for interacting with Thinkerbell FAISS Service."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip('/')
    
    def health(self) -> Dict[str, Any]:
        """Get service health status."""
        response = requests.get(f"{self.base_url}/health")
        response.raise_for_status()
        return response.json()
    
    def embed(self, text: str) -> Dict[str, Any]:
        """Embed text and return vector."""
        payload = {"text": text}
        response = requests.post(
            f"{self.base_url}/embed",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        response.raise_for_status()
        return response.json()
    
    def search(self, text: str, k: int = 5, filters: Dict[str, str] = None, 
               ef_search: int = None) -> Dict[str, Any]:
        """Search for similar documents."""
        payload = {
            "text": text,
            "k": k
        }
        if filters:
            payload["filters"] = filters
        
        headers = {"Content-Type": "application/json"}
        if ef_search:
            headers["X-efSearch"] = str(ef_search)
        
        response = requests.post(
            f"{self.base_url}/search",
            json=payload,
            headers=headers
        )
        response.raise_for_status()
        return response.json()


def test_service():
    """Test the FAISS service endpoints."""
    
    client = ThinkerBellClient()
    
    print("🧪 Testing Thinkerbell FAISS Service")
    print("=" * 50)
    
    # Test health endpoint
    print("\n1. Testing health endpoint...")
    try:
        health = client.health()
        print(f"✅ Health Status: {health['status']}")
        print(f"   Model loaded: {health['model']['loaded']}")
        print(f"   Device: {health['model']['device']}")
        print(f"   Main index: {health['indices']['main']['vectors']} vectors")
        print(f"   BONES index: {health['indices']['bones']['templates']} templates")
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        return
    
    # Test embed endpoint
    print("\n2. Testing embed endpoint...")
    test_text = "Need influencer for Woolworths campaign. Budget is $21,938."
    
    try:
        start_time = time.time()
        embed_result = client.embed(test_text)
        embed_time = time.time() - start_time
        
        print(f"✅ Embedding generated")
        print(f"   Text: {test_text[:50]}...")
        print(f"   Vector dimension: {len(embed_result['vector'])}")
        print(f"   Device: {embed_result['device']}")
        print(f"   Server timing: {embed_result['timing']['embed_ms']:.2f}ms")
        print(f"   Client timing: {embed_time*1000:.2f}ms")
        
        # Show first few vector values
        vector = embed_result['vector']
        print(f"   First 5 values: {[f'{v:.4f}' for v in vector[:5]]}")
        
    except Exception as e:
        print(f"❌ Embedding failed: {e}")
        return
    
    # Test search endpoint
    print("\n3. Testing search endpoint...")
    search_queries = [
        {
            "text": "influencer campaign budget",
            "k": 3,
            "description": "Basic search"
        },
        {
            "text": "brand partnership agreement",
            "k": 5,
            "filters": {"template": "template_01_simple"},
            "description": "Filtered search"
        },
        {
            "text": "social media collaboration",
            "k": 3,
            "ef_search": 128,
            "description": "High-quality search"
        }
    ]
    
    for i, query in enumerate(search_queries):
        try:
            print(f"\n   3.{i+1} {query['description']}:")
            print(f"        Query: {query['text']}")
            
            start_time = time.time()
            search_result = client.search(
                text=query['text'],
                k=query['k'],
                filters=query.get('filters'),
                ef_search=query.get('ef_search')
            )
            search_time = time.time() - start_time
            
            print(f"        ✅ Found {len(search_result['hits'])} results")
            print(f"        Server timing: embed={search_result['timing']['embed_ms']:.1f}ms, search={search_result['timing']['search_ms']:.1f}ms")
            print(f"        Client timing: {search_time*1000:.2f}ms")
            print(f"        Used main index: {search_result['used']['main']}")
            print(f"        efSearch: {search_result['used']['efSearch']}")
            
            if search_result['used'].get('fallback'):
                print(f"        ⚠️  Used BONES fallback")
            
            # Show top results
            for j, hit in enumerate(search_result['hits'][:2]):
                print(f"        {j+1}. {hit['sample_id']} (score: {hit['score']:.4f}, template: {hit['template']})")
            
        except Exception as e:
            print(f"        ❌ Search failed: {e}")
    
    print("\n" + "=" * 50)
    print("🎉 Service test completed!")


def demo_curl_commands():
    """Print equivalent curl commands for testing."""
    
    print("\n🔧 Equivalent curl commands:")
    print("=" * 50)
    
    print("\n# Health check")
    print('curl "http://localhost:8000/health"')
    
    print("\n# Embed text")
    print('curl -X POST "http://localhost:8000/embed" \\')
    print('  -H "Content-Type: application/json" \\')
    print('  -d \'{"text": "Need influencer for campaign"}\'')
    
    print("\n# Basic search")
    print('curl -X POST "http://localhost:8000/search" \\')
    print('  -H "Content-Type: application/json" \\')
    print('  -d \'{"text": "influencer campaign", "k": 3}\'')
    
    print("\n# Filtered search with custom efSearch")
    print('curl -X POST "http://localhost:8000/search" \\')
    print('  -H "Content-Type: application/json" \\')
    print('  -H "X-efSearch: 128" \\')
    print('  -d \'{"text": "brand partnership", "k": 5, "filters": {"template": "template_01_simple"}}\'')
    
    print("\n# Start service")
    print('uvicorn faiss_service:app --host 0.0.0.0 --port 8000')
    print('# Or with auto-reload for development')
    print('uvicorn faiss_service:app --host 0.0.0.0 --port 8000 --reload')


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Test Thinkerbell FAISS Service")
    parser.add_argument("--url", default="http://localhost:8000", help="Service URL")
    parser.add_argument("--curl-only", action="store_true", help="Only show curl commands")
    
    args = parser.parse_args()
    
    if args.curl_only:
        demo_curl_commands()
    else:
        try:
            # Update client URL
            client = ThinkerBellClient(args.url)
            test_service()
        except requests.ConnectionError:
            print("❌ Cannot connect to service. Make sure it's running:")
            print("   uvicorn faiss_service:app --host 0.0.0.0 --port 8000")
        except Exception as e:
            print(f"❌ Test failed: {e}")
        finally:
            demo_curl_commands()
