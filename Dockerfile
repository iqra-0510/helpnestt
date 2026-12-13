
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

# 1) Install packages first (Docker caches this layer, so rebuilds are fast)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 2) Download the small embedding model now, so the first RAG question is not slow
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')"

# 3) Copy the project
COPY . .

# HelpNest database and tickets.csv live in /app/storage
ENV HELPNEST_DB=/app/storage/helpnest.db

RUN mkdir -p /app/storage

EXPOSE 8501 8000

# Default: the Streamlit app. docker-compose overrides this for the API service.
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
