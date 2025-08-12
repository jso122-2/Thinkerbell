#!/usr/bin/env python3
"""
Performance Monitoring and Auto-Tuning System
==============================================

Comprehensive performance monitoring, auto-tuning, and SLA compliance for FAISS services.
Maintains <200ms P95 latency through intelligent efSearch optimization.
"""

import json
import logging
import math
import os
import pickle
import psutil
import statistics
import time
import threading
from collections import deque, defaultdict
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Union

import numpy as np
import faiss
import torch

logger = logging.getLogger(__name__)


@dataclass
class PerformanceMetrics:
    """Performance metrics snapshot."""
    timestamp: datetime
    p50_latency: float
    p95_latency: float 
    p99_latency: float
    mean_latency: float
    accuracy: float
    r_at_5: float
    mrr: float
    throughput_qps: float
    error_rate: float
    abstention_rate: float
    cpu_percent: float
    memory_percent: float
    memory_used_gb: float


@dataclass
class TuningDecision:
    """Auto-tuning decision record."""
    timestamp: datetime
    old_ef_search: int
    new_ef_search: int
    trigger_reason: str
    p95_before: float
    p95_after: Optional[float]
    accuracy_impact: Optional[float]
    success: bool


@dataclass
class SLAViolation:
    """SLA violation record."""
    timestamp: datetime
    metric: str
    threshold: float
    actual_value: float
    severity: str  # "warning", "critical"
    description: str


