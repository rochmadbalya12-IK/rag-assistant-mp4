FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    EMBED_CACHE=/app/models

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Unduh model embedding SAAT BUILD supaya container tidak perlu internet ke Hugging Face saat dijalankan
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', cache_dir='/app/models')"

COPY app/ ./app/
COPY data/ ./data/

# Tidak ada API key di dalam image. Kunci diberikan saat `docker run` lewat --env-file.
# Default: mode interaktif (jalankan dengan -it). Alternatif: --demo atau --ask "pertanyaan"
ENTRYPOINT ["python", "-m", "app.main"]
