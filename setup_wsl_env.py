#!/usr/bin/env python3
"""
Setup Thinkerbell Environment in WSL

This script sets up the Thinkerbell project environment when already inside WSL.
It copies the project to /root/Thinkerbell and sets up the Python environment.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path
import time

def run_command(command, shell=True):
    """Run a command and return success status."""
    try:
        result = subprocess.run(command, shell=shell, capture_output=True, text=True, check=True)
        return result.stdout.strip(), True
    except subprocess.CalledProcessError as e:
        print(f"❌ Command failed: {e}")
        if e.stderr:
            print(f"Error: {e.stderr}")
        return e.stderr, False

def check_environment():
    """Check if we're in WSL and what's available."""
    print("🔍 Checking environment...")
    
    # Check if we're in WSL
    try:
        with open('/proc/version', 'r') as f:
            version_info = f.read()
            if 'microsoft' in version_info.lower() or 'wsl' in version_info.lower():
                print("✅ Running inside WSL")
            else:
                print("ℹ️  Running on native Linux")
    except FileNotFoundError:
        print("ℹ️  Not on Linux/WSL")
    
    # Check Python
    output, success = run_command('python3 --version')
    if success:
        print(f"✅ Python available: {output}")
    else:
        print("❌ Python3 not found")
        return False
    
    # Check current location
    current_path = Path.cwd()
    print(f"📁 Current directory: {current_path}")
    
    return True

def copy_project_to_root():
    """Copy project to /root/Thinkerbell if not already there."""
    current_path = Path.cwd()
    target_path = Path("/root/Thinkerbell")
    
    print(f"📁 Current location: {current_path}")
    print(f"🎯 Target location: {target_path}")
    
    # If we're already in /root/Thinkerbell, no need to copy
    if current_path == target_path:
        print("✅ Already in target directory!")
        return True, target_path
    
    # Check if this looks like the Thinkerbell project
    if not (current_path / "dataset_orchestrator.py").exists():
        print("❌ This doesn't appear to be the Thinkerbell project directory")
        print("Please run this script from the Thinkerbell project root")
        return False, None
    
    # Remove existing target if it exists
    if target_path.exists():
        print("🗑️  Removing existing directory...")
        shutil.rmtree(target_path)
    
    # Copy project
    print("📦 Copying project to /root/Thinkerbell...")
    try:
        shutil.copytree(current_path, target_path)
        print("✅ Project copied successfully!")
        return True, target_path
    except Exception as e:
        print(f"❌ Failed to copy project: {e}")
        return False, None

def setup_python_environment(project_path):
    """Setup Python environment."""
    print("🐍 Setting up Python environment...")
    
    os.chdir(project_path)
    
    # Check pip
    output, success = run_command('which pip3')
    if not success:
        print("📦 Installing pip...")
        run_command('apt update && apt install -y python3-pip')
    
    # Install requirements
    requirements_files = [
        'requirements-minimal.txt',
        'requirements.txt'
    ]
    
    installed = False
    for req_file in requirements_files:
        if (project_path / req_file).exists():
            print(f"📦 Installing {req_file}...")
            output, success = run_command(f'pip3 install -r {req_file}')
            if success:
                print(f"✅ {req_file} installed successfully")
                installed = True
                break
            else:
                print(f"⚠️  Failed to install {req_file}, trying next...")
    
    if not installed:
        print("📦 Installing basic requirements manually...")
        basic_packages = [
            'numpy', 'pandas', 'scikit-learn', 'tqdm',
            'transformers', 'sentence-transformers',
            'spacy', 'python-docx'
        ]
        
        for package in basic_packages:
            print(f"Installing {package}...")
            output, success = run_command(f'pip3 install {package}')
            if success:
                print(f"✅ {package} installed")
            else:
                print(f"⚠️  Failed to install {package}")
    
    # Download spaCy model
    print("📥 Downloading spaCy model...")
    run_command('python3 -m spacy download en_core_web_sm')
    
    return True

def create_shortcuts(project_path):
    """Create useful shortcuts and aliases."""
    print("🔗 Creating shortcuts...")
    
    # Create aliases
    aliases = f'''
# Thinkerbell Project Aliases
alias tb='cd {project_path}'
alias tb-generate='cd {project_path} && python3 dataset_orchestrator.py'
alias tb-test='cd {project_path} && python3 -c "from tb_dataset import SemanticSmoother; print(\\"✅ Import successful!\\")"'
alias tb-offline='cd {project_path} && python3 dataset_orchestrator.py --offline'
alias tb-help='cd {project_path} && python3 dataset_orchestrator.py --help'
'''
    
    # Add to bashrc if not already there
    bashrc_path = Path.home() / '.bashrc'
    if bashrc_path.exists():
        with open(bashrc_path, 'r') as f:
            content = f.read()
        
        if 'Thinkerbell Project Aliases' not in content:
            with open(bashrc_path, 'a') as f:
                f.write(aliases)
            print("✅ Aliases added to ~/.bashrc")
        else:
            print("ℹ️  Aliases already exist in ~/.bashrc")
    
    # Create startup script
    startup_script = f'''#!/bin/bash
echo "🚀 Thinkerbell Development Environment"
echo "📁 Project location: {project_path}"
echo ""
echo "Useful commands:"
echo "  tb           - Go to project directory"
echo "  tb-generate  - Run dataset generator"
echo "  tb-test      - Test imports"
echo "  tb-offline   - Run in offline mode"
echo "  tb-help      - Show help"
echo ""
cd {project_path}
'''
    
    dev_script_path = project_path / 'dev_env.sh'
    with open(dev_script_path, 'w') as f:
        f.write(startup_script)
    
    # Make executable
    run_command(f'chmod +x {dev_script_path}')
    
    print("✅ Shortcuts created")

def test_installation(project_path):
    """Test the installation."""
    print("🧪 Testing installation...")
    
    os.chdir(project_path)
    
    # Test imports
    test_command = '''python3 -c "
try:
    from tb_dataset import SemanticSmoother, BusinessRuleEngine
    print('✅ Core imports successful!')
except ImportError as e:
    print(f'❌ Import failed: {e}')
    exit(1)
"'''
    
    output, success = run_command(test_command)
    print(output)
    
    if success:
        # Test basic functionality
        print("🔧 Testing basic functionality...")
        output, success = run_command('python3 dataset_orchestrator.py --help')
        if success:
            print("✅ Dataset orchestrator is working!")
            return True
        else:
            print("❌ Dataset orchestrator failed")
            return False
    else:
        return False

def main():
    """Main setup function."""
    print("🚀 Setting up Thinkerbell Environment in WSL")
    print("=" * 50)
    
    # Check environment
    if not check_environment():
        return 1
    
    # Copy project to target location
    success, project_path = copy_project_to_root()
    if not success:
        return 1
    
    # Setup Python environment
    setup_python_environment(project_path)
    
    # Create shortcuts
    create_shortcuts(project_path)
    
    # Test installation
    if test_installation(project_path):
        print("\n" + "=" * 50)
        print("✅ SETUP COMPLETE!")
        print("=" * 50)
        print(f"📍 Project location: {project_path}")
        print("")
        print("🎯 Next steps:")
        print("1. Run: source ~/.bashrc")
        print("2. Run: tb (to go to project directory)")
        print("3. Run: tb-test (to test imports)")
        print("4. Run: tb-generate --samples 5 --offline (to test generation)")
        print("")
        print("🎉 Environment is ready for development!")
        return 0
    else:
        print("❌ Setup completed but tests failed. Check error messages above.")
        return 1

if __name__ == "__main__":
    sys.exit(main()) 