# 🎬 VideoLens AI - Multimodal Video Search & Discovery Platform

<p align="center">
  <img src="docs/assets/logo.png" alt="VideoLens AI" width="200"/>
</p>

<p align="center">
  <strong>An AI-powered video search and discovery platform with multimodal understanding</strong>
</p>

<p align="center">
  <a href="#features">Features</a> •
  <a href="#architecture">Architecture</a> •
  <a href="#quick-start">Quick Start</a> •
  <a href="#api-documentation">API</a> •
  <a href="#deployment">Deployment</a>
</p>

---

## 🌟 Features

### Core Capabilities
- **🔍 Semantic Video Search** - Search videos using natural language queries
- **🎵 Audio Understanding** - Transcription, music detection, and audio fingerprinting
- **👁️ Visual Analysis** - Scene detection, object recognition, and visual similarity
- **📝 Text Extraction** - OCR from video frames, subtitle extraction
- **🎯 Multimodal Fusion** - Combined understanding across video, audio, and text

### Technical Highlights
- **Scalable Ingestion Pipeline** - Process thousands of videos concurrently
- **Vector Search** - Sub-millisecond similarity search with Qdrant
- **Hybrid Retrieval** - Combine semantic and keyword search via Elasticsearch
- **Real-time Processing** - Live video analysis and indexing
- **Cloud-Native** - Kubernetes-ready with horizontal scaling

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              VideoLens AI Platform                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐                  │
│  │   Frontend   │    │   API        │    │   Workers    │                  │
│  │   (Next.js)  │───▶│   Gateway    │───▶│   (Celery)   │                  │
│  └──────────────┘    └──────────────┘    └──────────────┘                  │
│                              │                   │                          │
│                              ▼                   ▼                          │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                        ML Processing Pipeline                         │  │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐    │  │
│  │  │  Video  │  │  Audio  │  │  Text   │  │ Fusion  │  │Embedding│    │  │
│  │  │Processor│  │Processor│  │Processor│  │ Engine  │  │ Generator│   │  │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────┘  └─────────┘    │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                              │                                              │
│                              ▼                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                         Storage Layer                                 │  │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐             │  │
│  │  │  Qdrant  │  │Elastic-  │  │PostgreSQL│  │   S3/    │             │  │
│  │  │ (Vector) │  │ search   │  │(Metadata)│  │  MinIO   │             │  │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘             │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.11+
- Node.js 18+
- NVIDIA GPU (optional, for accelerated inference)

### Local Development

```bash
# Clone the repository
git clone https://github.com/your-org/videolens-ai.git
cd videolens-ai

# Start infrastructure services
docker-compose up -d postgres redis qdrant elasticsearch minio

# Set up Python environment
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# Start the backend API
uvicorn app.main:app --reload --port 8000

# In another terminal, start Celery workers
celery -A app.workers worker --loglevel=info

# Start the frontend (in another terminal)
cd frontend
npm install
npm run dev
```

### Using Docker Compose (Full Stack)

```bash
# Start everything
docker-compose up -d

# Access the application
# Frontend: http://localhost:3000
# API: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

## 📁 Project Structure

```
videolens-ai/
├── backend/                    # FastAPI backend
│   ├── app/
│   │   ├── api/               # API routes
│   │   ├── core/              # Core configuration
│   │   ├── models/            # SQLAlchemy models
│   │   ├── schemas/           # Pydantic schemas
│   │   ├── services/          # Business logic
│   │   ├── ml/                # ML pipelines
│   │   │   ├── video/         # Video processing
│   │   │   ├── audio/         # Audio processing
│   │   │   ├── text/          # Text/NLP processing
│   │   │   └── embeddings/    # Embedding generation
│   │   └── workers/           # Celery tasks
│   ├── tests/                 # Test suite
│   └── alembic/               # Database migrations
├── frontend/                   # Next.js frontend
│   ├── src/
│   │   ├── app/               # App router pages
│   │   ├── components/        # React components
│   │   ├── hooks/             # Custom hooks
│   │   └── lib/               # Utilities
│   └── public/                # Static assets
├── ml-models/                  # ML model configs
├── k8s/                        # Kubernetes manifests
├── docker/                     # Docker configurations
├── .github/                    # GitHub Actions CI/CD
├── docs/                       # Documentation
├── monitoring/                 # Prometheus/Grafana configs
└── scripts/                    # Utility scripts
```

## 🔧 Configuration

### Environment Variables

```bash
# Backend
DATABASE_URL=postgresql://user:pass@localhost:5432/videolens
REDIS_URL=redis://localhost:6379/0
QDRANT_URL=http://localhost:6333
ELASTICSEARCH_URL=http://localhost:9200
S3_ENDPOINT=http://localhost:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin

# ML Models
OPENAI_API_KEY=sk-...  # For embeddings (optional)
HF_TOKEN=hf_...        # HuggingFace token (optional)

# Frontend
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## 📖 API Documentation

### Video Ingestion

```bash
# Upload a video
curl -X POST "http://localhost:8000/api/v1/videos/upload" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@video.mp4" \
  -F "title=My Video" \
  -F "description=A sample video"

# Check processing status
curl "http://localhost:8000/api/v1/videos/{video_id}/status"
```

### Search

```bash
# Text search
curl "http://localhost:8000/api/v1/search?q=sunset+at+beach&limit=10"

# Similarity search (find similar videos)
curl "http://localhost:8000/api/v1/search/similar/{video_id}"

# Multimodal search
curl -X POST "http://localhost:8000/api/v1/search/multimodal" \
  -H "Content-Type: application/json" \
  -d '{"text": "person dancing", "audio_features": {...}}'
```

## 🧪 Testing

```bash
# Backend tests
cd backend
pytest tests/ -v --cov=app

# Frontend tests
cd frontend
npm run test

# E2E tests
npm run test:e2e
```

## 📊 Monitoring & Observability

- **Prometheus** - Metrics collection (port 9090)
- **Grafana** - Dashboards and visualization (port 3001)
- **Jaeger** - Distributed tracing (port 16686)
- **ELK Stack** - Centralized logging

## 🚢 Deployment

### Kubernetes

```bash
# Apply all manifests
kubectl apply -k k8s/overlays/production

# Check deployment status
kubectl get pods -n videolens
```

### Cloud Deployment

See [deployment documentation](docs/deployment.md) for:
- AWS EKS deployment
- Google Cloud GKE deployment
- Azure AKS deployment

## 🔒 Security

- JWT-based authentication
- Role-based access control (RBAC)
- API rate limiting
- Input validation and sanitization
- Encrypted data at rest and in transit

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see [LICENSE](LICENSE) file.

## 🙏 Acknowledgments

- [OpenAI CLIP](https://github.com/openai/CLIP) - Visual embeddings
- [OpenAI Whisper](https://github.com/openai/whisper) - Audio transcription
- [Qdrant](https://qdrant.tech/) - Vector database
- [FastAPI](https://fastapi.tiangolo.com/) - Backend framework

