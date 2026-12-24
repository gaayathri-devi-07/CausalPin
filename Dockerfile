FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && python -m spacy download en_core_web_sm

COPY member1/*.py ./member1/
COPY member2/__init__.py ./member2/__init__.py
COPY member2/app ./member2/app
COPY integration/*.py ./integration/

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "integration.app:app", "--host", "0.0.0.0", "--port", "8000"]
