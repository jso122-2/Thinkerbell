# Thinkerbell Sync System - Quick Start Guide

## Current Status ✅
Based on your last sync check, the system is working correctly:
- Windows Accessible: ✅
- tqdm Available: ✅  
- Last Sync: 2025-08-12T04:35:13.867544
- **Files Needing Sync: 0** (everything is in sync!)

## How to Use the Sync System

### Step 1: Switch to Ubuntu WSL Environment

From your Windows PowerShell/Command Prompt:

```bash
# Start WSL Ubuntu (this is what you need to do)
wsl

# OR if you have a specific distribution
wsl -d Ubuntu
```

### Step 2: Navigate to the Sync Directory

Once in Ubuntu:

```bash
# Go to the sync directory
cd ~/scripts/Thinkerbell

# Check status
./check_status.sh

# Or use the alias (if set up)
tb-status
```

### Step 3: Available Sync Commands

In the Ubuntu environment, you have these commands:

```bash
# Check sync status
tb-status

# Sync all files from Windows to Ubuntu
tb-sync

# Watch for changes and auto-sync
tb-watch

# Quick sync using shell script
./fast_sync.sh

# Manual sync with Python script
python3 wsl_ubuntu_sync.py --fast --sync
```

## Troubleshooting

### If Aliases Don't Work

```bash
# Reload bashrc
source ~/.bashrc

# Check if aliases exist
alias | grep tb-

# If not found, run setup again
./setup_wsl_sync.sh
```

### If Sync Isn't Working

```bash
# Check Windows mount accessibility
ls -la /mnt/c/Users/Admin/OneDrive/Desktop/scripts/Thinkerbell/

# Force a fresh sync
python3 wsl_ubuntu_sync.py --fast --sync

# Check for permission issues
chmod +x *.sh
```

### Emergency Reset

If nothing works:

```bash
# Remove Ubuntu installation
rm -rf ~/scripts/Thinkerbell/

# Re-run setup from Windows side
# (Run this from Windows PowerShell in the Thinkerbell directory)
bash setup_wsl_sync.sh
```

## Current Working Environment Check

**Important**: Make sure you're in the right environment:

- ❌ Windows PowerShell: `PS C:\Users\Admin\...` (won't work)
- ✅ Ubuntu WSL: `root@PC:~/scripts/Thinkerbell#` (this works!)

Your sync is already working - you just need to make sure you're in the Ubuntu environment to use the sync commands! 