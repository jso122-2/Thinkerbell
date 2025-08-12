#!/usr/bin/env python3
"""
Thinkerbell One-Click Pipeline Runner
====================================

Chains training, evaluation, and service deployment with proper guards and error handling.

Usage:
    python run_pipeline.py                    # Full pipeline with defaults
    python run_pipeline.py --train-only       # Just training
    python run_pipeline.py --eval-only        # Just evaluation (requires trained model)
    python run_pipeline.py --serve-only       # Just serve (requires indices)
    python run_pipeline.py --quick            # Quick training (1 epoch) for testing
"""

import argparse
import json
import logging
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class PipelineRunner:
    """Orchestrates the complete Thinkerbell pipeline."""
    
    def __init__(self):
        self.start_time = datetime.now()
        self.results = {
            'start_time': self.start_time.isoformat(),
            'steps_completed': [],
            'errors': [],
            'artifacts_created': []
        }
    
    def log_step(self, step: str, status: str, details: Optional[Dict] = None):
        """Log pipeline step completion."""
        step_info = {
            'step': step,
            'status': status,
            'timestamp': datetime.now().isoformat(),
            'details': details or {}
        }
        
        if status == 'completed':
            self.results['steps_completed'].append(step_info)
            logger.info(f"✅ {step} completed successfully")
        elif status == 'failed':
            self.results['errors'].append(step_info)
            logger.error(f"❌ {step} failed")
        elif status == 'skipped':
            logger.info(f"⏭️  {step} skipped")
        
        if details:
            for key, value in details.items():
                logger.info(f"   {key}: {value}")
    
    def check_prerequisites(self) -> bool:
        """Check if basic prerequisites are met."""
        logger.info("🔍 Checking prerequisites...")
        
        # Check data availability
        data_dirs = ["emergency_dataset", "synthetic_dataset"]
        data_found = False
        
        for data_dir in data_dirs:
            if os.path.exists(data_dir):
                json_files = list(Path(data_dir).rglob("*.json"))
                if json_files:
                    logger.info(f"   ✅ Found {len(json_files)} JSON files in {data_dir}")
                    data_found = True
                else:
                    logger.warning(f"   ⚠️  {data_dir} exists but contains no JSON files")
            else:
                logger.warning(f"   ⚠️  {data_dir} not found")
        
        if not data_found:
            logger.error("❌ No training data found in emergency_dataset/ or synthetic_dataset/")
            return False
        
        # Check Python scripts
        required_scripts = ["train_pipeline.py", "build_index_and_eval.py", "faiss_service.py"]
        for script in required_scripts:
            if os.path.exists(script):
                logger.info(f"   ✅ {script}")
            else:
                logger.error(f"   ❌ {script} not found")
                return False
        
        logger.info("✅ Prerequisites check passed")
        return True
    
    def check_artifacts(self) -> Dict[str, bool]:
        """Check which artifacts already exist."""
        artifacts = {
            'model': os.path.exists("models/thinkerbell-encoder-best/config.json"),
            'embeddings': os.path.exists("artifacts/embeddings/encoder_vectors.npy"),
            'main_index': os.path.exists("faiss_indices/main.index"),
            'bones_index': os.path.exists("faiss_indices/bones.index"),
            'eval_results': os.path.exists("artifacts/eval/eval_results.json")
        }
        
        logger.info("📋 Checking existing artifacts:")
        for artifact, exists in artifacts.items():
            status = "✅" if exists else "❌"
            logger.info(f"   {status} {artifact}")
        
        return artifacts
    
    def run_training(self, epochs: int = 2, batch_size: int = 64, lr: float = 2e-5, 
                    device: str = "auto", force: bool = False) -> bool:
        """Run the training pipeline."""
        
        # Check if model already exists
        if not force and os.path.exists("models/thinkerbell-encoder-best/config.json"):
            logger.info("🏋️  Trained model already exists")
            choice = input("   Continue anyway? [y/N]: ").lower().strip()
            if choice != 'y':
                self.log_step("training", "skipped", {"reason": "model already exists"})
                return True
        
        logger.info("🏋️  Starting training pipeline...")
        
        cmd = [
            sys.executable, "train_pipeline.py",
            "--epochs", str(epochs),
            "--batch-size", str(batch_size),
            "--lr", str(lr),
            "--device", device
        ]
        
        logger.info(f"   Command: {' '.join(cmd)}")
        
        try:
            start_time = time.time()
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            duration = time.time() - start_time
            
            # Check if artifacts were created
            model_exists = os.path.exists("models/thinkerbell-encoder-best/config.json")
            embeddings_exist = os.path.exists("artifacts/embeddings/encoder_vectors.npy")
            
            if model_exists and embeddings_exist:
                self.log_step("training", "completed", {
                    "duration_minutes": f"{duration/60:.1f}",
                    "epochs": epochs,
                    "batch_size": batch_size,
                    "artifacts": ["model", "embeddings"]
                })
                self.results['artifacts_created'].extend(["model", "embeddings"])
                return True
            else:
                self.log_step("training", "failed", {"reason": "artifacts not created"})
                return False
                
        except subprocess.CalledProcessError as e:
            logger.error(f"Training failed with exit code {e.returncode}")
            logger.error(f"Error output: {e.stderr}")
            self.log_step("training", "failed", {"error": str(e), "stderr": e.stderr})
            return False
    
    def run_evaluation(self, M: int = 32, efC: int = 200, efS: int = 64, 
                      device: str = "auto", force: bool = False) -> bool:
        """Run the evaluation and indexing pipeline."""
        
        # Check if model exists
        if not os.path.exists("models/thinkerbell-encoder-best/config.json"):
            logger.error("❌ No trained model found. Run training first.")
            self.log_step("evaluation", "failed", {"reason": "no trained model"})
            return False
        
        # Check if indices already exist
        if not force and os.path.exists("faiss_indices/main.index"):
            logger.info("📊 FAISS indices already exist")
            choice = input("   Continue anyway? [y/N]: ").lower().strip()
            if choice != 'y':
                self.log_step("evaluation", "skipped", {"reason": "indices already exist"})
                return True
        
        logger.info("📊 Starting evaluation and indexing...")
        
        cmd = [
            sys.executable, "build_index_and_eval.py",
            "--out", "faiss_indices",
            "--device", device,
            "--M", str(M),
            "--efC", str(efC),
            "--efS", str(efS)
        ]
        
        logger.info(f"   Command: {' '.join(cmd)}")
        
        try:
            start_time = time.time()
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            duration = time.time() - start_time
            
            # Check if artifacts were created
            main_index = os.path.exists("faiss_indices/main.index")
            bones_index = os.path.exists("faiss_indices/bones.index")
            eval_results = os.path.exists("artifacts/eval/eval_results.json")
            
            if main_index and bones_index and eval_results:
                # Try to extract metrics from eval results
                metrics = {}
                try:
                    with open("artifacts/eval/eval_results.json", 'r') as f:
                        eval_data = json.load(f)
                        metrics = eval_data.get('evaluation_metrics', {})
                except:
                    pass
                
                self.log_step("evaluation", "completed", {
                    "duration_minutes": f"{duration/60:.1f}",
                    "accuracy": metrics.get('accuracy', 'unknown'),
                    "mrr": metrics.get('MRR', 'unknown'),
                    "r_at_5": metrics.get('R@5', 'unknown'),
                    "artifacts": ["main_index", "bones_index", "eval_results"]
                })
                self.results['artifacts_created'].extend(["main_index", "bones_index", "eval_results"])
                return True
            else:
                self.log_step("evaluation", "failed", {"reason": "artifacts not created"})
                return False
                
        except subprocess.CalledProcessError as e:
            logger.error(f"Evaluation failed with exit code {e.returncode}")
            logger.error(f"Error output: {e.stderr}")
            self.log_step("evaluation", "failed", {"error": str(e), "stderr": e.stderr})
            return False
    
    def start_service(self, host: str = "0.0.0.0", port: int = 8000, 
                     background: bool = False) -> bool:
        """Start the FastAPI service."""
        
        # Check if indices exist
        if not os.path.exists("faiss_indices/main.index"):
            logger.error("❌ No FAISS indices found. Run evaluation first.")
            self.log_step("service", "failed", {"reason": "no indices"})
            return False
        
        logger.info("🚀 Starting FastAPI service...")
        
        cmd = ["uvicorn", "faiss_service:app", "--host", host, "--port", str(port)]
        
        if background:
            cmd.append("--reload")
        
        logger.info(f"   Command: {' '.join(cmd)}")
        logger.info(f"   Service will be available at: http://{host}:{port}")
        logger.info(f"   API documentation: http://{host}:{port}/docs")
        
        try:
            if background:
                # Start in background and return
                process = subprocess.Popen(cmd)
                logger.info(f"   Service started in background (PID: {process.pid})")
                self.log_step("service", "completed", {
                    "host": host,
                    "port": port,
                    "pid": process.pid,
                    "background": True
                })
                return True
            else:
                # Run in foreground (blocking)
                logger.info("   Starting service in foreground (Ctrl+C to stop)...")
                subprocess.run(cmd, check=True)
                return True
                
        except subprocess.CalledProcessError as e:
            logger.error(f"Service failed to start: {e}")
            self.log_step("service", "failed", {"error": str(e)})
            return False
        except KeyboardInterrupt:
            logger.info("\n🛑 Service stopped by user")
            self.log_step("service", "completed", {"stopped_by": "user"})
            return True
    
    def save_results(self):
        """Save pipeline results to file."""
        self.results['end_time'] = datetime.now().isoformat()
        self.results['duration_minutes'] = (datetime.now() - self.start_time).total_seconds() / 60
        
        results_file = f"pipeline_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        with open(results_file, 'w') as f:
            json.dump(self.results, f, indent=2)
        
        logger.info(f"📄 Pipeline results saved to {results_file}")
    
    def print_summary(self):
        """Print pipeline execution summary."""
        duration = (datetime.now() - self.start_time).total_seconds() / 60
        
        print("\n" + "="*60)
        print("🎯 THINKERBELL PIPELINE SUMMARY")
        print("="*60)
        print(f"⏱️  Total Duration: {duration:.1f} minutes")
        print(f"✅ Steps Completed: {len(self.results['steps_completed'])}")
        print(f"❌ Errors: {len(self.results['errors'])}")
        print(f"📦 Artifacts Created: {len(self.results['artifacts_created'])}")
        
        if self.results['steps_completed']:
            print(f"\n📋 Completed Steps:")
            for step in self.results['steps_completed']:
                print(f"   ✅ {step['step']}")
        
        if self.results['errors']:
            print(f"\n❌ Errors:")
            for error in self.results['errors']:
                print(f"   ❌ {error['step']}: {error['details'].get('reason', 'unknown')}")
        
        if self.results['artifacts_created']:
            print(f"\n📦 Artifacts Created:")
            for artifact in set(self.results['artifacts_created']):
                print(f"   📄 {artifact}")
        
        print("\n" + "="*60)


