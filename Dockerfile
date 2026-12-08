# Hikma: the web app and the search API in one image, listening on $PORT (default 7860).
#
# Hosting platforms (Hugging Face Spaces, Render, Railway, Fly.io, Google Cloud Run)
# build this file on their own servers: Docker Desktop is not needed on your computer.
# The model is downloaded while the image is built, so the server starts without
# network access and the library opens in about 20 seconds.

# ---- 1. build the web app -------------------------------------------------
FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build


# ---- 2. the API, which also serves the web app ---------------------------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/app/.cache/huggingface \
    PORT=7860

# Hugging Face Spaces runs containers as user 1000.
RUN useradd --create-home --uid 1000 app && mkdir -p /app && chown app:app /app
WORKDIR /app

# CPU-only PyTorch: about 200 MB instead of several GB of CUDA libraries.
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch

COPY backend/pyproject.toml backend/pyproject.toml
COPY backend/library_search backend/library_search
COPY backend/api backend/api
COPY backend/data backend/data
RUN pip install -e "./backend[api]"

# api/web.py serves ../frontend/dist, relative to the backend folder.
COPY --from=web /web/dist frontend/dist

USER app
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

WORKDIR /app/backend
EXPOSE 7860
CMD ["sh", "-c", "exec python -m uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
