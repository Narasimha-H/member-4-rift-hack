FROM python:3.11-slim
WORKDIR /app
COPY backend/requirements.txt /app/requirements.txt
# install git so GitPython can operate inside the container
RUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --upgrade pip && pip install --no-cache-dir -r /app/requirements.txt
COPY backend /app
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