class PerformanceMonitor:
    """Comprehensive performance monitoring and auto-tuning system."""
    
    def __init__(self, 
                 target_p95_ms: float = 200.0,
                 min_ef_search: int = 16,
                 max_ef_search: int = 512,
                 performance_window: int = 100,
                 auto_tune_enabled: bool = True):
        
        # Configuration
        self.target_p95_ms = target_p95_ms
        self.min_ef_search = min_ef_search
        self.max_ef_search = max_ef_search
        self.performance_window = performance_window
        self.auto_tune_enabled = auto_tune_enabled
        
        # Current settings
        self.current_ef_search = 64
        self.last_tune_time = datetime.now()
        self.tune_cooldown_minutes = 5
        
        # Performance tracking
        self.latency_history = deque(maxlen=1000)
        self.accuracy_history = deque(maxlen=1000)
        self.request_count = 0
        self.error_count = 0
        self.abstention_count = 0
        
        # Auto-tuning history
        self.tuning_decisions = deque(maxlen=100)
        self.baseline_metrics = None
        
        # SLA monitoring
        self.sla_violations = deque(maxlen=1000)
        self.alert_callbacks = []
        
        # Resource monitoring
        self.last_resource_check = datetime.now()
        self.resource_check_interval = timedelta(seconds=30)
        
        # Thread safety
        self.lock = threading.RLock()
        
        logger.info(f"PerformanceMonitor initialized - Target P95: {target_p95_ms}ms")
    
    def record_request(self, latency_ms: float, accuracy: float = None, 
                      error: bool = False, abstained: bool = False):
        """Record performance metrics for a single request."""
        with self.lock:
            self.latency_history.append(latency_ms)
            self.request_count += 1
            
            if accuracy is not None:
                self.accuracy_history.append(accuracy)
            
            if error:
                self.error_count += 1
            
            if abstained:
                self.abstention_count += 1
            
            # Check for auto-tuning every performance_window requests
            if self.request_count % self.performance_window == 0:
                self._check_auto_tune()
            
            # Check SLA violations
            self._check_sla_violations()
    
    def get_current_metrics(self) -> PerformanceMetrics:
        """Get current performance metrics snapshot."""
        with self.lock:
            if not self.latency_history:
                return self._get_empty_metrics()
            
            latencies = list(self.latency_history)
            accuracies = list(self.accuracy_history) if self.accuracy_history else [0.0]
            
            # Calculate latency percentiles
            p50 = statistics.median(latencies)
            p95 = statistics.quantile(latencies, 0.95) if len(latencies) > 1 else latencies[0]
            p99 = statistics.quantile(latencies, 0.99) if len(latencies) > 1 else latencies[0]
            mean_lat = statistics.mean(latencies)
            
            # Calculate rates
            total_requests = max(1, self.request_count)
            error_rate = self.error_count / total_requests
            abstention_rate = self.abstention_count / total_requests
            
            # Calculate throughput (requests per second over last minute)
            recent_requests = min(60, len(latencies))  # Approximate
            throughput = recent_requests / 60.0 if recent_requests > 0 else 0.0
            
            # Get resource usage
            cpu_percent = psutil.cpu_percent()
            mem_info = psutil.virtual_memory()
            memory_percent = mem_info.percent
            memory_used_gb = mem_info.used / (1024**3)
            
            return PerformanceMetrics(
                timestamp=datetime.now(),
                p50_latency=p50,
                p95_latency=p95,
                p99_latency=p99,
                mean_latency=mean_lat,
                accuracy=statistics.mean(accuracies),
                r_at_5=0.0,  # Would need to be computed separately
                mrr=0.0,     # Would need to be computed separately
                throughput_qps=throughput,
                error_rate=error_rate,
                abstention_rate=abstention_rate,
                cpu_percent=cpu_percent,
                memory_percent=memory_percent,
                memory_used_gb=memory_used_gb
            )
    
    def _get_empty_metrics(self) -> PerformanceMetrics:
        """Get empty metrics when no data available."""
        return PerformanceMetrics(
            timestamp=datetime.now(),
            p50_latency=0.0, p95_latency=0.0, p99_latency=0.0, mean_latency=0.0,
            accuracy=0.0, r_at_5=0.0, mrr=0.0, throughput_qps=0.0,
            error_rate=0.0, abstention_rate=0.0,
            cpu_percent=0.0, memory_percent=0.0, memory_used_gb=0.0
        )
    
    def _check_auto_tune(self):
        """Check if auto-tuning should be triggered."""
        if not self.auto_tune_enabled:
            return
        
        # Cooldown check
        if datetime.now() - self.last_tune_time < timedelta(minutes=self.tune_cooldown_minutes):
            return
        
        current_metrics = self.get_current_metrics()
        current_p95 = current_metrics.p95_latency
        
        # Auto-tuning logic
        tuning_decision = None
        
        if current_p95 > self.target_p95_ms * 1.2:  # 20% over target
            # Too slow - reduce efSearch
            new_ef = max(self.min_ef_search, int(self.current_ef_search * 0.75))
            if new_ef != self.current_ef_search:
                tuning_decision = TuningDecision(
                    timestamp=datetime.now(),
                    old_ef_search=self.current_ef_search,
                    new_ef_search=new_ef,
                    trigger_reason=f"P95 latency {current_p95:.1f}ms > target {self.target_p95_ms}ms",
                    p95_before=current_p95,
                    p95_after=None,
                    accuracy_impact=None,
                    success=False  # Will be updated after applying
                )
        
        elif current_p95 < self.target_p95_ms * 0.6:  # 40% under target
            # Room for improvement - increase efSearch for better accuracy
            new_ef = min(self.max_ef_search, int(self.current_ef_search * 1.25))
            if new_ef != self.current_ef_search:
                tuning_decision = TuningDecision(
                    timestamp=datetime.now(),
                    old_ef_search=self.current_ef_search,
                    new_ef_search=new_ef,
                    trigger_reason=f"P95 latency {current_p95:.1f}ms << target {self.target_p95_ms}ms",
                    p95_before=current_p95,
                    p95_after=None,
                    accuracy_impact=None,
                    success=False
                )
        
        if tuning_decision:
            self._apply_tuning_decision(tuning_decision)
    
    def _apply_tuning_decision(self, decision: TuningDecision):
        """Apply auto-tuning decision."""
        try:
            old_ef = self.current_ef_search
            new_ef = decision.new_ef_search
            
            self.current_ef_search = new_ef
            self.last_tune_time = datetime.now()
            
            decision.success = True
            self.tuning_decisions.append(decision)
            
            logger.info(f"🔧 Auto-tuned efSearch: {old_ef} → {new_ef} ({decision.trigger_reason})")
            
        except Exception as e:
            decision.success = False
            self.tuning_decisions.append(decision)
            logger.error(f"Auto-tuning failed: {e}")
    
    def _check_sla_violations(self):
        """Check for SLA violations and trigger alerts."""
        current_metrics = self.get_current_metrics()
        violations = []
        
        # Latency SLA
        if current_metrics.p95_latency > self.target_p95_ms:
            violations.append(SLAViolation(
                timestamp=datetime.now(),
                metric="p95_latency",
                threshold=self.target_p95_ms,
                actual_value=current_metrics.p95_latency,
                severity="critical" if current_metrics.p95_latency > self.target_p95_ms * 1.5 else "warning",
                description=f"P95 latency {current_metrics.p95_latency:.1f}ms exceeds target {self.target_p95_ms}ms"
            ))
        
        # Error rate SLA
        if current_metrics.error_rate > 0.01:  # 1%
            violations.append(SLAViolation(
                timestamp=datetime.now(),
                metric="error_rate",
                threshold=0.01,
                actual_value=current_metrics.error_rate,
                severity="critical" if current_metrics.error_rate > 0.05 else "warning",
                description=f"Error rate {current_metrics.error_rate:.1%} exceeds 1% threshold"
            ))
        
        # Abstention rate SLA
        if current_metrics.abstention_rate > 0.20:  # 20%
            violations.append(SLAViolation(
                timestamp=datetime.now(),
                metric="abstention_rate", 
                threshold=0.20,
                actual_value=current_metrics.abstention_rate,
                severity="warning",
                description=f"Abstention rate {current_metrics.abstention_rate:.1%} exceeds 20% threshold"
            ))
        
        # Resource SLAs
        if current_metrics.memory_percent > 90:
            violations.append(SLAViolation(
                timestamp=datetime.now(),
                metric="memory_usage",
                threshold=90.0,
                actual_value=current_metrics.memory_percent,
                severity="critical",
                description=f"Memory usage {current_metrics.memory_percent:.1f}% exceeds 90% threshold"
            ))
        
        # Record violations and trigger alerts
        for violation in violations:
            self.sla_violations.append(violation)
            self._trigger_alert(violation)
    
    def _trigger_alert(self, violation: SLAViolation):
        """Trigger alert for SLA violation."""
        logger.warning(f"🚨 SLA Violation [{violation.severity}]: {violation.description}")
        
        # Call registered alert callbacks
        for callback in self.alert_callbacks:
            try:
                callback(violation)
            except Exception as e:
                logger.error(f"Alert callback failed: {e}")
    
    def add_alert_callback(self, callback):
        """Add callback function for SLA violations."""
        self.alert_callbacks.append(callback)
    
    def set_baseline_metrics(self, metrics: PerformanceMetrics):
        """Set baseline metrics for degradation detection."""
        self.baseline_metrics = metrics
        logger.info(f"Baseline metrics set: P95={metrics.p95_latency:.1f}ms, Accuracy={metrics.accuracy:.3f}")
    
    def detect_performance_degradation(self) -> Dict[str, str]:
        """Detect performance degradation compared to baseline."""
        if not self.baseline_metrics:
            return {}
        
        current = self.get_current_metrics()
        baseline = self.baseline_metrics
        degradations = {}
        
        # Latency degradation (20% worse)
        if current.p95_latency > baseline.p95_latency * 1.2:
            degradations["latency"] = f"{current.p95_latency:.1f}ms vs baseline {baseline.p95_latency:.1f}ms (+{((current.p95_latency/baseline.p95_latency-1)*100):.1f}%)"
        
        # Accuracy degradation (5% worse)
        if current.accuracy < baseline.accuracy - 0.05:
            degradations["accuracy"] = f"{current.accuracy:.3f} vs baseline {baseline.accuracy:.3f} ({(current.accuracy-baseline.accuracy):.3f})"
        
        # Throughput degradation (20% worse)
        if current.throughput_qps < baseline.throughput_qps * 0.8:
            degradations["throughput"] = f"{current.throughput_qps:.1f} QPS vs baseline {baseline.throughput_qps:.1f} QPS ({((current.throughput_qps/baseline.throughput_qps-1)*100):.1f}%)"
        
        return degradations
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """Get comprehensive performance summary."""
        current_metrics = self.get_current_metrics()
        degradations = self.detect_performance_degradation()
        
        # Recent tuning decisions
        recent_tuning = list(self.tuning_decisions)[-5:] if self.tuning_decisions else []
        
        # Recent SLA violations
        recent_violations = [v for v in self.sla_violations if v.timestamp > datetime.now() - timedelta(hours=1)]
        
        return {
            "current_metrics": asdict(current_metrics),
            "performance_gates": {
                "p95_latency_gate": {
                    "target": self.target_p95_ms,
                    "actual": current_metrics.p95_latency,
                    "passed": current_metrics.p95_latency <= self.target_p95_ms
                },
                "error_rate_gate": {
                    "target": 0.01,
                    "actual": current_metrics.error_rate,
                    "passed": current_metrics.error_rate <= 0.01
                },
                "abstention_rate_gate": {
                    "target": 0.20,
                    "actual": current_metrics.abstention_rate,
                    "passed": current_metrics.abstention_rate <= 0.20
                }
            },
            "auto_tuning": {
                "enabled": self.auto_tune_enabled,
                "current_ef_search": self.current_ef_search,
                "last_tune_time": self.last_tune_time.isoformat(),
                "recent_decisions": [asdict(d) for d in recent_tuning]
            },
            "degradations": degradations,
            "sla_violations": [asdict(v) for v in recent_violations],
            "statistics": {
                "total_requests": self.request_count,
                "total_errors": self.error_count,
                "total_abstentions": self.abstention_count,
                "uptime_hours": (datetime.now() - self.last_tune_time).total_seconds() / 3600
            }
        }
    
    def save_performance_history(self, file_path: str):
        """Save performance history to file."""
        history_data = {
            "metrics_history": [asdict(self.get_current_metrics())],
            "tuning_decisions": [asdict(d) for d in self.tuning_decisions],
            "sla_violations": [asdict(v) for v in self.sla_violations],
            "baseline_metrics": asdict(self.baseline_metrics) if self.baseline_metrics else None,
            "config": {
                "target_p95_ms": self.target_p95_ms,
                "min_ef_search": self.min_ef_search,
                "max_ef_search": self.max_ef_search,
                "performance_window": self.performance_window
            }
        }
        
        with open(file_path, 'w') as f:
            json.dump(history_data, f, indent=2, default=str)
        
        logger.info(f"Performance history saved to {file_path}")


