FROM python:3.12-slim

WORKDIR /app

# Install build deps for some packages if needed
RUN apt-get update && apt-get install -y --no-install-recommends gcc libffi-dev && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app

ENV FLASK_ENV=production
ENV PYTHONUNBUFFERED=1

EXPOSE 5000

# Use gunicorn with eventlet worker for Socket.IO
CMD ["gunicorn", "-k", "eventlet", "-w", "1", "wsgi:application", "-b", "0.0.0.0:5000"]
