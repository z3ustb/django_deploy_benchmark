"""
URL configuration for benchmark_project.
"""

from django.urls import path, include

urlpatterns = [
    path('api/', include('benchmark_app.urls')),
]
