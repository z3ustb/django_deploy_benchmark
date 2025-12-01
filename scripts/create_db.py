
import os
import MySQLdb
from dotenv import load_dotenv

load_dotenv()

host = os.getenv('MYSQL_HOST', '127.0.0.1')
port = int(os.getenv('MYSQL_PORT', '3306'))
user = os.getenv('MYSQL_USER', 'benchmark_user')
password = os.getenv('MYSQL_PASSWORD', 'benchmark_password')
dbname = os.getenv('MYSQL_DATABASE', 'benchmark_db')

print(f"Connecting to MySQL at {host}:{port} as {user}...")

try:
    # Connect without selecting a database
    conn = MySQLdb.connect(host=host, port=port, user=user, passwd=password)
    cursor = conn.cursor()
    
    print(f"Creating database '{dbname}' if it doesn't exist...")
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS {dbname} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    print("Database created successfully.")
    
    cursor.close()
    conn.close()
except Exception as e:
    print(f"Error creating database: {e}")
    exit(1)
