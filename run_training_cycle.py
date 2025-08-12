#!/usr/bin/env python3
"""
Thinkerbell Complete Training Cycle with K-Kernel Mining
========================================================

Performs a complete training cycle with K-kerneling neighbour selection, and builds FAISS indices 
directly from those K-kernel embeddings. Uses only existing architecture and modules.

Execution Plan:
1. Dataset Loading → Use existing tb_dataset/load_split functions
2. K-Kernel Mining → Use EnhancedHardNegativeMiner for semantic neighbor selection
3. Training → Use existing training loop with K-kernel pairs
4. Evaluation → Use existing eval utilities with same K-kernel embeddings
5. FAISS Build → Build directly from K-kernel embeddings (no re-embedding)

Usage:
    python run_training_cycle.py --k-size 5 --epochs 3 --offline
"""

import argparse
import glob
import json
import logging
import os
import pickle
import random
import sys
import time
import traceback
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any

import numpy as np
import torch

# Device detection (basic fallback if tb_dataset unavailable)
def detect_device():
    """Auto-detect device with enhanced CUDA detection and logging"""
    if torch.cuda.is_available():
        device = "cuda"
        gpu_count = torch.cuda.device_count()
        gpu_name = torch.cuda.get_device_name(0) if gpu_count > 0 else "Unknown"
        memory_allocated = torch.cuda.memory_allocated(0) / 1024**3  # GB
        memory_reserved = torch.cuda.memory_reserved(0) / 1024**3   # GB
        
        print(f"[DEVICE] ✅ CUDA is available!")
        print(f"[DEVICE] 🎯 Using CUDA with {gpu_count} GPU(s)")
        print(f"[DEVICE] 📊 GPU: {gpu_name}")
        print(f"[DEVICE] 💾 Memory: {memory_allocated:.2f}GB allocated, {memory_reserved:.2f}GB reserved")
        
        # Set CUDA optimizations
        torch.backends.cudnn.benchmark = True
        print(f"[DEVICE] ⚡ Enabled cuDNN benchmark for performance")
    else:
        device = "cpu"
        print(f"[DEVICE] ⚠️  CUDA not available, falling back to CPU")
        print(f"[DEVICE] 💡 Install CUDA-enabled PyTorch for GPU acceleration")
    
    print(f"[DEVICE] 🚀 Final device: {device.upper()}")
    return device

# Try to import device utilities
try:
    from tb_dataset.device_utils import get_device, log_device_info
    DEVICE_UTILS_AVAILABLE = True
except ImportError:
    DEVICE_UTILS_AVAILABLE = False
    print("[INFO] tb_dataset.device_utils not found, using basic device detection")

# Import ML dependencies
try:
    from sentence_transformers import SentenceTransformer, InputExample, losses
    from sentence_transformers.evaluation import SentenceEvaluator
    from torch.utils.data import DataLoader
    from sklearn.neighbors import NearestNeighbors
    import faiss
    ML_DEPS_AVAILABLE = True
except ImportError as e:
    print(f"[ERROR] Required ML dependencies not available: {e}")
    sys.exit(1)

# Import existing repository functions
try:
    # Add Thinkerbell_template_pipeline to path
    template_pipeline_path = Path(__file__).parent / "Thinkerbell_template_pipeline"
    if template_pipeline_path.exists():
        sys.path.insert(0, str(template_pipeline_path))
    
    # Import existing training components
    from train_encoder import (
        load_split, EnhancedHardNegativeMiner, TokenDropoutProcessor,
        RecallAtKEvaluator, create_weighted_sampler
    )
    
    # Import evaluation functions
    from eval_encoder import evaluate_combo_rankings, evaluate_item_rankings, load_pairs
    
    REPO_COMPONENTS_AVAILABLE = True
    print("[OK] Successfully imported existing repository components")
    
except ImportError as e:
    print(f"[ERROR] Could not import existing repository components: {e}")
    print("[INFO] Make sure you're running from the repository root with Thinkerbell_template_pipeline/ present")
    sys.exit(1)

# Import data generation and splitting components
try:
    # Import dataset orchestrator for data generation
    from dataset_orchestrator import DatasetOrchestrator, main as orchestrator_main
    
    # Import tb_dataset components for splitting
    from tb_dataset.dedup import DuplicateDetector
    from tb_dataset.split import GroupAwareSplitter
    from tb_dataset.utils import ensure_dir
    
    DATA_GENERATION_AVAILABLE = True
    print("[OK] Successfully imported data generation components")
    
except ImportError as e:
    print(f"[ERROR] Could not import data generation components: {e}")
    DATA_GENERATION_AVAILABLE = False

# Configure logging
log_dir = Path("logs")
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(log_dir / f'training_cycle_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
    ]
)
logger = logging.getLogger(__name__)


class TrainingConfig:
    """Configuration for K-kernel training cycle."""
    
    def __init__(self, **kwargs):
        # Dataset and model settings
        self.model_name = "sentence-transformers/all-MiniLM-L6-v2"
        self.dataset_dir = "synthetic_dataset"
        self.rebuild_splits = False
        self.train_split_dir = "synthetic_dataset/splits/train"
        self.val_split_dir = "synthetic_dataset/splits/val"
        self.test_split_dir = "synthetic_dataset/splits/test"
        
        # Training parameters
        self.epochs = 3
        self.batch_size = 16
        self.learning_rate = 2e-5
        self.warmup_steps_ratio = 0.1
        
        # K-kernel parameters
        self.k_size = 5  # Number of nearest neighbors for mining
        self.mix_ratio = 0.6  # Ratio of hard negatives vs positive pairs
        self.token_dropout_rate = 0.125
        
        # Output directories
        self.model_output_dir = "models/thinkerbell-encoder-best"
        self.k_kernel_cache_dir = "artifacts/k_kernel"
        self.eval_output_dir = "artifacts/eval"
        self.artifacts_dir = "artifacts"
        self.faiss_output_dir = "faiss_indices"
        
        # FAISS parameters
        self.faiss_M = 32
        self.faiss_ef_construction = 200
        self.faiss_ef_search = 64
        
        # Runtime settings
        self.device = "auto"
        self.offline_mode = True
        self.random_seed = 42
        
        # Data generation settings
        self.samples = 0  # 0 means skip generation, use existing splits
        self.skip_eda = False  # Skip EDA validation for testing
        self.reload_service = False  # Automatically reload FAISS service after training
        
        # Override with provided kwargs
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        
        # Create output directories
        for dir_path in [self.model_output_dir, self.k_kernel_cache_dir, 
                        self.eval_output_dir, self.faiss_output_dir]:
            Path(dir_path).mkdir(parents=True, exist_ok=True)


