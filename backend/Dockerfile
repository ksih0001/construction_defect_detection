# Container image for the Detecta inspection website (Google Cloud Run).
FROM litestream/litestream:0.3.13 AS litestream
FROM python:3.12-slim

# Litestream copies the SQLite database to Cloud Storage; see litestream.yml.
COPY --from=litestream /usr/local/bin/litestream /usr/local/bin/litestream

# OpenCV (pulled in by Ultralytics) needs these shared libraries.
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Spaces run the container as user 1000.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR /home/user/app

# CPU-only PyTorch keeps the image small; Spaces' free hardware has no GPU.
RUN pip install --no-cache-dir --user torch torchvision --index-url https://download.pytorch.org/whl/cpu
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt "ultralytics==8.4.239" opencv-python-headless

COPY --chown=user . .

ENV PORT=7860 PCS_BIND=0.0.0.0 PCS_MODE=auto YOLO_CONFIG_DIR=/home/user/.config/Ultralytics
EXPOSE 7860
CMD ["./start.sh"]
