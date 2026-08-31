# Use the official Python slim image -- much smaller than the full Python image
FROM python:3.12-slim

# Don't write .pyc files or buffer stdout -- best practices for containers
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
# Forces numpy/pandas' underlying math libraries (OpenBLAS/MKL/OpenMP)
# to use a single thread instead of auto-detecting multiple. Multi-
# threaded BLAS operations are a well-documented cause of segfaults
# (exit code 139) inside Docker containers on Windows/WSL2 hosts --
# this is the standard fix for exactly that failure signature.
ENV OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1
ENV MKL_NUM_THREADS=1
ENV NUMEXPR_NUM_THREADS=1

WORKDIR /app

# Fixes a known Docker/numpy/pandas segfault issue: the slim base
# image is missing libgomp, which numpy/pandas need for internal
# multi-threaded math operations (groupby, datetime resampling, etc).
# Without it, heavy numpy/pandas usage can segfault (exit code 139) --
# exactly the crash pattern the dashboard container was hitting.
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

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