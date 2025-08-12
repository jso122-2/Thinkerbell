#!/usr/bin/env python3
"""
Thinkerbell Training Pipeline
============================

A comprehensive training pipeline for template classification using sentence transformers
with contrastive learning. Loads per-sample JSON datasets and trains a classification model
with mixed objectives (cross-entropy + NTXent contrastive loss).

Usage:
    python train_pipeline.py --epochs 5 --batch-size 32 --lr 1e-5
"""

import argparse
import json
import logging
import os
import random
import hashlib
import glob
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader
from torch.optim import AdamW
from torch.cuda.amp import autocast, GradScaler
from transformers import AutoTokenizer, AutoModel
from sentence_transformers import SentenceTransformer
from sklearn.metrics import accuracy_score, classification_report
import onnx
import onnxruntime


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class TrainingConfig:
    """Training configuration parameters."""
    epochs: int = 2
    batch_size: int = 64
    learning_rate: float = 2e-5
    model_output_dir: str = "models/thinkerbell-encoder"
    device: str = "auto"
    max_tokens: int = 512
    contrastive_weight: float = 0.3
    classification_weight: float = 0.7
    temperature: float = 0.07
    seed: int = 42
    train_split: float = 0.8
    val_split: float = 0.1
    test_split: float = 0.1


class ThinkerBellDataset(Dataset):
    """Dataset class for loading and processing Thinkerbell JSON samples."""
    
    def __init__(self, samples: List[Dict], tokenizer, max_tokens: int = 512):
        self.samples = samples
        self.tokenizer = tokenizer
        self.max_tokens = max_tokens
        
        # Build label mapping
        unique_templates = sorted(set(s['template'] for s in samples))
        self.template_to_id = {template: idx for idx, template in enumerate(unique_templates)}
        self.id_to_template = {idx: template for template, idx in self.template_to_id.items()}
        self.num_classes = len(unique_templates)
        
        logger.info(f"Dataset initialized with {len(samples)} samples, {self.num_classes} classes")
        logger.info(f"Template classes: {unique_templates}")
    
    def __len__(self) -> int:
        return len(self.samples)
    
    def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
        sample = self.samples[idx]
        
        # Tokenize text
        encoding = self.tokenizer(
            sample['text'],
            max_length=self.max_tokens,
            padding='max_length',
            truncation=True,
            return_tensors='pt'
        )
        
        return {
            'input_ids': encoding['input_ids'].squeeze(0),
            'attention_mask': encoding['attention_mask'].squeeze(0),
            'label': torch.tensor(self.template_to_id[sample['template']], dtype=torch.long),
            'sample_id': sample['sample_id'],
            'template': sample['template'],
            'path': sample['path']
        }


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


def ntxent_loss(projections: torch.Tensor, labels: torch.Tensor, temperature: float = 0.07) -> torch.Tensor:
    """Normalized Temperature-scaled Cross Entropy (NTXent) loss for contrastive learning."""
    
    batch_size = projections.shape[0]
    device = projections.device
    
    # Compute similarity matrix
    similarity_matrix = torch.matmul(projections, projections.T) / temperature
    
    # Create positive pairs mask (same labels)
    labels_expanded = labels.unsqueeze(1)
    positive_mask = (labels_expanded == labels_expanded.T).float()
    
    # Remove self-similarity
    positive_mask.fill_diagonal_(0)
    
    # Compute loss
    exp_sim = torch.exp(similarity_matrix)
    
    # Sum over all negatives (including hardest negatives)
    neg_sum = torch.sum(exp_sim * (1 - positive_mask), dim=1, keepdim=True)
    
    # For each positive pair
    pos_sim = exp_sim * positive_mask
    
    # Avoid division by zero
    pos_sum = torch.sum(pos_sim, dim=1)
    valid_positives = pos_sum > 0
    
    if valid_positives.sum() == 0:
        return torch.tensor(0.0, device=device)
    
    # Compute loss only for samples with positive pairs
    loss = -torch.log(pos_sum[valid_positives] / (pos_sum[valid_positives] + neg_sum.squeeze()[valid_positives]))
    
    return loss.mean()


