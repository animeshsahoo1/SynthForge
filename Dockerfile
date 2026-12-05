# SynthForge: web app + API on port 8080, and the Python test suite (runs offline inside the image).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/code/src \
    SYNTHFORGE_STORE_DIR=/data/configs \
    SYNTHFORGE_RUNS_DIR=/data/runs \
    APP_PORT=8080

WORKDIR /app

# Dependencies first so this layer is cached; pytest is in requirements.txt (the tests run inside the image).
COPY code/requirements.txt code/requirements.txt
RUN pip install -r code/requirements.txt

# Everything else that is committed (see .dockerignore for what is left out). The web UI is already built
# into code/src/synthforge/api/static, so no Node is needed.
COPY . .

# The organisers' sample data is committed as a ZIP only (the unzipped folder is git-ignored); some tests read it unzipped.
RUN python -c "import zipfile; zipfile.ZipFile('docs/Data and FAQs/UC08_SynthForge_Sample_Data.zip').extractall('docs/Data and FAQs/UC08_SynthForge_Sample_Data')"

# Non-root user; /data holds saved configurations and run packs, /app is writable for the tests.
RUN useradd --create-home --uid 10001 synthforge \
    && mkdir -p /data/configs /data/runs \
    && chown -R synthforge:synthforge /app /data
USER synthforge
VOLUME ["/data"]

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('APP_PORT','8080'), timeout=4)"

# Tests:  docker run --rm --network=none <image> python -m pytest -q -p no:cacheprovider
CMD ["python", "-m", "synthforge.api"]