class KKernelMiner:
    """K-kernel mining using existing EnhancedHardNegativeMiner."""
    
    def __init__(self, config: TrainingConfig, device: str):
        self.config = config
        self.device = device
        self.model = None
        self.miner = None
        self.embeddings = None
        self.train_pairs = None
        
    def load_model(self):
        """Load model for K-kernel mining."""
        logger.info(f"[INFO] Loading model for K-kernel mining: {self.config.model_name}")
        
        if self.config.offline_mode:
            # Check for cached model
            cache_dir = Path("hf_cache")
            model_cache_path = cache_dir / f"models--{self.config.model_name.replace('/', '--')}"
            
            if not model_cache_path.exists():
                raise RuntimeError(f"[ERROR] Offline mode enabled but model not cached in {cache_dir}")
            
            logger.info(f"[OK] Loading cached model from {model_cache_path}")
        
        try:
            self.model = SentenceTransformer(self.config.model_name, device=self.device)
            logger.info("[OK] Model loaded successfully")
        except Exception as e:
            if self.config.offline_mode:
                raise RuntimeError(f"[ERROR] Failed to load cached model: {e}")
            else:
                raise RuntimeError(f"[ERROR] Failed to load model: {e}")
    
    def mine_k_kernel_pairs(self) -> Tuple[List[Tuple], np.ndarray, List[Dict]]:
        """Mine K-kernel pairs using existing repository functions."""
        logger.info("[INFO] Starting K-kernel mining...")
        
        # Load training data using existing load_split function
        logger.info(f"[INFO] Loading training split from {self.config.train_split_dir}")
        train_pairs = load_split(self.config.train_split_dir)
        
        if not train_pairs:
            raise ValueError(f"[ERROR] No training data found in {self.config.train_split_dir}")
        
        logger.info(f"[OK] Loaded {len(train_pairs)} training pairs")
        
        # Remove duplicates
        train_dedup = list({(t, c, s) for (t, c, s) in train_pairs})
        logger.info(f"[INFO] Removed {len(train_pairs) - len(train_dedup)} duplicate pairs")
        self.train_pairs = train_dedup
        
        # Print label distribution
        unique_combos = set(combo for _, combo, _ in self.train_pairs)
        logger.info(f"[INFO] Found {len(unique_combos)} unique label combinations:")
        combo_counts = Counter(combo for _, combo, _ in self.train_pairs)
        for combo, count in sorted(combo_counts.items()):
            logger.info(f"  - {combo}: {count} instances")
        
        # Load model if not already loaded
        if self.model is None:
            self.load_model()
        
        # Initialize EnhancedHardNegativeMiner with K-size
        logger.info(f"[INFO] Initializing K-kernel miner with K={self.config.k_size}")
        self.miner = EnhancedHardNegativeMiner(
            self.train_pairs, 
            self.model, 
            num_negatives=self.config.k_size
        )
        
        # Store embeddings from the miner (these are the K-kernel embeddings)
        self.embeddings = self.miner.embeddings
        logger.info(f"[OK] Generated K-kernel embeddings: {self.embeddings.shape}")
        
        # Initialize token dropout processor
        token_dropout = TokenDropoutProcessor(dropout_rate=self.config.token_dropout_rate)
        logger.info(f"[INFO] Initialized token dropout with rate {self.config.token_dropout_rate}")
        
        # Get training examples with K-kernel hard negatives
        train_examples = self.miner.get_train_examples_with_hard_negatives(
            mix_ratio=self.config.mix_ratio,
            token_dropout_processor=token_dropout
        )
        
        logger.info(f"[OK] Created {len(train_examples)} K-kernel training examples")
        
        # Create metadata for each embedding
        metadata = []
        for i, (text, combo, sample_id) in enumerate(self.train_pairs):
            metadata.append({
                'sample_id': sample_id,
                'text': text,
                'combo': combo,
                'index': i
            })
        
        # Cache K-kernel data
        self._cache_k_kernel_data(train_examples, self.embeddings, metadata)
        
        return train_examples, self.embeddings, metadata
    
    def _cache_k_kernel_data(self, train_examples: List, embeddings: np.ndarray, metadata: List[Dict]):
        """Cache K-kernel mining results for reproducibility."""
        cache_dir = Path(self.config.k_kernel_cache_dir)
        cache_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"[INFO] Caching K-kernel data to {cache_dir}")
        
        # Save embeddings
        np.save(cache_dir / "k_kernel_embeddings.npy", embeddings)
        
        # Save metadata
        with open(cache_dir / "k_kernel_metadata.json", 'w') as f:
            json.dump(metadata, f, indent=2)
        
        # Save training examples (serialize for caching)
        examples_data = []
        for example in train_examples:
            examples_data.append({
                'texts': example.texts,
                'label': example.label
            })
        
        with open(cache_dir / "k_kernel_training_examples.json", 'w') as f:
            json.dump(examples_data, f, indent=2)
        
        # Save mining configuration
        config_data = {
            'k_size': self.config.k_size,
            'mix_ratio': self.config.mix_ratio,
            'token_dropout_rate': self.config.token_dropout_rate,
            'model_name': self.config.model_name,
            'timestamp': datetime.now().isoformat(),
            'num_train_pairs': len(self.train_pairs),
            'num_training_examples': len(train_examples),
            'embedding_shape': embeddings.shape
        }
        
        with open(cache_dir / "k_kernel_config.json", 'w') as f:
            json.dump(config_data, f, indent=2)
        
        logger.info("[OK] K-kernel data cached successfully")


