#!/bin/bash
# Install system dependencies needed to build psycopg2 on Amazon Linux 2023 / Python 3.13
set -euo pipefail

echo "[prebuild] Installing PostgreSQL client dev libs and build tools"
echo "[prebuild] Installing PostgreSQL client dev libs and build tools"
# Install Postgres 15 dev headers (matches RDS 15) plus compiler
sudo dnf install -y postgresql15-devel gcc python3.13-devel

# Make sure pg_config is available in PATH for psycopg2 compilation
export PG_CONFIG=/usr/pgsql-15/bin/pg_config
sudo ln -sf /usr/pgsql-15/bin/pg_config /usr/bin/pg_config 2>/dev/null || true
export PATH="/usr/pgsql-15/bin:$PATH"

echo "[prebuild] Finished installing pg_config and build deps"
