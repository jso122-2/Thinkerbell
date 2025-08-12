#!/usr/bin/env python3
"""
Thinkerbell Index Builder and Evaluator
=======================================

Evaluates trained encoder and builds FAISS indices for efficient similarity search.

Features:
- Evaluates accuracy, R@1/3/5, MRR on held-out test split
- Builds MAIN index (HNSW) over item embeddings  
- Builds BONES index (FlatIP) over template signatures
- Performance tuning sweep for optimal efSearch parameters
- Comprehensive persistence of indices and metadata

Usage:
    python build_index_and_eval.py --embeddings artifacts/embeddings/encoder_vectors.npy
"""

import argparse
import json
import logging
import os
import pickle
import random
import hashlib
import glob
import time
import traceback
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from collections import defaultdict, Counter

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import AutoTokenizer
from sentence_transformers import SentenceTransformer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from scipy.optimize import minimize_scalar
import faiss
import math

# Import our bulletproof policy module
try:
    from clean_thinkerbell.core.policy import (
        kernel_probabilities, compute_template_centroids, fit_temperature,
        expected_calibration_error, DEFAULT_POLICY, save_policy
    )
except ImportError:
    try:
        from thinkerbell.core.policy import (
            kernel_probabilities, compute_template_centroids, fit_temperature,
            expected_calibration_error, DEFAULT_POLICY, save_policy
        )
    except ImportError:
        logger.error("Could not import policy module. Please ensure core/policy.py exists.")
        raise

# Import data hygiene system for index manifest generation
try:
    from clean_thinkerbell.core.data_hygiene import create_index_manifest
except ImportError:
    try:
        from thinkerbell.core.data_hygiene import create_index_manifest
    except ImportError:
        logger.warning("Data hygiene system not available for index manifest generation")
        create_index_manifest = None

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class EvalConfig:
    """Evaluation and indexing configuration."""
    embeddings_path: str = "artifacts/embeddings/encoder_vectors.npy"
    metadata_path: str = "artifacts/embeddings/metadata.jsonl"
    model_path: str = "models/thinkerbell-encoder-best"
    output_dir: str = "faiss_indices"
    report_path: str = "artifacts/eval/eval_results.json"
    device: str = "auto"
    
    # FAISS HNSW parameters
    M: int = 32
    efConstruction: int = 200
    efSearch: int = 64
    
    # Evaluation parameters
    test_split: float = 0.1
    val_split: float = 0.1
    train_split: float = 0.8
    seed: int = 42


class ContrastiveClassificationModel(nn.Module):
    """Model combining sentence transformer with classification head and contrastive learning."""
    
    def __init__(self, model_name: str, num_classes: int, hidden_dim: int = 384):
        super().__init__()
        
        # Load pre-trained sentence transformer
        self.encoder = SentenceTransformer(model_name)
        self.hidden_dim = hidden_dim
        
        # Classification head
        self.classifier = nn.Sequential(
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim // 2, num_classes)
        )
        
        # Projection head for contrastive learning
        self.projector = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim // 2)
        )
    
    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """Forward pass returning embeddings, projections, and logits."""
        
        # Get embeddings from sentence transformer
        with torch.no_grad():
            embeddings = self.encoder.encode(
                [self.encoder.tokenizer.decode(ids, skip_special_tokens=True) for ids in input_ids],
                convert_to_tensor=True,
                device=input_ids.device
            )
        
        # Classification logits
        logits = self.classifier(embeddings)
        
        # Contrastive projections
        projections = self.projector(embeddings)
        projections = F.normalize(projections, p=2, dim=1)
        
        return embeddings, projections, logits


# ============================================================================
# K-KERNELING + CONFIDENCE GATES IMPLEMENTATION
# ============================================================================

