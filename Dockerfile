FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-ara poppler-utils \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV MUTABIQ_CACHE=evaluation/cache PORT=10000
CMD uvicorn app.web.main:app --host 0.0.0.0 --port ${PORT}
