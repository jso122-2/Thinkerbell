# ThinkerBell Pipeline Deployment Guide

## 🚀 Quick Start

### 1. System Requirements

**Minimum Requirements:**
- Python 3.8+
- 8GB RAM
- 20GB disk space
- CPU: 4 cores recommended

**Recommended Requirements:**
- Python 3.10+
- 16GB RAM
- 50GB disk space
- CPU: 8 cores
- GPU: NVIDIA GPU with 8GB VRAM (optional)

### 2. Installation

#### Option A: Standard Installation
```bash
# Clone or extract the pipeline
cd thinkerbell-pipeline

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements_production.txt

# Download required models (optional - can be done automatically)
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
python -c "from transformers import AutoTokenizer; AutoTokenizer.from_pretrained('sentence-transformers/all-MiniLM-L6-v2')"
```

#### Option B: Docker Installation (Coming Soon)
```bash
# Build container
docker build -t thinkerbell-pipeline .

# Run pipeline
docker run -v $(pwd)/output:/app/output thinkerbell-pipeline --samples 1000
```

### 3. Pre-Flight Check

Always run validation before starting production:

```bash
# Run comprehensive validation
python validation_suite.py

# Check specific configuration
python validation_suite.py --config thinkerbell_config.yaml --save-report validation_report.json
```

### 4. Basic Usage

```bash
# Generate 1000 samples with default settings
python thinkerbell_pipeline.py --samples 1000

# Use custom configuration
python thinkerbell_pipeline.py --config thinkerbell_config.yaml

# Monitor progress with dashboard
python thinkerbell_pipeline.py --samples 5000 --batch-size 100
```

## 📋 Configuration Management

### Configuration File

Create and customize `thinkerbell_config.yaml`:

```bash
# Create default configuration
python thinkerbell_pipeline.py --create-config

# Edit configuration
nano thinkerbell_config.yaml
```

### Environment Variables

Set environment variables for model configuration:

```bash
# Linux/Mac
export TB_EMBED_MODEL="sentence-transformers/all-MiniLM-L6-v2"
export TB_TOKENIZER_MODEL="sentence-transformers/all-MiniLM-L6-v2"
export TB_OFFLINE_MODE=false
export TB_LOG_LEVEL=INFO

# Windows
set TB_EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2
set TB_TOKENIZER_MODEL=sentence-transformers/all-MiniLM-L6-v2
set TB_OFFLINE_MODE=false
set TB_LOG_LEVEL=INFO
```

### Configuration Priority

1. Command line arguments (highest priority)
2. Configuration file (`--config`)
3. Environment variables
4. Default values (lowest priority)

## 🏗️ Production Deployment

### 1. Server Setup

#### System Preparation
```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Python and dependencies
sudo apt install python3.10 python3.10-venv python3.10-dev

# Install system dependencies
sudo apt install git curl wget build-essential
```

#### User Setup
```bash
# Create dedicated user
sudo useradd -m -s /bin/bash thinkerbell
sudo usermod -aG sudo thinkerbell

# Switch to user
sudo su - thinkerbell
```

### 2. Application Deployment

```bash
# Clone/copy pipeline code
git clone <repository> /home/thinkerbell/pipeline
cd /home/thinkerbell/pipeline

# Setup virtual environment
python3.10 -m venv venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements_production.txt

# Download models
python download_models.py
```

### 3. Configuration for Production

```bash
# Copy production configuration
cp thinkerbell_config.yaml thinkerbell_config_prod.yaml

# Edit for production settings
nano thinkerbell_config_prod.yaml
```

Production configuration example:
```yaml
# Production optimized settings
samples_target: 50000
batch_size: 200
output_dir: "/data/thinkerbell_output"
checkpoint_interval: 1000
parallel_workers: 8
memory_efficient_mode: true
save_diagnostics: true
log_level: "INFO"
```

### 4. Service Setup (Systemd)

Create service file:
```bash
sudo nano /etc/systemd/system/thinkerbell.service
```

Service configuration:
```ini
[Unit]
Description=ThinkerBell Data Generation Pipeline
After=network.target

[Service]
Type=simple
User=thinkerbell
Group=thinkerbell
WorkingDirectory=/home/thinkerbell/pipeline
Environment=PATH=/home/thinkerbell/pipeline/venv/bin
Environment=TB_EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2
Environment=TB_TOKENIZER_MODEL=sentence-transformers/all-MiniLM-L6-v2
ExecStart=/home/thinkerbell/pipeline/venv/bin/python thinkerbell_pipeline.py --config thinkerbell_config_prod.yaml
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable thinkerbell.service
sudo systemctl start thinkerbell.service

# Check status
sudo systemctl status thinkerbell.service
```