def kernel_probabilities(hits: List[Tuple[float, str]], alpha: float = 8.0) -> Tuple[List[Tuple[str, float]], Dict[str, float], float, float]:
    """
    Convert FAISS hits to kernel-weighted probabilities.
    
    Args:
        hits: List of (score, template_id) pairs from FAISS search
        alpha: Exponential weighting parameter (default: 8.0)
    
    Returns:
        Tuple of (ranked_probs, prob_dict, entropy, margin)
    """
    per_class = {}
    
    for score, template_id in hits:
        weight = math.exp(alpha * float(score))
        per_class[template_id] = per_class.get(template_id, 0.0) + weight
    
    total_weight = sum(per_class.values()) or 1.0
    probs = {tpl: w/total_weight for tpl, w in per_class.items()}
    ranked = sorted(probs.items(), key=lambda x: x[1], reverse=True)
    
    # Calculate confidence metrics
    prob_values = sorted(probs.values(), reverse=True)
    entropy = -sum(p * math.log(p) for p in prob_values if p > 0)
    margin = prob_values[0] - prob_values[1] if len(prob_values) > 1 else 1.0
    
    return ranked, probs, entropy, margin


def compute_template_centroids(embeddings: np.ndarray, labels: List[str]) -> Tuple[Dict[str, np.ndarray], np.ndarray]:
    """
    Compute per-template centroids and shared covariance.
    
    Args:
        embeddings: Document embeddings [N, D]
        labels: Template labels for each embedding
    
    Returns:
        Tuple of (centroids_dict, diagonal_covariance)
    """
    from collections import defaultdict
    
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
    
    cov_diag = np.var(all_diffs, axis=0)
    
    logger.info(f"Computed centroids for {len(centroids)} templates")
    logger.info(f"Diagonal covariance shape: {cov_diag.shape}")
    
    return centroids, cov_diag


def softmax(logits: np.ndarray, axis: int = 1) -> np.ndarray:
    """Compute softmax probabilities."""
    exp_logits = np.exp(logits - np.max(logits, axis=axis, keepdims=True))
    return exp_logits / np.sum(exp_logits, axis=axis, keepdims=True)


def temperature_calibration(logits: np.ndarray, labels: np.ndarray) -> float:
    """
    Learn temperature T for probability calibration.
    
    Args:
        logits: Model logits [N, C]
        labels: True class labels [N]
    
    Returns:
        Optimal temperature T
    """
    def nll_loss(T):
        scaled_logits = logits / T
        probs = softmax(scaled_logits, axis=1)
        return -np.mean(np.log(probs[range(len(labels)), labels] + 1e-8))
    
    result = minimize_scalar(nll_loss, bounds=(0.1, 10.0), method='bounded')
    logger.info(f"Optimal temperature: {result.x:.4f}")
    
    return result.x


def mahalanobis_distance(embedding: np.ndarray, centroid: np.ndarray, cov_diag_inv: np.ndarray) -> float:
    """
    Compute Mahalanobis distance to template centroid.
    
    Args:
        embedding: Query embedding [D]
        centroid: Template centroid [D] 
        cov_diag_inv: Inverse diagonal covariance [D]
    
    Returns:
        Mahalanobis distance
    """
    diff = embedding - centroid
    return np.sqrt(np.sum(diff**2 * cov_diag_inv))


def evaluate_confidence_gates(prob_top: float, margin: float, entropy: float, 
                             confidence_threshold: float = 0.55,
                             margin_threshold: float = 0.15,
                             entropy_threshold: float = 1.2) -> bool:
    """
    Evaluate confidence gates policy.
    
    Args:
        prob_top: Top probability
        margin: Margin between top two probabilities
        entropy: Probability distribution entropy
        confidence_threshold: Minimum confidence threshold
        margin_threshold: Minimum margin threshold
        entropy_threshold: Maximum entropy threshold
    
    Returns:
        True if should commit, False if should abstain (route to BONES)
    """
    return (prob_top >= confidence_threshold and 
            margin >= margin_threshold and 
            entropy <= entropy_threshold)


def compute_ece(probs: np.ndarray, predictions: np.ndarray, labels: np.ndarray, n_bins: int = 10) -> float:
    """
    Compute Expected Calibration Error (ECE).
    
    Args:
        probs: Predicted probabilities [N]
        predictions: Predicted classes [N]
        labels: True labels [N]
        n_bins: Number of calibration bins
    
    Returns:
        Expected Calibration Error
    """
    bin_boundaries = np.linspace(0, 1, n_bins + 1)
    bin_lowers = bin_boundaries[:-1]
    bin_uppers = bin_boundaries[1:]
    
    ece = 0.0
    for bin_lower, bin_upper in zip(bin_lowers, bin_uppers):
        # Select samples in this confidence bin
        in_bin = (probs > bin_lower) & (probs <= bin_upper)
        prop_in_bin = in_bin.mean()
        
        if prop_in_bin > 0:
            # Accuracy and confidence in this bin
            accuracy_in_bin = (predictions[in_bin] == labels[in_bin]).mean()
            avg_confidence_in_bin = probs[in_bin].mean()
            
            # Add to ECE
            ece += np.abs(avg_confidence_in_bin - accuracy_in_bin) * prop_in_bin
    
    return ece


