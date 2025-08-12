#!/usr/bin/env python3
"""
Checks for duplicate text chunks across train/validation/test splits
Identifies both exact duplicates (via MD5 hash) and near-duplicates (via embedding similarity)
Also tracks document_id values appearing in multiple splits
"""

import os
import json
import hashlib
import glob
from collections import defaultdict
from pathlib import Path
import numpy as np
import re

# Configure paths
BASE_DIR = os.path.join("Thinkerbell_template_pipeline", "synthetic_dataset", "splits")
OUTPUT_DIR = "dedup_results"
SPLITS = ["train", "val", "test"]

def extract_document_id(chunk_id):
    """Extract document_id from chunk_id (e.g., 'sample_123_c1' -> 'sample_123')"""
    # Default pattern: remove _c\d+ suffix
    match = re.match(r'(.*?)_c\d+$', chunk_id)
    if match:
        return match.group(1)
    return chunk_id  # If no match, return the original chunk_id

def load_chunks_from_split(split_dir):
    """Load all chunks from a split directory"""
    chunks = []
    
    print(f"Loading chunks from {split_dir}")
    for file_path in glob.glob(os.path.join(split_dir, "*.json")):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                chunk_id = data.get('chunk_id', os.path.basename(file_path).split('.')[0])
                
                # Extract or derive document_id
                document_id = data.get('document_id', None)
                if document_id is None:
                    document_id = extract_document_id(chunk_id)
                
                chunk_info = {
                    'file_path': file_path,
                    'text': data.get('text', ''),
                    'chunk_id': chunk_id,
                    'document_id': document_id
                }
                chunks.append(chunk_info)
        except Exception as e:
            print(f"Error loading {file_path}: {e}")
    
    print(f"Loaded {len(chunks)} chunks from {split_dir}")
    return chunks

def compute_md5_hash(text):
    """Compute MD5 hash of a text string"""
    return hashlib.md5(text.encode('utf-8')).hexdigest()

def find_exact_duplicates(splits_data):
    """Find exact duplicates across splits using MD5 hashes"""
    print("\nChecking for exact duplicates...")
    
    # Store hash -> [(split_name, file_path)] mapping
    hash_to_files = defaultdict(list)
    
    # Process each split
    for split_name, chunks in splits_data.items():
        for chunk in chunks:
            text_hash = compute_md5_hash(chunk['text'])
            hash_to_files[text_hash].append((split_name, chunk['file_path']))
    
    # Find hashes that appear in multiple splits
    duplicates = {}
    for text_hash, occurrences in hash_to_files.items():
        # Group by split name
        splits_with_hash = {split_name for split_name, _ in occurrences}
        
        # If hash appears in more than one split
        if len(splits_with_hash) > 1:
            duplicates[text_hash] = occurrences
    
    return duplicates

def find_cross_split_documents(splits_data):
    """Find document_ids that appear in more than one split"""
    print("\nChecking for documents with chunks in multiple splits...")
    
    # Store document_id -> {split_name: [chunks]} mapping
    doc_to_splits = defaultdict(lambda: defaultdict(list))
    
    # Process each split
    for split_name, chunks in splits_data.items():
        for chunk in chunks:
            document_id = chunk['document_id']
            doc_to_splits[document_id][split_name].append(chunk)
    
    # Find document_ids that appear in multiple splits
    cross_split_docs = {}
    for document_id, splits_chunks in doc_to_splits.items():
        if len(splits_chunks) > 1:  # Document appears in more than one split
            cross_split_docs[document_id] = {
                split_name: len(chunks) for split_name, chunks in splits_chunks.items()
            }
    
    return cross_split_docs

def check_embedding_dependencies():
    """Check if dependencies for embedding-based similarity are available"""
    try:
        import torch
        from sentence_transformers import SentenceTransformer
        return True
    except ImportError:
        print("\nSentence-transformers or PyTorch not available.")
        print("To install: pip install torch sentence-transformers")
        return False

