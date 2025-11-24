FROM python:3.13-slim

ENV DEBIAN_FRONTEND=noninteractive

# Instala driver ODBC para SQL Server (usa gpg --dearmor en Debian trixie)
RUN apt-get update \
 && apt-get install -y curl gnupg ca-certificates apt-transport-https build-essential \
 && mkdir -p /usr/share/keyrings \
 && curl -s https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor > /usr/share/keyrings/microsoft.gpg \
 && echo "deb [signed-by=/usr/share/keyrings/microsoft.gpg] https://packages.microsoft.com/debian/12/prod trixie main" > /etc/apt/sources.list.d/microsoft.list \
 && apt-get update \
 && ACCEPT_EULA=Y apt-get install -y msodbcsql17 unixodbc-dev \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Instala dependencias
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia el código
COPY . .

# Static files
RUN python manage.py collectstatic --noinput

# Comando de arranque
CMD ["sh", "-c", "gunicorn gestion_utes.wsgi:application --bind 0.0.0.0:${PORT}"]
