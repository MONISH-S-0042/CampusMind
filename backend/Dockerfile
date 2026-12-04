# 1. Starting point: Python 3.13 on a minimal Debian
FROM python:3.13-slim

# 2. Settings stored in the image (never secrets)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/models

# 3. Folder inside the image where everything below happens
WORKDIR /backend

# 4. Install CPU-only PyTorch (avoids multi-GB CUDA libraries)
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# 5. Install your dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 6. Copy your application code
COPY . .

# 7. Create a normal user and run as that user
RUN useradd --create-home appuser \
    && mkdir /models \
    && chown -R appuser /backend /models
USER appuser

# 8. Document the port the app listens on
EXPOSE 8000

# 9. Command that runs when the container starts
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]