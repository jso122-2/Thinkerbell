#!/usr/bin/env python3
"""
Enhanced WSL Ubuntu Sync Tool for Thinkerbell
Efficiently syncs changes from Windows codebase to native Ubuntu shell environment
"""

import os
import sys
import shutil
import json
import hashlib
import subprocess
import time
import signal
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Set, Tuple, Optional
from dataclasses import dataclass

try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False
    # Fallback progress indicator
    class tqdm:
        def __init__(self, iterable=None, total=None, desc=None, **kwargs):
            self.iterable = iterable or []
            self.total = total or len(self.iterable) if hasattr(self.iterable, '__len__') else 0
            self.desc = desc or ""
            self.count = 0
            if self.desc:
                print(f"Starting: {self.desc}")
        
        def __iter__(self):
            for item in self.iterable:
                yield item
                self.update(1)
            self.close()
        
        def __enter__(self):
            return self
        
        def __exit__(self, *args):
            self.close()
        
        def update(self, n=1):
            self.count += n
            if self.total > 0 and self.count % max(1, self.total // 10) == 0:
                percent = (self.count / self.total) * 100
                print(f"Progress: {self.count}/{self.total} ({percent:.1f}%)")
        
        def close(self):
            if self.desc and self.total > 0:
                print(f"Completed: {self.desc} - {self.count}/{self.total}")
        
        def set_description(self, desc):
            self.desc = desc

@dataclass
class SyncConfig:
    """Configuration for sync operations"""
    windows_root: str = "C:/Users/Admin/OneDrive/Desktop/scripts/Thinkerbell"
    ubuntu_root: str = "/home/$USER/scripts/Thinkerbell"
    wsl_mount_path: str = "/mnt/c/Users/Admin/OneDrive/Desktop/scripts/Thinkerbell"
    backup_enabled: bool = True
    watch_mode: bool = False
    exclude_patterns: List[str] = None
    include_extensions: List[str] = None
    
    def __post_init__(self):
        if self.exclude_patterns is None:
            self.exclude_patterns = [
                "__pycache__",
                "*.pyc", 
                ".git",
                "node_modules",
                "*.log",
                "sync_log.json",
                "*.tmp",
                ".sync_metadata.json",
                ".backups",
                "complete_pipeline_5000",
                "synthetic_dataset",
                "test_output",
                "test_cli_output",
                "archive",
                "models",
                "checkpoints",
                "eda_results",
                "dedup_results",
                "validation_batch",
                "test_chunks",
                "chunks",
                "samples",
                "splits",
                "holdout_samples",
                "batch_*",
                "*.safetensors",
                "*.bin",
                "*.csv",
                "*.png",
                "*.jpg",
                "*.jpeg",
                "*.pdf",
                "*.docx",
                "*.xlsx"
            ]
        if self.include_extensions is None:
            # Only Python and Markdown files for fast sync
            self.include_extensions = [".py", ".md"]

class WSLUbuntuSync:
    """Enhanced sync tool for WSL Ubuntu environment"""
    
    def __init__(self, config: SyncConfig = None):
        self.config = config or SyncConfig()
        self.sync_log = []
        self.file_hashes = {}
        self.last_sync_time = None
        self.backup_dir = None
        
        # Expand environment variables
        self.ubuntu_root = Path(os.path.expandvars(self.config.ubuntu_root))
        self.wsl_mount_path = Path(self.config.wsl_mount_path)
        
        # Initialize directories
        self.ubuntu_root.mkdir(parents=True, exist_ok=True)
        
        # Set up backup directory if enabled
        if self.config.backup_enabled:
            self.backup_dir = self.ubuntu_root / ".backups"
            self.backup_dir.mkdir(exist_ok=True)
    
    def print_status(self, message: str, level: str = "INFO"):
        """Print colored status messages"""
        colors = {
            "INFO": "\033[0;32m",
            "WARNING": "\033[1;33m", 
            "ERROR": "\033[0;31m",
            "HEADER": "\033[0;34m"
        }
        reset = "\033[0m"
        color = colors.get(level, "")
        print(f"{color}[{level}]{reset} {message}")
    
    def print_header(self, title: str):
        """Print section header"""
        self.print_status("=" * 50, "HEADER")
        self.print_status(title, "HEADER") 
        self.print_status("=" * 50, "HEADER")
    
    def calculate_file_hash(self, file_path: Path) -> str:
        """Calculate MD5 hash of a file"""
        try:
            with open(file_path, 'rb') as f:
                return hashlib.md5(f.read()).hexdigest()
        except Exception:
            return ""
    
    def _find_files_by_extension(self, root_path: Path, extension: str, max_files: int = 1000) -> List[Path]:
        """Find files with specific extension, with limits to prevent hanging"""
        files = []
        dirs_to_check = [root_path]
        files_checked = 0
        max_checks = 5000  # Limit total file checks
        
        self.print_status(f"Searching for {extension} files...")
        
        while dirs_to_check and len(files) < max_files and files_checked < max_checks:
            try:
                current_dir = dirs_to_check.pop(0)
                
                # Skip known large/unwanted directories immediately
                dir_name = current_dir.name.lower()
                if any(skip in dir_name for skip in [
                    'complete_pipeline', 'synthetic_dataset', 'node_modules', 
                    '__pycache__', '.git', 'archive', 'models', 'checkpoint',
                    'batch_', 'samples', 'chunks', 'splits'
                ]):
                    continue
                
                # Check files in current directory
                for item in current_dir.iterdir():
                    files_checked += 1
                    if files_checked >= max_checks:
                        self.print_status(f"Reached max check limit for {extension}", "WARNING")
                        break
                        
                    if item.is_file() and item.suffix == extension:
                        # Quick size check
                        try:
                            if item.stat().st_size < 10 * 1024 * 1024:  # < 10MB
                                files.append(item)
                        except:
                            continue
                    elif item.is_dir():
                        # Add subdirectory to check later
                        dirs_to_check.append(item)
                        
            except (PermissionError, OSError):
                # Skip directories we can't access
                continue
            except Exception as e:
                self.print_status(f"Error checking directory: {e}", "WARNING")
                continue
        
        if len(files) >= max_files:
            self.print_status(f"Found {max_files}+ {extension} files (limited for performance)", "WARNING")
        
        return files

    def should_sync_file(self, file_path: Path) -> bool:
        """Check if a file should be synced based on config"""
        # Check extension first (fastest check)
        if self.config.include_extensions:
            if file_path.suffix not in self.config.include_extensions:
                return False
        
        # Quick size check - skip very large files
        try:
            if file_path.stat().st_size > 10 * 1024 * 1024:  # Skip files > 10MB
                return False
        except:
            return False
        
        # Check exclude patterns
        file_str = str(file_path)
        file_parts = file_path.parts
        
        for pattern in self.config.exclude_patterns:
            # Check if pattern matches any part of the path
            if pattern.startswith("*"):
                # Wildcard pattern
                if any(part.endswith(pattern[1:]) for part in file_parts):
                    return False
                if file_path.name.endswith(pattern[1:]):
                    return False
            elif pattern in file_str or any(pattern in part for part in file_parts):
                return False
            elif file_path.name == pattern:
                return False
        
        return True
    
    def get_files_to_sync(self) -> List[Tuple[Path, Path]]:
        """Get list of (source, target) file pairs to sync"""
        files_to_sync = []
        
        if not self.wsl_mount_path.exists():
            self.print_status(f"Windows mount path not found: {self.wsl_mount_path}", "ERROR")
            return files_to_sync
        
        self.print_status("Scanning for Python and Markdown files only...")
        
        # Use specific glob patterns for faster scanning
        patterns = ["**/*.py", "**/*.md"]
        all_files = []
        
        for pattern in patterns:
            try:
                self.print_status(f"Scanning {pattern}...")
                
                # Use iterdir approach for better control and speed
                pattern_files = []
                if pattern == "**/*.py":
                    pattern_files = self._find_files_by_extension(self.wsl_mount_path, ".py")
                elif pattern == "**/*.md":
                    pattern_files = self._find_files_by_extension(self.wsl_mount_path, ".md")
                
                all_files.extend(pattern_files)
                self.print_status(f"Found {len(pattern_files)} {pattern} files")
                
            except Exception as e:
                self.print_status(f"Error scanning {pattern}: {e}", "WARNING")
        
        self.print_status(f"Total files to check: {len(all_files)}")
        
        # Filter files with progress bar
        with tqdm(
            all_files, 
            desc="Filtering files", 
            unit="file",
            leave=False,
            bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt}" if TQDM_AVAILABLE else None
        ) as pbar:
            for source_file in pbar:
                if not source_file.is_file():
                    continue
                    
                if not self.should_sync_file(source_file):
                    continue
                
                # Calculate target path
                rel_path = source_file.relative_to(self.wsl_mount_path)
                target_file = self.ubuntu_root / rel_path
                
                files_to_sync.append((source_file, target_file))
        
        self.print_status(f"Found {len(files_to_sync)} eligible files to sync")
        return files_to_sync
    
    def needs_sync(self, source_file: Path, target_file: Path) -> bool:
        """Check if a file needs to be synced"""
        if not target_file.exists():
            return True
        
        # Compare modification times
        try:
            source_mtime = source_file.stat().st_mtime
            target_mtime = target_file.stat().st_mtime
            return source_mtime > target_mtime
        except Exception:
            # If we can't compare, assume it needs sync
            return True
    
    def backup_file(self, target_file: Path) -> bool:
        """Create backup of existing file"""
        if not self.config.backup_enabled or not target_file.exists():
            return True
        
        try:
            # Create backup path with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            rel_path = target_file.relative_to(self.ubuntu_root)
            backup_path = self.backup_dir / f"{rel_path.name}_{timestamp}"
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            
            shutil.copy2(target_file, backup_path)
            return True
        except Exception as e:
            self.print_status(f"Failed to backup {target_file}: {e}", "WARNING")
            return False
    
    def sync_file(self, source_file: Path, target_file: Path) -> bool:
        """Sync a single file"""
        try:
            # Create target directory
            target_file.parent.mkdir(parents=True, exist_ok=True)
            
            # Backup existing file
            self.backup_file(target_file)
            
            # Copy file
            shutil.copy2(source_file, target_file)
            
            # Make executable if it's a script
            if target_file.suffix in ['.sh', '.py']:
                os.chmod(target_file, 0o755)
            
            # Log the sync
            self.sync_log.append({
                "action": "sync",
                "source": str(source_file),
                "target": str(target_file),
                "timestamp": datetime.now().isoformat(),
                "success": True
            })
            
            return True
            
        except Exception as e:
            self.sync_log.append({
                "action": "sync",
                "source": str(source_file),
                "target": str(target_file),
                "timestamp": datetime.now().isoformat(),
                "success": False,
                "error": str(e)
            })
            self.print_status(f"Failed to sync {source_file.name}: {e}", "ERROR")
            return False
    
    def sync_all_files(self) -> Dict[str, int]:
        """Sync all files from Windows to Ubuntu"""
        self.print_header("Syncing Thinkerbell Codebase to Ubuntu")
        
        files_to_sync = self.get_files_to_sync()
        
        stats = {
            "total_files": len(files_to_sync),
            "synced_files": 0,
            "skipped_files": 0,
            "failed_files": 0,
            "new_files": 0,
            "updated_files": 0
        }
        
        self.print_status(f"Found {stats['total_files']} files to process")
        
        # Use tqdm for progress bar
        with tqdm(
            files_to_sync, 
            desc="Syncing files", 
            unit="file",
            bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]" if TQDM_AVAILABLE else None
        ) as pbar:
            for source_file, target_file in pbar:
                rel_path = target_file.relative_to(self.ubuntu_root)
                
                if self.needs_sync(source_file, target_file):
                    is_new = not target_file.exists()
                    
                    # Update progress bar description
                    if TQDM_AVAILABLE:
                        pbar.set_description(f"Syncing {rel_path.name}")
                    
                    if self.sync_file(source_file, target_file):
                        stats["synced_files"] += 1
                        if is_new:
                            stats["new_files"] += 1
                            if not TQDM_AVAILABLE:
                                self.print_status(f"➕ {rel_path}", "INFO")
                        else:
                            stats["updated_files"] += 1
                            if not TQDM_AVAILABLE:
                                self.print_status(f"🔄 {rel_path}", "INFO")
                    else:
                        stats["failed_files"] += 1
                        if not TQDM_AVAILABLE:
                            self.print_status(f"❌ {rel_path}", "ERROR")
                else:
                    stats["skipped_files"] += 1
        
        self.last_sync_time = datetime.now()
        return stats
    
    def create_ubuntu_tools(self) -> bool:
        """Create Ubuntu-specific tools and aliases"""
        try:
            # Create a simple sync command
            sync_command_path = self.ubuntu_root / "sync_from_windows.sh"
            sync_command_content = f"""#!/bin/bash
# Quick sync command for Thinkerbell
python3 "{self.ubuntu_root}/wsl_ubuntu_sync.py" --sync
"""
            with open(sync_command_path, 'w') as f:
                f.write(sync_command_content)
            os.chmod(sync_command_path, 0o755)
            
            # Create status command
            status_command_path = self.ubuntu_root / "check_sync_status.sh"
            status_command_content = f"""#!/bin/bash
# Check sync status for Thinkerbell
python3 "{self.ubuntu_root}/wsl_ubuntu_sync.py" --status
"""
            with open(status_command_path, 'w') as f:
                f.write(status_command_content)
            os.chmod(status_command_path, 0o755)
            
            # Create bash aliases
            bashrc_additions = f"""
# Thinkerbell WSL Sync Aliases
alias tb-sync='python3 {self.ubuntu_root}/wsl_ubuntu_sync.py --sync'
alias tb-status='python3 {self.ubuntu_root}/wsl_ubuntu_sync.py --status'
alias tb-watch='python3 {self.ubuntu_root}/wsl_ubuntu_sync.py --watch'
alias tb-root='cd {self.ubuntu_root}'
"""
            
            # Check if aliases are already in bashrc
            bashrc_path = Path.home() / ".bashrc"
            if bashrc_path.exists():
                with open(bashrc_path, 'r') as f:
                    bashrc_content = f.read()
                
                if "Thinkerbell WSL Sync Aliases" not in bashrc_content:
                    with open(bashrc_path, 'a') as f:
                        f.write(bashrc_additions)
                    self.print_status("Added aliases to ~/.bashrc")
                else:
                    self.print_status("Aliases already exist in ~/.bashrc")
            
            return True
            
        except Exception as e:
            self.print_status(f"Failed to create Ubuntu tools: {e}", "ERROR")
            return False
    
    def save_sync_metadata(self) -> bool:
        """Save sync metadata and log"""
        try:
            metadata = {
                "last_sync": self.last_sync_time.isoformat() if self.last_sync_time else None,
                "config": {
                    "windows_root": self.config.windows_root,
                    "ubuntu_root": str(self.ubuntu_root),
                    "wsl_mount_path": str(self.wsl_mount_path),
                    "backup_enabled": self.config.backup_enabled
                },
                "sync_log": self.sync_log[-50:]  # Keep last 50 entries
            }
            
            metadata_path = self.ubuntu_root / ".sync_metadata.json"
            with open(metadata_path, 'w') as f:
                json.dump(metadata, f, indent=2)
            
            return True
        except Exception as e:
            self.print_status(f"Failed to save metadata: {e}", "ERROR")
            return False
    
    def load_sync_metadata(self) -> Dict:
        """Load existing sync metadata"""
        try:
            metadata_path = self.ubuntu_root / ".sync_metadata.json"
            if metadata_path.exists():
                with open(metadata_path, 'r') as f:
                    return json.load(f)
        except Exception:
            pass
        return {}
    
    def show_status(self):
        """Show current sync status"""
        self.print_header("Thinkerbell WSL Ubuntu Sync Status")
        
        metadata = self.load_sync_metadata()
        
        # Basic info
        self.print_status(f"Ubuntu Root: {self.ubuntu_root}")
        self.print_status(f"Windows Mount: {self.wsl_mount_path}")
        self.print_status(f"Windows Accessible: {'✅' if self.wsl_mount_path.exists() else '❌'}")
        self.print_status(f"tqdm Available: {'✅' if TQDM_AVAILABLE else '❌ (using fallback progress)'}")
        
        # Last sync info
        last_sync = metadata.get("last_sync")
        if last_sync:
            self.print_status(f"Last Sync: {last_sync}")
        else:
            self.print_status("Last Sync: Never")
        
        # File counts with progress
        self.print_status("Analyzing file status...")
        files_to_sync = self.get_files_to_sync()
        
        # Check which files need sync with progress bar
        files_needing_sync = []
        with tqdm(
            files_to_sync,
            desc="Checking sync status",
            unit="file",
            leave=False,
            bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt}" if TQDM_AVAILABLE else None
        ) as pbar:
            for source, target in pbar:
                if self.needs_sync(source, target):
                    files_needing_sync.append((source, target))
        
        self.print_status(f"Total Files: {len(files_to_sync)}")
        self.print_status(f"Files Needing Sync: {len(files_needing_sync)}")
        
        # Show some files that need sync
        if files_needing_sync:
            self.print_status("\nFiles needing sync (showing first 10):")
            for source, target in files_needing_sync[:10]:
                rel_path = target.relative_to(self.ubuntu_root)
                status = "NEW" if not target.exists() else "UPDATED"
                self.print_status(f"  {status}: {rel_path}")
            
            if len(files_needing_sync) > 10:
                self.print_status(f"  ... and {len(files_needing_sync) - 10} more files")
        
        # Available commands
        self.print_status("\nAvailable Commands:")
        self.print_status("  tb-sync     - Sync Python & Markdown files (fast)")
        self.print_status("  tb-status   - Show this status")
        self.print_status("  tb-watch    - Watch for changes")
        self.print_status("  tb-root     - Navigate to Thinkerbell root")
        self.print_status("")
        self.print_status("Fast Mode Examples:")
        self.print_status("  python3 wsl_ubuntu_sync.py --fast --sync")
        self.print_status("  python3 wsl_ubuntu_sync.py --include .py .md .json --sync")
        self.print_status("  ./fast_sync.sh  # Quick script with timeout")
    
    def watch_for_changes(self):
        """Watch for file changes and auto-sync"""
        self.print_header("Watching for Changes")
        self.print_status("Monitoring Windows codebase for changes...")
        self.print_status("Press Ctrl+C to stop")
        
        last_check = {}
        check_count = 0
        
        try:
            while True:
                check_count += 1
                files_to_sync = self.get_files_to_sync()
                changes_detected = False
                
                # Use progress bar for checking files
                with tqdm(
                    files_to_sync,
                    desc=f"Check #{check_count}: Monitoring files",
                    unit="file",
                    leave=False,
                    bar_format="{desc} {n_fmt}/{total_fmt}" if TQDM_AVAILABLE else None
                ) as pbar:
                    for source_file, target_file in pbar:
                        try:
                            current_mtime = source_file.stat().st_mtime
                            last_mtime = last_check.get(str(source_file), 0)
                            
                            if current_mtime > last_mtime:
                                if self.needs_sync(source_file, target_file):
                                    rel_path = target_file.relative_to(self.ubuntu_root)
                                    self.print_status(f"Change detected: {rel_path}")
                                    
                                    if TQDM_AVAILABLE:
                                        pbar.set_description(f"Syncing {rel_path.name}")
                                    
                                    if self.sync_file(source_file, target_file):
                                        self.print_status(f"Synced: {rel_path}")
                                        changes_detected = True
                                
                                last_check[str(source_file)] = current_mtime
                        
                        except Exception:
                            continue
                
                if changes_detected:
                    self.save_sync_metadata()
                
                if not changes_detected and TQDM_AVAILABLE:
                    print(f"\r✅ Check #{check_count} complete - no changes detected", end="", flush=True)
                
                time.sleep(2)  # Check every 2 seconds
                
        except KeyboardInterrupt:
            print()  # New line after progress indicator
            self.print_status("Stopped watching for changes")
    
    def run_sync(self) -> Dict:
        """Run complete sync operation"""
        stats = self.sync_all_files()
        
        # Create Ubuntu tools
        tools_created = self.create_ubuntu_tools()
        
        # Save metadata
        metadata_saved = self.save_sync_metadata()
        
        # Print summary
        self.print_header("Sync Complete")
        self.print_status(f"Files processed: {stats['total_files']}")
        self.print_status(f"Files synced: {stats['synced_files']}")
        self.print_status(f"New files: {stats['new_files']}")
        self.print_status(f"Updated files: {stats['updated_files']}")
        self.print_status(f"Skipped files: {stats['skipped_files']}")
        self.print_status(f"Failed files: {stats['failed_files']}")
        
        if tools_created:
            self.print_status("Ubuntu tools created successfully")
        
        self.print_status("\nUsage:")
        self.print_status("  tb-sync     # Quick sync")
        self.print_status("  tb-status   # Check status")
        self.print_status("  tb-watch    # Auto-sync on changes")
        
        if stats['synced_files'] > 0:
            self.print_status("\n💡 Restart your terminal or run 'source ~/.bashrc' to use new aliases")
        
        return {
            "stats": stats,
            "tools_created": tools_created,
            "metadata_saved": metadata_saved
        }

