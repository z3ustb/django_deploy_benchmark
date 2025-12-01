"""
Locust load testing configuration for Django deployment benchmark.

Usage:
    # Run against Daphne
    locust -f benchmark/locustfile.py --host=http://localhost:8001

    # Run against Gunicorn+Uvicorn
    locust -f benchmark/locustfile.py --host=http://localhost:8002

    # Run headless with specific parameters
    locust -f benchmark/locustfile.py --host=http://localhost:8001 \
           --headless -u 100 -r 10 -t 60s

    # Run with custom endpoint types
    ENDPOINT_TYPES=no_db,mysql_read locust -f benchmark/locustfile.py
"""

import os
import random
from locust import HttpUser, task, between, events
from locust.runners import MasterRunner


# Configuration via environment variables
ENDPOINT_TYPES = os.getenv('ENDPOINT_TYPES', 'no_db,mysql_read,mysql_write,mysql_complex,raw_sql').split(',')


class BenchmarkUser(HttpUser):
    """
    Simulated user for benchmark testing.
    """
    # Wait time between requests (seconds)
    wait_time = between(0.1, 0.5)

    def on_start(self):
        """Called when a simulated user starts."""
        # Verify service is healthy
        response = self.client.get('/api/health/')
        if response.status_code != 200:
            print(f"Warning: Health check failed with status {response.status_code}")

    @task(10)
    def no_db_get(self):
        """Test no-DB GET endpoint."""
        if 'no_db' not in ENDPOINT_TYPES:
            return
        self.client.get('/api/no-db/', name='/api/no-db/ [GET]')

    @task(5)
    def no_db_post(self):
        """Test no-DB POST endpoint with computation."""
        if 'no_db' not in ENDPOINT_TYPES:
            return
        self.client.post(
            '/api/no-db/',
            json={
                'data': f'benchmark_{random.randint(1, 1000)}',
                'iterations': 50
            },
            name='/api/no-db/ [POST]'
        )

    @task(8)
    def mysql_read_get(self):
        """Test MySQL read GET endpoint."""
        if 'mysql_read' not in ENDPOINT_TYPES:
            return
        limit = random.choice([5, 10, 20])
        self.client.get(
            f'/api/mysql/read/?limit={limit}',
            name='/api/mysql/read/ [GET]'
        )

    @task(4)
    def mysql_read_post(self):
        """Test MySQL read POST endpoint with filtering."""
        if 'mysql_read' not in ENDPOINT_TYPES:
            return
        self.client.post(
            '/api/mysql/read/',
            json={
                'name': 'record',
                'min_value': random.randint(0, 500),
                'limit': 10
            },
            name='/api/mysql/read/ [POST]'
        )

    @task(3)
    def mysql_write_post(self):
        """Test MySQL write POST endpoint."""
        if 'mysql_write' not in ENDPOINT_TYPES:
            return
        self.client.post(
            '/api/mysql/write/',
            json={
                'name': f'locust_record_{random.randint(1, 100000)}',
                'value': random.randint(1, 1000),
                'data': 'Benchmark test data'
            },
            name='/api/mysql/write/ [POST]'
        )

    @task(2)
    def mysql_write_put(self):
        """Test MySQL atomic counter update."""
        if 'mysql_write' not in ENDPOINT_TYPES:
            return
        self.client.put(
            '/api/mysql/write/',
            json={
                'key': f'counter_{random.randint(1, 10)}',
                'increment': 1
            },
            name='/api/mysql/write/ [PUT]'
        )

    @task(2)
    def mysql_complex(self):
        """Test complex MySQL operations."""
        if 'mysql_complex' not in ENDPOINT_TYPES:
            return
        self.client.post(
            '/api/mysql/complex/',
            json={},
            name='/api/mysql/complex/ [POST]'
        )

    @task(5)
    def raw_sql_get(self):
        """Test raw SQL query endpoint."""
        if 'raw_sql' not in ENDPOINT_TYPES:
            return
        limit = random.choice([5, 10, 20])
        self.client.get(
            f'/api/mysql/raw/?limit={limit}',
            name='/api/mysql/raw/ [GET]'
        )


class NoDBUser(HttpUser):
    """
    User that only tests no-DB endpoints (for pure performance testing).
    """
    wait_time = between(0.01, 0.1)

    @task
    def no_db_get(self):
        """Test no-DB GET endpoint."""
        self.client.get('/api/no-db/')


class MySQLReadUser(HttpUser):
    """
    User that only tests MySQL read endpoints.
    """
    wait_time = between(0.1, 0.3)

    @task
    def mysql_read_get(self):
        """Test MySQL read GET endpoint."""
        self.client.get('/api/mysql/read/?limit=10')


class MySQLWriteUser(HttpUser):
    """
    User that only tests MySQL write endpoints.
    """
    wait_time = between(0.1, 0.5)

    @task
    def mysql_write_post(self):
        """Test MySQL write POST endpoint."""
        self.client.post(
            '/api/mysql/write/',
            json={
                'name': f'write_test_{random.randint(1, 100000)}',
                'value': random.randint(1, 1000),
            }
        )


# Event hooks for reporting
@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    """Called when test starts."""
    print(f"\n{'='*60}")
    print(f"Starting benchmark test against: {environment.host}")
    print(f"Active endpoint types: {ENDPOINT_TYPES}")
    print(f"{'='*60}\n")


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """Called when test stops."""
    print(f"\n{'='*60}")
    print("Benchmark test completed!")
    print(f"{'='*60}\n")
