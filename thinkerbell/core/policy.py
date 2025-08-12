#!/usr/bin/env python3
"""
Bulletproof Policy Module - Single Source of Truth
================================================

Centralizes all k-kerneling, confidence gates, and calibration logic for
consistent behavior across training (build_index_and_eval.py) and 
inference (faiss_service.py).

Features:
- K-kerneling with exponential weighting
- Confidence-based abstention gates
- Temperature calibration
- Mahalanobis OOD detection
- Auto-tuning efSearch optimization
- Comprehensive evaluation metrics
- Health check utilities

Usage:
    from core.policy import (
        kernel_probabilities, make_decision, fit_temperature,
        compute_template_centroids, DEFAULT_POLICY
    )
"""

import json
import math
import logging
import time
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any, Union
from collections import defaultdict
import numpy as np

logger = logging.getLogger(__name__)

# Default policy configuration - single source of truth
DEFAULT_POLICY = {
    # K-kerneling parameters
    "kernel_alpha": 8.0,                # Exponential weighting strength
    
    # Confidence gate thresholds
    "abstain_p_min": 0.55,             # Minimum confidence to commit
    "abstain_margin_min": 0.15,         # Minimum margin between top-2
    "abstain_entropy_max": 1.2,         # Maximum entropy to commit
    
    # OOD detection
    "ood_maha_tau": 3.0,               # Mahalanobis distance threshold
    
    # FAISS performance tuning
    "efSearch_default": 64,             # Default efSearch parameter
    "efSearch_min": 32,                 # Minimum efSearch for auto-tuning
    "efSearch_max": 128,                # Maximum efSearch
    "latency_target_ms": 200,           # Target p95 latency
    "accuracy_tolerance": 0.015,        # Max accuracy drop for speed (1.5%)
    
    # Temperature calibration
    "temperature_bounds": [0.1, 10.0],  # Temperature scaling bounds
    
    # Health checks
    "canary_pass_rate": 1.0,           # Required canary pass rate
    "canary_timeout_ms": 1000,         # Max time per canary query
    
    # Performance monitoring
    "latency_window_size": 100,        # Sliding window for latency tracking
    "accuracy_window_size": 50,        # Window for accuracy monitoring
    "auto_tune_interval": 100,         # Requests between auto-tune checks
}


def validate_policy(policy: Dict[str, Any]) -> bool:
    """Validate policy configuration parameters."""
    
    required_keys = [
        "kernel_alpha", "abstain_p_min", "abstain_margin_min", 
        "abstain_entropy_max", "ood_maha_tau", "efSearch_default"
    ]
    
    for key in required_keys:
        if key not in policy:
            logger.error(f"Missing required policy key: {key}")
            return False
    
    # Validate ranges
    if not (0.0 < policy["abstain_p_min"] < 1.0):
        logger.error(f"Invalid abstain_p_min: {policy['abstain_p_min']}")
        return False
        
    if not (0.0 < policy["abstain_margin_min"] < 1.0):
        logger.error(f"Invalid abstain_margin_min: {policy['abstain_margin_min']}")
        return False
        
    if policy["abstain_entropy_max"] < 0:
        logger.error(f"Invalid abstain_entropy_max: {policy['abstain_entropy_max']}")
        return False
    
    if policy["ood_maha_tau"] <= 0:
        logger.error(f"Invalid ood_maha_tau: {policy['ood_maha_tau']}")
        return False
        
    if not (16 <= policy["efSearch_default"] <= 512):
        logger.error(f"Invalid efSearch_default: {policy['efSearch_default']}")
        return False
    
    logger.info("Policy validation passed")
    return True


# ============================================================================
# K-KERNELING FUNCTIONS
# ============================================================================

