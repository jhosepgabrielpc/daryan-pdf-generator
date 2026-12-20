FROM mcr.microsoft.com/playwright/python:v1.50.0-noble

WORKDIR /app

# Copiar dependencias e instalarlas
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Asegurar que Chromium de Playwright esté listo
RUN playwright install chromium

# Copiar todo el código del proyecto (incluye logo_daryan.jpg y templates/)
COPY . .

# Crear carpeta para los PDFs generados
RUN mkdir -p salidas

# Variables por defecto para producción
ENV HEADLESS=true
ENV PYTHONUNBUFFERED=1

# Render asigna el puerto dinámicamente en $PORT
CMD ["sh", "-c", "gunicorn app:app --bind 0.0.0.0:${PORT:-5000} --timeout 180 --workers 1"]