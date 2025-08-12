#!/usr/bin/env python3
"""
Simple Direct Sync for Thinkerbell
Manually copies known important files without complex scanning
"""

import os
import shutil
from pathlib import Path

def simple_sync():
    """Simple direct file sync for known important files"""
    
    # Paths
    windows_base = Path("/mnt/c/Users/Admin/OneDrive/Desktop/scripts/Thinkerbell")
    ubuntu_base = Path.home() / "scripts" / "Thinkerbell"
    
    print("🚀 Simple Direct Sync")
    print("=" * 30)
    
    # Known important files to sync
    important_files = [
        # Core sync tools
        "wsl_ubuntu_sync.py",
        "setup_wsl_sync.sh",
        "fast_sync.sh",
        "README_WSL_SYNC.md",
        
        # Main project files
        "MAKE.md",
        "README.md",
        
        # Dataset tools (common Python files)
        "dataset_orchestrator.py",
        "dedup_across_splits.py",
        
        # Thinkerbell package
        "thinkerbell/__init__.py",
        "thinkerbell/api/__init__.py",
        "thinkerbell/api/backend_server.py",
        "thinkerbell/api/semantic_bridge.py",
        "thinkerbell/config/__init__.py",
        "thinkerbell/config/constants.py",
        "thinkerbell/config/settings.py",
        "thinkerbell/core/__init__.py",
        "thinkerbell/core/enhanced_thinkerbell_formatter.py",
        "thinkerbell/core/semantic_classifier.py",
        "thinkerbell/models/__init__.py",
        "thinkerbell/models/semantic_thinkerbell_pipeline.py",
        "thinkerbell/models/thinkerbell_pipeline.py",
        "thinkerbell/utils/__init__.py",
        
        # Template pipeline essentials
        "Thinkerbell_template_pipeline/chunk_generator.py",
        "Thinkerbell_template_pipeline/dataset_loader.py",
        "Thinkerbell_template_pipeline/dataset_validation.py",
        
        # TB Dataset package
        "tb_dataset/__init__.py",
        "tb_dataset/__main__.py",
        "tb_dataset/business_preamble.py",
    ]
    
    # Create ubuntu base directory
    ubuntu_base.mkdir(parents=True, exist_ok=True)
    
    synced = 0
    failed = 0
    
    for file_path in important_files:
        source = windows_base / file_path
        target = ubuntu_base / file_path
        
        try:
            if source.exists():
                # Create target directory
                target.parent.mkdir(parents=True, exist_ok=True)
                
                # Copy file
                shutil.copy2(source, target)
                
                # Make executable if it's a script
                if target.suffix in ['.py', '.sh']:
                    os.chmod(target, 0o755)
                
                print(f"✅ {file_path}")
                synced += 1
            else:
                print(f"⏭️  {file_path} (not found)")
        except Exception as e:
            print(f"❌ {file_path}: {e}")
            failed += 1
    
    print(f"\n📊 Summary:")
    print(f"   ✅ Synced: {synced}")
    print(f"   ❌ Failed: {failed}")
    print(f"   📁 Target: {ubuntu_base}")
    
    # Copy any additional Python files from main directory
    print(f"\n🔍 Scanning main directory for additional .py files...")
    main_py_files = []
    try:
        for item in windows_base.iterdir():
            if item.is_file() and item.suffix == '.py':
                if item.name not in [f.split('/')[-1] for f in important_files if f.endswith('.py')]:
                    main_py_files.append(item.name)
    except Exception as e:
        print(f"⚠️  Error scanning main directory: {e}")
    
    for py_file in main_py_files[:10]:  # Limit to 10 additional files
        source = windows_base / py_file
        target = ubuntu_base / py_file
        try:
            shutil.copy2(source, target)
            os.chmod(target, 0o755)
            print(f"✅ {py_file} (additional)")
            synced += 1
        except Exception as e:
            print(f"❌ {py_file}: {e}")
    
    print(f"\n🎯 Simple sync complete!")
    print(f"💡 Run from Ubuntu: cd ~/scripts/Thinkerbell && python3 wsl_ubuntu_sync.py --status")

if __name__ == "__main__":
    simple_sync() 