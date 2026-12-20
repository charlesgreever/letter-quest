FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng libgomp1 ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --only-binary=:all: piper-tts==1.9.2

# Fetch the reading voice at build time. Gameplay never sends a word to a TTS service.
ENV LETTER_QUEST_VOICE=/opt/voice/en_US-lessac-medium.onnx
RUN mkdir -p /opt/voice && cd /opt/voice \
    && python -c "from urllib.request import urlretrieve; base='https://huggingface.co/rhasspy/piper-voices/resolve/496a42ec36e99a5b544de784a102fbbb35b9967d/en/en_US/lessac/medium/'; [urlretrieve(base+f, f) for f in ('en_US-lessac-medium.onnx','en_US-lessac-medium.onnx.json','MODEL_CARD')]" \
    && echo "5efe09e69902187827af646e1a6e9d269dee769f9877d17b16b1b46eeaaf019f  en_US-lessac-medium.onnx" | sha256sum -c - \
    && echo "efe19c417bed055f2d69908248c6ba650fa135bc868b0e6abb3da181dab690a0  en_US-lessac-medium.onnx.json" | sha256sum -c -

COPY server.py terrain.py adventure.py multiplayer.py profiles.py farming.py inventory.py reading.py phonics.py /app/
COPY phonics_data /app/phonics_data
COPY public /app/public
RUN mkdir -p /data && chmod 777 /data
ENV PORT=8080 \
    DATA_DIR=/data \
    PYTHONUNBUFFERED=1

EXPOSE 8080
VOLUME ["/data"]

HEALTHCHECK --interval=30s --timeout=4s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health')"

CMD ["python", "/app/server.py"]