def load_dataset_samples(data_dirs: List[str]) -> List[Dict[str, Any]]:
    """Load all sample JSON files from specified directories (reused from train_pipeline.py)."""
    
    samples = []
    
    for data_dir in data_dirs:
        if not os.path.exists(data_dir):
            logger.warning(f"Directory {data_dir} does not exist, skipping...")
            continue
            
        # Find all sample JSON files
        pattern = os.path.join(data_dir, "**", "*.json")
        json_files = glob.glob(pattern, recursive=True)
        
        logger.info(f"Found {len(json_files)} JSON files in {data_dir}")
        
        for file_path in json_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Validate required fields
                if 'raw_input' not in data or 'text' not in data['raw_input']:
                    continue
                
                if 'template_mapping' not in data or 'best_template_match' not in data['template_mapping']:
                    continue
                
                sample = {
                    'sample_id': data.get('sample_id', Path(file_path).stem),
                    'text': data['raw_input']['text'],
                    'template': data['template_mapping']['best_template_match'],
                    'extracted_fields': data.get('extracted_fields', {}),
                    'path': file_path
                }
                
                samples.append(sample)
                
            except Exception as e:
                logger.debug(f"Error loading {file_path}: {e}")
                continue
    
    logger.info(f"Successfully loaded {len(samples)} samples")
    return samples


def split_dataset_by_hash(samples: List[Dict], config: EvalConfig) -> Tuple[List[Dict], List[Dict], List[Dict]]:
    """Split dataset into train/val/test based on sample_id hash (reused from train_pipeline.py)."""
    
    train_samples, val_samples, test_samples = [], [], []
    
    for sample in samples:
        # Use hash of sample_id for deterministic splitting
        sample_hash = int(hashlib.md5(sample['sample_id'].encode()).hexdigest(), 16)
        hash_ratio = (sample_hash % 1000) / 1000.0
        
        if hash_ratio < config.train_split:
            train_samples.append(sample)
        elif hash_ratio < config.train_split + config.val_split:
            val_samples.append(sample)
        else:
            test_samples.append(sample)
    
    logger.info(f"Dataset split - Train: {len(train_samples)}, Val: {len(val_samples)}, Test: {len(test_samples)}")
    return train_samples, val_samples, test_samples


def load_embeddings_and_metadata(embeddings_path: str, metadata_path: str) -> Tuple[np.ndarray, List[Dict]]:
    """Load embeddings and metadata from training artifacts."""
    
    logger.info(f"Loading embeddings from {embeddings_path}")
    embeddings = np.load(embeddings_path)
    logger.info(f"Loaded embeddings shape: {embeddings.shape}")
    
    logger.info(f"Loading metadata from {metadata_path}")
    metadata = []
    with open(metadata_path, 'r') as f:
        for line in f:
            metadata.append(json.loads(line.strip()))
    
    logger.info(f"Loaded {len(metadata)} metadata entries")
    
    if len(embeddings) != len(metadata):
        raise ValueError(f"Embeddings ({len(embeddings)}) and metadata ({len(metadata)}) count mismatch")
    
    return embeddings, metadata


def load_trained_model(model_path: str, device: torch.device) -> ContrastiveClassificationModel:
    """Load the trained model from artifacts."""
    
    model_path = Path(model_path)
    
    # Load configuration
    config_path = model_path / "config.json"
    with open(config_path, 'r') as f:
        model_config = json.load(f)
    
    # Initialize model
    model = ContrastiveClassificationModel(
        model_name=model_config['model_name'],
        num_classes=model_config['num_classes'],
        hidden_dim=model_config['hidden_dim']
    )
    
    # Load weights
    weights_path = model_path / "pytorch_model.bin"
    model.load_state_dict(torch.load(weights_path, map_location=device))
    model.to(device)
    model.eval()
    
    logger.info(f"Loaded trained model with {model_config['num_classes']} classes")
    return model, model_config