def find_near_duplicates(splits_data, model_name='sentence-transformers/all-MiniLM-L6-v2', 
                          similarity_threshold=0.95):
    """Find near-duplicates across splits using embedding similarity"""
    try:
        import torch
        from sentence_transformers import SentenceTransformer
        from tqdm import tqdm
    except ImportError:
        return []

    print(f"\nChecking for near-duplicates (similarity > {similarity_threshold})...")
    
    # Load model
    print(f"Loading model: {model_name}")
    model = SentenceTransformer(model_name)
    
    # Prepare data for embedding
    val_and_test_chunks = []
    for split_name in ['val', 'test']:
        if split_name in splits_data:
            val_and_test_chunks.extend([(split_name, chunk) for chunk in splits_data[split_name]])
    
    train_chunks = []
    if 'train' in splits_data:
        train_chunks = splits_data['train']
    
    if not val_and_test_chunks or not train_chunks:
        print("Not enough splits to compare near-duplicates")
        return []
    
    # Encode validation and test chunks
    print(f"Encoding {len(val_and_test_chunks)} validation/test chunks")
    val_test_texts = [chunk['text'] for _, chunk in val_and_test_chunks]
    val_test_embeddings = model.encode(val_test_texts, convert_to_numpy=True, show_progress_bar=True)
    
    # Encode training chunks
    print(f"Encoding {len(train_chunks)} training chunks")
    train_texts = [chunk['text'] for chunk in train_chunks]
    train_embeddings = model.encode(train_texts, convert_to_numpy=True, show_progress_bar=True)
    
    # Find near-duplicates
    print("Computing similarities and finding near-duplicates...")
    near_duplicates = []
    
    # Calculate cosine similarities in batches
    batch_size = 100  # Process in batches to avoid memory issues
    
    for i in range(0, len(val_test_embeddings), batch_size):
        print(f"Processing batch {i//batch_size + 1}/{(len(val_test_embeddings)-1)//batch_size + 1}")
        batch_embeddings = val_test_embeddings[i:i+batch_size]
        batch_chunks = val_and_test_chunks[i:i+batch_size]
        
        # Compute similarities using numpy
        # Normalize embeddings for cosine similarity
        batch_norm = np.linalg.norm(batch_embeddings, axis=1, keepdims=True)
        train_norm = np.linalg.norm(train_embeddings, axis=1, keepdims=True)
        
        batch_normalized = batch_embeddings / batch_norm
        train_normalized = train_embeddings / train_norm
        
        # Compute similarities (cosine similarity)
        similarities = np.dot(batch_normalized, train_normalized.T)
        
        # Find high similarities
        for j, (split_name, val_test_chunk) in enumerate(batch_chunks):
            high_sim_indices = np.where(similarities[j] > similarity_threshold)[0]
            
            for idx in high_sim_indices:
                train_chunk = train_chunks[idx]
                similarity = similarities[j, idx]
                
                # Skip self-comparisons (same text)
                if compute_md5_hash(val_test_chunk['text']) == compute_md5_hash(train_chunk['text']):
                    continue
                
                near_duplicates.append({
                    'val_test_split': split_name,
                    'val_test_path': val_test_chunk['file_path'],
                    'train_path': train_chunk['file_path'],
                    'similarity': float(similarity),  # Convert to Python float for JSON
                    'val_test_text': val_test_chunk['text'][:100] + '...' if len(val_test_chunk['text']) > 100 else val_test_chunk['text'],
                    'train_text': train_chunk['text'][:100] + '...' if len(train_chunk['text']) > 100 else train_chunk['text'],
                    'val_test_document_id': val_test_chunk['document_id'],
                    'train_document_id': train_chunk['document_id']
                })
    
    return near_duplicates

