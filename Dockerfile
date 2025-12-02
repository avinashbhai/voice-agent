# Dockerfile - FastAPI + Whisper Large + WebSocket AI Voice Agent
FROM nvidia/cuda:12.2.0-runtime-ubuntu22.04

# Install system dependencies
RUN apt-get update && apt-get install -y \
    python3-pip \
    python3-venv \
    git \
    curl \
    ffmpeg \
    libpq-dev \
    build-essential \
    && apt-get clean

# Create app directory
WORKDIR /app

# Copy requirement files
COPY requirements.txt .

# Install pip packages
RUN pip3 install --upgrade pip && pip3 install -r requirements.txt

# Copy app code
COPY . .

# Expose FastAPI + WebSocket port
EXPOSE 8888

# Start the app using startup script
CMD ["bash", "start.sh"]

RUN apt-get install -y libpq-dev