def build_test_set_from_splits(config: EvalConfig) -> Tuple[List[str], Dict[str, str]]:
    """Build test set by reloading dataset and applying split logic."""
    
    logger.info("Building test set from dataset splits...")
    
    # Load all samples
    data_dirs = ["synthetic_dataset", "emergency_dataset"]
    all_samples = load_dataset_samples(data_dirs)
    
    # Apply split logic
    train_samples, val_samples, test_samples = split_dataset_by_hash(all_samples, config)
    
    # Create sample_id to template mapping for test set
    test_sample_ids = []
    test_id_to_template = {}
    
    for sample in test_samples:
        test_sample_ids.append(sample['sample_id'])
        test_id_to_template[sample['sample_id']] = sample['template']
    
    logger.info(f"Built test set with {len(test_sample_ids)} samples")
    return test_sample_ids, test_id_to_template


def filter_embeddings_for_test(embeddings: np.ndarray, metadata: List[Dict], 
                              test_sample_ids: List[str]) -> Tuple[np.ndarray, List[Dict], List[int]]:
    """Filter embeddings and metadata to only include test samples."""
    
    test_indices = []
    test_embeddings_list = []
    test_metadata_list = []
    
    # Create lookup set for efficiency
    test_ids_set = set(test_sample_ids)
    
    for i, meta in enumerate(metadata):
        if meta['sample_id'] in test_ids_set:
            test_indices.append(i)
            test_embeddings_list.append(embeddings[i])
            test_metadata_list.append(meta)
    
    test_embeddings = np.vstack(test_embeddings_list) if test_embeddings_list else np.empty((0, embeddings.shape[1]))
    
    logger.info(f"Filtered to {len(test_embeddings)} test embeddings")
    return test_embeddings, test_metadata_list, test_indices


def compute_retrieval_metrics(query_embeddings: np.ndarray, db_embeddings: np.ndarray,
                            query_templates: List[str], db_templates: List[str],
                            k_values: List[int] = [1, 3, 5]) -> Dict[str, float]:
    """Compute retrieval metrics (R@K, MRR) using cosine similarity via inner product."""
    
    # Normalize embeddings for cosine similarity via inner product
    query_embeddings = query_embeddings / np.linalg.norm(query_embeddings, axis=1, keepdims=True)
    db_embeddings = db_embeddings / np.linalg.norm(db_embeddings, axis=1, keepdims=True)
    
    # Compute similarity matrix
    similarity_matrix = np.dot(query_embeddings, db_embeddings.T)
    
    # Get top-k indices for each query
    max_k = max(k_values)
    top_k_indices = np.argsort(-similarity_matrix, axis=1)[:, :max_k]
    
    # Compute metrics
    metrics = {}
    reciprocal_ranks = []
    
    for i, query_template in enumerate(query_templates):
        # Find rank of first correct match
        for rank, idx in enumerate(top_k_indices[i]):
            if db_templates[idx] == query_template:
                reciprocal_ranks.append(1.0 / (rank + 1))
                break
        else:
            reciprocal_ranks.append(0.0)
    
    # MRR
    metrics['MRR'] = np.mean(reciprocal_ranks)
    
    # R@K
    for k in k_values:
        hits = 0
        for i, query_template in enumerate(query_templates):
            top_k_templates = [db_templates[idx] for idx in top_k_indices[i][:k]]
            if query_template in top_k_templates:
                hits += 1
        
        metrics[f'R@{k}'] = hits / len(query_templates)
    
    return metrics


