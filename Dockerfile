# Battery Lot Settlement Engine - runs the same on Windows, Linux and Mac.
# Build:  docker build -t blse-sage .
# Run:    docker run --rm blse-sage
# Tests:  docker run --rm blse-sage python -m unittest -v

# Small official Python image (only the standard library is needed - nothing to pip install)
FROM python:3.12-slim

# No __pycache__ files, and print output shows up straight away
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# All project files go in /app inside the container
WORKDIR /app
COPY . .

# Run the tests while building: if any rule is broken, the image is not built
RUN python -m unittest

# Don't run as root (safer)
RUN useradd --create-home appuser && mkdir -p /app/out && chown appuser /app/out
USER appuser

# Default command: print the settlement. Can be replaced, e.g. "python -m unittest -v"
CMD ["python", "main.py"]
