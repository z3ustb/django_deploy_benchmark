"""
URL routing for benchmark app.
"""

from django.urls import path
from . import views

urlpatterns = [
    # Health check
    path('health/', views.HealthCheckView.as_view(), name='health'),

    # Endpoint info
    path('endpoints/', views.EndpointInfoView.as_view(), name='endpoints'),

    # No DB operations
    path('no-db/', views.NoDBView.as_view(), name='no_db'),

    # MySQL read operations
    path('mysql/read/', views.MySQLReadView.as_view(), name='mysql_read'),

    # MySQL write operations
    path('mysql/write/', views.MySQLWriteView.as_view(), name='mysql_write'),

    # Complex MySQL operations
    path('mysql/complex/', views.MySQLComplexView.as_view(), name='mysql_complex'),

    # Raw SQL operations
    path('mysql/raw/', views.RawSQLView.as_view(), name='raw_sql'),

    # Large payload
    path('large-payload/', views.LargePayloadView.as_view(), name='large_payload'),
]