def evaluate_test_set(test_embeddings: np.ndarray, test_metadata: List[Dict],
                     test_id_to_template: Dict[str, str], all_embeddings: np.ndarray,
                     all_metadata: List[Dict]) -> Dict[str, Any]:
    """Evaluate retrieval performance on test set."""
    
    logger.info("Evaluating test set performance...")
    
    # Get test templates
    test_templates = [test_id_to_template[meta['sample_id']] for meta in test_metadata]
    
    # Get all templates for database
    all_templates = [meta['template'] for meta in all_metadata]
    
    # Compute retrieval metrics
    metrics = compute_retrieval_metrics(
        test_embeddings, all_embeddings, test_templates, all_templates
    )
    
    # Compute classification accuracy (closest match)
    query_embeddings_norm = test_embeddings / np.linalg.norm(test_embeddings, axis=1, keepdims=True)
    db_embeddings_norm = all_embeddings / np.linalg.norm(all_embeddings, axis=1, keepdims=True)
    
    similarity_matrix = np.dot(query_embeddings_norm, db_embeddings_norm.T)
    top_1_indices = np.argmax(similarity_matrix, axis=1)
    
    predicted_templates = [all_templates[idx] for idx in top_1_indices]
    accuracy = sum(pred == true for pred, true in zip(predicted_templates, test_templates)) / len(test_templates)
    
    metrics['accuracy'] = accuracy
    
    # Template distribution in test set
    template_counts = Counter(test_templates)
    metrics['test_template_distribution'] = dict(template_counts)
    
    # Per-template performance
    per_template_metrics = defaultdict(lambda: {'tp': 0, 'fp': 0, 'fn': 0})
    
    for pred, true in zip(predicted_templates, test_templates):
        if pred == true:
            per_template_metrics[true]['tp'] += 1
        else:
            per_template_metrics[pred]['fp'] += 1
            per_template_metrics[true]['fn'] += 1
    
    # Compute per-template precision, recall, F1
    template_performance = {}
    for template in template_counts.keys():
        tp = per_template_metrics[template]['tp']
        fp = per_template_metrics[template]['fp']
        fn = per_template_metrics[template]['fn']
        
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
        
        template_performance[template] = {
            'precision': precision,
            'recall': recall,
            'f1': f1,
            'support': template_counts[template]
        }
    
    metrics['per_template_performance'] = template_performance
    
    logger.info(f"Test set evaluation complete:")
    logger.info(f"  Accuracy: {accuracy:.4f}")
    logger.info(f"  MRR: {metrics['MRR']:.4f}")
    logger.info(f"  R@1: {metrics['R@1']:.4f}")
    logger.info(f"  R@3: {metrics['R@3']:.4f}")
    logger.info(f"  R@5: {metrics['R@5']:.4f}")
    
    return metrics


def build_hnsw_index(embeddings: np.ndarray, config: EvalConfig) -> faiss.IndexHNSWFlat:
    """Build HNSW index for main embedding search."""
    
    logger.info("Building HNSW index...")
    
    # Normalize embeddings for cosine similarity
    embeddings_norm = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings_norm = embeddings_norm.astype(np.float32)
    
    # Create HNSW index
    dim = embeddings.shape[1]
    index = faiss.IndexHNSWFlat(dim, config.M)
    index.hnsw.efConstruction = config.efConstruction
    index.hnsw.efSearch = config.efSearch
    
    # Add embeddings to index
    index.add(embeddings_norm)
    
    logger.info(f"HNSW index built with {index.ntotal} vectors")
    logger.info(f"  Dimension: {dim}")
    logger.info(f"  M: {config.M}")
    logger.info(f"  efConstruction: {config.efConstruction}")
    logger.info(f"  efSearch: {config.efSearch}")
    
    return index


def build_template_signatures(embeddings: np.ndarray, metadata: List[Dict]) -> Tuple[np.ndarray, List[str]]:
    """Build template signatures by averaging embeddings per template."""
    
    logger.info("Building template signatures...")
    
    # Group embeddings by template
    template_embeddings = defaultdict(list)
    
    for i, meta in enumerate(metadata):
        template = meta['template']
        template_embeddings[template].append(embeddings[i])
    
    # Compute average embeddings per template
    template_signatures = []
    template_names = []
    
    for template, emb_list in template_embeddings.items():
        avg_embedding = np.mean(emb_list, axis=0)
        template_signatures.append(avg_embedding)
        template_names.append(template)
    
    template_signatures = np.vstack(template_signatures)
    
    # Normalize for cosine similarity
    template_signatures = template_signatures / np.linalg.norm(template_signatures, axis=1, keepdims=True)
    template_signatures = template_signatures.astype(np.float32)
    
    logger.info(f"Built {len(template_names)} template signatures")
    logger.info(f"Template names: {template_names}")
    
    return template_signatures, template_names


