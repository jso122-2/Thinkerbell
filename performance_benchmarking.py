#!/usr/bin/env python3
"""
Performance Benchmarking for FAISS Pipeline
==========================================

Comprehensive performance benchmarking and acceptance gates for the FAISS build pipeline.
Ensures models meet production SLA requirements before deployment.
"""

import json
import logging
import math
import os
import time
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime

import numpy as np
import faiss
import torch
from sentence_transformers import SentenceTransformer

from performance_monitor import (
    PerformanceMonitor, AcceptanceGates, PerformanceMetrics,
    optimize_faiss_performance, monitor_resource_usage
)

logger = logging.getLogger(__name__)


@dataclass
class BenchmarkResult:
    """Benchmark result for a specific configuration."""
    ef_search: int
    p95_latency_ms: float
    mean_latency_ms: float
    p99_latency_ms: float
    accuracy: float
    r_at_5: float
    mrr: float
    throughput_qps: float
    memory_usage_mb: float
    cpu_percent: float


@dataclass
class AcceptanceGateResult:
    """Result of acceptance gate evaluation."""
    gate_name: str
    passed: bool
    details: Dict[str, Any]
    threshold: Optional[float] = None
    actual_value: Optional[float] = None


class PerformanceBenchmarker:
    """Comprehensive performance benchmarking system."""
    
    def __init__(self, 
                 target_p95_ms: float = 200.0,
                 min_accuracy: float = 0.85,
                 min_r_at_5: float = 0.90,
                 min_mrr: float = 0.70):
        
        self.target_p95_ms = target_p95_ms
        self.min_accuracy = min_accuracy
        self.min_r_at_5 = min_r_at_5
        self.min_mrr = min_mrr
        
        # Benchmark configurations
        self.ef_search_values = [16, 32, 64, 128, 256, 512]
        self.num_benchmark_queries = 100
        self.warmup_queries = 10
        
        # Results storage
        self.benchmark_results = []
        self.acceptance_results = []
        
        logger.info(f"PerformanceBenchmarker initialized - Target P95: {target_p95_ms}ms")
    
    def benchmark_efSearch_performance(self, 
                                     index: faiss.Index,
                                     query_embeddings: np.ndarray,
                                     ground_truth_templates: List[str],
                                     db_templates: List[str],
                                     model: SentenceTransformer = None) -> List[BenchmarkResult]:
        """
        Benchmark efSearch performance across different values.
        
        Args:
            index: FAISS index to benchmark
            query_embeddings: Query embeddings for testing
            ground_truth_templates: Ground truth template labels
            db_templates: Database template labels
            model: Optional sentence transformer model for end-to-end testing
        
        Returns:
            List of benchmark results for each efSearch value
        """
        logger.info(f"🚀 Starting efSearch performance benchmark...")
        
        results = []
        
        # Ensure we have enough queries
        num_queries = min(self.num_benchmark_queries, len(query_embeddings))
        if num_queries < 10:
            logger.warning(f"Only {num_queries} queries available for benchmarking")
        
        # Select random subset of queries
        query_indices = np.random.choice(len(query_embeddings), num_queries, replace=False)
        test_queries = query_embeddings[query_indices]
        test_labels = [ground_truth_templates[i] for i in query_indices]
        
        for ef_search in self.ef_search_values:
            logger.info(f"  📊 Benchmarking efSearch = {ef_search}")
            
            # Set efSearch parameter
            original_ef = None
            if hasattr(index, 'hnsw'):
                original_ef = index.hnsw.efSearch
                index.hnsw.efSearch = ef_search
            
            # Warmup
            logger.info(f"    🔥 Warming up with {self.warmup_queries} queries...")
            for i in range(min(self.warmup_queries, len(test_queries))):
                query_norm = test_queries[i].reshape(1, -1).astype(np.float32)
                faiss.normalize_L2(query_norm)
                index.search(query_norm, 10)
            
            # Benchmark latency
            logger.info(f"    ⏱️ Benchmarking latency...")
            latencies = []
            accuracies = []
            r_at_5_scores = []
            mrr_scores = []
            
            # Get resource usage before benchmark
            resource_before = monitor_resource_usage()
            
            for i, query in enumerate(test_queries):
                start_time = time.time()
                
                # Normalize query
                query_norm = query.reshape(1, -1).astype(np.float32)
                faiss.normalize_L2(query_norm)
                
                # Search
                distances, indices = index.search(query_norm, 10)
                
                latency_ms = (time.time() - start_time) * 1000
                latencies.append(latency_ms)
                
                # Calculate accuracy metrics
                if indices[0][0] != -1:
                    # Top-1 accuracy
                    predicted_template = db_templates[indices[0][0]]
                    accuracy = 1.0 if predicted_template == test_labels[i] else 0.0
                    accuracies.append(accuracy)
                    
                    # R@5
                    top_5_templates = [db_templates[idx] for idx in indices[0][:5] if idx != -1]
                    r_at_5 = 1.0 if test_labels[i] in top_5_templates else 0.0
                    r_at_5_scores.append(r_at_5)
                    
                    # MRR
                    mrr = 0.0
                    for rank, idx in enumerate(indices[0]):
                        if idx != -1 and db_templates[idx] == test_labels[i]:
                            mrr = 1.0 / (rank + 1)
                            break
                    mrr_scores.append(mrr)
                else:
                    accuracies.append(0.0)
                    r_at_5_scores.append(0.0)
                    mrr_scores.append(0.0)
            
            # Get resource usage after benchmark
            resource_after = monitor_resource_usage()
            
            # Calculate metrics
            p95_latency = np.percentile(latencies, 95)
            mean_latency = np.mean(latencies)
            p99_latency = np.percentile(latencies, 99)
            accuracy = np.mean(accuracies)
            r_at_5 = np.mean(r_at_5_scores)
            mrr = np.mean(mrr_scores)
            
            # Calculate throughput (queries per second)
            total_time_s = sum(latencies) / 1000
            throughput_qps = len(latencies) / total_time_s if total_time_s > 0 else 0.0
            
            # Memory usage estimation
            memory_usage_mb = resource_after.get("memory_used_gb", 0) * 1024
            cpu_percent = resource_after.get("cpu_percent", 0)
            
            result = BenchmarkResult(
                ef_search=ef_search,
                p95_latency_ms=p95_latency,
                mean_latency_ms=mean_latency,
                p99_latency_ms=p99_latency,
                accuracy=accuracy,
                r_at_5=r_at_5,
                mrr=mrr,
                throughput_qps=throughput_qps,
                memory_usage_mb=memory_usage_mb,
                cpu_percent=cpu_percent
            )
            
            results.append(result)
            
            logger.info(f"    ✅ Results: P95={p95_latency:.1f}ms, Accuracy={accuracy:.3f}, R@5={r_at_5:.3f}")
            
            # Restore original efSearch
            if original_ef is not None and hasattr(index, 'hnsw'):
                index.hnsw.efSearch = original_ef
        
        self.benchmark_results = results
        
        # Find optimal efSearch
        optimal_result = self._find_optimal_ef_search(results)
        if optimal_result:
            logger.info(f"🎯 Optimal efSearch: {optimal_result.ef_search} "
                       f"(P95={optimal_result.p95_latency_ms:.1f}ms, "
                       f"Accuracy={optimal_result.accuracy:.3f})")
        
        return results
    
    def _find_optimal_ef_search(self, results: List[BenchmarkResult]) -> Optional[BenchmarkResult]:
        """Find optimal efSearch balancing latency and accuracy."""
        
        # Filter results that meet latency requirement
        valid_results = [r for r in results if r.p95_latency_ms <= self.target_p95_ms]
        
        if not valid_results:
            logger.warning("❌ No efSearch values meet latency requirement!")
            return None
        
        # Among valid results, find the one with highest accuracy
        optimal_result = max(valid_results, key=lambda r: (r.accuracy, r.r_at_5, r.mrr))
        
        return optimal_result
    
    def run_pipeline_performance_gates(self, 
                                     training_time_minutes: float,
                                     training_accuracy: float,
                                     training_memory_gb: float,
                                     evaluation_time_minutes: float,
                                     eval_metrics: Dict[str, float],
                                     service_startup_time_seconds: float,
                                     service_metrics: PerformanceMetrics) -> List[AcceptanceGateResult]:
        """
        Run comprehensive pipeline performance gates.
        
        Args:
            training_time_minutes: Time taken for training
            training_accuracy: Final training accuracy
            training_memory_gb: Peak memory usage during training
            evaluation_time_minutes: Time taken for evaluation
            eval_metrics: Evaluation metrics (R@5, MRR, ECE, etc.)
            service_startup_time_seconds: Service startup time
            service_metrics: Real-time service performance metrics
        
        Returns:
            List of acceptance gate results
        """
        logger.info("🎯 Running pipeline performance gates...")
        
        results = []
        
        # Training gate
        training_gate = {
            "max_training_time_minutes": 15,
            "min_final_accuracy": 0.85,
            "max_memory_usage_gb": 8.0
        }
        
        training_passed = (
            training_time_minutes <= training_gate["max_training_time_minutes"] and
            training_accuracy >= training_gate["min_final_accuracy"] and
            training_memory_gb <= training_gate["max_memory_usage_gb"]
        )
        
        results.append(AcceptanceGateResult(
            gate_name="training_gate",
            passed=training_passed,
            details={
                "training_time_minutes": training_time_minutes,
                "training_accuracy": training_accuracy,
                "training_memory_gb": training_memory_gb,
                "thresholds": training_gate
            }
        ))
        
        # Evaluation gate
        evaluation_gate = {
            "max_eval_time_minutes": 2,
            "min_r_at_5": 0.90,
            "min_mrr": 0.70,
            "max_ece": 0.08
        }
        
        evaluation_passed = (
            evaluation_time_minutes <= evaluation_gate["max_eval_time_minutes"] and
            eval_metrics.get("r_at_5", 0.0) >= evaluation_gate["min_r_at_5"] and
            eval_metrics.get("mrr", 0.0) >= evaluation_gate["min_mrr"] and
            eval_metrics.get("ece", 1.0) <= evaluation_gate["max_ece"]
        )
        
        results.append(AcceptanceGateResult(
            gate_name="evaluation_gate",
            passed=evaluation_passed,
            details={
                "evaluation_time_minutes": evaluation_time_minutes,
                "eval_metrics": eval_metrics,
                "thresholds": evaluation_gate
            }
        ))
        
        # Service gate
        service_gate = {
            "max_startup_time_seconds": 30,
            "max_p95_latency_ms": 200.0,
            "min_throughput_qps": 50,
            "max_memory_percent": 80.0
        }
        
        service_passed = (
            service_startup_time_seconds <= service_gate["max_startup_time_seconds"] and
            service_metrics.p95_latency <= service_gate["max_p95_latency_ms"] and
            service_metrics.throughput_qps >= service_gate["min_throughput_qps"] and
            service_metrics.memory_percent <= service_gate["max_memory_percent"]
        )
        
        results.append(AcceptanceGateResult(
            gate_name="service_gate",
            passed=service_passed,
            details={
                "service_startup_time_seconds": service_startup_time_seconds,
                "service_metrics": asdict(service_metrics),
                "thresholds": service_gate
            }
        ))
        
        # Overall gate
        all_passed = all(result.passed for result in results)
        results.append(AcceptanceGateResult(
            gate_name="overall_gate",
            passed=all_passed,
            details={"individual_gates": [r.gate_name for r in results if not r.passed]}
        ))
        
        self.acceptance_results = results
        
        # Log results
        for result in results:
            status = "✅ PASS" if result.passed else "❌ FAIL"
            logger.info(f"  {status} {result.gate_name}")
        
        if all_passed:
            logger.info("🎉 All pipeline performance gates PASSED!")
        else:
            failed_gates = [r.gate_name for r in results if not r.passed and r.gate_name != "overall_gate"]
            logger.error(f"❌ Pipeline performance gates FAILED: {failed_gates}")
            raise ValueError(f"Pipeline performance gates failed: {failed_gates}")
        
        return results
    
    def detect_performance_degradation(self, 
                                     baseline_metrics: Dict[str, float],
                                     current_metrics: Dict[str, float]) -> Dict[str, str]:
        """
        Detect performance degradation compared to baseline.
        
        Args:
            baseline_metrics: Baseline performance metrics
            current_metrics: Current performance metrics
        
        Returns:
            Dictionary of detected degradations
        """
        logger.info("🔍 Detecting performance degradation...")
        
        degradations = {}
        
        # Latency degradation (20% worse)
        baseline_latency = baseline_metrics.get("p95_latency_ms", 0)
        current_latency = current_metrics.get("p95_latency_ms", 0)
        
        if baseline_latency > 0 and current_latency > baseline_latency * 1.2:
            degradations["latency"] = (
                f"P95 latency degraded: {current_latency:.1f}ms vs baseline {baseline_latency:.1f}ms "
                f"(+{((current_latency/baseline_latency-1)*100):.1f}%)"
            )
        
        # Accuracy degradation (5% worse)
        baseline_accuracy = baseline_metrics.get("accuracy", 0)
        current_accuracy = current_metrics.get("accuracy", 0)
        
        if baseline_accuracy > 0 and current_accuracy < baseline_accuracy - 0.05:
            degradations["accuracy"] = (
                f"Accuracy degraded: {current_accuracy:.3f} vs baseline {baseline_accuracy:.3f} "
                f"({current_accuracy-baseline_accuracy:.3f})"
            )
        
        # Throughput degradation (20% worse)
        baseline_throughput = baseline_metrics.get("throughput_qps", 0)
        current_throughput = current_metrics.get("throughput_qps", 0)
        
        if baseline_throughput > 0 and current_throughput < baseline_throughput * 0.8:
            degradations["throughput"] = (
                f"Throughput degraded: {current_throughput:.1f} QPS vs baseline {baseline_throughput:.1f} QPS "
                f"({((current_throughput/baseline_throughput-1)*100):.1f}%)"
            )
        
        # Memory usage increase (50% worse)
        baseline_memory = baseline_metrics.get("memory_usage_mb", 0)
        current_memory = current_metrics.get("memory_usage_mb", 0)
        
        if baseline_memory > 0 and current_memory > baseline_memory * 1.5:
            degradations["memory"] = (
                f"Memory usage increased: {current_memory:.1f}MB vs baseline {baseline_memory:.1f}MB "
                f"(+{((current_memory/baseline_memory-1)*100):.1f}%)"
            )
        
        if degradations:
            logger.warning(f"⚠️ Performance degradations detected: {list(degradations.keys())}")
        else:
            logger.info("✅ No performance degradation detected")
        
        return degradations
    
    def generate_performance_report(self, output_path: str):
        """Generate comprehensive performance report."""
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "benchmark_config": {
                "target_p95_ms": self.target_p95_ms,
                "min_accuracy": self.min_accuracy,
                "min_r_at_5": self.min_r_at_5,
                "min_mrr": self.min_mrr,
                "ef_search_values": self.ef_search_values,
                "num_benchmark_queries": self.num_benchmark_queries
            },
            "benchmark_results": [asdict(result) for result in self.benchmark_results],
            "acceptance_results": [asdict(result) for result in self.acceptance_results],
            "optimal_configuration": None,
            "recommendations": []
        }
        
        # Find optimal configuration
        if self.benchmark_results:
            optimal = self._find_optimal_ef_search(self.benchmark_results)
            if optimal:
                report["optimal_configuration"] = asdict(optimal)
        
        # Generate recommendations
        recommendations = self._generate_recommendations()
        report["recommendations"] = recommendations
        
        # Save report
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"📊 Performance report saved to {output_path}")
        
        return report
    
    def _generate_recommendations(self) -> List[str]:
        """Generate performance optimization recommendations."""
        recommendations = []
        
        if not self.benchmark_results:
            return recommendations
        
        # Analyze results and generate recommendations
        best_latency = min(r.p95_latency_ms for r in self.benchmark_results)
        best_accuracy = max(r.accuracy for r in self.benchmark_results)
        
        # Latency recommendations
        if best_latency > self.target_p95_ms:
            recommendations.append(
                f"🚨 Target latency not achieved. Best P95: {best_latency:.1f}ms > {self.target_p95_ms}ms. "
                "Consider reducing efSearch further or optimizing hardware."
            )
        
        # Accuracy recommendations
        if best_accuracy < self.min_accuracy:
            recommendations.append(
                f"🚨 Target accuracy not achieved. Best accuracy: {best_accuracy:.3f} < {self.min_accuracy:.3f}. "
                "Consider retraining model or increasing efSearch."
            )
        
        # Memory recommendations
        max_memory = max(r.memory_usage_mb for r in self.benchmark_results)
        if max_memory > 8000:  # 8GB
            recommendations.append(
                f"⚠️ High memory usage detected: {max_memory:.1f}MB. "
                "Consider using GPU acceleration or optimizing index size."
            )
        
        # CPU recommendations
        max_cpu = max(r.cpu_percent for r in self.benchmark_results)
        if max_cpu > 80:
            recommendations.append(
                f"⚠️ High CPU usage detected: {max_cpu:.1f}%. "
                "Consider increasing FAISS thread count or using GPU acceleration."
            )
        
        # Performance trade-off recommendations
        latency_vs_accuracy = [
            (r.p95_latency_ms, r.accuracy, r.ef_search) for r in self.benchmark_results
        ]
        
        if len(latency_vs_accuracy) > 1:
            # Find sweet spot
            within_target = [r for r in self.benchmark_results if r.p95_latency_ms <= self.target_p95_ms]
            if within_target:
                best_within_target = max(within_target, key=lambda r: r.accuracy)
                recommendations.append(
                    f"💡 Recommended efSearch: {best_within_target.ef_search} "
                    f"(P95={best_within_target.p95_latency_ms:.1f}ms, "
                    f"Accuracy={best_within_target.accuracy:.3f})"
                )
        
        return recommendations


