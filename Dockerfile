# Two images from one file:
#   --target api      small runtime, champion model baked in (needs build/model)
#   --target trainer  full MLflow: tracking server and training jobs
FROM python:3.13-slim AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
# Security fixes released since the base image was built.
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
RUN useradd --uid 10001 --create-home app

FROM base AS build
RUN pip install --no-cache-dir uv==0.14.0
COPY pyproject.toml uv.lock README.md ./
# Dependencies first: this layer is reused until uv.lock changes.
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM build AS build-trainer
RUN uv sync --frozen --no-dev --no-editable --extra train

FROM base AS trainer
COPY --from=build-trainer /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH GIT_PYTHON_REFRESH=quiet
RUN mkdir /data && chown app /data
USER 10001
WORKDIR /data

FROM base AS api
# The running API never installs anything. Removing pip removes its bundled packages too.
RUN pip uninstall -y pip && rm -rf /usr/local/lib/python3.13/ensurepip
COPY --from=build /app/.venv /app/.venv
COPY build/model /app/model
ENV PATH=/app/.venv/bin:$PATH MODEL_URI=/app/model
USER 10001
EXPOSE 8000
CMD ["uvicorn", "handset.api:app", "--host", "0.0.0.0", "--port", "8000"]