def build_bones_index(template_signatures: np.ndarray) -> faiss.IndexFlatIP:
    """Build FlatIP index for template signatures."""
    
    logger.info("Building BONES (FlatIP) index...")
    
    dim = template_signatures.shape[1]
    index = faiss.IndexFlatIP(dim)
    
    # Add template signatures
    index.add(template_signatures)
    
    logger.info(f"BONES index built with {index.ntotal} template signatures")
    
    return index


def performance_tuning_sweep(index: faiss.IndexHNSWFlat, query_embeddings: np.ndarray,
                           ground_truth_templates: List[str], db_templates: List[str],
                           ef_search_values: List[int] = [32, 64, 128, 200]) -> Dict[str, Any]:
    """Perform efSearch parameter tuning sweep."""
    
    logger.info("Performing efSearch tuning sweep...")
    
    tuning_results = {}
    num_queries = min(200, len(query_embeddings))
    
    # Randomly sample queries for timing
    query_indices = np.random.choice(len(query_embeddings), num_queries, replace=False)
    sample_queries = query_embeddings[query_indices]
    sample_gt_templates = [ground_truth_templates[i] for i in query_indices]
    
    for ef_search in ef_search_values:
        logger.info(f"  Testing efSearch = {ef_search}")
        
        # Set efSearch parameter
        original_ef = index.hnsw.efSearch
        index.hnsw.efSearch = ef_search
        
        # Time the queries
        start_time = time.time()
        
        # Search top-5 for each query
        _, top_k_indices = index.search(sample_queries, 5)
        
        end_time = time.time()
        
        # Compute R@5
        hits = 0
        for i, gt_template in enumerate(sample_gt_templates):
            top_5_templates = [db_templates[idx] for idx in top_k_indices[i]]
            if gt_template in top_5_templates:
                hits += 1
        
        r_at_5 = hits / len(sample_gt_templates)
        
        # Compute latency per 1000 queries
        total_time = end_time - start_time
        latency_per_1000 = (total_time / num_queries) * 1000
        
        tuning_results[str(ef_search)] = {
            'efSearch': ef_search,
            'latency_per_1000_queries_ms': latency_per_1000,
            'R@5': r_at_5,
            'total_time_s': total_time,
            'num_queries': num_queries
        }
        
        logger.info(f"    Latency/1000: {latency_per_1000:.2f}ms, R@5: {r_at_5:.4f}")
        
        # Restore original efSearch
        index.hnsw.efSearch = original_ef
    
    return tuning_results


def save_indices_and_metadata(main_index: faiss.IndexHNSWFlat, bones_index: faiss.IndexFlatIP,
                             all_metadata: List[Dict], template_names: List[str],
                             output_dir: str):
    """Save FAISS indices and associated metadata."""
    
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Save main HNSW index
    main_index_path = output_path / "main.index"
    faiss.write_index(main_index, str(main_index_path))
    logger.info(f"Saved main HNSW index to {main_index_path}")
    
    # Save main index metadata
    metadata_path = output_path / "metadata.pkl"
    with open(metadata_path, 'wb') as f:
        pickle.dump(all_metadata, f)
    logger.info(f"Saved main index metadata to {metadata_path}")
    
    # Save BONES index
    bones_index_path = output_path / "bones.index"
    faiss.write_index(bones_index, str(bones_index_path))
    logger.info(f"Saved BONES index to {bones_index_path}")
    
    # Save BONES metadata
    bones_meta_path = output_path / "bones_meta.json"
    bones_metadata = {
        'template_names': template_names,
        'num_templates': len(template_names),
        'index_type': 'FlatIP',
        'created_at': datetime.now().isoformat()
    }
    
    with open(bones_meta_path, 'w') as f:
        json.dump(bones_metadata, f, indent=2)
    logger.info(f"Saved BONES metadata to {bones_meta_path}")


