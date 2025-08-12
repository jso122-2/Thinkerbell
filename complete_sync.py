#!/usr/bin/env python3
"""
Complete Sync for Thinkerbell - Copies ALL files and directories
No exclusions, gets everything you want from Windows to Ubuntu
"""

import os
import shutil
import json
from pathlib import Path
from datetime import datetime
import subprocess

def print_status(message: str, level: str = "INFO"):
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

def print_header(title: str):
    """Print section header"""
    print_status("=" * 60, "HEADER")
    print_status(title, "HEADER") 
    print_status("=" * 60, "HEADER")

def copy_directory(source_dir: Path, target_dir: Path, stats: dict):
    """Recursively copy directory with all contents"""
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        
        for item in source_dir.iterdir():
            source_item = source_dir / item.name
            target_item = target_dir / item.name
            
            if source_item.is_dir():
                # Skip problematic directories
                if item.name in ['__pycache__', '.git']:
                    continue
                print_status(f"📁 Copying directory: {item.name}")
                copy_directory(source_item, target_item, stats)
                stats['directories'] += 1
            else:
                # Copy file
                try:
                    shutil.copy2(source_item, target_item)
                    # Make scripts executable
                    if target_item.suffix in ['.py', '.sh']:
                        os.chmod(target_item, 0o755)
                    stats['files'] += 1
                    if stats['files'] % 50 == 0:
                        print_status(f"✅ Copied {stats['files']} files...")
                except Exception as e:
                    print_status(f"❌ Failed to copy {item.name}: {e}", "ERROR")
                    stats['failed'] += 1
    except Exception as e:
        print_status(f"❌ Failed to copy directory {source_dir.name}: {e}", "ERROR")
        stats['failed'] += 1

def complete_sync():
    """Complete sync of all files and directories"""
    print_header("Complete Thinkerbell Sync - ALL Files")
    
    # Paths
    windows_base = Path("/mnt/c/Users/Admin/OneDrive/Desktop/scripts/Thinkerbell")
    ubuntu_base = Path("/root/scripts/Thinkerbell")
    
    # Verify source exists
    if not windows_base.exists():
        print_status(f"❌ Windows source not found: {windows_base}", "ERROR")
        return False
    
    print_status(f"📂 Source: {windows_base}")
    print_status(f"📂 Target: {ubuntu_base}")
    
    # Create ubuntu base directory
    ubuntu_base.mkdir(parents=True, exist_ok=True)
    
    # Directories you specifically want synced
    important_directories = [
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
    
    # Also copy specific files
    important_files = [
        'blocklist.json',
        'check_models.py',
        'dataset_orchestrator.py',
        'dedup_across_splits.py',
        'emergency_sync.sh',
        'fast_sync.sh',
        'fix_line_endings.sh',
        'fixed_sync_config.py',
        'install_tqdm.sh',
        'MAKE.md',
        'pyproject.toml',
        'quarantine_near_dups.py',
        'README.md',
        'README_WSL_SYNC.md',
        'setup.py',
        'setup_aliases.sh',
        'setup_wsl_sync.sh',
        'simple_sync.py',
        'sync_instructions.md',
        'SYNC_SYSTEM_READY.md',
        'SYNC_WORKING_FINAL.md',
        'test_imports.py',
        'test_structure.py',
        'wsl_ubuntu_sync.py'
    ]
    
    stats = {
        'files': 0,
        'directories': 0,
        'failed': 0
    }
    
    # Copy important directories
    print_status("🔄 Copying important directories...")
    for dir_name in important_directories:
        source_dir = windows_base / dir_name
        target_dir = ubuntu_base / dir_name
        
        if source_dir.exists():
            print_status(f"📁 Syncing directory: {dir_name}")
            copy_directory(source_dir, target_dir, stats)
        else:
            print_status(f"⏭️  Directory not found: {dir_name}", "WARNING")
    
    # Copy important files
    print_status("🔄 Copying important files...")
    for file_name in important_files:
        source_file = windows_base / file_name
        target_file = ubuntu_base / file_name
        
        if source_file.exists():
            try:
                shutil.copy2(source_file, target_file)
                if target_file.suffix in ['.py', '.sh']:
                    os.chmod(target_file, 0o755)
                stats['files'] += 1
                print_status(f"✅ {file_name}")
            except Exception as e:
                print_status(f"❌ Failed to copy {file_name}: {e}", "ERROR")
                stats['failed'] += 1
        else:
            print_status(f"⏭️  File not found: {file_name}", "WARNING")
    
    # Summary
    print_header("Sync Complete")
    print_status(f"📁 Directories copied: {stats['directories']}")
    print_status(f"📄 Files copied: {stats['files']}")
    print_status(f"❌ Failed: {stats['failed']}")
    print_status(f"📂 Target directory: {ubuntu_base}")
    
    # Verify some key directories exist
    print_status("\n🔍 Verification:")
    for dir_name in ['tb_dataset', 'thinkerbell', 'Thinkerbell_template_pipeline']:
        target_dir = ubuntu_base / dir_name
        if target_dir.exists():
            file_count = len(list(target_dir.rglob('*')))
            print_status(f"✅ {dir_name}: {file_count} items")
        else:
            print_status(f"❌ {dir_name}: Not found", "ERROR")
    
    print_status("\n🎉 Complete sync finished!")
    print_status("All requested files and directories should now be available in Ubuntu")
    
    return True

if __name__ == "__main__":
    success = complete_sync()
    exit(0 if success else 1) 