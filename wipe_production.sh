#!/bin/bash

# Wipe production database data
echo "⚠️  WARNING: This will wipe ALL data from the production database!"
echo "Are you sure you want to continue? (type 'yes' to confirm)"
read confirmation

if [ "$confirmation" != "yes" ]; then
    echo "Operation cancelled."
    exit 1
fi

echo "🗑️ Wiping production database..."

# Set production environment variables and run wipe script
FLASK_ENV=production \
DATABASE_URL=postgresql://elara_admin:REDACTED_DB_PASSWORD@REDACTED_RDS_HOST:5432/elara \
python3 wipe_data.py

echo "✅ Production database wiped!"