# Risk analytics portal image (Streamlit), run on Amazon EKS.
# Build from the repository root:  docker build -f app/Dockerfile -t portal .
FROM python:3.12-slim

# Install the newest OS security fixes at build time instead of waiting for the base
# image to be republished.
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Runtime dependencies first, so this layer is cached when only the code changes.
COPY app/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Our code only: the page and the portal package. No tests or dev tools.
COPY app/streamlit_app.py ./
COPY app/portal ./portal

# Run as a normal user, not root. A number (not a name) lets Kubernetes check it
# (runAsNonRoot). The code stays owned by root, so the portal can't change itself.
RUN useradd --uid 10001 --create-home portal
USER 10001

# Streamlit settings. 0.0.0.0: listen on the container's network, so Kubernetes (or
# "docker run -p") can reach it. viewer: hide the Deploy button and developer menu.
ENV PYTHONUNBUFFERED=1 \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_FILE_WATCHER_TYPE=none \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    STREAMLIT_CLIENT_TOOLBAR_MODE=viewer

EXPOSE 8501

# For Docker only. Kubernetes ignores it and uses the probes in the Helm chart (18e).
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://localhost:8501/_stcore/health', timeout=2)"]

# DECISIONS_TABLE, PROFILES_TABLE, AWS_REGION and PORTAL_ENVIRONMENT are set at run time.
CMD ["python", "-m", "streamlit", "run", "streamlit_app.py"]
