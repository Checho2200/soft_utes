#!/usr/bin/env bash
# Build script for Render: installs SQL Server ODBC driver and project deps.
set -e

# Render native builders pueden tener /var/lib/apt como solo lectura; usa /tmp para estado/cache de apt.
APT_TMP="/tmp/apt"
APT_OPTS="-o dir::state::status=${APT_TMP}/status -o dir::state::lists=${APT_TMP}/lists -o dir::state::lists/partial=${APT_TMP}/lists/partial -o dir::cache::archives=${APT_TMP}/cache/archives"
mkdir -p "${APT_TMP}/lists/partial" "${APT_TMP}/cache/archives"

apt-get update ${APT_OPTS}
apt-get install -y curl gnupg apt-transport-https ${APT_OPTS}
curl https://packages.microsoft.com/keys/microsoft.asc | apt-key add -
curl https://packages.microsoft.com/config/debian/12/prod.list > /etc/apt/sources.list.d/microsoft.list
apt-get update ${APT_OPTS}
ACCEPT_EULA=Y apt-get install -y msodbcsql17 unixodbc-dev ${APT_OPTS}

pip install -r requirements.txt
python manage.py collectstatic --noinput
