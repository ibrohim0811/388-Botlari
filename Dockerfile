# Yengil Python image
FROM python:3.12-slim

# .pyc yozilmasin, loglar darhol ko'rinsin
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /app

# Avval kutubxonalar: kod o'zgarsa ham bu qatlam keshdan olinadi
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Loyiha kodi
COPY . .

# Root bo'lmagan foydalanuvchi
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]