### 5. Monitoring Setup

#### Log Monitoring
```bash
# View real-time logs
sudo journalctl -u thinkerbell.service -f

# View recent logs
sudo journalctl -u thinkerbell.service --since "1 hour ago"
```

#### Resource Monitoring
```bash
# Install monitoring tools
sudo apt install htop iotop

# Monitor process
htop -p $(pgrep -f thinkerbell_pipeline)
```

#### Dashboard Access
```bash
# Run monitoring dashboard separately
python monitoring_dashboard.py --target-samples 50000
```

## 🔧 Performance Optimization

### 1. Memory Optimization

```yaml
# In configuration file
memory_efficient_mode: true
batch_size: 50  # Reduce if memory constrained
chunk_max_tokens: 256  # Reduce for lower memory usage
cache_embeddings: false  # Disable caching if memory limited
```

### 2. CPU Optimization

```yaml
# Adjust worker count based on CPU cores
parallel_workers: 8  # Set to number of CPU cores

# Enable parallel processing
enable_parallel_validation: true
```

### 3. Storage Optimization

```yaml
# Configure storage efficiently
save_intermediate: false  # Disable for production
checkpoint_interval: 2000  # Reduce checkpoint frequency
output_compression: true  # Enable compression (if available)
```

### 4. GPU Acceleration (Optional)

For GPU acceleration:
```bash
# Install GPU dependencies
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
pip install faiss-gpu

# Set environment variables
export CUDA_VISIBLE_DEVICES=0
export TB_DEVICE=cuda
```

Configuration for GPU:
```yaml
# GPU settings
device_preference: "cuda"
batch_size: 500  # Increase for GPU
parallel_workers: 2  # Reduce for GPU workloads
```

## 🐛 Troubleshooting

### Common Issues

#### 1. Out of Memory Errors
```bash
# Symptoms: OOM killed, memory allocation errors
# Solutions:
# - Reduce batch_size in config
# - Enable memory_efficient_mode
# - Reduce parallel_workers
# - Increase system swap space
```

#### 2. Model Download Failures
```bash
# Symptoms: Connection errors, timeout errors
# Solutions:
# - Run in offline mode with pre-downloaded models
# - Use proxy settings if behind firewall
# - Download models manually

# Manual model download:
python -c "
from sentence_transformers import SentenceTransformer
from transformers import AutoTokenizer
SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
AutoTokenizer.from_pretrained('sentence-transformers/all-MiniLM-L6-v2')
"
```

#### 3. Template Loading Issues
```bash
# Symptoms: "Templates processed: 0"
# Solutions:
# - Check templates_dir path in config
# - Verify file permissions
# - Check file formats (PDF, DOCX supported)

# Debug template loading:
python -c "
from pathlib import Path
templates_dir = Path('./Thinkerbell_template_pipeline/thinkerbell/data')
print(f'Directory exists: {templates_dir.exists()}')
print(f'Files found: {list(templates_dir.glob(\"*\"))}')
"
```

#### 4. Validation Failures
```bash
# Symptoms: All samples fail validation
# Solutions:
# - Lower coherence_threshold
# - Check business rules configuration
# - Run validation_suite.py for diagnostics

# Test validation:
python -c "
from tb_dataset.business_rules_fixed import FixedBusinessRuleEngine
engine = FixedBusinessRuleEngine()
content = engine.generate_agreement_content()
result = engine.validate_agreement(content)
print(f'Validation result: {result}')
"
```

### Performance Issues

#### Slow Generation
```bash
# Check system resources
htop
iotop

# Profile pipeline
python -m cProfile thinkerbell_pipeline.py --samples 100

# Enable debug logging
python thinkerbell_pipeline.py --log-level DEBUG
```

#### Disk Space Issues
```bash
# Check disk usage
df -h
du -sh thinkerbell_output/

# Clean temporary files
rm -rf thinkerbell_output/cache/temp/
rm -rf thinkerbell_output/logs/*.log
```

### Network Issues

#### Proxy Configuration
```bash
# Set proxy for model downloads
export HTTP_PROXY=http://proxy.company.com:8080
export HTTPS_PROXY=http://proxy.company.com:8080
export NO_PROXY=localhost,127.0.0.1
```

#### Offline Deployment
```bash
# Run completely offline
export TB_OFFLINE_MODE=true
python thinkerbell_pipeline.py --offline --config config.yaml
```

## 📊 Monitoring and Maintenance

### 1. Health Checks

