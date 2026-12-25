FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    CAUSALPIN_DATA_DIR=/data \
    CAUSALPIN_KEY_DIR=/keys

WORKDIR /app

COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && python -m spacy download en_core_web_sm

COPY backend ./backend

RUN useradd --uid 10001 --create-home causalpin \
    && mkdir -p /data /keys \
    && chown -R causalpin:causalpin /data /keys
USER causalpin

EXPOSE 8000

CMD ["uvicorn", "backend.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
