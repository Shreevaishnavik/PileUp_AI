FROM python:3.11-slim

# Minimal system deps — only what psycopg2, httpx, and easyocr/opencv need
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ libpq-dev tesseract-ocr libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Pre-install CPU-only PyTorch to avoid massive CUDA downloads which crash builds
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
