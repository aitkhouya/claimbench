# claimbench lab image. Base image pinned by digest (python:3.12-slim, digest taken 2026-12-06).
FROM python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS build
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
COPY docker/requirements.lock /tmp/requirements.lock
RUN python -m venv /venv && /venv/bin/pip install --require-hashes -r /tmp/requirements.lock
COPY pyproject.toml README.md LICENSE /src/
COPY src /src/src
RUN /venv/bin/pip install --no-deps /src

FROM python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
LABEL org.opencontainers.image.title="claimbench-lab" \
      org.opencontainers.image.description="Deliberately vulnerable local lab. Publish on 127.0.0.1 only." \
      org.opencontainers.image.licenses="MIT"
COPY --from=build /venv /venv
ENV PATH=/venv/bin:$PATH PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin lab
USER 10001:10001
EXPOSE 18080
CMD ["python", "-m", "claimbench.lab.server", "--host", "127.0.0.1", "--port", "18080"]