def kernel_probabilities(hits: List[Tuple[float, str]], alpha: float = 8.0) -> Tuple[List[Tuple[str, float]], Dict[str, float], float, float]:
    """
    Convert FAISS hits to kernel-weighted probabilities.
    
    Args:
        hits: List of (score, template_id) tuples from FAISS search
        alpha: Exponential weighting strength (higher = more peaked)
        
    Returns:
        ranked: List of (template_id, probability) sorted by probability desc
        probs: Dict mapping template_id to probability
        entropy: Shannon entropy of probability distribution
        margin: Difference between top-2 probabilities
    """
    
    if not hits:
        return [], {}, float('inf'), 0.0
    
    # Compute exponential weights per template
    per_class = defaultdict(float)
    for score, template_id in hits:
        weight = math.exp(alpha * float(score))
        per_class[template_id] += weight
    
    # Normalize to probabilities
    total_weight = sum(per_class.values())
    if total_weight == 0:
        total_weight = 1.0
        
    probs = {tpl: w / total_weight for tpl, w in per_class.items()}
    
    # Rank by probability
    ranked = sorted(probs.items(), key=lambda x: x[1], reverse=True)
    
    # Calculate confidence metrics
    prob_values = sorted(probs.values(), reverse=True)
    
    # Shannon entropy
    entropy = -sum(p * math.log(p) for p in prob_values if p > 0)
    
    # Margin between top-2
    if len(prob_values) >= 2:
        margin = prob_values[0] - prob_values[1]
    else:
        margin = prob_values[0] if prob_values else 0.0
    
    return ranked, probs, entropy, margin


def compute_confidence_metrics(probs: Dict[str, float]) -> Tuple[float, float, float]:
    """
    Calculate confidence metrics from probability distribution.
    
    Args:
        probs: Template probability distribution
        
    Returns:
        top_prob: Highest probability
        entropy: Shannon entropy
        margin: Difference between top-2 probabilities
    """
    
    if not probs:
        return 0.0, float('inf'), 0.0
    
    prob_values = sorted(probs.values(), reverse=True)
    
    # Top probability
    top_prob = prob_values[0]
    
    # Shannon entropy
    entropy = -sum(p * math.log(p) for p in prob_values if p > 0)
    
    # Margin between top-2
    if len(prob_values) >= 2:
        margin = prob_values[0] - prob_values[1]
    else:
        margin = top_prob
    
    return top_prob, entropy, margin


def apply_temperature_calibration(probs: Dict[str, float], temperature: float) -> Dict[str, float]:
    """
    Apply temperature scaling to probability distribution.
    
    Args:
        probs: Original probability distribution
        temperature: Temperature parameter T (T>1 smooths, T<1 sharpens)
        
    Returns:
        calibrated_probs: Temperature-scaled probabilities
    """
    
    if not probs or temperature <= 0:
        return probs
    
    # Convert to logits, apply temperature, convert back
    calibrated_probs = {}
    
    # Compute logits (avoiding log(0))
    logits = {}
    for template, prob in probs.items():
        logits[template] = math.log(max(prob, 1e-8))
    
    # Apply temperature scaling
    scaled_logits = {template: logit / temperature for template, logit in logits.items()}
    
    # Convert back to probabilities via softmax
    max_logit = max(scaled_logits.values())
    exp_logits = {template: math.exp(logit - max_logit) for template, logit in scaled_logits.items()}
    
    total_exp = sum(exp_logits.values())
    calibrated_probs = {template: exp_val / total_exp for template, exp_val in exp_logits.items()}
    
    return calibrated_probs


# ============================================================================
# CONFIDENCE GATE LOGIC
# ============================================================================

