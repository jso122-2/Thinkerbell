# 🚀 Auto-Syncer for Thinkerbell - Complete Guide

## ✅ **AUTO-SYNCER IS READY!**

Your auto-syncer system is now fully set up and ready to automatically monitor Windows files and sync them to your Ubuntu WSL environment in real-time!

## 🎯 **What the Auto-Syncer Does**

- **👀 Watches** all your important files and directories in Windows
- **🔄 Automatically syncs** changes to Ubuntu immediately when detected
- **💾 Monitors** Python, Markdown, JSON, YAML, shell scripts, and config files
- **📁 Tracks** all directories: `tb_dataset`, `thinkerbell`, `Thinkerbell_template_pipeline`, `models`, etc.
- **⚡ Fast** - checks for changes every 2 seconds
- **📊 Smart** - only syncs files that actually changed (using file hashes)

## 🚀 **How to Use the Auto-Syncer**

### **Quick Start (Recommended)**

```bash
# Start auto-syncer in background
./start_auto_syncer.sh

# Check status
python3 auto_syncer.py status

# Stop when done
./stop_auto_syncer.sh
```

### **Manual Commands**

```bash
# One-time check and sync
python3 auto_syncer.py check

# Start watching (foreground - press Ctrl+C to stop)
python3 auto_syncer.py start

# Show detailed status
python3 auto_syncer.py status

# Custom interval (5 seconds instead of 2)
python3 auto_syncer.py start --interval 5
```

## 📁 **What Gets Monitored**

### **Directories Watched:**
- ✅ `tb_dataset/` - Your dataset package
- ✅ `thinkerbell/` - Core Thinkerbell package  
- ✅ `Thinkerbell_template_pipeline/` - Template pipeline
- ✅ `demo_dataset/` - Demo data
- ✅ `dedup_results/` - Deduplication results
- ✅ `models/` - Model files
- ✅ `synthetic_dataset/` - Synthetic data
- ✅ `test_cli_output/` - Test outputs
- ✅ `test_output/` - Test results

### **File Types Monitored:**
- ✅ **Python files** (`.py`) 
- ✅ **Markdown** (`.md`)
- ✅ **JSON configs** (`.json`)
- ✅ **Shell scripts** (`.sh`)
- ✅ **Text files** (`.txt`)
- ✅ **YAML configs** (`.yaml`, `.yml`)
- ✅ **Config files** (`.toml`, `.cfg`, `.ini`)
- ✅ **CSV data** (`.csv`)

### **Important Root Files:**
- ✅ `check_models.py`, `dataset_orchestrator.py`
- ✅ `dedup_across_splits.py`, `quarantine_near_dups.py`
- ✅ `README.md`, `MAKE.md`, `setup.py`
- ✅ All sync scripts and auto-syncer itself

## 🔧 **Background Service Management**

### **Start Auto-Syncer as Service**
```bash
./start_auto_syncer.sh
```
This will:
- ✅ Start auto-syncer in background
- ✅ Create log file: `auto_syncer.log`
- ✅ Save PID for management
- ✅ Show initial status

### **Stop Auto-Syncer Service**
```bash
./stop_auto_syncer.sh
```
This will:
- ✅ Gracefully stop the service
- ✅ Clean up PID files
- ✅ Show final log entries

### **Monitor Auto-Syncer**
```bash
# Watch log in real-time
tail -f auto_syncer.log

# Check if running
ps aux | grep auto_syncer

# Quick status
python3 auto_syncer.py status
```

## 📊 **Example Workflow**

### **1. Start Auto-Syncing**
```bash
cd /root/scripts/Thinkerbell
./start_auto_syncer.sh
```

### **2. Edit Files in Windows**
- Edit any Python file in Windows
- Modify configurations
- Add new files to monitored directories

### **3. See Automatic Sync**
```bash
# Watch the log to see real-time syncing
tail -f auto_syncer.log
```

You'll see messages like:
```
[12:34:56] 🔄 Synced: tb_dataset/business_preamble.py
[12:34:57] ✅ Check #45: 1 files synced
```

### **4. Stop When Done**
```bash
./stop_auto_syncer.sh
```

## ⚡ **Performance Features**

- **Hash-based detection** - Only syncs actually changed files
- **Smart monitoring** - Skips `__pycache__`, `.git`, and other junk
- **Background operation** - Doesn't interfere with your work
- **Efficient scanning** - Fast file discovery with limits
- **State persistence** - Remembers what it has seen before
- **Graceful shutdown** - Saves state when stopped

## 🆘 **Troubleshooting**

### **Auto-Syncer Not Working?**
```bash
# Check status
python3 auto_syncer.py status

# Test one-time sync
python3 auto_syncer.py check

# Check Windows mount
ls -la /mnt/c/Users/Admin/OneDrive/Desktop/scripts/Thinkerbell/
```

### **Too Many/Few Files?**
Edit `auto_syncer.py` to modify:
- `self.monitored_dirs` - Add/remove directories
- `self.monitored_extensions` - Add/remove file types
- `self.monitored_files` - Add/remove specific files

### **Change Check Interval?**
```bash
# Check every 5 seconds instead of 2
python3 auto_syncer.py start --interval 5
```

## 🎯 **Key Benefits**

1. **🔄 Real-time sync** - Changes appear in Ubuntu within 2 seconds
2. **🧠 Smart detection** - Only syncs what actually changed
3. **💪 Reliable** - Background service with logging and recovery
4. **⚡ Fast** - Efficient file monitoring and hash-based detection
5. **📊 Transparent** - Full logging and status reporting
6. **🛡️ Safe** - Graceful shutdown and state management

## 🎉 **You're All Set!**

Your auto-syncer is now ready to keep your Windows and Ubuntu environments perfectly synchronized! 

**Start it up and never worry about manual syncing again!** 🚀

```bash
# Start auto-syncing now!
./start_auto_syncer.sh
``` 