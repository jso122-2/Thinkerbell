# 🎭 ThinkerBell Docker Deployment

Production-ready Docker setup for ThinkerBell document template matching system with Redis caching and MinIO storage.

## 🚀 Quick Start

### Prerequisites
- Docker 20.10+ and Docker Compose v2
- 4GB+ available RAM
- 10GB+ disk space

### Deploy All Services
```bash
# Linux/Mac
./deploy.sh

# Windows (PowerShell)
docker-compose up -d
```

### Access Services
- **Frontend**: http://localhost/
- **API**: http://localhost:8000/
- **API Docs**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health
- **MinIO Console**: http://localhost:9001/

## 📋 Service Architecture

```
┌─────────────┐    ┌──────────────┐    ┌─────────────┐
│   Nginx     │ -> │ ThinkerBell  │ -> │   Redis     │
│ (Port 80)   │    │ API (8000)   │    │ (Cache)     │
└─────────────┘    └──────────────┘    └─────────────┘
                           │
                           v
                   ┌─────────────┐
                   │   MinIO     │
                   │ (Storage)   │
                   └─────────────┘
```

### Core Services

1. **thinkerbell-api**: FastAPI service with semantic search
2. **redis**: In-memory caching for <200ms response times
3. **minio**: Object storage for models and file uploads
4. **nginx**: Reverse proxy with rate limiting and SSL support

### Optional Training Service

```bash
# Start training service
docker-compose --profile training up thinkerbell-trainer
```

## 🛠 Configuration

### Environment Variables

Create `.env` file:
```bash
# Core Configuration
REDIS_URL=redis://redis:6379
MINIO_ENDPOINT=minio:9000
MINIO_ACCESS_KEY=thinkerbell
MINIO_SECRET_KEY=measuredmagic2025

# Performance Tuning
MODEL_CACHE_TTL=3600
EMBEDDING_CACHE_TTL=1800

# API Settings
THINKERBELL_API_HOST=0.0.0.0
THINKERBELL_API_PORT=8000
THINKERBELL_API_DEBUG=False
```

### Model Configuration

Place trained models in `./models/` directory:
```
models/
├── thinkerbell-encoder-best/
│   ├── config.json
│   ├── pytorch_model.bin
│   └── tokenizer.json
└── indices/
    ├── main.index
    └── bones.index
```

## 🔧 Management Commands

### Service Control
```bash
# View logs
docker-compose logs -f

# Stop services
docker-compose down

# Restart specific service
docker-compose restart thinkerbell-api

# Scale API service
docker-compose up -d --scale thinkerbell-api=3
```

### Health Monitoring
```bash
# Check all services
curl http://localhost:8000/health

# Check individual components
curl http://localhost:9000/minio/health/live
docker-compose exec redis redis-cli ping
```

### Cache Management
```bash
# Clear Redis cache
curl -X DELETE http://localhost:8000/api/cache

# View cache metrics
curl http://localhost:8000/api/metrics
```

## 📊 Performance Tuning

### Redis Optimization
```yaml
# In docker-compose.yml
redis:
  command: redis-server --maxmemory 1gb --maxmemory-policy allkeys-lru
```

### API Scaling
```yaml
# Scale API workers
thinkerbell-api:
  command: uvicorn api.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### Nginx Tuning
```nginx
# In nginx.conf
worker_processes auto;
worker_connections 2048;
keepalive_timeout 65;
```

## 🔒 Security Configuration

### Production SSL Setup
1. Obtain SSL certificates
2. Place in `./ssl/` directory
3. Uncomment HTTPS server block in `nginx.conf`
4. Update ports in `docker-compose.yml`

### Access Control
```nginx
# Restrict admin endpoints in nginx.conf
location /api/metrics {
    allow 10.0.0.0/8;
    deny all;
}
```

### MinIO Security
```bash
# Change default credentials
MINIO_ROOT_USER=your-secure-username
MINIO_ROOT_PASSWORD=your-secure-password-32chars+
```

## 🏋️ Training Service

### Deploy Training Environment
```bash
# Start training service
docker-compose --profile training up -d thinkerbell-trainer

# Monitor training
docker-compose logs -f thinkerbell-trainer
```

### Training Configuration
```yaml
# Environment variables for training
WANDB_PROJECT=thinkerbell-training
TRAINING_DATA_DIR=/app/training_data
MODEL_OUTPUT_DIR=/app/model_outputs
```

## 🐛 Troubleshooting

### Common Issues

**API not starting:**
```bash
# Check logs
docker-compose logs thinkerbell-api

# Common fix: model files missing
ls -la models/
```

**Redis connection failed:**
```bash
# Check Redis status
docker-compose exec redis redis-cli ping

# Restart Redis
docker-compose restart redis
```

**MinIO access denied:**
```bash
# Verify credentials
docker-compose exec minio mc config host ls

# Reset MinIO data
docker-compose down -v
docker-compose up -d minio
```

### Performance Issues

**Slow API responses:**
1. Check Redis cache hit rate: `curl localhost:8000/api/metrics`
2. Monitor system resources: `docker stats`
3. Scale API workers: `docker-compose up -d --scale thinkerbell-api=3`

**High memory usage:**
1. Reduce Redis memory: Update `maxmemory` in compose file
2. Enable model quantization in API settings
3. Use GPU acceleration for large models

### Logs and Debugging
```bash
# Follow all logs
docker-compose logs -f

# Service-specific logs
docker-compose logs -f thinkerbell-api
docker-compose logs -f redis
docker-compose logs -f minio

# Debug container
docker-compose exec thinkerbell-api bash
```

## 📈 Monitoring

### Health Endpoints
- **System Health**: `GET /health`
- **Performance Metrics**: `GET /api/metrics`
- **Service Status**: Individual service health checks

### Metrics Available
- API response times
- Cache hit/miss rates
- Model inference times
- Redis memory usage
- MinIO storage metrics

### Integration with Monitoring Tools
```yaml
# Add monitoring stack
version: '3.8'
services:
  prometheus:
    image: prom/prometheus
    ports:
      - "9090:9090"
  
  grafana:
    image: grafana/grafana
    ports:
      - "3000:3000"
```

## 🔄 Updates and Maintenance

### Update Deployment
```bash
# Pull latest changes
git pull

# Rebuild and redeploy
docker-compose build --no-cache
docker-compose up -d
```

### Backup Strategy
```bash
# Backup MinIO data
docker-compose exec minio mc cp --recursive minio/models /backup/

# Backup Redis (if persistent)
docker-compose exec redis redis-cli BGSAVE
```

### Rolling Updates
```bash
# Zero-downtime update
docker-compose up -d --force-recreate --no-deps thinkerbell-api
```

## 📚 API Documentation

Once deployed, visit:
- **Interactive Docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI Schema**: http://localhost:8000/openapi.json

## ⚙️ Development Setup

For development with hot reloading:
```yaml
# docker-compose.dev.yml
version: '3.8'
services:
  thinkerbell-api:
    build: .
    volumes:
      - ./clean_thinkerbell:/app
    environment:
      - THINKERBELL_API_DEBUG=True
    command: uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

Run with: `docker-compose -f docker-compose.yml -f docker-compose.dev.yml up`

---

## 📞 Support

For issues and questions:
1. Check logs: `docker-compose logs`
2. Verify health: `curl localhost:8000/health`
3. Review this documentation
4. Check GitHub issues

**Default Credentials:**
- MinIO: `thinkerbell` / `measuredmagic2025`