def should_abstain(probs: Dict[str, float], entropy: float, margin: float, policy: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Decision logic for abstaining vs committing based on confidence.
    
    Args:
        probs: Template probability distribution
        entropy: Shannon entropy of distribution
        margin: Margin between top-2 probabilities
        policy: Policy configuration
        
    Returns:
        should_abstain: True if should abstain (route to fallback)
        reason: Human-readable reason for decision
    """
    
    if not probs:
        return True, "Empty probability distribution"
    
    top_prob = max(probs.values())
    
    # Check confidence thresholds
    if top_prob < policy["abstain_p_min"]:
        return True, f"Low confidence: {top_prob:.3f} < {policy['abstain_p_min']}"
        
    if margin < policy["abstain_margin_min"]:
        return True, f"Low margin: {margin:.3f} < {policy['abstain_margin_min']}"
        
    if entropy > policy["abstain_entropy_max"]:
        return True, f"High entropy: {entropy:.3f} > {policy['abstain_entropy_max']}"
    
    return False, f"High confidence: p={top_prob:.3f}, margin={margin:.3f}, entropy={entropy:.3f}"


def should_flag_ood(maha_distance: float, policy: Dict[str, Any]) -> Tuple[bool, str]:
    """
    OOD detection based on Mahalanobis distance.
    
    Args:
        maha_distance: Mahalanobis distance to nearest template centroid
        policy: Policy configuration
        
    Returns:
        is_ood: True if input is out-of-distribution
        reason: Human-readable reason
    """
    
    threshold = policy["ood_maha_tau"]
    
    if maha_distance > threshold:
        return True, f"OOD detected: distance {maha_distance:.3f} > {threshold}"
    
    return False, f"In-distribution: distance {maha_distance:.3f} <= {threshold}"


def make_decision(probs: Dict[str, float], entropy: float, margin: float, 
                 maha_distance: float, policy: Dict[str, Any]) -> Tuple[str, str]:
    """
    Central decision function: commit/abstain/ood routing.
    
    Args:
        probs: Template probability distribution
        entropy: Shannon entropy
        margin: Margin between top-2 probabilities
        maha_distance: Mahalanobis distance to nearest centroid
        policy: Policy configuration
        
    Returns:
        decision: "commit" | "abstain_fallback" | "ood_fallback"
        reason: Human-readable decision reason
    """
    
    # Check OOD first (most serious)
    is_ood, ood_reason = should_flag_ood(maha_distance, policy)
    if is_ood:
        return "ood_fallback", ood_reason
    
    # Check confidence gates
    abstain, abstain_reason = should_abstain(probs, entropy, margin, policy)
    if abstain:
        return "abstain_fallback", abstain_reason
    
    # High confidence - commit to prediction
    top_prob = max(probs.values()) if probs else 0.0
    return "commit", f"High confidence commit: p={top_prob:.3f}"


# ============================================================================
# CALIBRATION UTILITIES
# ============================================================================

def temperature_calibration_loss(logits: np.ndarray, labels: np.ndarray, temperature: float) -> float:
    """
    Negative log-likelihood loss for temperature calibration.
    
    Args:
        logits: Raw model logits [N, C]
        labels: True class indices [N]
        temperature: Temperature parameter
        
    Returns:
        nll_loss: Negative log-likelihood loss
    """
    
    # Apply temperature scaling
    scaled_logits = logits / temperature
    
    # Compute softmax probabilities
    exp_logits = np.exp(scaled_logits - np.max(scaled_logits, axis=1, keepdims=True))
    probs = exp_logits / np.sum(exp_logits, axis=1, keepdims=True)
    
    # Compute NLL
    log_probs = np.log(probs + 1e-8)
    nll = -np.mean(log_probs[np.arange(len(labels)), labels])
    
    return nll


def fit_temperature(logits: np.ndarray, labels: np.ndarray, 
                   bounds: Tuple[float, float] = (0.1, 10.0)) -> float:
    """
    Learn optimal temperature T using golden section search.
    
    Args:
        logits: Model logits [N, C]
        labels: True class indices [N]
        bounds: Temperature search bounds
        
    Returns:
        optimal_temperature: Best temperature parameter
    """
    
    def objective(T):
        return temperature_calibration_loss(logits, labels, T)
    
    # Golden section search for minimum
    phi = (1 + math.sqrt(5)) / 2
    resphi = 2 - phi
    
    # Initialize
    a, b = bounds
    tol = 1e-5
    
    # Shrink interval
    x1 = a + resphi * (b - a)
    x2 = a + (1 - resphi) * (b - a)
    f1 = objective(x1)
    f2 = objective(x2)
    
    while abs(b - a) > tol:
        if f1 < f2:
            b = x2
            x2 = x1
            f2 = f1
            x1 = a + resphi * (b - a)
            f1 = objective(x1)
        else:
            a = x1
            x1 = x2
            f1 = f2
            x2 = a + (1 - resphi) * (b - a)
            f2 = objective(x2)
    
    optimal_temperature = (a + b) / 2
    logger.info(f"Optimal temperature: {optimal_temperature:.4f}")
    
    return optimal_temperature


def expected_calibration_error(probs: np.ndarray, labels: np.ndarray, n_bins: int = 10) -> float:
    """
    Compute Expected Calibration Error (ECE) for calibration quality.
    
    Args:
        probs: Predicted probabilities [N, C]
        labels: True class indices [N]
        n_bins: Number of calibration bins
        
    Returns:
        ece: Expected calibration error
    """
    
    # Get predicted probabilities and classes
    pred_probs = np.max(probs, axis=1)
    pred_classes = np.argmax(probs, axis=1)
    
    # Compute accuracy
    accuracies = (pred_classes == labels).astype(float)
    
    # Bin boundaries
    bin_boundaries = np.linspace(0, 1, n_bins + 1)
    bin_lowers = bin_boundaries[:-1]
    bin_uppers = bin_boundaries[1:]
    
    ece = 0.0
    
    for bin_lower, bin_upper in zip(bin_lowers, bin_uppers):
        # Identify samples in this bin
        in_bin = (pred_probs > bin_lower) & (pred_probs <= bin_upper)
        prop_in_bin = in_bin.mean()
        
        if prop_in_bin > 0:
            # Compute accuracy and confidence in this bin
            accuracy_in_bin = accuracies[in_bin].mean()
            avg_confidence_in_bin = pred_probs[in_bin].mean()
            
            # Add to ECE
            ece += np.abs(avg_confidence_in_bin - accuracy_in_bin) * prop_in_bin
    
    return ece


# ============================================================================
# OOD DETECTION
# ============================================================================

def compute_template_centroids(embeddings: np.ndarray, labels: List[str]) -> Tuple[Dict[str, np.ndarray], np.ndarray]:
    """
    Compute per-template centroids and shared diagonal covariance matrix.
    
    Args:
        embeddings: Embedding vectors [N, D]
        labels: Template labels [N]
        
    Returns:
        centroids: Dict mapping template to centroid vector
        cov_diag: Shared diagonal covariance matrix [D]
    """
    
    # Group embeddings by template
    template_embeddings = defaultdict(list)
    for emb, label in zip(embeddings, labels):
        template_embeddings[label].append(emb)
    
    # Compute centroids
    centroids = {}
    for template, embs in template_embeddings.items():
        centroids[template] = np.mean(embs, axis=0)
    
    # Compute shared diagonal covariance
    all_diffs = []
    for template, embs in template_embeddings.items():
        centroid = centroids[template]
        diffs = np.array(embs) - centroid
        all_diffs.extend(diffs)
    
    if all_diffs:
        cov_diag = np.var(all_diffs, axis=0)
        # Add regularization to prevent numerical issues
        cov_diag = np.maximum(cov_diag, 1e-6)
    else:
        cov_diag = np.ones(embeddings.shape[1]) * 1e-6
    
    logger.info(f"Computed centroids for {len(centroids)} templates")
    logger.info(f"Covariance diagonal shape: {cov_diag.shape}")
    
    return centroids, cov_diag


def mahalanobis_distance(embedding: np.ndarray, centroid: np.ndarray, cov_diag_inv: np.ndarray) -> float:
    """
    Compute Mahalanobis distance to template centroid.
    
    Args:
        embedding: Query embedding vector [D]
        centroid: Template centroid vector [D]
        cov_diag_inv: Inverse diagonal covariance [D]
        
    Returns:
        distance: Mahalanobis distance
    """
    
    diff = embedding - centroid
    distance = np.sqrt(np.sum(diff**2 * cov_diag_inv))
    
    return distance


def detect_ood(embedding: np.ndarray, centroids: Dict[str, np.ndarray], 
               cov_diag_inv: np.ndarray, policy: Dict[str, Any]) -> Tuple[bool, float, str]:
    """
    OOD detection pipeline using Mahalanobis distance.
    
    Args:
        embedding: Query embedding vector
        centroids: Template centroid vectors
        cov_diag_inv: Inverse diagonal covariance
        policy: Policy configuration
        
    Returns:
        is_ood: True if out-of-distribution
        min_distance: Minimum Mahalanobis distance to any centroid
        nearest_template: Template with minimum distance
    """
    
    if not centroids:
        return True, float('inf'), "no_templates"
    
    # Find minimum distance to any template centroid
    min_distance = float('inf')
    nearest_template = None
    
    for template, centroid in centroids.items():
        distance = mahalanobis_distance(embedding, centroid, cov_diag_inv)
        if distance < min_distance:
            min_distance = distance
            nearest_template = template
    
    # Check against threshold
    is_ood = min_distance > policy["ood_maha_tau"]
    
    return is_ood, min_distance, nearest_template or "unknown"


# ============================================================================
# PERFORMANCE UTILITIES
# ============================================================================

def auto_tune_efSearch(current_ef: int, latency_p95: float, accuracy_drop: float, 
                      policy: Dict[str, Any]) -> Tuple[int, str]:
    """
    Auto-tune efSearch based on performance metrics.
    
    Args:
        current_ef: Current efSearch value
        latency_p95: Current p95 latency in ms
        accuracy_drop: Recent accuracy drop (0.0 = no drop)
        policy: Policy configuration
        
    Returns:
        new_ef: New efSearch value
        reason: Tuning decision reason
    """
    
    target_latency = policy["latency_target_ms"]
    tolerance = policy["accuracy_tolerance"]
    min_ef = policy["efSearch_min"]
    max_ef = policy["efSearch_max"]
    
    # If accuracy dropped too much, increase efSearch
    if accuracy_drop > tolerance:
        new_ef = min(current_ef * 2, max_ef)
        reason = f"Accuracy drop {accuracy_drop:.3f} > {tolerance}, increasing efSearch"
        
    # If latency too high, decrease efSearch
    elif latency_p95 > target_latency:
        new_ef = max(current_ef // 2, min_ef)
        reason = f"Latency {latency_p95:.1f}ms > {target_latency}ms, decreasing efSearch"
        
    # Performance acceptable
    else:
        new_ef = current_ef
        reason = f"Performance OK: latency={latency_p95:.1f}ms, accuracy_drop={accuracy_drop:.3f}"
    
    # Clamp to bounds
    new_ef = max(min_ef, min(new_ef, max_ef))
    
    return new_ef, reason


def load_artifacts(base_path: str) -> Dict[str, Any]:
    """
    Load all policy artifacts from disk.
    
    Args:
        base_path: Base directory containing artifacts
        
    Returns:
        artifacts: Dict containing loaded artifacts
    """
    
    base = Path(base_path)
    artifacts = {}
    
    try:
        # Load policy configuration
        policy_path = base / "faiss_indices" / "policy.json"
        if policy_path.exists():
            with open(policy_path, 'r') as f:
                artifacts['policy'] = json.load(f)
            logger.info(f"Loaded policy from {policy_path}")
        else:
            artifacts['policy'] = DEFAULT_POLICY.copy()
            logger.warning(f"Policy file not found, using default")
        
        # Load temperature calibration
        calib_path = base / "artifacts" / "eval" / "calibration.json"
        if calib_path.exists():
            with open(calib_path, 'r') as f:
                artifacts['calibration'] = json.load(f)
            logger.info(f"Loaded calibration from {calib_path}")
        else:
            artifacts['calibration'] = {'temperature': 1.0}
            logger.warning("Calibration file not found, using T=1.0")
        
        # Load template centroids
        centroids_path = base / "faiss_indices" / "centroids.npy"
        if centroids_path.exists():
            centroids_array = np.load(centroids_path, allow_pickle=True)
            artifacts['centroids'] = centroids_array.item() if centroids_array.dtype == object else {}
            logger.info(f"Loaded centroids from {centroids_path}")
        else:
            artifacts['centroids'] = {}
            logger.warning("Centroids file not found")
        
        # Load covariance diagonal
        cov_path = base / "faiss_indices" / "cov_diag.npy"
        if cov_path.exists():
            artifacts['cov_diag'] = np.load(cov_path)
            artifacts['cov_diag_inv'] = 1.0 / artifacts['cov_diag']
            logger.info(f"Loaded covariance from {cov_path}")
        else:
            artifacts['cov_diag'] = np.ones(384) * 1e-6  # Default dimension
            artifacts['cov_diag_inv'] = 1.0 / artifacts['cov_diag']
            logger.warning("Covariance file not found, using identity")
        
        # Load canary queries
        canary_path = base / "artifacts" / "eval" / "canaries.json"
        if canary_path.exists():
            with open(canary_path, 'r') as f:
                artifacts['canaries'] = json.load(f)
            logger.info(f"Loaded canaries from {canary_path}")
        else:
            artifacts['canaries'] = []
            logger.warning("Canaries file not found")
            
    except Exception as e:
        logger.error(f"Error loading artifacts: {e}")
        # Return minimal defaults
        artifacts = {
            'policy': DEFAULT_POLICY.copy(),
            'calibration': {'temperature': 1.0},
            'centroids': {},
            'cov_diag': np.ones(384) * 1e-6,
            'cov_diag_inv': np.ones(384) * 1e6,
            'canaries': []
        }
    
    return artifacts


# ============================================================================
# EVALUATION HELPERS
# ============================================================================

def evaluate_with_confidence(predictions: List[str], true_labels: List[str], 
                           decisions: List[str], policy: Dict[str, Any]) -> Dict[str, float]:
    """
    Evaluation including abstention and OOD rates.
    
    Args:
        predictions: Predicted template IDs
        true_labels: True template IDs
        decisions: Decision types ("commit", "abstain_fallback", "ood_fallback")
        policy: Policy configuration
        
    Returns:
        metrics: Comprehensive evaluation metrics
    """
    
    if len(predictions) != len(true_labels) or len(predictions) != len(decisions):
        raise ValueError("All input lists must have same length")
    
    metrics = {}
    
    # Overall statistics
    total = len(predictions)
    commit_count = sum(1 for d in decisions if d == "commit")
    abstain_count = sum(1 for d in decisions if d == "abstain_fallback")
    ood_count = sum(1 for d in decisions if d == "ood_fallback")
    
    metrics['total_samples'] = total
    metrics['commit_rate'] = commit_count / total if total > 0 else 0.0
    metrics['abstention_rate'] = abstain_count / total if total > 0 else 0.0
    metrics['ood_rate'] = ood_count / total if total > 0 else 0.0
    
    # Accuracy on committed predictions only
    commit_correct = sum(1 for pred, true, dec in zip(predictions, true_labels, decisions)
                        if dec == "commit" and pred == true)
    
    metrics['commit_accuracy'] = commit_correct / commit_count if commit_count > 0 else 0.0
    
    # Overall accuracy (including fallbacks as incorrect)
    overall_correct = sum(1 for pred, true in zip(predictions, true_labels) if pred == true)
    metrics['overall_accuracy'] = overall_correct / total if total > 0 else 0.0
    
    # Coverage-accuracy tradeoff
    if commit_count > 0:
        metrics['coverage_accuracy_product'] = metrics['commit_rate'] * metrics['commit_accuracy']
    else:
        metrics['coverage_accuracy_product'] = 0.0
    
    return metrics


def compute_decision_metrics(decisions: List[str], true_labels: List[str]) -> Dict[str, Any]:
    """
    Compute decision-specific metrics.
    
    Args:
        decisions: Decision types per sample
        true_labels: True template labels
        
    Returns:
        decision_metrics: Breakdown by decision type
    """
    
    from collections import Counter
    
    decision_counts = Counter(decisions)
    total = len(decisions)
    
    metrics = {
        'decision_counts': dict(decision_counts),
        'decision_rates': {k: v/total for k, v in decision_counts.items()} if total > 0 else {}
    }
    
    # Per-decision type analysis
    for decision_type in ['commit', 'abstain_fallback', 'ood_fallback']:
        indices = [i for i, d in enumerate(decisions) if d == decision_type]
        
        if indices:
            labels_subset = [true_labels[i] for i in indices]
            label_dist = Counter(labels_subset)
            
            metrics[f'{decision_type}_template_distribution'] = dict(label_dist)
        else:
            metrics[f'{decision_type}_template_distribution'] = {}
    
    return metrics


def run_canary_tests(search_function, canary_queries: List[Dict], policy: Dict[str, Any]) -> Dict[str, Any]:
    """
    Health check with known good queries.
    
    Args:
        search_function: Function that takes query text and returns prediction
        canary_queries: List of {"query": str, "expected": str} dicts
        policy: Policy configuration
        
    Returns:
        canary_results: Test results and statistics
    """
    
    if not canary_queries:
        return {
            'pass_rate': 1.0,
            'total_tests': 0,
            'passed_tests': 0,
            'failed_tests': [],
            'avg_latency_ms': 0.0
        }
    
    passed = 0
    failed_tests = []
    latencies = []
    
    for i, canary in enumerate(canary_queries):
        query = canary.get('query', '')
        expected = canary.get('expected', '')
        
        try:
            # Time the query
            start_time = time.time()
            result = search_function(query)
            latency_ms = (time.time() - start_time) * 1000
            
            latencies.append(latency_ms)
            
            # Check timeout
            if latency_ms > policy.get('canary_timeout_ms', 1000):
                failed_tests.append({
                    'test_id': i,
                    'query': query,
                    'expected': expected,
                    'error': f'Timeout: {latency_ms:.1f}ms'
                })
                continue
            
            # Check prediction
            prediction = result.get('template_id', '') if isinstance(result, dict) else str(result)
            
            if prediction == expected:
                passed += 1
            else:
                failed_tests.append({
                    'test_id': i,
                    'query': query,
                    'expected': expected,
                    'predicted': prediction,
                    'latency_ms': latency_ms
                })
                
        except Exception as e:
            failed_tests.append({
                'test_id': i,
                'query': query,
                'expected': expected,
                'error': str(e)
            })
    
    total_tests = len(canary_queries)
    pass_rate = passed / total_tests if total_tests > 0 else 0.0
    avg_latency = np.mean(latencies) if latencies else 0.0
    
    results = {
        'pass_rate': pass_rate,
        'total_tests': total_tests,
        'passed_tests': passed,
        'failed_tests': failed_tests,
        'avg_latency_ms': avg_latency
    }
    
    if pass_rate < policy.get('canary_pass_rate', 1.0):
        logger.warning(f"Canary pass rate {pass_rate:.3f} below threshold {policy['canary_pass_rate']}")
    else:
        logger.info(f"Canary tests passed: {passed}/{total_tests} ({pass_rate:.3f})")
    
    return results


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def save_policy(policy: Dict[str, Any], path: str):
    """Save policy configuration to JSON file."""
    
    with open(path, 'w') as f:
        json.dump(policy, f, indent=2)
    
    logger.info(f"Saved policy to {path}")


def load_policy(path: str) -> Dict[str, Any]:
    """Load policy configuration from JSON file."""
    
    try:
        with open(path, 'r') as f:
            policy = json.load(f)
        
        # Validate and merge with defaults
        merged_policy = DEFAULT_POLICY.copy()
        merged_policy.update(policy)
        
        if validate_policy(merged_policy):
            logger.info(f"Loaded policy from {path}")
            return merged_policy
        else:
            logger.error("Policy validation failed, using defaults")
            return DEFAULT_POLICY.copy()
            
    except Exception as e:
        logger.error(f"Error loading policy from {path}: {e}")
        return DEFAULT_POLICY.copy()


def create_default_canaries() -> List[Dict[str, str]]:
    """Create default canary queries for health checks."""
    
    return [
        {"query": "Service Agreement between Company and Client", "expected": "simple_service"},
        {"query": "Employment Contract with salary and benefits", "expected": "employment_standard"},
        {"query": "Non-Disclosure Agreement confidential information", "expected": "nda_standard"},
        {"query": "Software License Agreement terms and conditions", "expected": "software_license"},
        {"query": "Consulting Agreement professional services", "expected": "consulting_standard"},
    ]


# Example usage and testing
if __name__ == "__main__":
    # Example usage
    print("Bulletproof Policy Module - Example Usage")
    print("=" * 50)
    
    # Test k-kerneling
    hits = [(0.95, "template1"), (0.85, "template2"), (0.90, "template1"), (0.70, "template3")]
    ranked, probs, entropy, margin = kernel_probabilities(hits, alpha=8.0)
    
    print(f"Kernel probabilities: {probs}")
    print(f"Entropy: {entropy:.3f}, Margin: {margin:.3f}")
    
    # Test decision making
    decision, reason = make_decision(probs, entropy, margin, 2.5, DEFAULT_POLICY)
    print(f"Decision: {decision}, Reason: {reason}")
    
    # Test policy validation
    is_valid = validate_policy(DEFAULT_POLICY)
    print(f"Default policy valid: {is_valid}")
