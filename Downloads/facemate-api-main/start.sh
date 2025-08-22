#!/bin/bash

# Exit immediately if a command exits with a non-zero status
set -e

echo "Applying latest migrations..."
alembic upgrade head

echo "Checking database migrations..."
python check_migrations.py

echo "Starting the server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000