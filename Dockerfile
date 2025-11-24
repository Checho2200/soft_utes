FROM python:3.13-slim

ENV DEBIAN_FRONTEND=noninteractive

# Instala driver ODBC para SQL Server
RUN apt-get update \
 && apt-get install -y curl gnupg apt-transport-https build-essential \
 && curl https://packages.microsoft.com/keys/microsoft.asc | apt-key add - \
 && curl https://packages.microsoft.com/config/debian/12/prod.list > /etc/apt/sources.list.d/microsoft.list \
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
