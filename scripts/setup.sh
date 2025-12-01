#!/bin/bash
# Setup script for Django deployment benchmark project
# Usage: ./scripts/setup.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo "Setting up Django Deployment Benchmark Project..."
echo "Project directory: $PROJECT_DIR"
echo ""

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Create necessary directories
echo "Creating directories..."
mkdir -p logs
mkdir -p benchmark/results

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    echo "Creating .env file..."
    cat > .env << 'EOF'
# Django settings
DJANGO_SECRET_KEY=your-secret-key-change-in-production
DJANGO_DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database settings (MySQL)
MYSQL_DATABASE=benchmark_db
MYSQL_USER=benchmark_user
MYSQL_PASSWORD=benchmark_password
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306

# Use SQLite for testing (set to True if MySQL is not available)
USE_SQLITE=True

# Server ports
DAPHNE_PORT=8001
GUNICORN_PORT=8002
GUNICORN_WORKERS=4
EOF
    echo ".env file created. Please update with your settings."
fi

# Make scripts executable
chmod +x scripts/*.sh

# Run migrations (with SQLite by default for setup)
echo "Running database migrations..."
export USE_SQLITE=True
python manage.py migrate --run-syncdb

# Create initial test data
echo "Creating initial test data..."
python manage.py shell << 'EOF'
from benchmark_app.models import BenchmarkRecord, BenchmarkCounter

# Create test records
if BenchmarkRecord.objects.count() < 100:
    records = [
        BenchmarkRecord(name=f'record_{i}', value=i*10, data=f'Test data for record {i}')
        for i in range(100)
    ]
    BenchmarkRecord.objects.bulk_create(records, ignore_conflicts=True)
    print(f"Created {BenchmarkRecord.objects.count()} records")

# Create counter
BenchmarkCounter.objects.get_or_create(key='default', defaults={'count': 0})
BenchmarkCounter.objects.get_or_create(key='complex_operations', defaults={'count': 0})
print("Counter initialized")
EOF

echo ""
echo "Setup complete!"
echo ""
echo "To start the servers:"
echo "  Daphne:    ./scripts/start_daphne.sh 8001"
echo "  Gunicorn:  ./scripts/start_gunicorn.sh 8002 4"
echo ""
echo "To run benchmarks:"
echo "  Simple:    python benchmark/simple_benchmark.py --compare"
echo "  Locust:    python benchmark/run_benchmark.py"
echo ""
