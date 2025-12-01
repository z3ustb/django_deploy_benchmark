#!/bin/bash
# Start multiple Daphne instances for benchmarking
# Usage: ./scripts/start_daphne_multi.sh [start_port] [num_instances]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
START_PORT=${1:-8001}
NUM_INSTANCES=${2:-4}

cd "$PROJECT_DIR"

# Activate virtual environment if exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

echo "Starting $NUM_INSTANCES Daphne instances starting at port $START_PORT..."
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

# Start multiple Daphne instances
for i in $(seq 0 $((NUM_INSTANCES - 1))); do
    PORT=$((START_PORT + i))
    echo "Starting Daphne instance $((i + 1)) on port $PORT..."
    
    daphne \
        -b 0.0.0.0 \
        -p "$PORT" \
        --access-log - \
        --proxy-headers \
        benchmark_project.asgi:application &
    
    PIDS[$i]=$!
done

echo ""
echo "Started $NUM_INSTANCES Daphne instances on ports $START_PORT-$((START_PORT + NUM_INSTANCES - 1))"
echo "PIDs: ${PIDS[@]}"
echo ""
echo "Press Ctrl+C to stop all instances..."

# Wait for all background processes
wait