def print_summary_table(eval_results: Dict[str, Any], tuning_results: Dict[str, Any]):
    """Print a summary table of results."""
    
    print("\n" + "="*80)
    print(" 🎯 THINKERBELL EVALUATION & INDEXING SUMMARY")
    print("="*80)
    
    # Evaluation metrics
    print("\n📊 RETRIEVAL PERFORMANCE:")
    print(f"  Accuracy:  {eval_results['accuracy']:.4f}")
    print(f"  MRR:       {eval_results['MRR']:.4f}")
    print(f"  R@1:       {eval_results['R@1']:.4f}")
    print(f"  R@3:       {eval_results['R@3']:.4f}")
    print(f"  R@5:       {eval_results['R@5']:.4f}")
    
    # Template distribution
    print(f"\n📋 TEST SET COMPOSITION:")
    template_dist = eval_results['test_template_distribution']
    for template, count in sorted(template_dist.items()):
        print(f"  {template}: {count} samples")
    
    # Performance tuning
    print(f"\n⚡ PERFORMANCE TUNING (efSearch sweep):")
    print(f"  {'efSearch':<10} {'Latency/1000':<15} {'R@5':<8}")
    print(f"  {'-'*10} {'-'*15} {'-'*8}")
    
    for ef_str, results in sorted(tuning_results.items(), key=lambda x: int(x[0])):
        ef = results['efSearch']
        latency = results['latency_per_1000_queries_ms']
        r_at_5 = results['R@5']
        print(f"  {ef:<10} {latency:<15.2f} {r_at_5:<8.4f}")
    
    print("\n" + "="*80)