class AcceptanceGates:
    """Comprehensive acceptance gates for model deployment."""
    
    def __init__(self):
        self.gates = {
            "metrics_gate": {
                "min_r_at_5": 0.90,
                "min_mrr": 0.70,
                "min_accuracy": 0.85
            },
            "calibration_gate": {
                "max_ece": 0.08,
                "min_confidence_coverage": 0.85
            },
            "latency_gate": {
                "max_p95_ms": 200.0,
                "max_p99_ms": 500.0
            },
            "resource_gate": {
                "max_memory_gb": 8.0,
                "max_cpu_percent": 80.0
            },
            "quality_gate": {
                "min_canary_pass_rate": 0.95,
                "max_abstention_rate": 0.20,
                "max_error_rate": 0.01
            }
        }
    
    def check_metrics_gate(self, metrics: Dict[str, float]) -> bool:
        """Check if metrics meet acceptance criteria."""
        gate = self.gates["metrics_gate"]
        
        checks = [
            metrics.get("r_at_5", 0.0) >= gate["min_r_at_5"],
            metrics.get("mrr", 0.0) >= gate["min_mrr"],
            metrics.get("accuracy", 0.0) >= gate["min_accuracy"]
        ]
        
        return all(checks)
    
    def check_calibration_gate(self, calibration_metrics: Dict[str, float]) -> bool:
        """Check if calibration meets acceptance criteria."""
        gate = self.gates["calibration_gate"]
        
        checks = [
            calibration_metrics.get("ece", 1.0) <= gate["max_ece"],
            calibration_metrics.get("confidence_coverage", 0.0) >= gate["min_confidence_coverage"]
        ]
        
        return all(checks)
    
    def check_latency_gate(self, performance_metrics: PerformanceMetrics) -> bool:
        """Check if latency meets acceptance criteria."""
        gate = self.gates["latency_gate"]
        
        checks = [
            performance_metrics.p95_latency <= gate["max_p95_ms"],
            performance_metrics.p99_latency <= gate["max_p99_ms"]
        ]
        
        return all(checks)
    
    def check_resource_gate(self, performance_metrics: PerformanceMetrics) -> bool:
        """Check if resource usage meets acceptance criteria."""
        gate = self.gates["resource_gate"]
        
        checks = [
            performance_metrics.memory_used_gb <= gate["max_memory_gb"],
            performance_metrics.cpu_percent <= gate["max_cpu_percent"]
        ]
        
        return all(checks)
    
    def check_quality_gate(self, quality_metrics: Dict[str, float]) -> bool:
        """Check if quality metrics meet acceptance criteria."""
        gate = self.gates["quality_gate"]
        
        checks = [
            quality_metrics.get("canary_pass_rate", 0.0) >= gate["min_canary_pass_rate"],
            quality_metrics.get("abstention_rate", 1.0) <= gate["max_abstention_rate"],
            quality_metrics.get("error_rate", 1.0) <= gate["max_error_rate"]
        ]
        
        return all(checks)
    
    def run_acceptance_gates(self, 
                           metrics: Dict[str, float],
                           calibration_metrics: Dict[str, float],
                           performance_metrics: PerformanceMetrics,
                           quality_metrics: Dict[str, float]) -> Dict[str, bool]:
        """Run all acceptance gates."""
        
        gate_results = {
            "metrics_gate": self.check_metrics_gate(metrics),
            "calibration_gate": self.check_calibration_gate(calibration_metrics),
            "latency_gate": self.check_latency_gate(performance_metrics),
            "resource_gate": self.check_resource_gate(performance_metrics),
            "quality_gate": self.check_quality_gate(quality_metrics)
        }
        
        all_passed = all(gate_results.values())
        gate_results["all_gates_passed"] = all_passed
        
        if not all_passed:
            failed_gates = [gate for gate, passed in gate_results.items() if not passed and gate != "all_gates_passed"]
            logger.error(f"🚨 Acceptance gates FAILED: {failed_gates}")
            raise ValueError(f"Acceptance gates failed: {failed_gates}")
        else:
            logger.info("✅ All acceptance gates PASSED")
        
        return gate_results