def load_dataset_samples(data_dirs: List[str]) -> List[Dict[str, Any]]:
    """Load all sample JSON files from specified directories."""
    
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
                    logger.debug(f"Skipping {file_path}: missing raw_input.text")
                    continue
                
                if 'template_mapping' not in data or 'best_template_match' not in data['template_mapping']:
                    logger.debug(f"Skipping {file_path}: missing template_mapping.best_template_match")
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
                logger.error(f"Error loading {file_path}: {e}")
                continue
    
    logger.info(f"Successfully loaded {len(samples)} samples")
    return samples


def split_dataset(samples: List[Dict], config: TrainingConfig) -> Tuple[List[Dict], List[Dict], List[Dict]]:
    """Split dataset into train/val/test based on sample_id hash."""
    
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


def setup_reproducibility(seed: int):
    """Setup reproducible training."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    
    if torch.cuda.is_available():
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False


def setup_device(device_arg: str) -> torch.device:
    """Setup and return the appropriate device."""
    if device_arg == "auto":
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    else:
        device = torch.device(device_arg)
    
    logger.info(f"🚀 Using device: {device}")
    
    if device.type == "cuda":
        logger.info(f"   GPU: {torch.cuda.get_device_name()}")
        logger.info(f"   Memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")
        torch.backends.cudnn.benchmark = True
    
    return device


def create_data_loaders(train_samples: List[Dict], val_samples: List[Dict], test_samples: List[Dict], 
                       tokenizer, config: TrainingConfig, device: torch.device) -> Tuple[DataLoader, DataLoader, DataLoader]:
    """Create data loaders for train, validation, and test sets."""
    
    train_dataset = ThinkerBellDataset(train_samples, tokenizer, config.max_tokens)
    val_dataset = ThinkerBellDataset(val_samples, tokenizer, config.max_tokens)
    test_dataset = ThinkerBellDataset(test_samples, tokenizer, config.max_tokens)
    
    # Use pin_memory for CUDA
    pin_memory = device.type == "cuda"
    
    train_loader = DataLoader(
        train_dataset, 
        batch_size=config.batch_size, 
        shuffle=True,
        pin_memory=pin_memory,
        num_workers=2 if device.type == "cuda" else 0
    )
    
    val_loader = DataLoader(
        val_dataset, 
        batch_size=config.batch_size, 
        shuffle=False,
        pin_memory=pin_memory,
        num_workers=2 if device.type == "cuda" else 0
    )
    
    test_loader = DataLoader(
        test_dataset, 
        batch_size=config.batch_size, 
        shuffle=False,
        pin_memory=pin_memory,
        num_workers=2 if device.type == "cuda" else 0
    )
    
    return train_loader, val_loader, test_loader, train_dataset


def validate_model(model: ContrastiveClassificationModel, val_loader: DataLoader, 
                  device: torch.device) -> Tuple[float, float]:
    """Validate the model and return accuracy and average loss."""
    
    model.eval()
    total_loss = 0
    all_predictions = []
    all_labels = []
    
    with torch.no_grad():
        for batch in val_loader:
            input_ids = batch['input_ids'].to(device, non_blocking=True)
            attention_mask = batch['attention_mask'].to(device, non_blocking=True)
            labels = batch['label'].to(device, non_blocking=True)
            
            _, projections, logits = model(input_ids, attention_mask)
            
            # Classification loss
            cls_loss = F.cross_entropy(logits, labels)
            
            # Contrastive loss
            cont_loss = ntxent_loss(projections, labels)
            
            total_loss += cls_loss.item() + cont_loss.item()
            
            predictions = torch.argmax(logits, dim=1)
            all_predictions.extend(predictions.cpu().numpy())
            all_labels.extend(labels.cpu().numpy())
    
    accuracy = accuracy_score(all_labels, all_predictions)
    avg_loss = total_loss / len(val_loader)
    
    return accuracy, avg_loss


def export_to_onnx(model: ContrastiveClassificationModel, tokenizer, output_path: str, device: torch.device):
    """Export the encoder part of the model to ONNX format."""
    
    model.eval()
    
    # Create dummy input
    dummy_text = "This is a sample text for ONNX export"
    encoding = tokenizer(
        dummy_text,
        max_length=512,
        padding='max_length',
        truncation=True,
        return_tensors='pt'
    )
    
    dummy_input_ids = encoding['input_ids'].to(device)
    dummy_attention_mask = encoding['attention_mask'].to(device)
    
    # Create a wrapper for just the encoder part
    class EncoderWrapper(nn.Module):
        def __init__(self, sentence_transformer):
            super().__init__()
            self.encoder = sentence_transformer
        
        def forward(self, input_ids, attention_mask):
            # Simple approach - just encode the text
            texts = [self.encoder.tokenizer.decode(ids, skip_special_tokens=True) for ids in input_ids]
            embeddings = self.encoder.encode(texts, convert_to_tensor=True, device=input_ids.device)
            return embeddings
    
    encoder_wrapper = EncoderWrapper(model.encoder).to(device)
    
    try:
        torch.onnx.export(
            encoder_wrapper,
            (dummy_input_ids, dummy_attention_mask),
            output_path,
            export_params=True,
            opset_version=11,
            do_constant_folding=True,
            input_names=['input_ids', 'attention_mask'],
            output_names=['embeddings'],
            dynamic_axes={
                'input_ids': {0: 'batch_size'},
                'attention_mask': {0: 'batch_size'},
                'embeddings': {0: 'batch_size'}
            }
        )
        logger.info(f"Successfully exported ONNX model to {output_path}")
        
        # Verify ONNX model
        onnx_model = onnx.load(output_path)
        onnx.checker.check_model(onnx_model)
        logger.info("ONNX model verification passed")
        
    except Exception as e:
        logger.error(f"Failed to export ONNX model: {e}")


def generate_embeddings(model: ContrastiveClassificationModel, data_loader: DataLoader, 
                       device: torch.device) -> Tuple[np.ndarray, List[Dict]]:
    """Generate embeddings for all samples in the data loader."""
    
    model.eval()
    all_embeddings = []
    all_metadata = []
    
    with torch.no_grad():
        for batch_idx, batch in enumerate(data_loader):
            input_ids = batch['input_ids'].to(device, non_blocking=True)
            attention_mask = batch['attention_mask'].to(device, non_blocking=True)
            
            embeddings, _, _ = model(input_ids, attention_mask)
            
            all_embeddings.append(embeddings.cpu().numpy())
            
            # Collect metadata
            for i in range(len(batch['sample_id'])):
                metadata = {
                    'id': batch_idx * data_loader.batch_size + i,
                    'sample_id': batch['sample_id'][i],
                    'template': batch['template'][i],
                    'path': batch['path'][i]
                }
                all_metadata.append(metadata)
    
    embeddings_array = np.vstack(all_embeddings).astype(np.float32)
    logger.info(f"Generated embeddings shape: {embeddings_array.shape}")
    
    return embeddings_array, all_metadata


def save_artifacts(model: ContrastiveClassificationModel, train_loader: DataLoader, val_loader: DataLoader,
                  tokenizer, config: TrainingConfig, device: torch.device):
    """Save all training artifacts."""
    
    # Create directories
    model_dir = Path(config.model_output_dir + "-best")
    model_dir.mkdir(parents=True, exist_ok=True)
    
    embeddings_dir = Path("artifacts/embeddings")
    embeddings_dir.mkdir(parents=True, exist_ok=True)
    
    # Save model
    model_path = model_dir / "pytorch_model.bin"
    torch.save(model.state_dict(), model_path)
    
    # Save tokenizer
    tokenizer.save_pretrained(str(model_dir))
    
    # Save model config
    model_config = {
        'model_name': 'sentence-transformers/all-MiniLM-L6-v2',
        'num_classes': train_loader.dataset.num_classes,
        'hidden_dim': 384,
        'template_to_id': train_loader.dataset.template_to_id,
        'id_to_template': train_loader.dataset.id_to_template
    }
    
    with open(model_dir / "config.json", 'w') as f:
        json.dump(model_config, f, indent=2)
    
    # Export to ONNX
    onnx_path = model_dir / "model.onnx"
    export_to_onnx(model, tokenizer, str(onnx_path), device)
    
    # Generate embeddings for train + val
    logger.info("Generating embeddings for all training and validation data...")
    
    # Combine train and val loaders
    combined_samples = train_loader.dataset.samples + val_loader.dataset.samples
    combined_dataset = ThinkerBellDataset(combined_samples, tokenizer, config.max_tokens)
    combined_loader = DataLoader(
        combined_dataset,
        batch_size=config.batch_size,
        shuffle=False,
        pin_memory=device.type == "cuda",
        num_workers=2 if device.type == "cuda" else 0
    )
    
    embeddings, metadata = generate_embeddings(model, combined_loader, device)
    
    # Save embeddings and metadata
    np.save(embeddings_dir / "encoder_vectors.npy", embeddings)
    
    with open(embeddings_dir / "metadata.jsonl", 'w') as f:
        for item in metadata:
            f.write(json.dumps(item) + '\n')
    
    logger.info(f"Saved {len(embeddings)} embeddings to {embeddings_dir}")


def setup_logging(config: TrainingConfig) -> str:
    """Setup JSONL logging and return log file path."""
    
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = logs_dir / f"train_{timestamp}.jsonl"
    
    return str(log_file)


def log_metrics(log_file: str, epoch: int, step: int, metrics: Dict[str, float]):
    """Log metrics to JSONL file."""
    
    log_entry = {
        'timestamp': datetime.now().isoformat(),
        'epoch': epoch,
        'step': step,
        **metrics
    }
    
    with open(log_file, 'a') as f:
        f.write(json.dumps(log_entry) + '\n')


def train_model(config: TrainingConfig):
    """Main training function."""
    
    # Setup reproducibility
    setup_reproducibility(config.seed)
    
    # Setup device
    device = setup_device(config.device)
    
    # Setup logging
    log_file = setup_logging(config)
    logger.info(f"Logging training metrics to {log_file}")
    
    # Load dataset
    logger.info("Loading dataset...")
    data_dirs = ["synthetic_dataset", "emergency_dataset"]
    samples = load_dataset_samples(data_dirs)
    
    if len(samples) == 0:
        raise ValueError("No valid samples found in dataset!")
    
    # Split dataset
    train_samples, val_samples, test_samples = split_dataset(samples, config)
    
    # Load tokenizer
    tokenizer = AutoTokenizer.from_pretrained("sentence-transformers/all-MiniLM-L6-v2")
    
    # Create data loaders
    train_loader, val_loader, test_loader, train_dataset = create_data_loaders(
        train_samples, val_samples, test_samples, tokenizer, config, device
    )
    
    # Initialize model
    logger.info("Initializing model...")
    model = ContrastiveClassificationModel(
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        num_classes=train_dataset.num_classes
    ).to(device)
    
    # Setup optimizer
    optimizer = AdamW(model.parameters(), lr=config.learning_rate, weight_decay=0.01)
    
    # Setup mixed precision training
    scaler = GradScaler() if device.type == "cuda" else None
    
    # Training loop
    logger.info("Starting training...")
    best_val_acc = 0.0
    
    for epoch in range(config.epochs):
        model.train()
        total_loss = 0
        num_batches = len(train_loader)
        
        for step, batch in enumerate(train_loader):
            input_ids = batch['input_ids'].to(device, non_blocking=True)
            attention_mask = batch['attention_mask'].to(device, non_blocking=True)
            labels = batch['label'].to(device, non_blocking=True)
            
            optimizer.zero_grad()
            
            if scaler:
                with autocast():
                    embeddings, projections, logits = model(input_ids, attention_mask)
                    
                    # Classification loss
                    cls_loss = F.cross_entropy(logits, labels)
                    
                    # Contrastive loss
                    cont_loss = ntxent_loss(projections, labels, config.temperature)
                    
                    # Combined loss
                    total_loss_batch = (config.classification_weight * cls_loss + 
                                      config.contrastive_weight * cont_loss)
                
                scaler.scale(total_loss_batch).backward()
                scaler.step(optimizer)
                scaler.update()
            else:
                embeddings, projections, logits = model(input_ids, attention_mask)
                
                # Classification loss
                cls_loss = F.cross_entropy(logits, labels)
                
                # Contrastive loss  
                cont_loss = ntxent_loss(projections, labels, config.temperature)
                
                # Combined loss
                total_loss_batch = (config.classification_weight * cls_loss + 
                                  config.contrastive_weight * cont_loss)
                
                total_loss_batch.backward()
                optimizer.step()
            
            total_loss += total_loss_batch.item()
            
            # Log every 10 steps
            if step % 10 == 0:
                avg_loss = total_loss / (step + 1)
                logger.info(f"Epoch {epoch+1}/{config.epochs}, Step {step+1}/{num_batches}, Loss: {avg_loss:.4f}")
                
                log_metrics(log_file, epoch, step, {
                    'train_loss': total_loss_batch.item(),
                    'train_cls_loss': cls_loss.item(),
                    'train_cont_loss': cont_loss.item(),
                    'learning_rate': optimizer.param_groups[0]['lr']
                })
        
        # Validation
        val_acc, val_loss = validate_model(model, val_loader, device)
        
        logger.info(f"Epoch {epoch+1} - Val Accuracy: {val_acc:.4f}, Val Loss: {val_loss:.4f}")
        
        log_metrics(log_file, epoch, -1, {
            'val_accuracy': val_acc,
            'val_loss': val_loss,
            'epoch_train_loss': total_loss / num_batches
        })
        
        # Save best model
        if val_acc > best_val_acc:
            best_val_acc = val_acc
            logger.info(f"New best validation accuracy: {best_val_acc:.4f}")
            
            # Save model artifacts
            save_artifacts(model, train_loader, val_loader, tokenizer, config, device)
    
    # Final test evaluation
    test_acc, test_loss = validate_model(model, test_loader, device)
    logger.info(f"Final Test Accuracy: {test_acc:.4f}, Test Loss: {test_loss:.4f}")
    
    log_metrics(log_file, -1, -1, {
        'final_test_accuracy': test_acc,
        'final_test_loss': test_loss,
        'best_val_accuracy': best_val_acc
    })
    
    logger.info("Training completed successfully!")


def main():
    """Main entry point."""
    
    parser = argparse.ArgumentParser(description="Thinkerbell Training Pipeline")
    
    parser.add_argument("--epochs", type=int, default=2, help="Number of training epochs")
    parser.add_argument("--batch-size", type=int, default=64, help="Batch size for training")
    parser.add_argument("--lr", type=float, default=2e-5, help="Learning rate")
    parser.add_argument("--model-out", type=str, default="models/thinkerbell-encoder", 
                       help="Output directory for trained model")
    parser.add_argument("--device", type=str, default="auto", 
                       help="Device to use (auto, cuda, cpu)")
    parser.add_argument("--contrastive-weight", type=float, default=0.3,
                       help="Weight for contrastive loss")
    parser.add_argument("--classification-weight", type=float, default=0.7,
                       help="Weight for classification loss")
    parser.add_argument("--temperature", type=float, default=0.07,
                       help="Temperature for contrastive loss")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    
    args = parser.parse_args()
    
    # Create config
    config = TrainingConfig(
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr,
        model_output_dir=args.model_out,
        device=args.device,
        contrastive_weight=args.contrastive_weight,
        classification_weight=args.classification_weight,
        temperature=args.temperature,
        seed=args.seed
    )
    
    # Print configuration
    logger.info("Training Configuration:")
    for key, value in config.__dict__.items():
        logger.info(f"  {key}: {value}")
    
    # Start training
    train_model(config)


if __name__ == "__main__":
    main()
