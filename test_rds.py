#!/usr/bin/env python3
"""
Simple test to verify RDS connection works
"""
import psycopg2
import sys

try:
    conn = psycopg2.connect(
        host="REDACTED_RDS_HOST",
        port=5432,
        database="elara",
        user="elara_admin",
        password="REDACTED_DB_PASSWORD"
    )
    print("✅ Direct RDS connection successful")
    conn.close()
except Exception as e:
    print(f"❌ RDS connection failed: {e}")
    sys.exit(1)