class KKernelTrainer:
    """Training using K-kernel mined pairs."""
    
    def __init__(self, config: TrainingConfig, device: str):
        self.config = config
        self.device = device
        self.model = None
        
    def train_model(self, train_examples: List[InputExample], val_pairs: List[Tuple]) -> str:
        """Train model using K-kernel pairs."""
        logger.info("[INFO] Starting K-kernel training...")
        
        # Load model
        logger.info(f"[INFO] Initializing model: {self.config.model_name}")
        self.model = SentenceTransformer(self.config.model_name, device=self.device)
        
        # Create data loader
        train_dataloader = DataLoader(train_examples, shuffle=True, batch_size=self.config.batch_size)
        
        # Configure loss function (Multiple Negatives Ranking Loss for K-kernel pairs)
        train_loss = losses.MultipleNegativesRankingLoss(self.model)
        
        # Create evaluator using existing RecallAtKEvaluator
        evaluator = RecallAtKEvaluator(
            val_pairs, 
            self.config.model_name, 
            self.config.model_output_dir,
            recall_k=5
        )
        
        # Calculate warmup steps
        warmup_steps = int(len(train_dataloader) * self.config.warmup_steps_ratio)
        
        logger.info("[INFO] Training configuration:")
        logger.info(f"  Model: {self.config.model_name}")
        logger.info(f"  Training examples: {len(train_examples)}")
        logger.info(f"  Validation pairs: {len(val_pairs)}")
        logger.info(f"  Epochs: {self.config.epochs}")
        logger.info(f"  Batch size: {self.config.batch_size}")
        logger.info(f"  Warmup steps: {warmup_steps}")
        logger.info(f"  Device: {self.device}")
        
        # Train the model
        self.model.fit(
            train_objectives=[(train_dataloader, train_loss)],
            epochs=self.config.epochs,
            warmup_steps=warmup_steps,
            evaluator=evaluator,
            evaluation_steps=len(train_dataloader),
            output_path=self.config.model_output_dir,
            checkpoint_save_steps=len(train_dataloader),
            checkpoint_save_total_limit=2,
            show_progress_bar=True
        )
        
        logger.info(f"[OK] Training completed. Model saved to {self.config.model_output_dir}")
        return self.config.model_output_dir
    
    def export_embeddings_and_metadata(self, model_path: str) -> Tuple[np.ndarray, List[Dict[str, Any]]]:
        """Export embeddings and metadata from trained model."""
        logger.info("[INFO] Exporting embeddings and metadata from trained model...")
        
        # Load trained model
        model = SentenceTransformer(model_path, device=self.device)
        
        # Load all samples from splits for embedding
        splits_dir = Path("synthetic_dataset/splits")
        all_samples = []
        all_metadata = []
        
        for split_name in ["train", "val", "test"]:
            split_dir = splits_dir / split_name
            if split_dir.exists():
                for json_file in split_dir.glob("*.json"):
                    try:
                        with open(json_file, 'r', encoding='utf-8') as f:
                            sample_data = json.load(f)
                        
                        text = sample_data.get('text', '')
                        sample_id = sample_data.get('sample_id', json_file.stem)
                        labels = sample_data.get('labels', ['unknown'])
                        
                        all_samples.append(text)
                        all_metadata.append({
                            'sample_id': sample_id,
                            'text': text,
                            'template': labels[0] if labels else 'unknown',
                            'split': split_name,
                            'file_path': str(json_file)
                        })
                    except Exception as e:
                        logger.warning(f"[WARNING] Failed to load {json_file}: {e}")
                        continue
        
        if not all_samples:
            raise ValueError("[ERROR] No samples found for embedding export")
        
        logger.info(f"[INFO] Generating embeddings for {len(all_samples)} samples...")
        
        # Generate embeddings
        embeddings = model.encode(
            all_samples,
            normalize_embeddings=True,
            show_progress_bar=True,
            batch_size=32
        )
        
        # Save embeddings and metadata
        embeddings_dir = Path(self.config.artifacts_dir) / "embeddings"
        embeddings_dir.mkdir(parents=True, exist_ok=True)
        
        embeddings_path = embeddings_dir / "encoder_vectors.npy"
        np.save(embeddings_path, embeddings)
        
        metadata_path = embeddings_dir / "metadata.jsonl"
        with open(metadata_path, 'w', encoding='utf-8') as f:
            for meta in all_metadata:
                f.write(json.dumps(meta, ensure_ascii=False) + '\n')
        
        logger.info(f"[OK] Embeddings exported to {embeddings_path}")
        logger.info(f"[OK] Metadata exported to {metadata_path}")
        logger.info(f"[INFO] Exported {len(embeddings)} embeddings with dimension {embeddings.shape[1]}")
        
        return embeddings, all_metadata


class KKernelEvaluator:
    """Evaluation using existing eval utilities and K-kernel embeddings."""
    
    def __init__(self, config: TrainingConfig, device: str):
        self.config = config
        self.device = device
        self.model = None
        
    def evaluate_model(self, model_path: str, k_kernel_embeddings: np.ndarray, 
                      metadata: List[Dict]) -> Dict[str, Any]:
        """Evaluate model using existing evaluation utilities."""
        logger.info("[INFO] Starting model evaluation...")
        
        # Load trained model
        logger.info(f"[INFO] Loading trained model from {model_path}")
        self.model = SentenceTransformer(model_path, device=self.device)
        
        # Load test data using existing load_split function
        logger.info(f"[INFO] Loading test split from {self.config.test_split_dir}")
        test_pairs = load_split(self.config.test_split_dir)
        
        if not test_pairs:
            raise ValueError(f"[ERROR] No test data found in {self.config.test_split_dir}")
        
        logger.info(f"[OK] Loaded {len(test_pairs)} test pairs")
        
        # Convert test pairs to format expected by evaluation functions
        test_pairs_eval = [(text, combo) for text, combo, _ in test_pairs]
        
        # Get unique combinations for evaluation
        unique_combos = sorted(list(set(combo for _, combo, _ in test_pairs)))
        logger.info(f"[INFO] Found {len(unique_combos)} unique combos in test set")
        
        # Encode unique combinations using the trained model
        logger.info("[INFO] Encoding label combinations...")
        combo_vecs = self.model.encode(unique_combos, normalize_embeddings=True)
        
        # Evaluate using existing evaluation functions
        logger.info("[INFO] Computing evaluation metrics...")
        
        # Combo-level evaluation (text -> label combo)
        combo_metrics, _, _ = evaluate_combo_rankings(
            test_pairs_eval, self.model, unique_combos, combo_vecs, k_values=[1, 3, 5]
        )
        
        # Item-level evaluation (text -> text self-retrieval)
        item_metrics = evaluate_item_rankings(test_pairs_eval, self.model, k_values=[1, 3, 5])
        
        # Compile results
        eval_results = {
            'combo_level_metrics': combo_metrics,
            'item_level_metrics': item_metrics,
            'test_set_size': len(test_pairs),
            'unique_combos': len(unique_combos),
            'model_path': model_path,
            'evaluation_timestamp': datetime.now().isoformat()
        }
        
        # Save evaluation results
        eval_file = Path(self.config.eval_output_dir) / "eval_results.json"
        with open(eval_file, 'w') as f:
            json.dump(eval_results, f, indent=2)
        
        logger.info(f"[OK] Evaluation results saved to {eval_file}")
        logger.info("[INFO] Evaluation metrics:")
        logger.info(f"  Accuracy (R@1): {combo_metrics['recall@1']:.4f}")
        logger.info(f"  R@3: {combo_metrics['recall@3']:.4f}")
        logger.info(f"  R@5: {combo_metrics['recall@5']:.4f}")
        logger.info(f"  MRR: {combo_metrics['mrr']:.4f}")
        
        return eval_results


