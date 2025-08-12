# Enhanced WSL Ubuntu Sync Tool for Thinkerbell

A streamlined tool to keep your native WSL Ubuntu shell environment updated with changes from your Windows Thinkerbell codebase without moving or duplicating the entire project.

## 🎯 Purpose

This tool solves the problem of keeping your Ubuntu development environment in sync with your Windows codebase by:
- **Smart syncing**: Only transfers files that have actually changed
- **Preserving structure**: Maintains directory structure and file permissions
- **Backup protection**: Creates backups before overwriting files
- **Watch mode**: Automatically syncs when changes are detected
- **Ubuntu integration**: Adds convenient aliases and commands

## 🚀 Quick Setup

### 1. Run the Setup Script

```bash
# From your Windows Thinkerbell directory
bash setup_wsl_sync.sh
```

The setup will:
- Install the sync tool to `~/scripts/Thinkerbell/`
- Create configuration files
- Add bash aliases
- Run an initial sync
- Set up helper scripts

### 2. Restart Your Terminal

```bash
# Or source your bashrc
source ~/.bashrc
```

### 3. Start Using

```bash
# Check sync status
tb-status

# Sync all files
tb-sync

# Watch for changes
tb-watch
```

## 📋 Available Commands

| Command | Description |
|---------|-------------|
| `tb-sync` | Sync all files from Windows to Ubuntu |
| `tb-status` | Show current sync status and pending changes |
| `tb-watch` | Watch for file changes and auto-sync |
| `tb-config` | Display current configuration |
| `tb-root` | Navigate to Thinkerbell Ubuntu directory |
| `tb-quick` | Quick sync using shell script |

## 🔧 How It Works

### File Detection
- Scans Windows codebase via WSL mount (`/mnt/c/...`)
- Compares modification times between Windows and Ubuntu files
- Only syncs files that have actually changed

### Supported File Types
- **Python files** (`.py`)
- **Shell scripts** (`.sh`) 
- **Configuration** (`.json`, `.toml`, `.yaml`, `.yml`)
- **Documentation** (`.md`, `.txt`)

### Smart Exclusions
Automatically excludes:
- `__pycache__` directories
- `.pyc` files
- `.git` directories
- `node_modules`
- Log files
- Temporary files

### Backup System
- Creates timestamped backups before overwriting
- Stored in `~/scripts/Thinkerbell/.backups/`
- Helps recover if sync goes wrong

## 📁 Directory Structure

After setup, your Ubuntu environment will have:

```
~/scripts/Thinkerbell/
├── wsl_ubuntu_sync.py         # Main sync tool
├── sync_config.py             # Configuration
├── quick_sync.sh              # Quick sync script
├── check_status.sh            # Status check script
├── watch_changes.sh           # File watcher script
├── uninstall_sync.sh          # Uninstall script
├── .sync_metadata.json        # Sync history
├── .backups/                  # File backups
└── [synced codebase files]    # Your Thinkerbell files
```

## 🛠️ Advanced Usage

### Manual Sync with Options

```bash
# Show detailed status
python3 ~/scripts/Thinkerbell/wsl_ubuntu_sync.py --status

# Run sync operation
python3 ~/scripts/Thinkerbell/wsl_ubuntu_sync.py --sync

# Watch for changes (Ctrl+C to stop)
python3 ~/scripts/Thinkerbell/wsl_ubuntu_sync.py --watch

# Show configuration
python3 ~/scripts/Thinkerbell/wsl_ubuntu_sync.py --config
```

### Custom Configuration

Edit `~/scripts/Thinkerbell/sync_config.py`:

```python
# Custom Windows mount path
WSL_MOUNT_PATH = "/mnt/d/MyProjects/Thinkerbell"

# Custom Ubuntu destination
UBUNTU_ROOT = "/home/myuser/development/Thinkerbell"

# Disable backups
BACKUP_ENABLED = False

# Add custom file extensions
INCLUDE_EXTENSIONS = [".py", ".sh", ".json", ".md", ".txt", ".yaml", ".sql"]

# Add custom exclusions
EXCLUDE_PATTERNS = ["__pycache__", "*.pyc", ".git", "*.log", "custom_temp_dir"]
```

### Watch Mode Features

The watch mode monitors your Windows codebase and automatically syncs changes:

```bash
# Start watching (runs in foreground)
tb-watch

# Or run in background
nohup tb-watch > sync.log 2>&1 &
```

Features:
- Checks for changes every 2 seconds
- Only syncs files that have actually changed
- Shows real-time notifications of synced files
- Press Ctrl+C to stop

## 🔍 Troubleshooting

### Common Issues

#### Windows Mount Not Found
```bash
# Check available mounts
ls -la /mnt/

# Find your Windows drive
ls -la /mnt/c/Users/Admin/

# Update configuration if needed
# Edit ~/scripts/Thinkerbell/sync_config.py
```

