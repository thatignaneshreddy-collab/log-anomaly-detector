# Use the official Python slim image -- much smaller than the full Python image
FROM python:3.12-slim

# Don't write .pyc files or buffer stdout -- best practices for containers
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install Python dependencies FIRST, before copying source code.
# This is a Docker layer-caching trick: as long as requirements.txt
# doesn't change, Docker reuses the cached "deps installed" layer
# on rebuilds, even if your source code changes -- making rebuilds
# go from minutes to seconds.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Now copy the rest of the project
COPY ml/ ./ml/
COPY producer/ ./producer/
COPY consumer/ ./consumer/
COPY api/ ./api/
COPY dashboard/ ./dashboard/

# The actual command (which Python script to run) is set per-service
# in docker-compose.yml, not here. That's why this Dockerfile has no
# CMD or ENTRYPOINT -- the same image runs different services.