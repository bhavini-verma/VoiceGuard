# Use official lightweight Python image
FROM python:3.10-slim

# Set working directory
WORKDIR /app

# Install system audio libraries for Librosa
RUN apt-get update && apt-get install -y ffmpeg libsndfile1 && rm -rf /var/lib/apt/lists/*

# Install dependencies (Caching layer)
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Install missing dependency isolated from the main requirements cache
RUN pip install imageio-ffmpeg

# Copy application source (Backend and Frontend)
COPY backend /app/backend
COPY frontend /app/frontend

# Copy heavy models directly into the image for portability
COPY models /app/models

# Set working directory to backend where main.py resides
WORKDIR /app/backend

# Expose FastAPI Port
EXPOSE 8001

# Start Uvicorn
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