Create health check script:
```bash
#!/bin/bash
# health_check.sh

# Check if service is running
if systemctl is-active --quiet thinkerbell.service; then
    echo "✅ Service is running"
else
    echo "❌ Service is not running"
    exit 1
fi

# Check output directory
if [ -d "/data/thinkerbell_output" ]; then
    echo "✅ Output directory exists"
else
    echo "❌ Output directory missing"
    exit 1
fi

# Check recent activity
if [ $(find /data/thinkerbell_output/samples -name "*.json" -mmin -60 | wc -l) -gt 0 ]; then
    echo "✅ Recent activity detected"
else
    echo "⚠️ No recent activity"
fi
```

### 2. Automated Monitoring

Setup monitoring cron job:
```bash
# Edit crontab
crontab -e

# Add monitoring job (every 15 minutes)
*/15 * * * * /home/thinkerbell/pipeline/health_check.sh >> /var/log/thinkerbell_health.log 2>&1
```

### 3. Log Rotation

Configure log rotation:
```bash
sudo nano /etc/logrotate.d/thinkerbell
```

Log rotation configuration:
```
/home/thinkerbell/pipeline/thinkerbell_output/logs/*.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    create 644 thinkerbell thinkerbell
    postrotate
        systemctl reload thinkerbell.service
    endscript
}
```

### 4. Backup Strategy

```bash
#!/bin/bash
# backup_pipeline.sh

DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/backup/thinkerbell"
SOURCE_DIR="/data/thinkerbell_output"

# Create backup directory
mkdir -p $BACKUP_DIR

# Backup generated data
tar -czf $BACKUP_DIR/thinkerbell_data_$DATE.tar.gz $SOURCE_DIR/samples/

# Backup configuration and logs
tar -czf $BACKUP_DIR/thinkerbell_config_$DATE.tar.gz \
    /home/thinkerbell/pipeline/*.yaml \
    $SOURCE_DIR/logs/ \
    $SOURCE_DIR/diagnostics/

# Keep only last 7 days of backups
find $BACKUP_DIR -name "*.tar.gz" -mtime +7 -delete

echo "Backup completed: $DATE"
```

## 🔐 Security Considerations

### 1. File Permissions

```bash
# Set appropriate permissions
chmod 755 /home/thinkerbell/pipeline/
chmod 644 /home/thinkerbell/pipeline/*.py
chmod 600 /home/thinkerbell/pipeline/*.yaml
chmod 700 /data/thinkerbell_output/
```

### 2. User Isolation

```bash
# Run as non-root user
sudo su - thinkerbell

# Limit user permissions
sudo usermod -s /bin/rbash thinkerbell  # Restricted bash
```

### 3. Network Security

```bash
# Firewall configuration (if needed)
sudo ufw allow from 10.0.0.0/8 to any port 22
sudo ufw enable
```

## 📈 Scaling and Load Balancing

### Horizontal Scaling

For large-scale deployments:

1. **Multiple Pipeline Instances**
```bash
# Instance 1: samples 1-10000
python thinkerbell_pipeline.py --samples 10000 --output-dir /data/instance1/

# Instance 2: samples 10001-20000  
python thinkerbell_pipeline.py --samples 10000 --output-dir /data/instance2/
```

2. **Load Balancer Setup**
```bash
# Use nginx for load balancing (if web interface added)
sudo apt install nginx
```

3. **Distributed Processing**
```yaml
# Configuration for distributed setup
distributed_mode: true
node_id: "node_001"
coordinator_url: "http://coordinator:8080"
```

### Vertical Scaling

```yaml
# High-performance configuration
parallel_workers: 16
batch_size: 1000
memory_efficient_mode: false
cache_embeddings: true
preload_models: true
```

## 📞 Support and Maintenance

### Getting Help

1. **Check logs first:**
```bash
tail -f /data/thinkerbell_output/logs/pipeline_*.log
```

2. **Run diagnostics:**
```bash
python validation_suite.py --save-report diagnostics.json
```

3. **Generate system report:**
```bash
python -c "
import sys, platform, psutil
print(f'Python: {sys.version}')
print(f'Platform: {platform.platform()}')
print(f'Memory: {psutil.virtual_memory().total // 1024**3} GB')
print(f'CPU: {psutil.cpu_count()} cores')
"
```

### Regular Maintenance

**Weekly:**
- Check disk space usage
- Review error logs  
- Validate output quality

**Monthly:**
- Update dependencies
- Review performance metrics
- Backup configuration

**Quarterly:**
- Update models if needed
- Review and optimize configuration
- Security audit

---

## 🚀 Ready for Production!

Your ThinkerBell pipeline is now ready for production deployment. This guide covers everything from basic setup to enterprise-scale deployment.

For additional support, refer to the validation suite and monitoring tools included in the pipeline. 