#!/usr/bin/env bash
# Build script for Render: installs SQL Server ODBC driver and project deps.
set -e

mkdir -p /var/lib/apt/lists/partial
apt-get update
apt-get install -y curl gnupg apt-transport-https
curl https://packages.microsoft.com/keys/microsoft.asc | apt-key add -
curl https://packages.microsoft.com/config/debian/12/prod.list > /etc/apt/sources.list.d/microsoft.list
apt-get update
ACCEPT_EULA=Y apt-get install -y msodbcsql17 unixodbc-dev

pip install -r requirements.txt
python manage.py collectstatic --noinput