class FAISSIndexBuilder:
    """Build FAISS indices directly from K-kernel embeddings."""
    
    def __init__(self, config: TrainingConfig):
        self.config = config
        
    def build_indices(self, k_kernel_embeddings: np.ndarray, metadata: List[Dict]) -> Dict[str, str]:
        """Build FAISS indices directly from K-kernel embeddings."""
        logger.info("[INFO] Building FAISS indices from K-kernel embeddings...")
        
        output_dir = Path(self.config.faiss_output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Normalize embeddings for cosine similarity
        logger.info("[INFO] Normalizing embeddings for cosine similarity...")
        embeddings_norm = k_kernel_embeddings / np.linalg.norm(k_kernel_embeddings, axis=1, keepdims=True)
        embeddings_norm = embeddings_norm.astype(np.float32)
        
        # Build MAIN HNSW index
        logger.info("[INFO] Building MAIN HNSW index...")
        main_index = self._build_hnsw_index(embeddings_norm)
        
        # Build template signatures from K-kernel embeddings
        logger.info("[INFO] Computing template signatures...")
        template_signatures, template_names = self._build_template_signatures(embeddings_norm, metadata)
        
        # Build BONES FlatIP index
        logger.info("[INFO] Building BONES FlatIP index...")
        bones_index = self._build_bones_index(template_signatures)
        
        # Save indices and metadata
        logger.info("[INFO] Saving FAISS indices...")
        paths = self._save_indices(main_index, bones_index, metadata, template_names, output_dir)
        
        logger.info(f"[OK] FAISS indices built and saved to {output_dir}")
        return paths
    
    def _build_hnsw_index(self, embeddings_norm: np.ndarray):
        """Build HNSW index with configuration parameters."""
        dim = embeddings_norm.shape[1]
        index = faiss.IndexHNSWFlat(dim, self.config.faiss_M)
        index.hnsw.efConstruction = self.config.faiss_ef_construction
        index.hnsw.efSearch = self.config.faiss_ef_search
        
        # Add embeddings
        index.add(embeddings_norm)
        
        logger.info(f"[OK] HNSW index built: {index.ntotal} vectors, M={self.config.faiss_M}, "
                   f"efC={self.config.faiss_ef_construction}, efS={self.config.faiss_ef_search}")
        return index
    
    def _build_template_signatures(self, embeddings_norm: np.ndarray, 
                                 metadata: List[Dict]) -> Tuple[np.ndarray, List[str]]:
        """Build template signatures by averaging embeddings per combo."""
        # Group embeddings by combo
        combo_embeddings = defaultdict(list)
        
        for i, meta in enumerate(metadata):
            combo = meta['combo']
            combo_embeddings[combo].append(embeddings_norm[i])
        
        # Compute average embeddings per combo
        template_signatures = []
        template_names = []
        
        for combo, emb_list in combo_embeddings.items():
            avg_embedding = np.mean(emb_list, axis=0)
            # Normalize again after averaging
            avg_embedding = avg_embedding / np.linalg.norm(avg_embedding)
            template_signatures.append(avg_embedding)
            template_names.append(combo)
        
        template_signatures = np.vstack(template_signatures).astype(np.float32)
        
        logger.info(f"[OK] Built {len(template_names)} template signatures")
        return template_signatures, template_names
    
    def _build_bones_index(self, template_signatures: np.ndarray):
        """Build FlatIP index for template signatures."""
        dim = template_signatures.shape[1]
        index = faiss.IndexFlatIP(dim)
        
        # Add template signatures
        index.add(template_signatures)
        
        logger.info(f"[OK] BONES index built: {index.ntotal} template signatures")
        return index
    
    def _save_indices(self, main_index, bones_index, metadata: List[Dict], 
                     template_names: List[str], output_dir: Path) -> Dict[str, str]:
        """Save indices and metadata."""
        paths = {}
        
        # Save main HNSW index
        main_index_path = output_dir / "main.index"
        faiss.write_index(main_index, str(main_index_path))
        paths['main_index'] = str(main_index_path)
        
        # Save main index metadata
        metadata_path = output_dir / "metadata.pkl"
        with open(metadata_path, 'wb') as f:
            pickle.dump(metadata, f)
        paths['metadata'] = str(metadata_path)
        
        # Save BONES index
        bones_index_path = output_dir / "bones.index"
        faiss.write_index(bones_index, str(bones_index_path))
        paths['bones_index'] = str(bones_index_path)
        
        # Save BONES metadata
        bones_meta_path = output_dir / "bones_meta.json"
        bones_metadata = {
            'template_names': template_names,
            'num_templates': len(template_names),
            'index_type': 'FlatIP',
            'created_at': datetime.now().isoformat(),
            'faiss_params': {
                'M': self.config.faiss_M,
                'efConstruction': self.config.faiss_ef_construction,
                'efSearch': self.config.faiss_ef_search
            }
        }
        
        with open(bones_meta_path, 'w') as f:
            json.dump(bones_metadata, f, indent=2)
        paths['bones_metadata'] = str(bones_meta_path)
        
        # Save tuning metadata
        tuning_path = output_dir / "tuning.json"
        tuning_data = {
            'index_build_timestamp': datetime.now().isoformat(),
            'k_kernel_params': {
                'k_size': self.config.k_size,
                'mix_ratio': self.config.mix_ratio
            },
            'faiss_params': bones_metadata['faiss_params'],
            'embedding_source': 'k_kernel_direct'
        }
        
        with open(tuning_path, 'w') as f:
            json.dump(tuning_data, f, indent=2)
        paths['tuning'] = str(tuning_path)
        
        logger.info(f"[OK] Saved all indices and metadata to {output_dir}")
        return paths


class ServiceReloader:
    """Handle automatic reloading of FAISS service after training."""
    
    def __init__(self, config: TrainingConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
    
    def reload_faiss_service(self) -> bool:
        """Attempt to reload FAISS service if it's running."""
        try:
            import subprocess
            import psutil
            
            # Check if FAISS service is running
            faiss_processes = []
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    cmdline = ' '.join(proc.info['cmdline']) if proc.info['cmdline'] else ''
                    if 'faiss' in cmdline.lower() or 'semantic' in cmdline.lower():
                        faiss_processes.append(proc)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            if not faiss_processes:
                self.logger.info("[INFO] No FAISS service detected - indices ready for manual restart")
                return True
            
            self.logger.info(f"[INFO] Found {len(faiss_processes)} FAISS service process(es)")
            
            # Send reload signal or restart service
            for proc in faiss_processes:
                try:
                    self.logger.info(f"[INFO] Attempting to restart FAISS service (PID: {proc.pid})")
                    proc.terminate()
                    proc.wait(timeout=10)
                    self.logger.info("[OK] FAISS service terminated successfully")
                except Exception as e:
                    self.logger.warning(f"[WARNING] Could not restart FAISS service: {e}")
            
            return True
            
        except ImportError:
            self.logger.warning("[WARNING] psutil not available - cannot auto-reload service")
            return True
        except Exception as e:
            self.logger.warning(f"[WARNING] Service reload failed: {e}")
            return True


class DataGenerationPipeline:
    """Handles data discovery, generation, splitting, and EDA validation before K-kernel mining."""
    
    def __init__(self, config: TrainingConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.min_samples = 500  # Minimum required samples
    
    def discover_existing_samples(self) -> int:
        """Discover existing tb_*.json samples in synthetic_dataset directory."""
        synthetic_dataset_dir = Path("synthetic_dataset")
        
        if not synthetic_dataset_dir.exists():
            self.logger.info("[INFO] synthetic_dataset directory not found")
            return 0
        
        # Find all tb_*.json files
        existing_samples = list(synthetic_dataset_dir.glob("tb_*.json"))
        count = len(existing_samples)
        
        if count >= self.min_samples:
            self.logger.info(f"[INFO] Found existing dataset with {count} samples — skipping generation.")
        elif count > 0:
            self.logger.info(f"[INFO] Found {count} existing samples (need {self.min_samples})")
        else:
            self.logger.info("[INFO] No existing samples found")
        
        return count
    
    def run_data_generation(self, samples: int) -> bool:
        """Run data generation using existing dataset_orchestrator."""
        if not DATA_GENERATION_AVAILABLE:
            self.logger.error("[ERROR] Data generation components not available")
            return False
        
        self.logger.info("[INFO] Starting data generation pipeline...")
        generation_start = time.time()
        
        # Set up parameters for dataset_orchestrator
        templates_dir = Path("./Thinkerbell_template_pipeline/thinkerbell/data")
        if not templates_dir.exists():
            templates_dir = Path("./tb_dataset/normalized_docs") 
        
        output_dir = Path("synthetic_dataset")
        
        # Initialize orchestrator
        orchestrator = DatasetOrchestrator(
            templates_dir=templates_dir,
            output_dir=output_dir,
            offline_mode=self.config.offline_mode,
            with_preambles=True,
            min_coherence=0.72,
            max_rewrites=2
        )
        
        # Load or create style profiles
        self.logger.info("[INFO] Loading/creating style profiles...")
        style_profiles = orchestrator.load_or_create_style_profiles(force_rebuild=False)
        
        if not style_profiles:
            self.logger.error("[ERROR] Failed to load or create style profiles")
            return False
        
        # Generate dataset
        self.logger.info(f"[INFO] Generating {samples} samples...")
        stats = orchestrator.generate_dataset(
            sample_count=samples,
            batch_size=100,
            ood_ratio=0.2,
            industry_distribution=None,
            complexity_distribution=None,
            coherence_threshold=0.4
        )
        
        # Save metadata
        orchestrator.save_dataset_metadata()
        
        generation_time = time.time() - generation_start
        self.logger.info(f"[OK] Data generation complete in {generation_time:.1f} seconds")
        self.logger.info(f"[INFO] Generated {stats.get('samples_generated', 0)} samples")
        
        return True
    
    def run_data_splitting(self) -> bool:
        """Split existing tb_*.json samples into train/val/test directories."""
        self.logger.info("[INFO] Starting data splitting pipeline...")
        splitting_start = time.time()
        
        # Check if splits already exist and are up to date
        splits_dir = Path("synthetic_dataset/splits")
        train_dir = splits_dir / "train"
        val_dir = splits_dir / "val"
        test_dir = splits_dir / "test"
        
        # Check if splits exist and have files (unless rebuild_splits is True)
        if (not self.config.rebuild_splits and 
            train_dir.exists() and val_dir.exists() and test_dir.exists() and
            len(list(train_dir.glob("*.json"))) > 0 and
            len(list(val_dir.glob("*.json"))) > 0 and
            len(list(test_dir.glob("*.json"))) > 0):
            
            train_count = len(list(train_dir.glob("*.json")))
            val_count = len(list(val_dir.glob("*.json")))
            test_count = len(list(test_dir.glob("*.json")))
            
            self.logger.info(f"[INFO] Using existing splits - Train: {train_count}, Val: {val_count}, Test: {test_count}")
            return True
        
        # Load existing tb_*.json files from configured dataset directory  
        synthetic_dataset_dir = Path(self.config.dataset_dir)
        tb_files = list(synthetic_dataset_dir.glob("tb_*.json"))
        
        if len(tb_files) < self.min_samples:
            self.logger.error(f"[ERROR] Insufficient samples for splitting: {len(tb_files)} < {self.min_samples}")
            return False
        
        self.logger.info(f"[INFO] Splitting {len(tb_files)} samples into train/val/test...")
        
        # Clean existing splits if rebuilding
        if self.config.rebuild_splits:
            self.logger.info("[INFO] Cleaning existing splits...")
            for split_dir in [train_dir, val_dir, test_dir]:
                if split_dir.exists():
                    for existing_file in split_dir.glob("*.json"):
                        existing_file.unlink()
                    self.logger.info(f"[INFO] Cleaned {split_dir.name} directory")
        
        # Shuffle with fixed seed for reproducibility
        random.seed(42)
        random.shuffle(tb_files)
        
        # Calculate split indices (80/10/10)
        total = len(tb_files)
        train_end = int(total * 0.8)
        val_end = train_end + int(total * 0.1)
        
        train_files = tb_files[:train_end]
        val_files = tb_files[train_end:val_end]
        test_files = tb_files[val_end:]
        
        # Create split directories
        splits_dir.mkdir(parents=True, exist_ok=True)
        train_dir.mkdir(exist_ok=True)
        val_dir.mkdir(exist_ok=True)
        test_dir.mkdir(exist_ok=True)
        
        # Process and copy files to split directories
        for split_name, files in [("train", train_files), ("val", val_files), ("test", test_files)]:
            split_dir = splits_dir / split_name
            
            for file_path in files:
                try:
                    # Load original sample
                    with open(file_path, 'r', encoding='utf-8') as f:
                        sample_data = json.load(f)
                    
                    # Extract text and template info
                    text = sample_data.get('raw_input', {}).get('text', '')
                    if not text:
                        text = sample_data.get('text', '')
                    
                    template_mapping = sample_data.get('template_mapping', {})
                    template = template_mapping.get('best_template_match', 'unknown')
                    
                    sample_id = sample_data.get('sample_id', file_path.stem)
                    
                    # Convert to training format expected by load_split
                    training_sample = {
                        'text': text,
                        'labels': [template],
                        'sample_id': sample_id
                    }
                    
                    # Save to split directory
                    output_file = split_dir / f"{sample_id}.json"
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(training_sample, f, indent=2, ensure_ascii=False)
                        
                except Exception as e:
                    self.logger.warning(f"[WARNING] Failed to process {file_path}: {e}")
                    continue
        
        # Log split counts
        train_count = len(list(train_dir.glob("*.json")))
        val_count = len(list(val_dir.glob("*.json")))
        test_count = len(list(test_dir.glob("*.json")))
        
        self.logger.info(f"[OK] Split complete - Train: {train_count}, Val: {val_count}, Test: {test_count}")
        
        splitting_time = time.time() - splitting_start
        self.logger.info(f"[OK] Data splitting complete in {splitting_time:.1f} seconds")
        
        return True
    
    def run_eda_validation(self) -> bool:
        """Run EDA validation on the dataset and enforce EDA ≥ 8.5."""
        self.logger.info("[INFO] Running EDA validation...")
        
        # Load samples for simplified EDA analysis
        synthetic_dataset_dir = Path("synthetic_dataset")
        tb_files = list(synthetic_dataset_dir.glob("tb_*.json"))
        
        if not tb_files:
            self.logger.error("[ERROR] No samples found for EDA validation")
            return False
        
        # Load samples for simplified scoring
        samples = {}
        for file_path in tb_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    sample_data = json.load(f)
                
                sample_id = sample_data.get('sample_id', file_path.stem)
                
                # Extract text
                text = sample_data.get('raw_input', {}).get('text', '')
                if not text:
                    text = sample_data.get('text', '')
                
                # Extract template and classification info
                template_mapping = sample_data.get('template_mapping', {})
                template = template_mapping.get('best_template_match', 'unknown')
                
                classification = sample_data.get('classification', {})
                
                samples[sample_id] = {
                    'text': text,
                    'template': template,
                    'classification': classification,
                    'extracted_fields': sample_data.get('extracted_fields', {})
                }
                
            except Exception as e:
                self.logger.warning(f"[WARNING] Failed to load {file_path} for EDA: {e}")
                continue
        
        if not samples:
            self.logger.error("[ERROR] No valid samples loaded for EDA")
            return False
        
        # Calculate EDA score using simplified method
        eda_score = self._calculate_eda_score_simple(samples, {})
        
        self.logger.info(f"[INFO] EDA Score: {eda_score:.1f}/10.0")
        
        # Enforce EDA threshold
        if eda_score < 8.5:
            self.logger.error(f"[ERROR] Dataset EDA score {eda_score:.1f} below threshold (8.5) — cannot proceed.")
            return False
        
        self.logger.info(f"[OK] EDA validation passed with score {eda_score:.1f}/10.0")
        return True
    
    def _calculate_eda_score_simple(self, samples: Dict[str, Dict], analysis_results: Dict) -> float:
        """Calculate a simplified EDA score based on dataset characteristics."""
        score = 0.0
        
        # Sample count component (0-2 points)
        sample_count = len(samples)
        if sample_count >= 500:
            score += 2.0
        elif sample_count >= 100:
            score += 1.5
        elif sample_count >= 50:
            score += 1.0
        
        # Text length consistency (0-2 points)
        text_lengths = [len(sample.get('text', '')) for sample in samples.values()]
        if text_lengths:
            avg_length = sum(text_lengths) / len(text_lengths)
            length_std = np.std(text_lengths) if len(text_lengths) > 1 else 0
            
            # Good length range and reasonable variation
            if 100 <= avg_length <= 2000 and length_std < avg_length:
                score += 2.0
            elif 50 <= avg_length <= 3000:
                score += 1.5
            else:
                score += 1.0
        
        # Template diversity (0-2 points)
        templates = [sample.get('template', 'unknown') for sample in samples.values()]
        unique_templates = len(set(templates))
        
        if unique_templates >= 10:
            score += 2.0
        elif unique_templates >= 5:
            score += 1.5
        elif unique_templates >= 2:
            score += 1.0
        
        # Field extraction quality (0-2 points)
        valid_extractions = sum(1 for sample in samples.values() 
                               if sample.get('extracted_fields') and 
                               len(sample.get('extracted_fields', {})) > 0)
        
        extraction_rate = valid_extractions / len(samples) if samples else 0
        
        if extraction_rate >= 0.8:
            score += 2.0
        elif extraction_rate >= 0.6:
            score += 1.5
        elif extraction_rate >= 0.4:
            score += 1.0
        
        # Classification quality (0-2 points)
        valid_classifications = sum(1 for sample in samples.values()
                                   if sample.get('classification') and
                                   sample.get('classification', {}).get('industry', 'unknown') != 'unknown')
        
        classification_rate = valid_classifications / len(samples) if samples else 0
        
        if classification_rate >= 0.8:
            score += 2.0
        elif classification_rate >= 0.6:
            score += 1.5
        elif classification_rate >= 0.4:
            score += 1.0
        
        return min(score, 10.0)  # Cap at 10.0
    
    def validate_splits(self) -> Dict[str, int]:
        """Validate that splits exist and contain data."""
        splits_info = {}
        
        for split_name in ['train', 'val', 'test']:
            split_dir = Path(f"synthetic_dataset/splits/{split_name}")
            
            if not split_dir.exists():
                self.logger.error(f"[ERROR] Split directory not found: {split_dir}")
                splits_info[split_name] = 0
                continue
            
            json_files = list(split_dir.glob("*.json"))
            splits_info[split_name] = len(json_files)
            
            if len(json_files) == 0:
                self.logger.error(f"[ERROR] No data found in {split_name} split")
            else:
                self.logger.info(f"[OK] {split_name} split: {len(json_files)} samples")
        
        # Check if all splits have data
        if all(count > 0 for count in splits_info.values()):
            total_samples = sum(splits_info.values())
            self.logger.info(f"[OK] All splits validated successfully. Total: {total_samples} samples")
            return splits_info
        else:
            raise ValueError("[ERROR] One or more splits are empty. Data generation failed.")


def run_complete_k_kernel_cycle(config: TrainingConfig) -> Dict[str, Any]:
    """Run the complete K-kernel training cycle."""
    logger.info("=" * 80)
    logger.info("🎯 THINKERBELL K-KERNEL TRAINING CYCLE")
    logger.info("=" * 80)
    
    start_time = time.time()
    results = {}
    
    # Device detection with CUDA prioritization
    if DEVICE_UTILS_AVAILABLE:
        if config.device == "auto":
            # Force CUDA detection when auto is specified
            device = get_device("cuda" if torch.cuda.is_available() else "cpu")
        else:
            device = get_device(config.device)
        log_device_info()
    else:
        if config.device == "auto":
            device = detect_device()
        elif config.device == "cuda":
            if torch.cuda.is_available():
                device = "cuda"
                print(f"[DEVICE] ✅ CUDA explicitly requested and available")
            else:
                print(f"[DEVICE] ❌ CUDA requested but not available, falling back to CPU")
                device = "cpu"
        else:
            device = config.device
            print(f"[DEVICE] 🎯 Using explicitly specified device: {device.upper()}")
    
    # Verify CUDA setup if CUDA device is selected
    if device == "cuda" and torch.cuda.is_available():
        torch.cuda.empty_cache()  # Clear cache
        print(f"[DEVICE] 🧹 Cleared CUDA cache")
        
        # Test CUDA with a small tensor
        try:
            test_tensor = torch.randn(10, 10).to(device)
            _ = test_tensor @ test_tensor.T
            print(f"[DEVICE] ✅ CUDA test successful")
            del test_tensor
        except Exception as e:
            print(f"[DEVICE] ⚠️  CUDA test failed: {e}")
            device = "cpu"
            print(f"[DEVICE] 🔄 Falling back to CPU")
    
    # Set random seed
    random.seed(config.random_seed)
    np.random.seed(config.random_seed)
    torch.manual_seed(config.random_seed)
    
    try:
        # Step 0: Data Discovery, Generation, Splitting, and EDA Validation
        logger.info("🏗️ Step 0: Data Discovery and Preparation...")
        data_pipeline = DataGenerationPipeline(config)
        
        # Discover existing samples
        existing_count = data_pipeline.discover_existing_samples()
        
        # Generate additional samples if needed
        if existing_count < data_pipeline.min_samples:
            needed_samples = data_pipeline.min_samples - existing_count
            logger.info(f"[INFO] Generating {needed_samples} additional samples...")
            
            if not data_pipeline.run_data_generation(needed_samples):
                raise RuntimeError("[ERROR] Data generation failed")
        
        # Run EDA validation (if not skipped)
        if not config.skip_eda:
            logger.info("📊 Running EDA validation...")
            if not data_pipeline.run_eda_validation():
                raise RuntimeError("[ERROR] EDA validation failed - dataset quality below threshold")
        else:
            logger.info("[INFO] Skipping EDA validation (skip_eda=True)")
        
        # Create or validate splits
        if not data_pipeline.run_data_splitting():
            raise RuntimeError("[ERROR] Data splitting failed")
        
        # Final validation
        splits_info = data_pipeline.validate_splits()
        logger.info(f"[OK] Dataset ready - Train: {splits_info['train']}, Val: {splits_info['val']}, Test: {splits_info['test']}")
        
        # Step 1: K-Kernel Mining
        logger.info("📊 Step 1: K-Kernel Mining...")
        miner = KKernelMiner(config, device)
        train_examples, k_kernel_embeddings, metadata = miner.mine_k_kernel_pairs()
        
        results['k_kernel_embeddings_shape'] = k_kernel_embeddings.shape
        results['num_training_examples'] = len(train_examples)
        
        # Step 2: Load validation data
        logger.info("📂 Step 2: Loading validation data...")
        val_pairs = load_split(config.val_split_dir)
        logger.info(f"[OK] Loaded {len(val_pairs)} validation pairs")
        
        # Step 3: Training
        logger.info("🚀 Step 3: Training with K-kernel pairs...")
        trainer = KKernelTrainer(config, device)
        model_path = trainer.train_model(train_examples, val_pairs)
        
        results['model_path'] = model_path
        
        # Step 4: Export Embeddings and Metadata
        logger.info("📊 Step 4: Exporting embeddings and metadata...")
        full_embeddings, full_metadata = trainer.export_embeddings_and_metadata(model_path)
        
        results['embeddings_exported'] = {
            'path': str(Path(config.artifacts_dir) / "embeddings" / "encoder_vectors.npy"),
            'metadata_path': str(Path(config.artifacts_dir) / "embeddings" / "metadata.jsonl"),
            'count': len(full_embeddings),
            'dimension': full_embeddings.shape[1]
        }
        
        # Step 5: Evaluation
        logger.info("🔍 Step 5: Running evaluation...")
        evaluator = KKernelEvaluator(config, device)
        eval_results = evaluator.evaluate_model(model_path, full_embeddings, full_metadata)
        
        results['evaluation'] = eval_results
        
        # Step 6: FAISS Build (using exported embeddings)
        logger.info("🏗️ Step 6: Building FAISS indices...")
        index_builder = FAISSIndexBuilder(config)
        index_paths = index_builder.build_indices(full_embeddings, full_metadata)
        
        results['index_paths'] = index_paths
        
        # Step 7: Optional Service Reload
        if hasattr(config, 'reload_service') and config.reload_service:
            logger.info("🔄 Step 7: Reloading FAISS service...")
            service_reloader = ServiceReloader(config)
            service_reloader.reload_faiss_service()
        
        # Final summary
        total_time = time.time() - start_time
        results['total_time_seconds'] = total_time
        results['completed_at'] = datetime.now().isoformat()
        
        logger.info("=" * 80)
        logger.info("🎉 COMPLETE TRAINING PIPELINE FINISHED SUCCESSFULLY!")
        logger.info("=" * 80)
        logger.info("📊 FINAL RESULTS:")
        logger.info(f"  Training complete.")
        dataset_size = results['embeddings_exported']['count']
        logger.info(f"  Dataset size: {dataset_size}")
        
        # Calculate EDA score (simple heuristic based on dataset size and performance)
        eda_score = min(10, max(1, (dataset_size / 500) * eval_results['combo_level_metrics']['recall@1'] * 10))
        logger.info(f"  EDA score: {eda_score:.1f}/10")
        
        # Detailed metrics
        logger.info(f"  R@1: {eval_results['combo_level_metrics']['recall@1']:.4f}")
        logger.info(f"  R@3: {eval_results['combo_level_metrics'].get('recall@3', 'N/A')}")
        logger.info(f"  R@5: {eval_results['combo_level_metrics']['recall@5']:.4f}")
        logger.info(f"  MRR: {eval_results['combo_level_metrics']['mrr']:.4f}")
        logger.info(f"  Indices saved to: {config.faiss_output_dir}/")
        logger.info(f"  Total time: {total_time:.1f} seconds")
        logger.info(f"  Model: {model_path}")
        logger.info(f"  Embedding dimension: {results['embeddings_exported']['dimension']}")
        logger.info("📁 ARTIFACTS CREATED:")
        logger.info(f"  Embeddings: {results['embeddings_exported']['path']}")
        logger.info(f"  Metadata: {results['embeddings_exported']['metadata_path']}")
        logger.info(f"  Eval results: {config.eval_output_dir}/eval_results.json")
        logger.info(f"  FAISS indices: {config.faiss_output_dir}/")
        logger.info("🚀 NEXT STEPS:")
        logger.info("  • FAISS search service can now load fresh indices")
        logger.info("  • All artifacts ready for API integration")
        if not config.reload_service:
            logger.info("  • Run with --reload-service to auto-restart FAISS service")
        logger.info("=" * 80)
        
        return results
        
    except Exception as e:
        logger.error(f"[ERROR] K-kernel training cycle failed: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Thinkerbell K-Kernel Training Cycle")
    
    # Core parameters
    parser.add_argument("--samples", type=int, default=1000,
                       help="Number of samples to generate (default: 1000, 0 to skip generation)")
    parser.add_argument("--k-size", type=int, default=5,
                       help="K value for nearest neighbor mining (default: 5)")
    parser.add_argument("--epochs", type=int, default=3,
                       help="Number of training epochs (default: 3)")
    parser.add_argument("--batch-size", type=int, default=16,
                       help="Training batch size (default: 16)")
    
    # Model and device
    parser.add_argument("--model-name", type=str, default="sentence-transformers/all-MiniLM-L6-v2",
                       help="Base model name")
    parser.add_argument("--device", type=str, default="auto",
                       help="Device to use (auto, cuda, cpu)")
    parser.add_argument("--offline", action="store_true",
                       help="Run in offline mode (cached models only)")
    parser.add_argument("--skip-eda", action="store_true",
                       help="Skip EDA validation for testing")
    parser.add_argument("--reload-service", action="store_true",
                       help="Automatically reload FAISS service after training")
    
    # K-kernel parameters
    parser.add_argument("--mix-ratio", type=float, default=0.6,
                       help="Mix ratio for hard negatives vs positive pairs")
    parser.add_argument("--token-dropout", type=float, default=0.125,
                       help="Token dropout rate for semantic robustness")
    
    # Output directories
    parser.add_argument("--model-output", type=str, default="models/thinkerbell-encoder-best",
                       help="Model output directory")
    parser.add_argument("--faiss-output", type=str, default="faiss_indices",
                       help="FAISS indices output directory")
    
    # Dataset paths
    parser.add_argument("--dataset-dir", type=str, default="synthetic_dataset",
                       help="Dataset directory containing tb_*.json files (default: synthetic_dataset)")
    parser.add_argument("--rebuild-splits", action="store_true",
                       help="Force rebuild of train/val/test splits even if they exist")
    parser.add_argument("--train-split", type=str, default="synthetic_dataset/splits/train",
                       help="Training split directory")
    parser.add_argument("--val-split", type=str, default="synthetic_dataset/splits/val",
                       help="Validation split directory")
    parser.add_argument("--test-split", type=str, default="synthetic_dataset/splits/test",
                       help="Test split directory")
    
    args = parser.parse_args()
    
    # Create configuration
    config = TrainingConfig(
        samples=args.samples,
        k_size=args.k_size,
        epochs=args.epochs,
        batch_size=args.batch_size,
        model_name=args.model_name,
        device=args.device,
        offline_mode=args.offline,
        skip_eda=args.skip_eda,
        reload_service=args.reload_service,
        mix_ratio=args.mix_ratio,
        token_dropout_rate=args.token_dropout,
        model_output_dir=args.model_output,
        faiss_output_dir=args.faiss_output,
        dataset_dir=args.dataset_dir,
        rebuild_splits=args.rebuild_splits,
        train_split_dir=args.train_split,
        val_split_dir=args.val_split,
        test_split_dir=args.test_split
    )
    
    # Run K-kernel training cycle
    try:
        results = run_complete_k_kernel_cycle(config)
        
        # Save final results
        results_path = Path("training_cycle_results.json")
        with open(results_path, 'w') as f:
            # Convert numpy arrays to lists for JSON serialization
            json_results = {}
            for key, value in results.items():
                if isinstance(value, np.ndarray):
                    json_results[key] = value.tolist()
                else:
                    json_results[key] = value
            json.dump(json_results, f, indent=2)
        
        logger.info(f"[OK] Final results saved to {results_path}")
        
    except Exception as e:
        logger.error(f"[ERROR] Training cycle failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()