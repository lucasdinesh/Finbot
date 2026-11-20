# Lightweight runtime image — no OCR, torch or OpenCV
FROM python:3.11-slim

WORKDIR /app

# Force unbuffered stdout/stderr so Docker captures logs immediately
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

CMD ["python", "main.py"]
