#!/usr/bin/env python3
"""
Move Thinkerbell Project to WSL Root

This script copies the entire Thinkerbell project to WSL root directory
for direct development in Ubuntu environment.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path
import time

def run_wsl_command(command):
    """Run a command in WSL and return the result."""
    try:
        result = subprocess.run(
            ['wsl', '-e', 'bash', '-c', command],
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout.strip(), True
    except subprocess.CalledProcessError as e:
        print(f"❌ WSL command failed: {e}")
        print(f"Error output: {e.stderr}")
        return e.stderr, False

def check_wsl():
    """Check if WSL is available and Ubuntu is installed."""
    print("🔍 Checking WSL availability...")
    
    # Check WSL
    try:
        result = subprocess.run(['wsl', '--status'], capture_output=True, text=True)
        print("✅ WSL is available")
    except FileNotFoundError:
        print("❌ WSL not found. Please install WSL first.")
        return False
    
    # Check Ubuntu
    output, success = run_wsl_command('echo "Ubuntu is available"')
    if success:
        print("✅ Ubuntu distribution is available")
        return True
    else:
        print("❌ Ubuntu distribution not found")
        return False

def get_wsl_path():
    """Get the WSL root path for Ubuntu."""
    # Get the Ubuntu distribution path
    output, success = run_wsl_command('pwd')
    if success:
        print(f"🏠 WSL home directory: {output}")
        
    # We'll use /root as the target directory
    output, success = run_wsl_command('echo $HOME')
    if success:
        wsl_root = output.strip()
        print(f"🎯 Target WSL directory: {wsl_root}")
        return wsl_root
    
    return "/root"  # Default fallback

def copy_project_to_wsl(source_dir, target_name="Thinkerbell"):
    """Copy the entire project to WSL."""
    source_path = Path(source_dir)
    
    if not source_path.exists():
        print(f"❌ Source directory not found: {source_path}")
        return False
    
    print(f"📁 Source directory: {source_path}")
    print(f"📦 Copying project to WSL...")
    
    # Get WSL root path
    wsl_root = get_wsl_path()
    wsl_target = f"{wsl_root}/{target_name}"
    
    # Remove existing directory in WSL if it exists
    print("🗑️  Removing existing directory in WSL...")
    run_wsl_command(f'rm -rf {wsl_target}')
    
    # Create target directory
    print("📂 Creating target directory...")
    output, success = run_wsl_command(f'mkdir -p {wsl_target}')
    if not success:
        print(f"❌ Failed to create target directory: {wsl_target}")
        return False
    
    # Use WSL to copy files (more reliable than Windows copying to WSL)
    windows_path = str(source_path).replace('\\', '/')
    # Convert Windows path to WSL mount point
    if ':' in windows_path:
        drive = windows_path[0].lower()
        path_without_drive = windows_path[2:]  # Remove "C:"
        wsl_source_path = f"/mnt/{drive}{path_without_drive}"
    else:
        wsl_source_path = windows_path
    
    print(f"🔄 Copying from: {wsl_source_path}")
    print(f"🎯 Copying to: {wsl_target}")
    
    # Copy all files
    copy_command = f'cp -r "{wsl_source_path}"/* "{wsl_target}/" 2>/dev/null || cp -r "{wsl_source_path}"/. "{wsl_target}/"'
    output, success = run_wsl_command(copy_command)
    
    if not success:
        print("❌ Copy operation failed")
        return False
    
    # Verify copy
    print("✅ Verifying copy...")
    output, success = run_wsl_command(f'ls -la {wsl_target} | head -10')
    if success:
        print("📋 Contents of target directory:")
        print(output)
    
    # Set permissions
    print("🔧 Setting permissions...")
    run_wsl_command(f'chmod -R 755 {wsl_target}')
    
    # Make Python files executable
    run_wsl_command(f'find {wsl_target} -name "*.py" -exec chmod +x {{}} \\;')
    
    print(f"✅ Project successfully copied to: {wsl_target}")
    return True, wsl_target

def setup_python_env(wsl_target):
    """Setup Python environment in WSL."""
    print("🐍 Setting up Python environment...")
    
    # Check Python
    output, success = run_wsl_command('python3 --version')
    if success:
        print(f"✅ Python available: {output}")
    else:
        print("❌ Python3 not found")
        return False
    
    # Install pip if not available
    output, success = run_wsl_command('which pip3')
    if not success:
        print("📦 Installing pip...")
        run_wsl_command('apt update && apt install -y python3-pip')
    
    # Install basic requirements
    print("📦 Installing basic requirements...")
    requirements = [
        'numpy',
        'pandas', 
        'scikit-learn',
        'transformers',
        'sentence-transformers',
        'tqdm',
        'spacy',
        'nltk'
    ]
    
    for req in requirements:
        print(f"Installing {req}...")
        output, success = run_wsl_command(f'cd {wsl_target} && pip3 install {req}')
        if success:
            print(f"✅ {req} installed")
        else:
            print(f"⚠️  Failed to install {req}")
    
    # Download spaCy model
    print("📥 Downloading spaCy model...")
    run_wsl_command(f'cd {wsl_target} && python3 -m spacy download en_core_web_sm')
    
    return True

def create_wsl_shortcuts(wsl_target):
    """Create useful shortcuts for WSL development."""
    print("🔗 Creating WSL shortcuts...")
    
    # Create alias file
    aliases = f'''
# Thinkerbell Project Aliases
alias tb='cd {wsl_target}'
alias tb-generate='cd {wsl_target} && python3 dataset_orchestrator.py'
alias tb-test='cd {wsl_target} && python3 -c "from tb_dataset import SemanticSmoother; print(\\"✅ Import successful!\\")"'
alias tb-offline='cd {wsl_target} && python3 dataset_orchestrator.py --offline'
'''
    
    # Add to bashrc
    run_wsl_command(f'echo "{aliases}" >> ~/.bashrc')
    
    # Create a startup script
    startup_script = f'''#!/bin/bash
echo "🚀 Thinkerbell Development Environment"
echo "📁 Project location: {wsl_target}"
echo ""
echo "Useful commands:"
echo "  tb           - Go to project directory"
echo "  tb-generate  - Run dataset generator"
echo "  tb-test      - Test imports"
echo "  tb-offline   - Run in offline mode"
echo ""
cd {wsl_target}
'''
    
    run_wsl_command(f'echo \'{startup_script}\' > {wsl_target}/dev_env.sh')
    run_wsl_command(f'chmod +x {wsl_target}/dev_env.sh')
    
    print("✅ Shortcuts created")

def main():
    """Main function to move project to WSL."""
    print("🚀 Moving Thinkerbell Project to WSL")
    print("=" * 50)
    
    # Check WSL
    if not check_wsl():
        return 1
    
    # Get current directory (should be Thinkerbell project)
    current_dir = Path.cwd()
    print(f"📁 Current directory: {current_dir}")
    
    # Confirm this is the Thinkerbell project
    if not (current_dir / "dataset_orchestrator.py").exists():
        print("❌ This doesn't appear to be the Thinkerbell project directory")
        print("Please run this script from the Thinkerbell project root")
        return 1
    
    # Copy project
    success, wsl_target = copy_project_to_wsl(current_dir)
    if not success:
        return 1
    
    # Setup Python environment
    setup_python_env(wsl_target)
    
    # Create shortcuts
    create_wsl_shortcuts(wsl_target)
    
    print("\n" + "=" * 50)
    print("✅ PROJECT SUCCESSFULLY MOVED TO WSL!")
    print("=" * 50)
    print(f"📍 Location: {wsl_target}")
    print("")
    print("🎯 Next steps:")
    print("1. Open a new WSL/Ubuntu terminal")
    print("2. Run: source ~/.bashrc")
    print("3. Run: tb (to go to project directory)")
    print("4. Run: tb-test (to test imports)")
    print("5. Run: tb-generate --samples 10 --offline (to test generation)")
    print("")
    print("🎉 You can now open Cursor in the WSL directory for direct development!")
    print(f"   Command: cursor {wsl_target}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main()) 