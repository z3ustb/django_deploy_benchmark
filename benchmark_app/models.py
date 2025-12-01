"""
Models for benchmark testing.
"""

from django.db import models


class BenchmarkRecord(models.Model):
    """
    Model for testing database read/write operations.
    """
    name = models.CharField(max_length=255, db_index=True)
    value = models.IntegerField(default=0)
    data = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'benchmark_record'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name}: {self.value}"


class BenchmarkCounter(models.Model):
    """
    Model for testing atomic operations.
    """
    key = models.CharField(max_length=100, unique=True)
    count = models.BigIntegerField(default=0)

    class Meta:
        db_table = 'benchmark_counter'

    def __str__(self):
        return f"{self.key}: {self.count}"
