"""
Benchmark API views.

Provides different types of endpoints for performance testing:
1. No DB operation - Pure computation/response
2. MySQL read operation
3. MySQL write operation
4. Extensible for future endpoint types
"""

import time
import random
import hashlib
from typing import Any

from django.db import connection
from django.db.models import F
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response

from .models import BenchmarkRecord, BenchmarkCounter


class EndpointRegistry:
    """
    Registry for benchmark endpoint types.
    Makes it easy to add new endpoint types in the future.
    """
    _endpoints: dict[str, type['BaseBenchmarkView']] = {}

    @classmethod
    def register(cls, endpoint_type: str):
        """Decorator to register an endpoint type."""
        def decorator(view_class):
            cls._endpoints[endpoint_type] = view_class
            return view_class
        return decorator

    @classmethod
    def get_all_types(cls) -> list[str]:
        """Get all registered endpoint types."""
        return list(cls._endpoints.keys())


class BaseBenchmarkView(APIView):
    """
    Base class for all benchmark endpoints.
    """
    endpoint_type: str = "base"
    description: str = "Base benchmark endpoint"

    def get_metadata(self) -> dict[str, Any]:
        """Return metadata about this endpoint."""
        return {
            "endpoint_type": self.endpoint_type,
            "description": self.description,
        }


@EndpointRegistry.register("no_db")
class NoDBView(BaseBenchmarkView):
    """
    Endpoint with no database operations.
    Tests pure Python/Django processing speed.
    """
    endpoint_type = "no_db"
    description = "No database operation - pure computation"

    def get(self, request):
        """
        Simple GET endpoint returning JSON.
        """
        return Response({
            "status": "ok",
            "type": self.endpoint_type,
            "timestamp": time.time(),
            "message": "No database operation performed",
        })

    def post(self, request):
        """
        POST endpoint with some computation.
        """
        data = request.data.get("data", "benchmark")
        iterations = min(int(request.data.get("iterations", 100)), 10000)

        # Perform some CPU work
        result = data
        for _ in range(iterations):
            result = hashlib.md5(result.encode()).hexdigest()

        return Response({
            "status": "ok",
            "type": self.endpoint_type,
            "hash": result,
            "iterations": iterations,
        })


@EndpointRegistry.register("mysql_read")
class MySQLReadView(BaseBenchmarkView):
    """
    Endpoint with MySQL read operations.
    """
    endpoint_type = "mysql_read"
    description = "MySQL read operations"

    def get(self, request):
        """
        Read records from database.
        """
        limit = min(int(request.query_params.get("limit", 10)), 100)

        records = BenchmarkRecord.objects.all()[:limit]
        data = [
            {
                "id": r.id,
                "name": r.name,
                "value": r.value,
            }
            for r in records
        ]

        return Response({
            "status": "ok",
            "type": self.endpoint_type,
            "count": len(data),
            "records": data,
        })

    def post(self, request):
        """
        Query records with filtering.
        """
        name_filter = request.data.get("name", "")
        min_value = request.data.get("min_value", 0)
        limit = min(int(request.data.get("limit", 10)), 100)

        queryset = BenchmarkRecord.objects.all()

        if name_filter:
            queryset = queryset.filter(name__icontains=name_filter)
        if min_value:
            queryset = queryset.filter(value__gte=min_value)

        records = queryset[:limit]
        data = [
            {
                "id": r.id,
                "name": r.name,
                "value": r.value,
            }
            for r in records
        ]

        return Response({
            "status": "ok",
            "type": self.endpoint_type,
            "count": len(data),
            "records": data,
        })


@EndpointRegistry.register("mysql_write")
class MySQLWriteView(BaseBenchmarkView):
    """
    Endpoint with MySQL write operations.
    """
    endpoint_type = "mysql_write"
    description = "MySQL write operations"

    def post(self, request):
        """
        Create a new record.
        """
        name = request.data.get("name", f"record_{random.randint(1000, 9999)}")
        value = request.data.get("value", random.randint(1, 1000))
        data = request.data.get("data", "")

        record = BenchmarkRecord.objects.create(
            name=name,
            value=value,
            data=data,
        )

        return Response({
            "status": "ok",
            "type": self.endpoint_type,
            "record": {
                "id": record.id,
                "name": record.name,
                "value": record.value,
            },
        }, status=status.HTTP_201_CREATED)

    def put(self, request):
        """
        Update counter atomically.
        """
        key = request.data.get("key", "default")
        increment = request.data.get("increment", 1)

        counter, created = BenchmarkCounter.objects.get_or_create(
            key=key,
            defaults={"count": increment}
        )

        if not created:
            BenchmarkCounter.objects.filter(key=key).update(
                count=F('count') + increment
            )
            counter.refresh_from_db()

        return Response({
            "status": "ok",
            "type": self.endpoint_type,
            "counter": {
                "key": counter.key,
                "count": counter.count,
            },
        })


