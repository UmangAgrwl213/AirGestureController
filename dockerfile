FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        libsm6 \
        libxext6 \
        libxrender1 \
        python3 \
        python3-pip \
        python3-tk \
        python3-venv \
        x11-utils \
        xvfb \
    && python3 -m venv /opt/venv \
    && rm -rf /var/lib/apt/lists/*

ENV PATH="/opt/venv/bin:$PATH"

COPY requirements-docker.lock .
RUN python -m pip install --no-cache-dir "pip==26.3" \
    && python -m pip install --no-cache-dir -r requirements-docker.lock

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "touch /tmp/.Xauthority; export DISPLAY=:99 XAUTHORITY=/tmp/.Xauthority; Xvfb \"$DISPLAY\" -screen 0 1280x1024x24 -ac & until xdpyinfo -display \"$DISPLAY\" >/dev/null 2>&1; do sleep 0.1; done; exec uvicorn server:app --host 0.0.0.0 --port 8000"]