def validate_pipeline_performance(training_results: Dict[str, Any],
                                evaluation_results: Dict[str, Any],
                                service_results: Dict[str, Any]) -> bool:
    """
    Validate end-to-end pipeline performance.
    
    Args:
        training_results: Training performance metrics
        evaluation_results: Evaluation performance metrics  
        service_results: Service performance metrics
    
    Returns:
        True if all performance gates pass
    """
    logger.info("🎯 Validating end-to-end pipeline performance...")
    
    benchmarker = PerformanceBenchmarker()
    
    try:
        # Extract metrics from results
        training_time = training_results.get("training_time_minutes", 0)
        training_accuracy = training_results.get("final_accuracy", 0)
        training_memory = training_results.get("peak_memory_gb", 0)
        
        eval_time = evaluation_results.get("evaluation_time_minutes", 0)
        eval_metrics = evaluation_results.get("metrics", {})
        
        service_startup_time = service_results.get("startup_time_seconds", 0)
        service_perf_data = service_results.get("performance_metrics", {})
        
        # Convert service metrics to PerformanceMetrics object
        service_metrics = PerformanceMetrics(
            timestamp=datetime.now(),
            p50_latency=service_perf_data.get("p50_latency", 0),
            p95_latency=service_perf_data.get("p95_latency", 0),
            p99_latency=service_perf_data.get("p99_latency", 0),
            mean_latency=service_perf_data.get("mean_latency", 0),
            accuracy=service_perf_data.get("accuracy", 0),
            r_at_5=service_perf_data.get("r_at_5", 0),
            mrr=service_perf_data.get("mrr", 0),
            throughput_qps=service_perf_data.get("throughput_qps", 0),
            error_rate=service_perf_data.get("error_rate", 0),
            abstention_rate=service_perf_data.get("abstention_rate", 0),
            cpu_percent=service_perf_data.get("cpu_percent", 0),
            memory_percent=service_perf_data.get("memory_percent", 0),
            memory_used_gb=service_perf_data.get("memory_used_gb", 0)
        )
        
        # Run pipeline performance gates
        gate_results = benchmarker.run_pipeline_performance_gates(
            training_time, training_accuracy, training_memory,
            eval_time, eval_metrics,
            service_startup_time, service_metrics
        )
        
        # Check if all gates passed
        all_passed = all(result.passed for result in gate_results)
        
        if all_passed:
            logger.info("🎉 Pipeline performance validation PASSED!")
        else:
            failed_gates = [r.gate_name for r in gate_results if not r.passed]
            logger.error(f"❌ Pipeline performance validation FAILED: {failed_gates}")
        
        return all_passed
        
    except Exception as e:
        logger.error(f"Pipeline performance validation failed: {e}")
        return False

