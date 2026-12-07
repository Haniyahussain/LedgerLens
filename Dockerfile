# LedgerLens backend — built and run by Hugging Face Spaces (Docker SDK, free CPU tier)

FROM python:3.13-slim

# libgomp1: OpenMP runtime that CPU torch needs
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.11.7 /uv /bin/uv

# Spaces run the container as user 1000
RUN useradd -m -u 1000 user
USER user

ENV HOME=/home/user \
    HF_HOME=/home/user/.cache/huggingface \
    PATH=/home/user/app/.venv/bin:$PATH \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1

WORKDIR /home/user/app

# 1. Python packages from uv.lock (CPU-only torch on Linux, see pyproject.toml)
COPY --chown=user pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

# 2. Embedding + reranker models, baked in so restarts don't re-download ~6.5 GB
#    (same ignore list FlagEmbedding uses when it downloads bge-m3 itself)
RUN python -c "from huggingface_hub import snapshot_download as d; \
d('BAAI/bge-m3', ignore_patterns=['flax_model.msgpack', 'rust_model.ot', 'tf_model.h5']); \
d('BAAI/bge-reranker-v2-m3')"

# 3. Source PDFs for visual grounding, from the public dataset
RUN python -c "from huggingface_hub import snapshot_download as d; \
d('haniya122/ledgerlens-nvidia-reports', repo_type='dataset', \
local_dir='backend/app/rag/NVIDIA_REPORTS', allow_patterns=['*.pdf'])"

# 4. App code last, so code-only changes rebuild quickly (steps 1-3 stay cached)
COPY --chown=user backend ./backend

# models are already in the image — don't contact the Hub at startup
ENV HF_HUB_OFFLINE=1

WORKDIR /home/user/app/backend
EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
