# Live demo for Hugging Face Spaces (Docker SDK, free CPU).
# Runs Param 2 Embedding locally on CPU (the event API stops at the deadline).
# Jobs, profiles, prototypes and example stories are pre-embedded in src/data/cache/embeddings.sqlite,
# so only new free-text queries hit the CPU model. Needs Space secret HF_TOKEN with access to the gated model.
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 EMBED_BACKEND=local EMBED_DIM=1024 HF_HOME=/tmp/hf PORT=7860
WORKDIR /app
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
COPY requirements-local.txt .
RUN pip install --no-cache-dir -r requirements.txt -r requirements-local.txt
COPY . .
# the sqlite cache must be writable for new queries
RUN chmod -R a+rwX /app/src/data
EXPOSE 7860
CMD ["sh", "-c", "uvicorn backend.main:app --app-dir src --host 0.0.0.0 --port ${PORT}"]
