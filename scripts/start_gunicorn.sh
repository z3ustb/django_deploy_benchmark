#!/bin/bash
# Start Gunicorn with Uvicorn workers for benchmarking
# Usage: ./scripts/start_gunicorn.sh [port] [workers]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PORT=${1:-8002}
WORKERS=${2:-4}

cd "$PROJECT_DIR"

# Activate virtual environment if exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

echo "Starting Gunicorn with $WORKERS Uvicorn workers on port $PORT..."
echo "Project directory: $PROJECT_DIR"

# Set Django settings
export DJANGO_SETTINGS_MODULE=benchmark_project.settings

# Run database migrations
python manage.py migrate --run-syncdb

# Create initial test data if needed
python manage.py shell -c "
from benchmark_app.models import BenchmarkRecord, BenchmarkCounter
if BenchmarkRecord.objects.count() < 100:
    print('Creating initial test data...')
    records = [BenchmarkRecord(name=f'record_{i}', value=i*10, data=f'Test data {i}') for i in range(100)]
    BenchmarkRecord.objects.bulk_create(records, ignore_conflicts=True)
    BenchmarkCounter.objects.get_or_create(key='default', defaults={'count': 0})
    print(f'Created {BenchmarkRecord.objects.count()} records')
else:
    print(f'Using existing {BenchmarkRecord.objects.count()} records')
" 2>/dev/null || echo "Note: Could not create test data (database might not be available)"

# Start Gunicorn with Uvicorn workers
exec gunicorn \
    benchmark_project.asgi:application \
    -w "$WORKERS" \
    -k uvicorn.workers.UvicornWorker \
    --bind "0.0.0.0:$PORT" \
    --timeout 120 \
    --keep-alive 5 \
    --max-requests 10000 \
    --max-requests-jitter 1000 \
    --access-logfile - \
    --error-logfile -
