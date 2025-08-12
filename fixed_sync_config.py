#!/usr/bin/env python3
"""
Fixed Sync Configuration for Thinkerbell
Properly configures the sync to use /root/scripts/Thinkerbell as target
"""

import os
from pathlib import Path

# Fixed sync configuration
SYNC_CONFIG = {
    "windows_root": "C:/Users/Admin/OneDrive/Desktop/scripts/Thinkerbell",
    "ubuntu_root": "/root/scripts/Thinkerbell",  # Fixed: was /home/$USER/scripts/Thinkerbell
    "wsl_mount_path": "/mnt/c/Users/Admin/OneDrive/Desktop/scripts/Thinkerbell",
    "backup_enabled": True,
    "include_extensions": [".py", ".md"],
    "exclude_patterns": [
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
}

def create_sync_aliases():
    """Create properly configured sync aliases"""
    aliases = f"""
# Thinkerbell WSL Sync Aliases (Fixed Configuration)
alias tb-sync='python3 /root/scripts/Thinkerbell/wsl_ubuntu_sync.py --ubuntu-root /root/scripts/Thinkerbell --fast --sync'
alias tb-status='python3 /root/scripts/Thinkerbell/wsl_ubuntu_sync.py --ubuntu-root /root/scripts/Thinkerbell --status'
alias tb-watch='python3 /root/scripts/Thinkerbell/wsl_ubuntu_sync.py --ubuntu-root /root/scripts/Thinkerbell --watch'
alias tb-root='cd /root/scripts/Thinkerbell'
alias tb-quick='python3 /root/scripts/Thinkerbell/wsl_ubuntu_sync.py --ubuntu-root /root/scripts/Thinkerbell --fast --sync | tail -10'
# End Thinkerbell aliases
"""
    return aliases

def apply_fix():
    """Apply the sync configuration fix"""
    print("🔧 Applying sync configuration fix...")
    
    # Check if Ubuntu directory exists
    ubuntu_dir = Path("/root/scripts/Thinkerbell")
    if ubuntu_dir.exists():
        print(f"✅ Ubuntu directory exists: {ubuntu_dir}")
        print(f"📁 Contains {len(list(ubuntu_dir.glob('**/*.py')))} Python files")
    else:
        print(f"❌ Ubuntu directory missing: {ubuntu_dir}")
        return False
    
    # Add fixed aliases to bashrc
    bashrc_path = Path.home() / ".bashrc"
    aliases = create_sync_aliases()
    
    try:
        with open(bashrc_path, 'r') as f:
            content = f.read()
        
        if "Fixed Configuration" not in content:
            with open(bashrc_path, 'a') as f:
                f.write(aliases)
            print("✅ Added fixed aliases to ~/.bashrc")
        else:
            print("✅ Fixed aliases already exist")
    except Exception as e:
        print(f"❌ Error updating bashrc: {e}")
        return False
    
    print("\n🎉 Sync configuration fixed!")
    print("\nNow use these commands:")
    print("  tb-sync     # Sync with fixed configuration")
    print("  tb-status   # Check status with fixed configuration")
    print("  tb-watch    # Watch with fixed configuration")
    print("\nOr run manually:")
    print("  python3 wsl_ubuntu_sync.py --ubuntu-root /root/scripts/Thinkerbell --fast --sync")
    
    return True

if __name__ == "__main__":
    apply_fix() 