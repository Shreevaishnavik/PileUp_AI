FROM python:3.11-slim

# System deps for psycopg2 and OpenCV (used by EasyOCR)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ libpq-dev \
    libglib2.0-0 libsm6 libxext6 libxrender-dev libgomp1 libgl1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
# Install CPU-only PyTorch first (EasyOCR dep) — skips the 900MB CUDA download
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
