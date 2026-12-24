FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
RUN npm install --global pnpm@12
COPY web/package.json web/pnpm-lock.yaml web/pnpm-workspace.yaml* ./
RUN pnpm install --frozen-lockfile
COPY web .
RUN pnpm build

# Apart from the code, so that an update of Wazo does not download the models again.
FROM --platform=$BUILDPLATFORM python:3.12-slim AS models
COPY wazo/models.py /
RUN python /models.py /models

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
RUN apt-get update \
  && apt-get install -y --no-install-recommends ffmpeg tzdata \
  && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=models /models models
ENV UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never PATH=/app/.venv/bin:$PATH
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY wazo wazo
RUN uv sync --frozen --no-dev --no-editable
ENV ORT_DISABLE_TELEMETRY=1 WAZO_DATA=/data WAZO_MODELS=/app/models WAZO_STATIC=/app/web
COPY --from=web /web/dist web
RUN useradd --uid 1000 wazo && mkdir -p /data/buffer && chown -R wazo /data
USER wazo
VOLUME /data
EXPOSE 8080
HEALTHCHECK --interval=30s --start-period=20s CMD \
  ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/session')"]
CMD ["wazo"]
