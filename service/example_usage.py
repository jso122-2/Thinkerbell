#!/usr/bin/env python3
"""
Example usage of Thinkerbell Search API
=======================================

This script demonstrates how to use the Thinkerbell Search API service
programmatically with Python requests.
"""

import json
import requests
import time
from typing import Dict, Any


class ThinkerbellSearchClient:
    """Simple client for the Thinkerbell Search API."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip('/')
        
    def health_check(self) -> Dict[str, Any]:
        """Check service health."""
        response = requests.get(f"{self.base_url}/health")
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


def main():
    """Main example function."""
    print("🔍 Thinkerbell Search API Example")
    print("=" * 50)
    
    # Initialize client
    client = ThinkerbellSearchClient()
    
    # Health check
    print("\n1. Health Check")
    print("-" * 20)
    try:
        health = client.health_check()
        print(f"✅ Service Status: {health['status']}")
        print(f"📊 Main Index Size: {health['main_index_size']} vectors")
        print(f"🦴 Bones Index Size: {health['bones_index_size']} templates")
        print(f"🧠 Model Loaded: {health['model_loaded']}")
        print(f"💻 Device: {health['device']}")
        print(f"📦 Version: {health['version']}")
    except requests.exceptions.RequestException as e:
        print(f"❌ Health check failed: {e}")
        print("💡 Make sure the service is running:")
        print("   uvicorn service.search_api:app --port 8000")
        return
    
    # Example searches
    print("\n2. Example Searches")
    print("-" * 20)
    
    example_queries = [
        "influencer campaign for fashion brand",
        "professional brand partnership agreement",
        "social media content creation contract",
        "enterprise marketing collaboration",
        "simple Instagram post requirements"
    ]
    
    for i, query in enumerate(example_queries, 1):
        print(f"\n🔍 Query {i}: \"{query}\"")
        
        try:
            start_time = time.time()
            results = client.search(text=query, k=3)
            search_time = (time.time() - start_time) * 1000
            
            print(f"⏱️  Total time: {search_time:.1f}ms (API: {results['timing']['total_ms']:.1f}ms)")
            print(f"🎯 Found {results['total_results']} results")
            print(f"🔧 Used efSearch: {results['used']['efSearch']}")
            print(f"🔄 Fallback used: {results['used']['fallback']}")
            
            for j, hit in enumerate(results['hits'], 1):
                print(f"   {j}. {hit['template']} (score: {hit['score']:.4f})")
                print(f"      Sample: {hit['sample_id']}")
            
        except requests.exceptions.RequestException as e:
            print(f"❌ Search failed: {e}")
    
    # Example with filters
    print("\n3. Search with Filters")
    print("-" * 25)
    
    try:
        filtered_results = client.search(
            text="brand collaboration",
            k=5,
            filters={"template": "template_01_simple"}  # Example filter
        )
        
        print(f"🎯 Filtered search found {filtered_results['total_results']} results")
        for hit in filtered_results['hits']:
            print(f"   • {hit['template']} - {hit['sample_id']} (score: {hit['score']:.4f})")
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Filtered search failed: {e}")
    
    # Example with custom efSearch
    print("\n4. Search with Custom efSearch")
    print("-" * 32)
    
    try:
        # Test with higher efSearch for potentially better accuracy
        high_accuracy_results = client.search(
            text="influencer partnership",
            k=3,
            ef_search=128
        )
        
        print(f"🎯 High-accuracy search (efSearch=128)")
        print(f"⏱️  Timing: {high_accuracy_results['timing']['total_ms']:.1f}ms")
        for hit in high_accuracy_results['hits']:
            print(f"   • {hit['template']} (score: {hit['score']:.4f})")
            
    except requests.exceptions.RequestException as e:
        print(f"❌ High-accuracy search failed: {e}")
    
    print("\n✅ Example completed!")
    print("\n💡 Try the interactive API docs at: http://localhost:8000/docs")


if __name__ == "__main__":
    main()