def main():
    """Main evaluation and indexing function."""
    
    parser = argparse.ArgumentParser(description="Thinkerbell Index Builder and Evaluator")
    
    parser.add_argument("--embeddings", type=str, default="artifacts/embeddings/encoder_vectors.npy",
                       help="Path to embeddings file")
    parser.add_argument("--meta", type=str, default="artifacts/embeddings/metadata.jsonl",
                       help="Path to metadata file")
    parser.add_argument("--model-path", type=str, default="models/thinkerbell-encoder-best",
                       help="Path to trained model directory")
    parser.add_argument("--out", type=str, default="faiss_indices",
                       help="Output directory for indices")
    parser.add_argument("--report", type=str, default="artifacts/eval/eval_results.json",
                       help="Path to evaluation report")
    parser.add_argument("--device", type=str, default="auto",
                       help="Device to use (auto, cuda, cpu)")
    
    # FAISS parameters
    parser.add_argument("--M", type=int, default=32,
                       help="HNSW M parameter")
    parser.add_argument("--efC", type=int, default=200,
                       help="HNSW efConstruction parameter")
    parser.add_argument("--efS", type=int, default=64,
                       help="HNSW efSearch parameter")
    
    args = parser.parse_args()
    
    # Create config
    config = EvalConfig(
        embeddings_path=args.embeddings,
        metadata_path=args.meta,
        model_path=args.model_path,
        output_dir=args.out,
        report_path=args.report,
        device=args.device,
        M=args.M,
        efConstruction=args.efC,
        efSearch=args.efS
    )
    
    # Setup device
    if config.device == "auto":
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    else:
        device = torch.device(config.device)
    
    logger.info(f"🚀 Using device: {device}")
    
    # Track build start time for manifest
    start_time = time.time()
    
    # Setup reproducibility
    random.seed(config.seed)
    np.random.seed(config.seed)
    torch.manual_seed(config.seed)
    
    # Load embeddings and metadata
    all_embeddings, all_metadata = load_embeddings_and_metadata(
        config.embeddings_path, config.metadata_path
    )
    
    # Build test set from dataset splits
    test_sample_ids, test_id_to_template = build_test_set_from_splits(config)
    
    # Filter embeddings for test set
    test_embeddings, test_metadata, test_indices = filter_embeddings_for_test(
        all_embeddings, all_metadata, test_sample_ids
    )
    
    if len(test_embeddings) == 0:
        logger.error("No test samples found in embeddings! Check data consistency.")
        return
    
    # Evaluate test set performance
    eval_results = evaluate_test_set(
        test_embeddings, test_metadata, test_id_to_template,
        all_embeddings, all_metadata
    )
    
    # Build HNSW index (MAIN)
    main_index = build_hnsw_index(all_embeddings, config)
    
    # Build template signatures and BONES index
    template_signatures, template_names = build_template_signatures(
        all_embeddings, all_metadata
    )
    bones_index = build_bones_index(template_signatures)
    
    # Performance tuning sweep
    test_templates = [test_id_to_template[meta['sample_id']] for meta in test_metadata]
    all_templates = [meta['template'] for meta in all_metadata]
    
    tuning_results = performance_tuning_sweep(
        main_index, test_embeddings, test_templates, all_templates
    )
    
    # Save indices and metadata
    save_indices_and_metadata(
        main_index, bones_index, all_metadata, template_names, config.output_dir
    )
    
    # Generate index manifest for production lineage tracking
    if create_index_manifest:
        logger.info("🗂️ Generating index manifest...")
        
        try:
            # Prepare index configuration
            index_config = {
                'main_index_type': 'IndexHNSWFlat',
                'M': config.M,
                'efConstruction': config.efConstruction,
                'efSearch': config.efSearch,
                'vector_count': main_index.ntotal,
                'dimension': all_embeddings.shape[1]
            }
            
            # Prepare bones configuration
            bones_config = {
                'bones_index_type': 'IndexFlatIP',
                'template_count': len(template_names),
                'fallback_guaranteed': True
            }
            
            # Combine performance metrics
            combined_metrics = {
                'build_time_seconds': time.time() - start_time if 'start_time' in locals() else 0.0,
                'index_size_mb': 0.0,  # Will be calculated in create_index_manifest
                'accuracy': eval_results.get('accuracy', 0.0),
                'mrr': eval_results.get('MRR', 0.0),
                'r_at_5': eval_results.get('R@5', 0.0)
            }
            
            # Add index config to combined metrics
            combined_metrics.update(index_config)
            combined_metrics.update(bones_config)
            
            # Create manifest (check if model manifest exists for lineage)
            model_manifest_path = Path(config.model_path) / "model_manifest.json"
            if not model_manifest_path.exists():
                # Create a minimal model manifest placeholder
                model_manifest_path.parent.mkdir(parents=True, exist_ok=True)
                minimal_model_manifest = {
                    'model_version': 'thinkerbell-encoder-best',
                    'base_model': 'sentence-transformers/all-MiniLM-L6-v2',
                    'training_timestamp': datetime.now().isoformat(),
                    'artifacts': {
                        'model_hash': 'unknown'
                    }
                }
                with open(model_manifest_path, 'w') as f:
                    json.dump(minimal_model_manifest, f, indent=2)
                logger.info(f"Created minimal model manifest at {model_manifest_path}")
            
            # Generate index manifest
            index_manifest = create_index_manifest(
                index_dir=config.output_dir,
                model_manifest_path=str(model_manifest_path),
                index_config=index_config,
                performance_metrics=combined_metrics,
                policy_config=None,  # Policy config would be added if k-kerneling was enabled
                version="1.0.0"
            )
            
            logger.info("✅ Index manifest generated successfully")
            logger.info(f"📋 Index version: {index_manifest['index_version']}")
            logger.info(f"📊 Performance: R@5={combined_metrics['r_at_5']:.3f}, MRR={combined_metrics['mrr']:.3f}")
            
        except Exception as e:
            logger.error(f"❌ Error generating index manifest: {e}")
            logger.error(f"Traceback: {traceback.format_exc()}")
    else:
        logger.warning("⚠️ Index manifest generation skipped (data hygiene system not available)")
    
    # Save evaluation results
    report_dir = Path(config.report_path).parent
    report_dir.mkdir(parents=True, exist_ok=True)
    
    full_results = {
        'evaluation_metrics': eval_results,
        'performance_tuning': tuning_results,
        'index_config': {
            'M': config.M,
            'efConstruction': config.efConstruction,
            'efSearch': config.efSearch
        },
        'dataset_info': {
            'total_embeddings': len(all_embeddings),
            'test_embeddings': len(test_embeddings),
            'embedding_dim': all_embeddings.shape[1],
            'num_templates': len(template_names)
        },
        'created_at': datetime.now().isoformat()
    }
    
    with open(config.report_path, 'w') as f:
        json.dump(full_results, f, indent=2)
    
    logger.info(f"Saved evaluation results to {config.report_path}")
    
    # Save tuning results separately
    tuning_path = Path(config.output_dir) / "tuning.json"
    with open(tuning_path, 'w') as f:
        json.dump(tuning_results, f, indent=2)
    
    logger.info(f"Saved tuning results to {tuning_path}")
    
    # Print summary
    print_summary_table(eval_results, tuning_results)
    
    logger.info("✅ Evaluation and indexing completed successfully!")


if __name__ == "__main__":
    main()