#### Permission Issues
```bash
# Fix script permissions
chmod +x ~/scripts/Thinkerbell/*.sh
chmod +x ~/scripts/Thinkerbell/wsl_ubuntu_sync.py
```

#### Sync Conflicts
```bash
# Check sync status
tb-status

# View recent backups
ls -la ~/scripts/Thinkerbell/.backups/

# Force fresh sync (removes Ubuntu files first)
rm -rf ~/scripts/Thinkerbell/thinkerbell/
tb-sync
```

#### Alias Not Working
```bash
# Reload bashrc
source ~/.bashrc

# Or restart terminal

# Check if aliases exist
alias | grep tb-
```

### Recovery Options

#### Restore from Backup
```bash
# List available backups
ls -la ~/scripts/Thinkerbell/.backups/

# Restore a specific file
cp ~/scripts/Thinkerbell/.backups/myfile.py_20240101_120000 ~/scripts/Thinkerbell/myfile.py
```

#### Complete Reset
```bash
# Remove Ubuntu installation
rm -rf ~/scripts/Thinkerbell/

# Re-run setup
bash setup_wsl_sync.sh
```

#### Uninstall
```bash
# Run uninstall script
~/scripts/Thinkerbell/uninstall_sync.sh

# Manual cleanup if needed
rm -rf ~/scripts/Thinkerbell/
sed -i '/# Thinkerbell WSL Sync Aliases/,/# End Thinkerbell aliases/d' ~/.bashrc
```

## 📊 Status Information

The `tb-status` command shows:

- **Ubuntu Root**: Where files are synced to
- **Windows Mount**: Path to Windows codebase
- **Windows Accessible**: Whether Windows files can be read
- **Last Sync**: When last sync operation completed
- **Total Files**: Count of files being tracked
- **Files Needing Sync**: Files that have changed since last sync
- **Recent Files**: List of files that need updating

Example output:
```
==================================================
Thinkerbell WSL Ubuntu Sync Status
==================================================
[INFO] Ubuntu Root: /home/user/scripts/Thinkerbell
[INFO] Windows Mount: /mnt/c/Users/Admin/OneDrive/Desktop/scripts/Thinkerbell
[INFO] Windows Accessible: ✅
[INFO] Last Sync: 2024-01-15T10:30:00
[INFO] Total Files: 156
[INFO] Files Needing Sync: 3

Files needing sync (showing first 10):
[INFO]   UPDATED: thinkerbell/core/formatter.py
[INFO]   NEW: thinkerbell/utils/new_helper.py
[INFO]   UPDATED: README.md
```

## 🎯 Benefits vs. Alternatives

### vs. Full Codebase Copy
- **Space efficient**: Only syncs necessary files
- **Faster**: Only transfers changed files
- **Selective**: Excludes build artifacts and cache files

### vs. Manual Copy
- **Automated**: Set-and-forget with watch mode
- **Safer**: Backup system prevents data loss
- **Smarter**: Only syncs what's actually changed

### vs. Git Sync
- **Real-time**: No need to commit/push/pull
- **Work-in-progress**: Syncs uncommitted changes
- **Simpler**: No git knowledge required

## 🔄 Workflow Integration

### Development Workflow
1. **Edit** files in Windows (your main environment)
2. **Auto-sync** with `tb-watch` running
3. **Test** in Ubuntu environment
4. **Iterate** without manual file copying

### One-time Sync
1. Make changes in Windows
2. Run `tb-sync` before testing
3. Work in Ubuntu with latest changes

### Continuous Sync
1. Start `tb-watch` in a terminal
2. Leave it running while developing
3. Changes appear automatically in Ubuntu

## 📚 Technical Details

### File Change Detection
- Uses file modification timestamps
- MD5 hashes for verification (optional)
- Preserves file permissions and timestamps

### Sync Algorithm
1. Scan Windows codebase for eligible files
2. Compare against Ubuntu files
3. Create backups of files being overwritten
4. Copy changed files preserving structure
5. Update metadata and logs

### Performance
- **Fast scans**: Only checks eligible file types
- **Efficient transfers**: Only copies changed files
- **Minimal overhead**: Lightweight Python implementation

### Safety Features
- **Backup system**: Creates backups before overwriting
- **Dry-run capable**: Can show what would be synced
- **Exclude patterns**: Prevents syncing unwanted files
- **Error handling**: Graceful failure with detailed logging

---

## 🎉 Success!

Your WSL Ubuntu environment is now seamlessly integrated with your Windows Thinkerbell codebase. You can:

- ✅ Keep Ubuntu files updated automatically
- ✅ Work primarily in Windows, test in Ubuntu  
- ✅ Never worry about manual file copying again
- ✅ Safely experiment with backup protection
- ✅ Monitor sync status at any time

**Happy coding!** 🚀 