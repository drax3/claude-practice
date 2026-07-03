FROM python:3.12-slim

WORKDIR /app

# Install deps first (layer cache — rebuilds only when requirements change)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source
COPY . .

# Default command — runs the interactive CLI
CMD ["python", "main.py"]