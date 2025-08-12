#!/usr/bin/env python3
"""
Auto-Syncer for Thinkerbell - Watches Windows files and auto-syncs to WSL
Monitors file changes and automatically copies updated files to Ubuntu environment
"""

import os
import sys
import time
import shutil
import signal
import threading
from pathlib import Path
from datetime import datetime
from typing import Dict, Set, List
import hashlib
import json

class AutoSyncer:
    """Auto-sync watcher for Thinkerbell files"""
    
    def __init__(self):
        # Configuration
        self.windows_base = Path("/mnt/c/Users/Admin/OneDrive/Desktop/scripts/Thinkerbell")
        self.ubuntu_base = Path("/root/scripts/Thinkerbell")
        self.check_interval = 2  # seconds
        self.running = False
        
        # File tracking
        self.file_hashes = {}
        self.last_check_time = datetime.now()
        self.sync_log = []
        
        # Directories to monitor
        self.monitored_dirs = [
            'tb_dataset',
            'thinkerbell', 
            'Thinkerbell_template_pipeline',
            'demo_dataset',
            'dedup_results',
            'models',
            'synthetic_dataset',
            'test_cli_output',
            'test_output'
        ]
        
        # File extensions to monitor
        self.monitored_extensions = {
            '.py', '.md', '.json', '.txt', '.sh', '.toml', 
            '.yaml', '.yml', '.cfg', '.ini', '.csv'
        }
        
        # Files to always monitor (in root directory)
        self.monitored_files = {
            'check_models.py',
            'dataset_orchestrator.py', 
            'dedup_across_splits.py',
            'quarantine_near_dups.py',
            'README.md',
            'MAKE.md',
            'setup.py',
            'wsl_ubuntu_sync.py',
            'complete_sync.py',
            'auto_syncer.py'
        }
        
        self.setup_signal_handlers()
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
    
    def signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        self.print_status(f"\n🛑 Received signal {signum}, stopping auto-syncer...")
        self.stop()
    
    def print_status(self, message: str, level: str = "INFO"):
        """Print colored status messages with timestamp"""
        colors = {
            "INFO": "\033[0;32m",
            "WARNING": "\033[1;33m", 
            "ERROR": "\033[0;31m",
            "HEADER": "\033[0;34m",
            "SUCCESS": "\033[1;32m"
        }
        reset = "\033[0m"
        color = colors.get(level, "")
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"{color}[{timestamp}] {message}{reset}")
    
    def calculate_file_hash(self, file_path: Path) -> str:
        """Calculate MD5 hash of a file"""
        try:
            with open(file_path, 'rb') as f:
                return hashlib.md5(f.read()).hexdigest()
        except Exception:
            return ""
    
    def get_files_to_monitor(self) -> List[Path]:
        """Get list of all files to monitor"""
        files_to_monitor = []
        
        if not self.windows_base.exists():
            self.print_status(f"❌ Windows source not accessible: {self.windows_base}", "ERROR")
            return files_to_monitor
        
        # Monitor root files
        for file_name in self.monitored_files:
            file_path = self.windows_base / file_name
            if file_path.exists() and file_path.is_file():
                files_to_monitor.append(file_path)
        
        # Monitor files in directories
        for dir_name in self.monitored_dirs:
            source_dir = self.windows_base / dir_name
            if source_dir.exists() and source_dir.is_dir():
                try:
                    for file_path in source_dir.rglob('*'):
                        if (file_path.is_file() and 
                            file_path.suffix in self.monitored_extensions and
                            '__pycache__' not in str(file_path) and
                            '.git' not in str(file_path)):
                            files_to_monitor.append(file_path)
                except Exception as e:
                    self.print_status(f"⚠️  Error scanning {dir_name}: {e}", "WARNING")
        
        return files_to_monitor
    
    def sync_file(self, source_file: Path) -> bool:
        """Sync a single file from Windows to Ubuntu"""
        try:
            # Calculate target path
            rel_path = source_file.relative_to(self.windows_base)
            target_file = self.ubuntu_base / rel_path
            
            # Create target directory
            target_file.parent.mkdir(parents=True, exist_ok=True)
            
            # Copy file
            shutil.copy2(source_file, target_file)
            
            # Make executable if it's a script
            if target_file.suffix in ['.py', '.sh']:
                os.chmod(target_file, 0o755)
            
            # Log the sync
            self.sync_log.append({
                "file": str(rel_path),
                "timestamp": datetime.now().isoformat(),
                "action": "synced"
            })
            
            return True
            
        except Exception as e:
            self.print_status(f"❌ Failed to sync {source_file.name}: {e}", "ERROR")
            return False
    
    def check_for_changes(self) -> int:
        """Check for file changes and sync if needed"""
        files_synced = 0
        files_to_monitor = self.get_files_to_monitor()
        
        if not files_to_monitor:
            return 0
        
        for file_path in files_to_monitor:
            try:
                current_hash = self.calculate_file_hash(file_path)
                file_key = str(file_path)
                
                # Check if file has changed
                if file_key not in self.file_hashes or self.file_hashes[file_key] != current_hash:
                    if current_hash:  # Only sync if we can read the file
                        rel_path = file_path.relative_to(self.windows_base)
                        
                        if self.sync_file(file_path):
                            self.print_status(f"🔄 Synced: {rel_path}", "SUCCESS")
                            files_synced += 1
                            self.file_hashes[file_key] = current_hash
                        
            except Exception as e:
                self.print_status(f"⚠️  Error checking {file_path.name}: {e}", "WARNING")
        
        return files_synced
    
    def save_state(self):
        """Save auto-syncer state"""
        try:
            state = {
                "last_check": self.last_check_time.isoformat(),
                "file_count": len(self.file_hashes),
                "sync_log": self.sync_log[-50:],  # Keep last 50 entries
                "config": {
                    "check_interval": self.check_interval,
                    "monitored_dirs": self.monitored_dirs,
                    "monitored_extensions": list(self.monitored_extensions)
                }
            }
            
            state_file = self.ubuntu_base / ".auto_syncer_state.json"
            with open(state_file, 'w') as f:
                json.dump(state, f, indent=2)
                
        except Exception as e:
            self.print_status(f"⚠️  Could not save state: {e}", "WARNING")
    
    def load_state(self):
        """Load previous auto-syncer state"""
        try:
            state_file = self.ubuntu_base / ".auto_syncer_state.json"
            if state_file.exists():
                with open(state_file, 'r') as f:
                    state = json.load(f)
                
                if "sync_log" in state:
                    self.sync_log = state["sync_log"]
                
                self.print_status(f"📂 Loaded previous state: {state.get('file_count', 0)} files tracked")
                
        except Exception as e:
            self.print_status(f"⚠️  Could not load state: {e}", "WARNING")
    
    def start(self):
        """Start the auto-syncer"""
        self.print_status("=" * 60, "HEADER")
        self.print_status("🚀 Starting Thinkerbell Auto-Syncer", "HEADER")
        self.print_status("=" * 60, "HEADER")
        
        # Create ubuntu base directory
        self.ubuntu_base.mkdir(parents=True, exist_ok=True)
        
        # Load previous state
        self.load_state()
        
        # Verify Windows source is accessible
        if not self.windows_base.exists():
            self.print_status(f"❌ Windows source not accessible: {self.windows_base}", "ERROR")
            return False
        
        self.print_status(f"📂 Monitoring: {self.windows_base}")
        self.print_status(f"📂 Syncing to: {self.ubuntu_base}")
        self.print_status(f"⏱️  Check interval: {self.check_interval} seconds")
        self.print_status(f"📁 Directories: {len(self.monitored_dirs)} monitored")
        self.print_status(f"📄 Extensions: {', '.join(sorted(self.monitored_extensions))}")
        
        # Initial sync check
        self.print_status("🔍 Running initial check...")
        initial_synced = self.check_for_changes()
        if initial_synced > 0:
            self.print_status(f"✅ Initial sync completed: {initial_synced} files", "SUCCESS")
        else:
            self.print_status("✅ All files up to date", "SUCCESS")
        
        self.print_status("👀 Watching for changes... (Press Ctrl+C to stop)")
        
        # Start monitoring loop
        self.running = True
        check_count = 0
        
        try:
            while self.running:
                check_count += 1
                self.last_check_time = datetime.now()
                
                files_synced = self.check_for_changes()
                
                if files_synced > 0:
                    self.print_status(f"✅ Check #{check_count}: {files_synced} files synced", "SUCCESS")
                    self.save_state()
                else:
                    # Show periodic status
                    if check_count % 30 == 0:  # Every minute (30 * 2 seconds)
                        self.print_status(f"👀 Check #{check_count}: monitoring... (no changes)")
                
                time.sleep(self.check_interval)
                
        except KeyboardInterrupt:
            self.print_status("\n🛑 Auto-syncer stopped by user")
        except Exception as e:
            self.print_status(f"❌ Auto-syncer error: {e}", "ERROR")
        finally:
            self.stop()
    
    def stop(self):
        """Stop the auto-syncer"""
        self.running = False
        self.save_state()
        self.print_status("💾 State saved")
        self.print_status("🎯 Auto-syncer stopped")
    
    def status(self):
        """Show auto-syncer status"""
        self.print_status("=" * 60, "HEADER")
        self.print_status("📊 Auto-Syncer Status", "HEADER")
        self.print_status("=" * 60, "HEADER")
        
        # Check accessibility
        windows_ok = self.windows_base.exists()
        ubuntu_ok = self.ubuntu_base.exists()
        
        self.print_status(f"📂 Windows Source: {self.windows_base}")
        self.print_status(f"   Status: {'✅ Accessible' if windows_ok else '❌ Not accessible'}")
        
        self.print_status(f"📂 Ubuntu Target: {self.ubuntu_base}")
        self.print_status(f"   Status: {'✅ Ready' if ubuntu_ok else '❌ Not found'}")
        
        if windows_ok:
            files_to_monitor = self.get_files_to_monitor()
            self.print_status(f"📄 Files to monitor: {len(files_to_monitor)}")
            
            # Show breakdown by directory
            by_dir = {}
            for file_path in files_to_monitor:
                rel_path = file_path.relative_to(self.windows_base)
                parent = str(rel_path.parent) if rel_path.parent != Path('.') else 'root'
                by_dir[parent] = by_dir.get(parent, 0) + 1
            
            for dir_name, count in sorted(by_dir.items()):
                self.print_status(f"   📁 {dir_name}: {count} files")
        
        # Recent sync activity
        if self.sync_log:
            self.print_status(f"🔄 Recent syncs: {len(self.sync_log)}")
            for entry in self.sync_log[-5:]:  # Show last 5
                timestamp = entry['timestamp'][:16].replace('T', ' ')  # Format: YYYY-MM-DD HH:MM
                self.print_status(f"   📝 {timestamp}: {entry['file']}")
        
        self.print_status("\n🚀 Commands:")
        self.print_status("   python3 auto_syncer.py start   # Start auto-syncer")
        self.print_status("   python3 auto_syncer.py status  # Show this status")
        self.print_status("   python3 auto_syncer.py check   # One-time check")

def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Thinkerbell Auto-Syncer")
    parser.add_argument("action", choices=["start", "status", "check"], 
                       help="Action to perform")
    parser.add_argument("--interval", type=int, default=2,
                       help="Check interval in seconds (default: 2)")
    
    args = parser.parse_args()
    
    syncer = AutoSyncer()
    syncer.check_interval = args.interval
    
    if args.action == "start":
        syncer.start()
    elif args.action == "status":
        syncer.status()
    elif args.action == "check":
        syncer.print_status("🔍 Running one-time check...")
        files_synced = syncer.check_for_changes()
        if files_synced > 0:
            syncer.print_status(f"✅ One-time check: {files_synced} files synced", "SUCCESS")
        else:
            syncer.print_status("✅ One-time check: all files up to date", "SUCCESS")

if __name__ == "__main__":
    main() 