#!/usr/bin/env python3
"""
Quick evaluation script that works with existing embeddings
"""

import json
import logging
import numpy as np
import random
from pathlib import Path
from collections import defaultdict, Counter
import faiss

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def quick_evaluation():
    """Run evaluation on existing embeddings."""
    
    # Load embeddings and metadata
    logger.info("Loading embeddings and metadata...")
    embeddings = np.load("artifacts/embeddings/encoder_vectors.npy")
    
    metadata = []
    with open("artifacts/embeddings/metadata.jsonl", 'r') as f:
        for line in f:
            metadata.append(json.loads(line.strip()))
    
    logger.info(f"Loaded {len(embeddings)} embeddings")
    
    # Use last 50 samples as test set
    test_size = min(50, len(embeddings) // 4)
    test_indices = list(range(len(embeddings) - test_size, len(embeddings)))
    db_indices = list(range(len(embeddings) - test_size))
    
    test_embeddings = embeddings[test_indices]
    db_embeddings = embeddings[db_indices]
    test_metadata = [metadata[i] for i in test_indices]
    db_metadata = [metadata[i] for i in db_indices]
    
    logger.info(f"Using {len(test_embeddings)} test samples, {len(db_embeddings)} database samples")
    
    # Normalize embeddings
    test_embeddings = test_embeddings / np.linalg.norm(test_embeddings, axis=1, keepdims=True)
    db_embeddings = db_embeddings / np.linalg.norm(db_embeddings, axis=1, keepdims=True)
    
    # Compute similarity and get top-5 matches for each test sample
    similarity_matrix = np.dot(test_embeddings, db_embeddings.T)
    top_5_indices = np.argsort(-similarity_matrix, axis=1)[:, :5]
    
    # Compute metrics
    test_templates = [meta['template'] for meta in test_metadata]
    db_templates = [meta['template'] for meta in db_metadata]
    
    # R@1, R@3, R@5
    metrics = {}
    for k in [1, 3, 5]:
        hits = 0
        for i, test_template in enumerate(test_templates):
            top_k_templates = [db_templates[idx] for idx in top_5_indices[i][:k]]
            if test_template in top_k_templates:
                hits += 1
        metrics[f'R@{k}'] = hits / len(test_templates)
    
    # MRR
    reciprocal_ranks = []
    for i, test_template in enumerate(test_templates):
        for rank, idx in enumerate(top_5_indices[i]):
            if db_templates[idx] == test_template:
                reciprocal_ranks.append(1.0 / (rank + 1))
                break
        else:
            reciprocal_ranks.append(0.0)
    
    metrics['MRR'] = np.mean(reciprocal_ranks)
    metrics['accuracy'] = metrics['R@1']  # R@1 is equivalent to accuracy
    
    # Template distribution
    template_counts = Counter(test_templates)
    
    logger.info("📊 Evaluation Results:")
    logger.info(f"  Accuracy: {metrics['accuracy']:.4f}")
    logger.info(f"  MRR: {metrics['MRR']:.4f}")
    logger.info(f"  R@1: {metrics['R@1']:.4f}")
    logger.info(f"  R@3: {metrics['R@3']:.4f}")
    logger.info(f"  R@5: {metrics['R@5']:.4f}")
    
    # Build FAISS indices
    logger.info("Building FAISS indices...")
    
    # Create output directory
    output_dir = Path("faiss_indices")
    output_dir.mkdir(exist_ok=True)
    
    # Main HNSW index
    logger.info("Building HNSW index...")
    all_embeddings_norm = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)
    all_embeddings_norm = all_embeddings_norm.astype(np.float32)
    
    dim = embeddings.shape[1]
    main_index = faiss.IndexHNSWFlat(dim, 32)  # M=32
    main_index.hnsw.efConstruction = 200
    main_index.hnsw.efSearch = 64
    main_index.add(all_embeddings_norm)
    
    # Save main index
    faiss.write_index(main_index, str(output_dir / "main.index"))
    
    # Save metadata
    import pickle
    with open(output_dir / "metadata.pkl", 'wb') as f:
        pickle.dump(metadata, f)
    
    logger.info(f"Saved main index with {main_index.ntotal} vectors")
    
    # BONES template index
    logger.info("Building BONES template index...")
    template_embeddings = defaultdict(list)
    
    for i, meta in enumerate(metadata):
        template = meta['template']
        template_embeddings[template].append(embeddings[i])
    
    # Compute template signatures
    template_signatures = []
    template_names = []
    
    for template, emb_list in template_embeddings.items():
        avg_embedding = np.mean(emb_list, axis=0)
        avg_embedding = avg_embedding / np.linalg.norm(avg_embedding)
        template_signatures.append(avg_embedding)
        template_names.append(template)
    
    template_signatures = np.vstack(template_signatures).astype(np.float32)
    
    # Create BONES index
    bones_index = faiss.IndexFlatIP(dim)
    bones_index.add(template_signatures)
    
    # Save BONES index
    faiss.write_index(bones_index, str(output_dir / "bones.index"))
    
    bones_metadata = {
        'template_names': template_names,
        'num_templates': len(template_names),
        'index_type': 'FlatIP'
    }
    
    with open(output_dir / "bones_meta.json", 'w') as f:
        json.dump(bones_metadata, f, indent=2)
    
    logger.info(f"Saved BONES index with {len(template_names)} templates: {template_names}")
    
    # Save evaluation results
    eval_dir = Path("artifacts/eval")
    eval_dir.mkdir(parents=True, exist_ok=True)
    
    eval_results = {
        'evaluation_metrics': metrics,
        'test_template_distribution': dict(template_counts),
        'dataset_info': {
            'total_embeddings': len(embeddings),
            'test_samples': len(test_embeddings),
            'embedding_dim': dim,
            'num_templates': len(template_names)
        }
    }
    
    with open(eval_dir / "eval_results.json", 'w') as f:
        json.dump(eval_results, f, indent=2)
    
    logger.info("✅ Evaluation and indexing completed!")
    
    # Print summary
    print("\n" + "="*60)
    print("🎯 QUICK EVALUATION SUMMARY")
    print("="*60)
    print(f"📊 Accuracy:  {metrics['accuracy']:.4f}")
    print(f"📊 MRR:       {metrics['MRR']:.4f}")
    print(f"📊 R@1:       {metrics['R@1']:.4f}")
    print(f"📊 R@3:       {metrics['R@3']:.4f}")
    print(f"📊 R@5:       {metrics['R@5']:.4f}")
    print(f"📦 Templates: {len(template_names)}")
    print(f"📦 Vectors:   {len(embeddings)}")
    print("="*60)

if __name__ == "__main__":
    quick_evaluation()
