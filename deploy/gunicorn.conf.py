"""
Gunicorn configuration file for benchmark project.
Use: gunicorn -c deploy/gunicorn.conf.py benchmark_project.asgi:application
"""

import multiprocessing
import os

# Server socket
bind = os.getenv('GUNICORN_BIND', '0.0.0.0:8000')
backlog = 2048

# Worker processes
# Recommended: 2-4 x $(NUM_CORES) for I/O bound applications
workers = int(os.getenv('GUNICORN_WORKERS', multiprocessing.cpu_count() * 2 + 1))
worker_class = 'uvicorn.workers.UvicornWorker'
worker_connections = 1000
threads = 1  # Not used with async workers

# Timeouts
timeout = 120
graceful_timeout = 30
keepalive = 5

# Request limits
max_requests = 10000
max_requests_jitter = 1000
limit_request_line = 4094
limit_request_fields = 100
limit_request_field_size = 8190

# Server mechanics
daemon = False
pidfile = None
umask = 0
user = None
group = None
tmp_upload_dir = None

# Logging
errorlog = os.getenv('GUNICORN_ERROR_LOG', '-')
accesslog = os.getenv('GUNICORN_ACCESS_LOG', '-')
loglevel = os.getenv('GUNICORN_LOG_LEVEL', 'info')
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s'

# Process naming
proc_name = 'benchmark_gunicorn'

# SSL (uncomment if needed)
# keyfile = '/path/to/keyfile'
# certfile = '/path/to/certfile'

# Hooks
def on_starting(server):
    """Called just before the master process is initialized."""
    pass

def on_reload(server):
    """Called to recycle workers during a reload via SIGHUP."""
    pass

def when_ready(server):
    """Called just after the server is started."""
    pass

def pre_fork(server, worker):
    """Called just before a worker is forked."""
    pass

def post_fork(server, worker):
    """Called just after a worker has been forked."""
    pass

def post_worker_init(worker):
    """Called just after a worker has initialized the application."""
    pass

def worker_exit(server, worker):
    """Called just after a worker has been exited."""
    pass
