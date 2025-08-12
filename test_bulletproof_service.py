#!/usr/bin/env python3
"""
Bulletproof FAISS Service Test Suite
===================================

Comprehensive testing for the bulletproof FAISS service with confidence gates.
"""

import asyncio
import json
import time
from typing import Dict, List
import requests
import numpy as np

class BulletproofServiceTester:
    """Test suite for bulletproof FAISS service."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.test_results = []
    
    def test_enhanced_search(self):
        """Test enhanced search with confidence gates."""
        print("🧪 Testing Enhanced Search with Confidence Gates...")
        
        test_cases = [
            {
                "name": "High Confidence - Simple Fashion",
                "text": "Simple influencer post for fashion brand collaboration",
                "expected_decision": "commit",
                "expected_confidence_range": (0.7, 1.0)
            },
            {
                "name": "Medium Confidence - Professional Agreement", 
                "text": "Professional brand partnership agreement with deliverables and timeline",
                "expected_decision": "commit",
                "expected_confidence_range": (0.6, 0.9)
            },
            {
                "name": "Low Confidence - Ambiguous Content",
                "text": "Random technical documentation about API endpoints",
                "expected_decision": "abstain_fallback",
                "expected_confidence_range": (0.0, 0.6)
            },
            {
                "name": "OOD Content - Medical Text",
                "text": "Medical diagnosis and treatment recommendations for patient care",
                "expected_decision": "ood_fallback",
                "expected_confidence_range": (0.0, 1.0)
            }
        ]
        
        for test_case in test_cases:
            print(f"  📋 {test_case['name']}")
            
            payload = {
                "text": test_case["text"],
                "k": 3,
                "return_confidence": True,
                "enable_fallback": True
            }
            
            try:
                response = requests.post(f"{self.base_url}/enhanced-search", json=payload)
                
                if response.status_code == 200:
                    data = response.json()
                    
                    # Check decision
                    actual_decision = data["decision"]
                    expected_decision = test_case["expected_decision"]
                    decision_match = actual_decision == expected_decision
                    
                    # Check confidence range
                    confidence = data["confidence"]
                    conf_min, conf_max = test_case["expected_confidence_range"]
                    confidence_in_range = conf_min <= confidence <= conf_max
                    
                    # Check response completeness
                    has_metrics = "metrics" in data
                    has_probabilities = "probabilities" in data
                    has_neighbors = "neighbors" in data
                    
                    result = {
                        "test": test_case["name"],
                        "success": decision_match and confidence_in_range and has_metrics,
                        "details": {
                            "decision": f"{actual_decision} (expected: {expected_decision})",
                            "confidence": f"{confidence:.3f} (range: {conf_min}-{conf_max})",
                            "processing_time_ms": data["metrics"]["processing_time_ms"],
                            "entropy": data["metrics"]["entropy"],
                            "margin": data["metrics"]["margin"],
                            "mahalanobis_distance": data["metrics"]["mahalanobis_distance"]
                        }
                    }
                    
                    status = "✅ PASS" if result["success"] else "❌ FAIL"
                    print(f"    {status} - Decision: {actual_decision}, Confidence: {confidence:.3f}")
                    print(f"         Processing: {data['metrics']['processing_time_ms']:.1f}ms")
                    
                else:
                    result = {
                        "test": test_case["name"],
                        "success": False,
                        "details": f"HTTP {response.status_code}: {response.text}"
                    }
                    print(f"    ❌ FAIL - HTTP {response.status_code}")
                
                self.test_results.append(result)
                
            except Exception as e:
                result = {
                    "test": test_case["name"],
                    "success": False,
                    "details": f"Exception: {str(e)}"
                }
                print(f"    ❌ FAIL - Exception: {e}")
                self.test_results.append(result)
        
        print()
    
    def test_performance_gates(self):
        """Test performance against target gates."""
        print("🎯 Testing Performance Gates...")
        
        # Run multiple requests to get latency statistics
        test_queries = [
            "Influencer collaboration for fashion brand",
            "Brand partnership agreement with social media deliverables", 
            "Professional marketing campaign with performance metrics",
            "Enterprise level brand ambassador contract",
            "Simple social media post collaboration"
        ] * 20  # 100 total requests
        
        latencies = []
        commit_count = 0
        abstention_count = 0
        ood_count = 0
        
        print(f"  📊 Running {len(test_queries)} performance test queries...")
        
        for i, query in enumerate(test_queries):
            start_time = time.time()
            
            try:
                response = requests.post(f"{self.base_url}/enhanced-search", json={
                    "text": query,
                    "k": 5,
                    "return_confidence": True,
                    "enable_fallback": True
                })
                
                if response.status_code == 200:
                    data = response.json()
                    latency = (time.time() - start_time) * 1000
                    latencies.append(latency)
                    
                    # Count decisions
                    decision = data["decision"]
                    if decision == "commit":
                        commit_count += 1
                    elif decision == "abstain_fallback":
                        abstention_count += 1
                    elif decision == "ood_fallback":
                        ood_count += 1
                
            except Exception as e:
                print(f"    ❌ Request {i+1} failed: {e}")
        
        # Calculate statistics
        if latencies:
            mean_latency = np.mean(latencies)
            p95_latency = np.percentile(latencies, 95)
            p99_latency = np.percentile(latencies, 99)
            
            total_requests = len(latencies)
            commit_rate = commit_count / total_requests
            abstention_rate = abstention_count / total_requests
            
            # Check against target gates
            gates = {
                "p95_latency_ms": {"target": 200.0, "actual": p95_latency, "pass": p95_latency <= 200.0},
                "commit_rate": {"target": 0.85, "actual": commit_rate, "pass": commit_rate >= 0.85},
                "abstention_rate": {"target": 0.15, "actual": abstention_rate, "pass": abstention_rate <= 0.15}
            }
            
            print(f"  📈 Performance Results:")
            print(f"    Mean Latency: {mean_latency:.1f}ms")
            print(f"    P95 Latency: {p95_latency:.1f}ms ({'✅' if gates['p95_latency_ms']['pass'] else '❌'} <= 200ms)")
            print(f"    P99 Latency: {p99_latency:.1f}ms")
            print(f"    Commit Rate: {commit_rate:.1%} ({'✅' if gates['commit_rate']['pass'] else '❌'} >= 85%)")
            print(f"    Abstention Rate: {abstention_rate:.1%} ({'✅' if gates['abstention_rate']['pass'] else '❌'} <= 15%)")
            
            # Overall gate status
            all_gates_pass = all(gate["pass"] for gate in gates.values())
            gate_status = "✅ ALL GATES PASS" if all_gates_pass else "❌ SOME GATES FAIL"
            print(f"  🎯 {gate_status}")
            
            self.test_results.append({
                "test": "Performance Gates",
                "success": all_gates_pass,
                "details": gates
            })
        
        print()
    
    def test_canary_health(self):
        """Test canary health monitoring."""
        print("🐤 Testing Canary Health Monitoring...")
        
        try:
            response = requests.get(f"{self.base_url}/health-enhanced")
            
            if response.status_code == 200:
                data = response.json()
                
                canaries = data.get("canaries", [])
                if canaries:
                    canary_pass_rate = sum(1 for c in canaries if c["success"]) / len(canaries)
                    
                    print(f"  📊 Canary Results ({len(canaries)} tests):")
                    for canary in canaries:
                        status = "✅" if canary["success"] else "❌"
                        print(f"    {status} {canary['query_id']}: {canary['actual_template']} (confidence: {canary['confidence']:.3f})")
                    
                    print(f"  🎯 Canary Pass Rate: {canary_pass_rate:.1%}")
                    
                    # Performance metrics
                    performance = data.get("performance", {})
                    if performance:
                        latency = performance.get("latency", {})
                        rates = performance.get("rates", {})
                        
                        print(f"  📈 Service Performance:")
                        print(f"    P95 Latency: {latency.get('p95_ms', 0):.1f}ms")
                        print(f"    Commit Rate: {rates.get('commit_rate', 0):.1%}")
                        print(f"    Abstention Rate: {rates.get('abstention_rate', 0):.1%}")
                        print(f"    Total Requests: {performance.get('counts', {}).get('total_requests', 0)}")
                    
                    self.test_results.append({
                        "test": "Canary Health",
                        "success": canary_pass_rate >= 0.8,
                        "details": {
                            "canary_pass_rate": canary_pass_rate,
                            "canaries": canaries,
                            "performance": performance
                        }
                    })
                    
                    print(f"  {'✅ PASS' if canary_pass_rate >= 0.8 else '❌ FAIL'} - Pass Rate: {canary_pass_rate:.1%}")
                else:
                    print("  ❌ No canary results found")
            else:
                print(f"  ❌ Health check failed: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"  ❌ Canary test failed: {e}")
        
        print()
    
    def test_backward_compatibility(self):
        """Test backward compatibility with original API."""
        print("🔄 Testing Backward Compatibility...")
        
        # Test original embed endpoint
        try:
            response = requests.post(f"{self.base_url}/embed", json={
                "text": "Test embedding text"
            })
            
            if response.status_code == 200:
                data = response.json()
                has_vector = "vector" in data and len(data["vector"]) == 384
                has_timing = "timing" in data
                print(f"  ✅ /embed endpoint: Vector dim {len(data['vector']) if 'vector' in data else 0}")
            else:
                print(f"  ❌ /embed endpoint failed: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"  ❌ /embed test failed: {e}")
        
        # Test original search endpoint
        try:
            response = requests.post(f"{self.base_url}/search", json={
                "text": "Fashion influencer collaboration",
                "k": 3
            })
            
            if response.status_code == 200:
                data = response.json()
                has_hits = "hits" in data
                has_timing = "timing" in data
                has_used = "used" in data
                print(f"  ✅ /search endpoint: {len(data.get('hits', []))} results")
            else:
                print(f"  ❌ /search endpoint failed: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"  ❌ /search test failed: {e}")
        
        # Test original health endpoint
        try:
            response = requests.get(f"{self.base_url}/health")
            
            if response.status_code == 200:
                data = response.json()
                status = data.get("status", "unknown")
                print(f"  ✅ /health endpoint: {status}")
            else:
                print(f"  ❌ /health endpoint failed: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"  ❌ /health test failed: {e}")
        
        print()
    
    def print_summary(self):
        """Print test summary."""
        print("="*80)
        print("🎯 BULLETPROOF FAISS SERVICE TEST SUMMARY")
        print("="*80)
        
        total_tests = len(self.test_results)
        passed_tests = sum(1 for result in self.test_results if result["success"])
        
        print(f"📊 Overall Results: {passed_tests}/{total_tests} tests passed ({passed_tests/total_tests:.1%})")
        print()
        
        print("📋 Detailed Results:")
        for result in self.test_results:
            status = "✅ PASS" if result["success"] else "❌ FAIL"
            print(f"  {status} {result['test']}")
            if not result["success"] and isinstance(result["details"], str):
                print(f"       {result['details']}")
        
        print()
        
        if passed_tests == total_tests:
            print("🎉 ALL TESTS PASSED! Bulletproof service is ready for production.")
        else:
            print("⚠️ Some tests failed. Please review and fix issues before deployment.")
        
        print("="*80)


def main():
    """Run comprehensive test suite."""
    print("🚀 Starting Bulletproof FAISS Service Test Suite")
    print("="*80)
    print()
    
    tester = BulletproofServiceTester()
    
    # Check if service is running
    try:
        response = requests.get(f"{tester.base_url}/health")
        if response.status_code != 200:
            print("❌ Service is not running or not healthy!")
            print("   Please start the service with: python bulletproof_faiss_service.py")
            return
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to service!")
        print("   Please start the service with: python bulletproof_faiss_service.py")
        return
    
    print("✅ Service is running, starting tests...")
    print()
    
    # Run test suite
    tester.test_enhanced_search()
    tester.test_performance_gates()
    tester.test_canary_health()
    tester.test_backward_compatibility()
    
    # Print summary
    tester.print_summary()


if __name__ == "__main__":
    main()

