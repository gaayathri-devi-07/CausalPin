FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    DATABASE_READONLY_URL=

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m spacy download en_core_web_sm

COPY member1 ./member1
COPY member2 ./member2
COPY integration ./integration

RUN mkdir -p /app/.runtime_data /app/.local_keys

EXPOSE 8000

CMD ["uvicorn", "integration.app:app", "--host", "0.0.0.0", "--port", "8000"]