def optimize_faiss_performance(index: faiss.Index, enable_gpu: bool = True) -> faiss.Index:
    """Optimize FAISS performance with threading and GPU acceleration."""
    
    # Pin FAISS threads for consistent performance
    max_threads = min(8, os.cpu_count() or 1)
    faiss.omp_set_num_threads(max_threads)
    logger.info(f"🧵 FAISS threads set to {max_threads}")
    
    # Enable GPU if available and requested
    if enable_gpu and torch.cuda.is_available():
        try:
            res = faiss.StandardGpuResources()
            gpu_index = faiss.index_cpu_to_gpu(res, 0, index)
            logger.info("🚀 FAISS GPU acceleration enabled")
            return gpu_index
        except Exception as e:
            logger.warning(f"GPU acceleration failed, using CPU: {e}")
    
    logger.info("💻 Using FAISS CPU index")
    return index


def monitor_resource_usage() -> Dict[str, float]:
    """Monitor system resource usage."""
    cpu_percent = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    
    return {
        "cpu_percent": cpu_percent,
        "memory_percent": memory.percent,
        "memory_used_gb": memory.used / (1024**3),
        "memory_available_gb": memory.available / (1024**3),
        "disk_usage_percent": disk.percent,
        "disk_free_gb": disk.free / (1024**3)
    }


def check_sla_violations(performance_metrics: PerformanceMetrics) -> List[str]:
    """Check for SLA violations."""
    violations = []
    
    if performance_metrics.p95_latency > 200:
        violations.append(f"SLA: P95 latency {performance_metrics.p95_latency:.1f}ms > 200ms")
    
    if performance_metrics.error_rate > 0.01:
        violations.append(f"SLA: Error rate {performance_metrics.error_rate:.1%} > 1%")
    
    if performance_metrics.abstention_rate > 0.20:
        violations.append(f"SLA: Abstention rate {performance_metrics.abstention_rate:.1%} > 20%")
    
    if performance_metrics.memory_percent > 90:
        violations.append(f"SLA: Memory usage {performance_metrics.memory_percent:.1f}% > 90%")
    
    if performance_metrics.cpu_percent > 95:
        violations.append(f"SLA: CPU usage {performance_metrics.cpu_percent:.1f}% > 95%")
    
    return violations

