FROM docker.io/library/python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.11.19 /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache --no-python-downloads

COPY levi ./levi
COPY personas ./personas

# Only /data is writable. Mount a volume there to keep saved profiles.
RUN useradd --system --uid 10001 --no-create-home levi && install -d -o levi -g levi -m 700 /data
USER levi
VOLUME /data

ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATABASE=/data/levi.sqlite
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=5s --start-period=15s \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/health', timeout=4)"]

# One worker only: live calls are kept in this process.
CMD ["uvicorn", "levi.server:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", "--ws", "websockets-sansio", "--no-access-log"]
