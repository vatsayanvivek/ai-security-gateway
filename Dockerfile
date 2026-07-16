FROM python:3.12-slim AS base

WORKDIR /app

# Install deps first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Hardened runtime: non-root user, no shell needed at runtime.
# /app/data is the SQLite data directory — created and owned by the
# gateway user at build time. Named Docker volumes are created
# root-owned by default, so mounting one directly at a path this
# non-root user needs to write to (e.g. bare "/data") fails with
# "unable to open database file". Mounting the volume at /app/data
# instead means it inherits this directory's ownership.
RUN mkdir -p /app/data \
    && groupadd -r gateway && useradd -r -g gateway gateway \
    && chown -R gateway:gateway /app

ENV PYTHONUNBUFFERED=1

USER gateway

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=3s --start-period=10s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