@EndpointRegistry.register("mysql_complex")
class MySQLComplexView(BaseBenchmarkView):
    """
    Endpoint with complex MySQL operations (read + write).
    Optimized to reduce lock contention with more shards and atomic operations.
    """
    endpoint_type = "mysql_complex"
    description = "Complex MySQL operations (read + write combined)"

    # Increase shards from 10 to 100 for better distribution
    SHARD_COUNT = 100

    def post(self, request):
        """
        Perform read, compute, and write operations.
        Optimized with more shards and direct atomic updates.
        """
        # Read existing records (use random offset to reduce contention)
        offset = random.randint(0, 100)
        records = list(BenchmarkRecord.objects.all()[offset:offset + 5])

        # Create new record with unique name using random suffix
        total_value = sum(r.value for r in records) if records else 0
        unique_id = f"{int(time.time() * 1000000)}_{random.randint(10000, 99999)}"
        name = f"complex_{unique_id}"

        new_record = BenchmarkRecord.objects.create(
            name=name,
            value=total_value + random.randint(1, 100),
            data=f"Computed from {len(records)} records",
        )

        # Update counter with more shards (100 instead of 10) and atomic upsert
        shard_id = random.randint(0, self.SHARD_COUNT - 1)
        key = f"complex_ops_v2_{shard_id}"

        # Use raw SQL for atomic upsert to avoid race conditions
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO benchmark_counter (`key`, `count`)
                VALUES (%s, 1)
                ON DUPLICATE KEY UPDATE `count` = `count` + 1
                """,
                [key]
            )

        return Response({
            "status": "ok",
            "type": self.endpoint_type,
            "read_count": len(records),
            "new_record": {
                "id": new_record.id,
                "name": new_record.name,
                "value": new_record.value,
            },
        }, status=status.HTTP_201_CREATED)


@EndpointRegistry.register("raw_sql")
class RawSQLView(BaseBenchmarkView):
    """
    Endpoint using raw SQL queries.
    Tests direct database connection performance.
    """
    endpoint_type = "raw_sql"
    description = "Raw SQL queries (bypassing ORM)"

    def get(self, request):
        """
        Execute raw SQL query.
        """
        limit = min(int(request.query_params.get("limit", 10)), 100)

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, name, value FROM benchmark_record ORDER BY id DESC LIMIT %s",
                [limit]
            )
            rows = cursor.fetchall()

        records = [
            {"id": row[0], "name": row[1], "value": row[2]}
            for row in rows
        ]

        return Response({
            "status": "ok",
            "type": self.endpoint_type,
            "count": len(records),
            "records": records,
        })


@EndpointRegistry.register("large_payload")
class LargePayloadView(BaseBenchmarkView):
    """
    Endpoint for testing large payload handling.
    """
    endpoint_type = "large_payload"
    description = "Large payload transfer"

    def get(self, request):
        """
        Return a large response.
        """
        size_kb = min(int(request.query_params.get("size_kb", 100)), 10240)  # Max 10MB
        data = "x" * (size_kb * 1024)
        
        return Response({
            "status": "ok",
            "type": self.endpoint_type,
            "size_kb": size_kb,
            "data": data,
        })

    def post(self, request):
        """
        Accept a large request body.
        """
        data = request.data.get("data", "")
        size_bytes = len(data)
        
        return Response({
            "status": "ok",
            "type": self.endpoint_type,
            "received_bytes": size_bytes,
            "message": f"Received {size_bytes} bytes",
        })


class HealthCheckView(APIView):
    """
    Health check endpoint.
    """
    def get(self, request):
        """Check service health."""
        db_status = "ok"
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception as e:
            db_status = f"error: {str(e)}"

        return Response({
            "status": "healthy",
            "database": db_status,
            "timestamp": time.time(),
        })


class EndpointInfoView(APIView):
    """
    Returns information about all available benchmark endpoints.
    """
    def get(self, request):
        """Get all endpoint types."""
        return Response({
            "available_endpoints": EndpointRegistry.get_all_types(),
            "description": "Use these endpoint types for benchmarking",
        })