def main():
    parser = argparse.ArgumentParser(description="Thinkerbell One-Click Pipeline Runner")
    
    # Pipeline control
    parser.add_argument("--train-only", action="store_true", help="Only run training")
    parser.add_argument("--eval-only", action="store_true", help="Only run evaluation")
    parser.add_argument("--serve-only", action="store_true", help="Only start service")
    parser.add_argument("--quick", action="store_true", help="Quick training (1 epoch) for testing")
    parser.add_argument("--force", action="store_true", help="Force re-run even if artifacts exist")
    
    # Training parameters
    parser.add_argument("--epochs", type=int, default=2, help="Training epochs")
    parser.add_argument("--batch-size", type=int, default=64, help="Training batch size")
    parser.add_argument("--lr", type=float, default=2e-5, help="Learning rate")
    
    # Evaluation parameters
    parser.add_argument("--M", type=int, default=32, help="HNSW M parameter")
    parser.add_argument("--efC", type=int, default=200, help="HNSW efConstruction")
    parser.add_argument("--efS", type=int, default=64, help="HNSW efSearch")
    
    # Service parameters
    parser.add_argument("--host", default="0.0.0.0", help="Service host")
    parser.add_argument("--port", type=int, default=8000, help="Service port")
    parser.add_argument("--background", action="store_true", help="Start service in background")
    
    # Global parameters
    parser.add_argument("--device", default="auto", help="Device (auto, cuda, cpu)")
    parser.add_argument("--no-interaction", action="store_true", help="No interactive prompts")
    
    args = parser.parse_args()
    
    # Quick mode adjustments
    if args.quick:
        args.epochs = 1
        args.batch_size = 128
        logger.info("🏃 Quick mode: 1 epoch, large batch size")
    
    # Initialize pipeline runner
    runner = PipelineRunner()
    
    logger.info("🚀 Starting Thinkerbell Pipeline")
    logger.info(f"   Mode: {'train-only' if args.train_only else 'eval-only' if args.eval_only else 'serve-only' if args.serve_only else 'full'}")
    logger.info(f"   Device: {args.device}")
    logger.info(f"   Force: {args.force}")
    
    try:
        # Check prerequisites
        if not runner.check_prerequisites():
            logger.error("❌ Prerequisites check failed")
            return 1
        
        # Check existing artifacts
        artifacts = runner.check_artifacts()
        
        success = True
        
        # Run training
        if not args.eval_only and not args.serve_only:
            success &= runner.run_training(
                epochs=args.epochs,
                batch_size=args.batch_size,
                lr=args.lr,
                device=args.device,
                force=args.force
            )
        
        # Run evaluation
        if success and not args.train_only and not args.serve_only:
            success &= runner.run_evaluation(
                M=args.M,
                efC=args.efC,
                efS=args.efS,
                device=args.device,
                force=args.force
            )
        
        # Start service
        if success and not args.train_only and not args.eval_only:
            success &= runner.start_service(
                host=args.host,
                port=args.port,
                background=args.background
            )
        
        # Save results and print summary
        runner.save_results()
        runner.print_summary()
        
        if success:
            logger.info("🎉 Pipeline completed successfully!")
            return 0
        else:
            logger.error("❌ Pipeline completed with errors")
            return 1
            
    except KeyboardInterrupt:
        logger.info("\n🛑 Pipeline interrupted by user")
        runner.save_results()
        return 130
    except Exception as e:
        logger.error(f"❌ Unexpected error: {e}")
        runner.save_results()
        return 1


if __name__ == "__main__":
    sys.exit(main())