def check_duplicates():
    """Main function to check for duplicates across splits"""
    # Load all chunks from each split
    splits_data = {}
    for split in SPLITS:
        split_dir = os.path.join(BASE_DIR, split)
        if os.path.exists(split_dir):
            splits_data[split] = load_chunks_from_split(split_dir)
        else:
            print(f"Warning: Split directory not found: {split_dir}")
    
    # Check if we have data from all splits
    if len(splits_data) < 2:
        print("Error: At least two splits are required for deduplication check")
        return
    
    # Find exact duplicates
    exact_duplicates = find_exact_duplicates(splits_data)
    
    # Print exact duplicates
    print(f"\n{len(exact_duplicates)} exact duplicates found across splits:")
    if exact_duplicates:
        for text_hash, occurrences in exact_duplicates.items():
            print(f"\nMD5 Hash: {text_hash}")
            for split_name, file_path in occurrences:
                print(f"  {split_name}: {file_path}")
    else:
        print("  No exact duplicates found")
    
    # Find documents with chunks in multiple splits
    cross_split_docs = find_cross_split_documents(splits_data)
    
    # Print cross-split documents
    print(f"\n{len(cross_split_docs)} documents found with chunks across multiple splits:")
    if cross_split_docs:
        for doc_id, split_counts in cross_split_docs.items():
            print(f"\nDocument ID: {doc_id}")
            total_chunks = sum(split_counts.values())
            for split_name, count in split_counts.items():
                print(f"  {split_name}: {count} chunks ({count/total_chunks*100:.1f}%)")
    else:
        print("  No documents with chunks across multiple splits")
    
    # Check for embedding dependencies
    has_embedding_deps = check_embedding_dependencies()
    
    # Find near-duplicates if dependencies available
    near_duplicates = []
    if has_embedding_deps:
        near_duplicates = find_near_duplicates(splits_data)
        
        # Print near-duplicates
        print(f"\n{len(near_duplicates)} near-duplicates found (similarity > 0.95):")
        for i, dup in enumerate(near_duplicates):
            if i < 10:  # Only print first 10 for brevity
                print(f"\nNear-duplicate #{i+1} (similarity: {dup['similarity']:.4f})")
                print(f"  {dup['val_test_split']}: {dup['val_test_path']} (Doc: {dup['val_test_document_id']})")
                print(f"  train: {dup['train_path']} (Doc: {dup['train_document_id']})")
                print(f"  {dup['val_test_split']} preview: {dup['val_test_text']}")
                print(f"  train preview: {dup['train_text']}")
        
        if len(near_duplicates) > 10:
            print(f"\n... and {len(near_duplicates) - 10} more near-duplicates.")
    
    # Save results to file
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    with open(os.path.join(OUTPUT_DIR, "exact_duplicates.json"), 'w', encoding='utf-8') as f:
        json.dump({hash_val: [{"split": split, "path": path} for split, path in occurrences] 
                  for hash_val, occurrences in exact_duplicates.items()}, 
                 f, indent=2)
    
    with open(os.path.join(OUTPUT_DIR, "cross_split_documents.json"), 'w', encoding='utf-8') as f:
        json.dump(cross_split_docs, f, indent=2)
    
    if has_embedding_deps:
        with open(os.path.join(OUTPUT_DIR, "near_duplicates.json"), 'w', encoding='utf-8') as f:
            json.dump(near_duplicates, f, indent=2)
    
    print(f"\nResults saved to {OUTPUT_DIR}/")
    
    # Summary
    if exact_duplicates or cross_split_docs or near_duplicates:
        print("\nDEDUPLICATION SUMMARY:")
        print(f"- {len(exact_duplicates)} exact duplicates found across splits")
        print(f"- {len(cross_split_docs)} documents with chunks split across different splits")
        print(f"- {len(near_duplicates)} near-duplicates found (similarity > 0.95)")
        print("\nRecommendation: Consider removing duplicates from validation/test sets and ensuring all chunks")
        print("from the same document are in the same split to prevent data leakage.")
    else:
        print("\nNo issues found across splits. The dataset appears to be properly split!")

if __name__ == "__main__":
    check_duplicates() 