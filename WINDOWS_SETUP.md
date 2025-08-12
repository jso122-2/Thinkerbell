# 🎭 ThinkerBell Windows Docker Setup

## 🚨 Fixing Docker Connection Issues

The error you encountered indicates Docker Desktop is not running or accessible. Here's how to fix it:

### Step 1: Install Docker Desktop (If Not Installed)

1. Download Docker Desktop for Windows from: https://www.docker.com/products/docker-desktop
2. Run the installer as Administrator
3. Restart your computer after installation

### Step 2: Start Docker Desktop

#### Option A: Automatic Setup (Recommended)
```cmd
# Run the Windows setup script
setup-windows.bat
```

#### Option B: Manual Setup

1. **Start Docker Desktop**:
   - Press `Win + R`, type `docker`, and press Enter
   - Or find "Docker Desktop" in Start Menu and run it
   - Wait for Docker Desktop to fully start (green icon in system tray)

2. **Verify Docker is Running**:
   ```cmd
   docker --version
   docker ps
   ```

3. **If you get permission errors**:
   - Right-click PowerShell/Command Prompt
   - Select "Run as Administrator"
   - Try the commands again

### Step 3: Deploy ThinkerBell

Once Docker Desktop is running:

```cmd
# Navigate to the ThinkerBell directory
cd C:\Users\Admin\OneDrive\Desktop\scripts\Thinkerbell

# Start all services
docker-compose up -d
```

## 🔧 Common Windows Issues & Solutions

### Issue 1: "Docker Engine Not Running"
```
Error: Cannot connect to the Docker daemon
```

**Solution:**
1. Open Docker Desktop from Start Menu
2. Wait for it to fully start (may take 1-2 minutes)
3. Look for green whale icon in system tray
4. Try the docker-compose command again

### Issue 2: "Access Denied" or Permission Errors
```
Error: permission denied while trying to connect to Docker daemon
```

**Solution:**
1. Right-click Command Prompt or PowerShell
2. Select "Run as Administrator"
3. Navigate back to your project directory
4. Run docker-compose commands

### Issue 3: WSL 2 Issues
```
Error: Docker Desktop requires WSL 2
```

**Solution:**
1. Enable WSL 2: `wsl --install`
2. Restart computer
3. Open Docker Desktop settings
4. Enable "Use WSL 2 based engine"

### Issue 4: Hyper-V Conflicts
```
Error: Hyper-V is not enabled
```

**Solution:**
1. Open PowerShell as Administrator
2. Run: `Enable-WindowsOptionalFeature -Online -FeatureName Microsoft-Hyper-V -All`
3. Restart computer

### Issue 5: Port Conflicts
```
Error: Port 80 is already in use
```

**Solution:**
1. Check what's using port 80: `netstat -ano | findstr :80`
2. Stop IIS if running: `iisreset /stop`
3. Or modify docker-compose.yml to use different ports:
   ```yaml
   nginx:
     ports:
       - "8080:80"  # Use port 8080 instead
   ```

## 🚀 Quick Start Commands

```cmd
# Check Docker status
docker --version
docker ps

# Start ThinkerBell (from project directory)
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down

# Restart services
docker-compose restart
```

## 🎯 Access Your Services

After successful deployment:

- **Frontend**: http://localhost/ (or http://localhost:8080/ if using alternate port)
- **API**: http://localhost:8000/
- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health
- **MinIO Console**: http://localhost:9001/

## 🔍 Verification Steps

1. **Check all containers are running**:
   ```cmd
   docker-compose ps
   ```

2. **Test API health**:
   ```cmd
   curl http://localhost:8000/health
   ```
   Or open in browser: http://localhost:8000/health

3. **Check logs for errors**:
   ```cmd
   docker-compose logs thinkerbell-api
   ```

## 📊 Performance Tips for Windows

1. **Allocate more resources to Docker**:
   - Open Docker Desktop settings
   - Go to Resources > Advanced
   - Increase Memory to 4GB+ and CPUs to 2+

2. **Use WSL 2 backend** (recommended):
   - Better performance than Hyper-V
   - Lower resource usage

3. **Close unnecessary applications**:
   - Docker containers need available RAM and CPU

## 🆘 Still Having Issues?

If you continue to have problems:

1. **Check Docker Desktop logs**:
   - Right-click Docker icon in system tray
   - Select "Troubleshoot"
   - Review diagnostic information

2. **Reset Docker Desktop**:
   - Open Docker Desktop settings
   - Go to Troubleshoot > Reset to factory defaults
   - This will remove all containers and images

3. **Windows-specific diagnostics**:
   ```cmd
   # Check Windows version (Docker requires Windows 10/11)
   winver
   
   # Check if virtualization is enabled
   systeminfo | findstr /i "Hyper-V"
   
   # Check Windows features
   dism /online /get-features | findstr /i "hyper-v\|containers"
   ```

## 🔐 Security Notes

- Docker Desktop on Windows may require administrator privileges
- Windows Defender might scan container files (can slow performance)
- Consider adding Docker directories to Windows Defender exclusions

---

## 📞 Need Help?

1. Run the automated setup: `setup-windows.bat`
2. Check Docker Desktop is running (green whale icon)
3. Try running PowerShell as Administrator
4. Review the error messages in detail

**Common Docker Desktop paths:**
- `C:\Program Files\Docker\Docker\Docker Desktop.exe`
- `%PROGRAMFILES%\Docker\Docker\Docker Desktop.exe`
