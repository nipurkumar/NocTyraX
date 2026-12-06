FROM python:3.12-slim AS base
ENV UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
RUN python -m pip install --no-cache-dir 'uv>=0.8,<1' \
    && useradd --uid 10001 --create-home app
WORKDIR /app
RUN mkdir /app/mail && chown app:app /app /app/mail
COPY --chown=app:app . .
# Windows build contexts can mark copied source files executable.
RUN find /app -type f -name '*.py' -exec chmod a-x {} +
USER app
FROM base AS test
RUN uv sync --locked
CMD ["/app/.venv/bin/pytest"]

FROM base AS runtime
RUN uv sync --locked --no-dev
CMD ["/app/.venv/bin/uvicorn", "noctyrax.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers", "--no-access-log", "--limit-concurrency", "64", "--timeout-graceful-shutdown", "10"]
