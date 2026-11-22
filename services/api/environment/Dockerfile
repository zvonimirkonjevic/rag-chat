FROM public.ecr.aws/docker/library/python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.8.18 /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY packages ./packages
COPY services ./services

RUN uv sync --frozen --no-dev --package api

ENV PATH="/app/.venv/bin:$PATH"

CMD ["uvicorn", "main:app", "--app-dir", "services/api/src", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--reload", "--reload-dir", "services/api/src", "--reload-dir", "packages/core/src", "--reload-dir", "packages/utils/src"]