def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Enhanced WSL Ubuntu Sync Tool for Thinkerbell",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 wsl_ubuntu_sync.py --sync          # Sync all files
  python3 wsl_ubuntu_sync.py --status        # Show status
  python3 wsl_ubuntu_sync.py --watch         # Watch for changes
  python3 wsl_ubuntu_sync.py --config        # Show config
        """
    )
    
    parser.add_argument("--sync", action="store_true", 
                       help="Run full sync operation")
    parser.add_argument("--status", action="store_true",
                       help="Show sync status")
    parser.add_argument("--watch", action="store_true",
                       help="Watch for changes and auto-sync")
    parser.add_argument("--config", action="store_true",
                       help="Show current configuration")
    parser.add_argument("--ubuntu-root", type=str,
                       help="Override Ubuntu root directory")
    parser.add_argument("--windows-mount", type=str,
                       help="Override Windows mount path")
    parser.add_argument("--include", type=str, nargs="+",
                       help="File extensions to include (e.g., .py .md .json)")
    parser.add_argument("--exclude", type=str, nargs="+", 
                       help="Additional patterns to exclude")
    parser.add_argument("--fast", action="store_true",
                       help="Fast mode: only Python and Markdown files")
    
    args = parser.parse_args()
    
    # Create config
    config = SyncConfig()
    if args.ubuntu_root:
        config.ubuntu_root = args.ubuntu_root
    if args.windows_mount:
        config.wsl_mount_path = args.windows_mount
    if args.include:
        config.include_extensions = args.include
    if args.exclude:
        config.exclude_patterns.extend(args.exclude)
    if args.fast:
        config.include_extensions = [".py", ".md"]
    
    # Create sync tool
    sync_tool = WSLUbuntuSync(config)
    
    if args.sync:
        result = sync_tool.run_sync()
        return result
    elif args.status:
        sync_tool.show_status()
    elif args.watch:
        sync_tool.watch_for_changes()
    elif args.config:
        sync_tool.print_header("Configuration")
        sync_tool.print_status(f"Windows Root: {config.windows_root}")
        sync_tool.print_status(f"Ubuntu Root: {config.ubuntu_root}")
        sync_tool.print_status(f"WSL Mount Path: {config.wsl_mount_path}")
        sync_tool.print_status(f"Backup Enabled: {config.backup_enabled}")
        sync_tool.print_status(f"Include Extensions: {', '.join(config.include_extensions)}")
    else:
        parser.print_help()
        sync_tool.print_status("\n💡 Use --sync to start syncing files")

if __name__ == "__main__":
    main() 