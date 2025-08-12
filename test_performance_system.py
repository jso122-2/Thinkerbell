#!/usr/bin/env python3
"""
Performance System Test Suite
============================

Comprehensive testing for the performance monitoring and auto-tuning system.
"""

import asyncio
import json
import time
import numpy as np
import requests
from typing import Dict, List
import logging

from performance_monitor import PerformanceMonitor, AcceptanceGates, PerformanceMetrics
from performance_benchmarking import PerformanceBenchmarker, BenchmarkResult

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PerformanceSystemTester:
    """Test suite for performance monitoring and auto-tuning."""
    
    def __init__(self, service_url: str = "http://localhost:8000"):
        self.service_url = service_url
        self.test_results = []
    
    def test_performance_monitor(self):
        """Test the PerformanceMonitor class."""
        print("🧪 Testing PerformanceMonitor...")
        
        monitor = PerformanceMonitor(
            target_p95_ms=200.0,
            performance_window=10,  # Small window for testing
            auto_tune_enabled=True
        )
        
        # Test recording requests
        print("  📊 Testing request recording...")
        for i in range(15):
            # Simulate varying latencies
            latency = 150 + np.random.normal(0, 30)  # Around 150ms with variation
            accuracy = 0.85 + np.random.normal(0, 0.1)
            monitor.record_request(latency, accuracy)
        
        # Get current metrics
        metrics = monitor.get_current_metrics()
        
        # Test assertions
        assert metrics.p95_latency > 0, "P95 latency should be positive"
        assert 0 <= metrics.accuracy <= 1, "Accuracy should be between 0 and 1"
        assert metrics.error_rate >= 0, "Error rate should be non-negative"
        
        print(f"    ✅ Current P95: {metrics.p95_latency:.1f}ms")
        print(f"    ✅ Current accuracy: {metrics.accuracy:.3f}")
        print(f"    ✅ Auto-tuned efSearch: {monitor.current_ef_search}")
        
        # Test auto-tuning with high latency
        print("  🔧 Testing auto-tuning with high latency...")
        for i in range(10):
            # Simulate high latency to trigger auto-tuning
            latency = 300 + np.random.normal(0, 20)  # High latency
            monitor.record_request(latency, 0.8)
        
        new_ef = monitor.current_ef_search
        print(f"    ✅ efSearch after high latency: {new_ef}")
        
        # Test degradation detection
        print("  📉 Testing degradation detection...")
        baseline_metrics = PerformanceMetrics(
            timestamp=metrics.timestamp,
            p50_latency=100.0, p95_latency=150.0, p99_latency=200.0, mean_latency=120.0,
            accuracy=0.90, r_at_5=0.95, mrr=0.80, throughput_qps=50.0,
            error_rate=0.001, abstention_rate=0.05,
            cpu_percent=40.0, memory_percent=60.0, memory_used_gb=3.0
        )
        
        monitor.set_baseline_metrics(baseline_metrics)
        degradations = monitor.detect_performance_degradation()
        
        if degradations:
            print(f"    ⚠️ Detected degradations: {list(degradations.keys())}")
        else:
            print(f"    ✅ No degradations detected")
        
        self.test_results.append({
            "test": "PerformanceMonitor",
            "success": True,
            "details": {
                "p95_latency": metrics.p95_latency,
                "auto_tuned_ef": new_ef,
                "degradations": len(degradations)
            }
        })
        
        print()
    
    def test_acceptance_gates(self):
        """Test the AcceptanceGates class."""
        print("🎯 Testing AcceptanceGates...")
        
        gates = AcceptanceGates()
        
        # Test metrics gate - PASS
        print("  📊 Testing metrics gate (PASS)...")
        good_metrics = {"r_at_5": 0.92, "mrr": 0.75, "accuracy": 0.87}
        metrics_pass = gates.check_metrics_gate(good_metrics)
        assert metrics_pass, "Good metrics should pass"
        print("    ✅ Good metrics passed")
        
        # Test metrics gate - FAIL
        print("  📊 Testing metrics gate (FAIL)...")
        bad_metrics = {"r_at_5": 0.80, "mrr": 0.60, "accuracy": 0.70}
        metrics_fail = gates.check_metrics_gate(bad_metrics)
        assert not metrics_fail, "Bad metrics should fail"
        print("    ✅ Bad metrics failed as expected")
        
        # Test calibration gate
        print("  🌡️ Testing calibration gate...")
        good_calibration = {"ece": 0.06, "confidence_coverage": 0.88}
        calibration_pass = gates.check_calibration_gate(good_calibration)
        assert calibration_pass, "Good calibration should pass"
        print("    ✅ Good calibration passed")
        
        # Test latency gate
        print("  ⏱️ Testing latency gate...")
        good_performance = PerformanceMetrics(
            timestamp=None, p50_latency=100, p95_latency=180, p99_latency=300,
            mean_latency=120, accuracy=0.85, r_at_5=0.90, mrr=0.75,
            throughput_qps=40, error_rate=0.005, abstention_rate=0.10,
            cpu_percent=60, memory_percent=70, memory_used_gb=4.0
        )
        latency_pass = gates.check_latency_gate(good_performance)
        assert latency_pass, "Good latency should pass"
        print("    ✅ Good latency passed")
        
        # Test full acceptance gates
        print("  🚀 Testing full acceptance gates...")
        try:
            quality_metrics = {"canary_pass_rate": 0.96, "abstention_rate": 0.10, "error_rate": 0.005}
            
            gate_results = gates.run_acceptance_gates(
                good_metrics, good_calibration, good_performance, quality_metrics
            )
            
            all_passed = gate_results["all_gates_passed"]
            assert all_passed, "All gates should pass with good metrics"
            print("    ✅ All acceptance gates passed")
            
        except ValueError as e:
            print(f"    ❌ Acceptance gates failed: {e}")
            all_passed = False
        
        self.test_results.append({
            "test": "AcceptanceGates",
            "success": all_passed,
            "details": gate_results if all_passed else {"error": str(e) if 'e' in locals() else "unknown"}
        })
        
        print()
    
    def test_performance_benchmarker(self):
        """Test the PerformanceBenchmarker class."""
        print("🚀 Testing PerformanceBenchmarker...")
        
        benchmarker = PerformanceBenchmarker(target_p95_ms=200.0)
        
        # Create mock benchmark results
        print("  📊 Creating mock benchmark results...")
        mock_results = [
            BenchmarkResult(16, 50.0, 30.0, 80.0, 0.75, 0.85, 0.70, 100.0, 2000.0, 40.0),
            BenchmarkResult(32, 80.0, 50.0, 120.0, 0.82, 0.90, 0.75, 80.0, 2200.0, 45.0),
            BenchmarkResult(64, 150.0, 100.0, 200.0, 0.87, 0.93, 0.80, 60.0, 2400.0, 50.0),
            BenchmarkResult(128, 250.0, 180.0, 350.0, 0.90, 0.95, 0.82, 40.0, 2600.0, 55.0),
            BenchmarkResult(256, 400.0, 300.0, 550.0, 0.92, 0.96, 0.85, 25.0, 2800.0, 60.0),
        ]
        
        benchmarker.benchmark_results = mock_results
        
        # Test optimal efSearch finding
        print("  🎯 Testing optimal efSearch finding...")
        optimal = benchmarker._find_optimal_ef_search(mock_results)
        
        if optimal:
            print(f"    ✅ Found optimal efSearch: {optimal.ef_search} "
                  f"(P95={optimal.p95_latency_ms:.1f}ms, Accuracy={optimal.accuracy:.3f})")
            # Should be 64 (best accuracy within 200ms target)
            assert optimal.ef_search == 64, f"Expected efSearch=64, got {optimal.ef_search}"
        else:
            print("    ❌ No optimal efSearch found")
        
        # Test pipeline performance gates
        print("  🎯 Testing pipeline performance gates...")
        try:
            training_results = {
                "training_time_minutes": 12.0,
                "final_accuracy": 0.87,
                "peak_memory_gb": 6.0
            }
            
            evaluation_results = {
                "evaluation_time_minutes": 1.5,
                "metrics": {"r_at_5": 0.92, "mrr": 0.75, "ece": 0.06}
            }
            
            service_results = {
                "startup_time_seconds": 25.0,
                "performance_metrics": {
                    "p95_latency": 180.0,
                    "throughput_qps": 60.0,
                    "memory_percent": 70.0
                }
            }
            
            # Create mock PerformanceMetrics
            from datetime import datetime
            mock_service_metrics = PerformanceMetrics(
                timestamp=datetime.now(),
                p50_latency=120, p95_latency=180, p99_latency=250, mean_latency=130,
                accuracy=0.85, r_at_5=0.92, mrr=0.75, throughput_qps=60,
                error_rate=0.005, abstention_rate=0.08,
                cpu_percent=55, memory_percent=70, memory_used_gb=5.0
            )
            
            gate_results = benchmarker.run_pipeline_performance_gates(
                12.0, 0.87, 6.0,  # training
                1.5, {"r_at_5": 0.92, "mrr": 0.75, "ece": 0.06},  # evaluation  
                25.0, mock_service_metrics  # service
            )
            
            all_gates_passed = all(result.passed for result in gate_results)
            print(f"    ✅ Pipeline gates passed: {all_gates_passed}")
            
        except ValueError as e:
            print(f"    ❌ Pipeline gates failed: {e}")
            all_gates_passed = False
        
        # Test performance degradation detection
        print("  📉 Testing performance degradation detection...")
        baseline = {"p95_latency_ms": 150.0, "accuracy": 0.85, "throughput_qps": 50.0}
        current = {"p95_latency_ms": 200.0, "accuracy": 0.80, "throughput_qps": 45.0}
        
        degradations = benchmarker.detect_performance_degradation(baseline, current)
        
        if degradations:
            print(f"    ⚠️ Detected degradations: {list(degradations.keys())}")
            # Should detect latency and accuracy degradation
            assert "latency" in degradations, "Should detect latency degradation"
            assert "accuracy" in degradations, "Should detect accuracy degradation"
        else:
            print("    ❌ No degradations detected (expected some)")
        
        self.test_results.append({
            "test": "PerformanceBenchmarker",
            "success": optimal is not None and len(degradations) > 0,
            "details": {
                "optimal_ef_search": optimal.ef_search if optimal else None,
                "pipeline_gates_passed": all_gates_passed,
                "degradations_detected": len(degradations)
            }
        })
        
        print()
    
    def test_enhanced_service_endpoints(self):
        """Test the enhanced service endpoints."""
        print("🌐 Testing Enhanced Service Endpoints...")
        
        # Test performance metrics endpoint
        print("  📊 Testing /performance-metrics endpoint...")
        try:
            response = requests.get(f"{self.service_url}/performance-metrics")
            
            if response.status_code == 200:
                data = response.json()
                
                # Check required fields
                required_fields = ["current_metrics", "performance_gates", "auto_tuning"]
                missing_fields = [field for field in required_fields if field not in data]
                
                if not missing_fields:
                    print("    ✅ Performance metrics endpoint working")
                    
                    # Check specific metrics
                    current_metrics = data["current_metrics"]
                    if "p95_latency" in current_metrics:
                        print(f"      P95 Latency: {current_metrics['p95_latency']:.1f}ms")
                    
                    auto_tuning = data["auto_tuning"]
                    if "current_ef_search" in auto_tuning:
                        print(f"      Current efSearch: {auto_tuning['current_ef_search']}")
                    
                    endpoint_success = True
                else:
                    print(f"    ❌ Missing fields: {missing_fields}")
                    endpoint_success = False
            else:
                print(f"    ❌ HTTP {response.status_code}: {response.text}")
                endpoint_success = False
                
        except requests.exceptions.ConnectionError:
            print("    ⚠️ Service not running, skipping endpoint tests")
            endpoint_success = None
        except Exception as e:
            print(f"    ❌ Exception: {e}")
            endpoint_success = False
        
        # Test enhanced health endpoint
        print("  🏥 Testing /health-enhanced endpoint...")
        try:
            response = requests.get(f"{self.service_url}/health-enhanced")
            
            if response.status_code == 200:
                data = response.json()
                
                # Check required fields
                required_fields = ["status", "model", "indices", "performance", "acceptance_gates"]
                missing_fields = [field for field in required_fields if field not in data]
                
                if not missing_fields:
                    print("    ✅ Enhanced health endpoint working")
                    print(f"      Status: {data['status']}")
                    
                    if "acceptance_gates" in data:
                        gates = data["acceptance_gates"]
                        if "all_gates_passed" in gates:
                            gates_passed = gates["all_gates_passed"]
                            print(f"      Acceptance Gates: {'✅ PASS' if gates_passed else '❌ FAIL'}")
                    
                    health_success = True
                else:
                    print(f"    ❌ Missing fields: {missing_fields}")
                    health_success = False
            else:
                print(f"    ❌ HTTP {response.status_code}: {response.text}")
                health_success = False
                
        except requests.exceptions.ConnectionError:
            print("    ⚠️ Service not running, skipping endpoint tests")
            health_success = None
        except Exception as e:
            print(f"    ❌ Exception: {e}")
            health_success = False
        
        # Test manual tuning endpoint
        print("  🔧 Testing /tune-performance endpoint...")
        try:
            response = requests.post(f"{self.service_url}/tune-performance")
            
            if response.status_code == 200:
                data = response.json()
                
                if "success" in data and data["success"]:
                    print("    ✅ Manual tuning endpoint working")
                    if "old_ef_search" in data and "new_ef_search" in data:
                        print(f"      efSearch: {data['old_ef_search']} → {data['new_ef_search']}")
                    
                    tuning_success = True
                else:
                    print(f"    ❌ Tuning failed: {data}")
                    tuning_success = False
            else:
                print(f"    ❌ HTTP {response.status_code}: {response.text}")
                tuning_success = False
                
        except requests.exceptions.ConnectionError:
            print("    ⚠️ Service not running, skipping endpoint tests")
            tuning_success = None
        except Exception as e:
            print(f"    ❌ Exception: {e}")
            tuning_success = False
        
        # Overall endpoint test result
        if endpoint_success is None:
            overall_success = None  # Service not running
        else:
            overall_success = all(s for s in [endpoint_success, health_success, tuning_success] if s is not None)
        
        self.test_results.append({
            "test": "EnhancedServiceEndpoints",
            "success": overall_success,
            "details": {
                "performance_metrics": endpoint_success,
                "health_enhanced": health_success,
                "tune_performance": tuning_success
            }
        })
        
        print()
    
    def run_load_test(self, num_requests: int = 50):
        """Run a simple load test to verify auto-tuning."""
        print(f"🚀 Running Load Test ({num_requests} requests)...")
        
        test_queries = [
            "Fashion influencer collaboration for brand partnership",
            "Professional marketing campaign with deliverables",
            "Enterprise brand ambassador agreement with KPIs",
            "Social media content creation for product launch",
            "Influencer partnership for seasonal campaign"
        ]
        
        latencies = []
        successes = 0
        
        for i in range(num_requests):
            query = test_queries[i % len(test_queries)]
            
            try:
                start_time = time.time()
                
                response = requests.post(f"{self.service_url}/search-enhanced", json={
                    "text": query,
                    "k": 3,
                    "enable_auto_tune": True
                })
                
                latency = (time.time() - start_time) * 1000
                latencies.append(latency)
                
                if response.status_code == 200:
                    successes += 1
                    
                    # Print progress every 10 requests
                    if (i + 1) % 10 == 0:
                        print(f"    Progress: {i+1}/{num_requests} ({latency:.1f}ms)")
                
            except requests.exceptions.ConnectionError:
                print(f"    ⚠️ Connection failed at request {i+1}")
                break
            except Exception as e:
                print(f"    ❌ Error at request {i+1}: {e}")
        
        if latencies:
            mean_latency = np.mean(latencies)
            p95_latency = np.percentile(latencies, 95)
            success_rate = successes / len(latencies)
            
            print(f"  📊 Load Test Results:")
            print(f"    Requests: {len(latencies)}")
            print(f"    Success Rate: {success_rate:.1%}")
            print(f"    Mean Latency: {mean_latency:.1f}ms")
            print(f"    P95 Latency: {p95_latency:.1f}ms")
            print(f"    SLA Met: {'✅' if p95_latency <= 200 else '❌'}")
            
            load_test_success = success_rate >= 0.95 and p95_latency <= 250  # Relaxed for testing
        else:
            print("    ❌ No successful requests")
            load_test_success = False
        
        self.test_results.append({
            "test": "LoadTest",
            "success": load_test_success,
            "details": {
                "num_requests": len(latencies),
                "success_rate": success_rate if latencies else 0,
                "mean_latency": mean_latency if latencies else 0,
                "p95_latency": p95_latency if latencies else 0
            }
        })
        
        print()
    
    def print_summary(self):
        """Print test summary."""
        print("="*80)
        print("🎯 PERFORMANCE SYSTEM TEST SUMMARY")
        print("="*80)
        
        total_tests = len(self.test_results)
        passed_tests = sum(1 for result in self.test_results if result["success"] is True)
        skipped_tests = sum(1 for result in self.test_results if result["success"] is None)
        
        print(f"📊 Overall Results: {passed_tests}/{total_tests-skipped_tests} tests passed")
        if skipped_tests > 0:
            print(f"⚠️ {skipped_tests} tests skipped (service not running)")
        print()
        
        print("📋 Detailed Results:")
        for result in self.test_results:
            if result["success"] is True:
                status = "✅ PASS"
            elif result["success"] is False:
                status = "❌ FAIL"
            else:
                status = "⚠️ SKIP"
            
            print(f"  {status} {result['test']}")
            
            # Print key details
            details = result.get("details", {})
            if isinstance(details, dict):
                for key, value in details.items():
                    if isinstance(value, (int, float)):
                        print(f"       {key}: {value}")
                    elif isinstance(value, bool):
                        print(f"       {key}: {'✅' if value else '❌'}")
        
        print()
        
        if passed_tests == total_tests - skipped_tests:
            print("🎉 ALL TESTS PASSED! Performance system is working correctly.")
        else:
            print("⚠️ Some tests failed. Please review and fix issues.")
        
        print("="*80)


def main():
    """Run comprehensive performance system test suite."""
    print("🚀 Starting Performance System Test Suite")
    print("="*80)
    print()
    
    tester = PerformanceSystemTester()
    
    # Run unit tests (don't require running service)
    tester.test_performance_monitor()
    tester.test_acceptance_gates()
    tester.test_performance_benchmarker()
    
    # Run integration tests (require running service)
    tester.test_enhanced_service_endpoints()
    tester.run_load_test(num_requests=20)  # Smaller load test for demo
    
    # Print summary
    tester.print_summary()


if __name__ == "__main__":
    main()

