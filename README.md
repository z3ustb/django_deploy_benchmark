# Django Deployment Benchmark

测试对比不同 Django 部署方案的性能基准测试项目。

## 部署方案对比

| 方案 | 说明 | 特点 |
|------|------|------|
| Supervisor + Daphne | 纯 ASGI 服务器 | 原生异步支持，配置简单 |
| Supervisor + Gunicorn + Uvicorn | Gunicorn 管理 Uvicorn workers | 成熟的进程管理，多 worker 支持 |

## 测试接口类型

| 类型 | 端点 | 说明 |
|------|------|------|
| `no_db` | `/api/no-db/` | 无数据库操作，纯计算 |
| `mysql_read` | `/api/mysql/read/` | MySQL 读操作 |
| `mysql_write` | `/api/mysql/write/` | MySQL 写操作 |
| `mysql_complex` | `/api/mysql/complex/` | 复合读写操作 |
| `raw_sql` | `/api/mysql/raw/` | 原生 SQL 查询 |

## 快速开始

### 1. 环境准备

```bash
# 克隆或进入项目目录
cd django_deploy_benchmark

# 运行安装脚本
chmod +x scripts/setup.sh
./scripts/setup.sh
```

### 2. 配置环境变量

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 文件，配置数据库等信息
# 如果没有 MySQL，可以设置 USE_SQLITE=True
```

### 3. 启动服务

在不同终端中启动两种部署方案：

```bash
# 终端 1: 启动 Daphne (端口 8001)
./scripts/start_daphne.sh 8001

# 终端 2: 启动 Gunicorn + Uvicorn (端口 8002)
./scripts/start_gunicorn.sh 8002 4  # 4 个 worker
```

### 4. 运行基准测试

#### 简单测试（使用 httpx）

```bash
# 对比两种部署方案
python benchmark/simple_benchmark.py --compare

# 测试单个端点
python benchmark/simple_benchmark.py --host http://localhost:8001 --endpoint no_db

# 测试所有端点
python benchmark/simple_benchmark.py --host http://localhost:8001 --all-endpoints

# 自定义并发和请求数
python benchmark/simple_benchmark.py --compare --concurrency 100 --requests 5000
```

#### 使用 Locust 进行更详细的测试

```bash
# 运行自动化对比测试
python benchmark/run_benchmark.py \
    --daphne-port 8001 \
    --gunicorn-port 8002 \
    --users 100 \
    --duration 60s

# 或者使用 Locust Web UI
locust -f benchmark/locustfile.py --host=http://localhost:8001
# 然后访问 http://localhost:8089
```

## 项目结构

```
django_deploy_benchmark/
├── benchmark_project/          # Django 项目配置
│   ├── settings.py            # Django 设置
│   ├── urls.py                # URL 路由
│   ├── wsgi.py                # WSGI 入口
│   └── asgi.py                # ASGI 入口
├── benchmark_app/              # 测试应用
│   ├── models.py              # 数据模型
│   ├── views.py               # API 视图
│   └── urls.py                # 应用路由
├── deploy/                     # 部署配置
│   ├── supervisor/            # Supervisor 配置文件
│   │   ├── daphne.conf
│   │   ├── daphne_workers.conf
│   │   ├── gunicorn_uvicorn.conf
│   │   └── supervisord.conf
│   └── gunicorn.conf.py       # Gunicorn 配置
├── benchmark/                  # 性能测试
│   ├── locustfile.py          # Locust 测试用例
│   ├── run_benchmark.py       # 自动化测试脚本
│   ├── simple_benchmark.py    # 简单基准测试
│   └── results/               # 测试结果
├── scripts/                    # 辅助脚本
│   ├── setup.sh               # 项目安装脚本
│   ├── start_daphne.sh        # Daphne 启动脚本
│   └── start_gunicorn.sh      # Gunicorn 启动脚本
├── requirements.txt           # Python 依赖
├── manage.py                  # Django 管理命令
└── .env.example               # 环境变量模板
```

## 扩展新的接口类型

在 `benchmark_app/views.py` 中添加新的视图类：

```python
from .views import EndpointRegistry, BaseBenchmarkView

@EndpointRegistry.register("new_type")
class NewTypeView(BaseBenchmarkView):
    """新的测试接口类型"""
    endpoint_type = "new_type"
    description = "新接口类型描述"

    def get(self, request):
        # 实现 GET 逻辑
        return Response({"status": "ok"})

    def post(self, request):
        # 实现 POST 逻辑
        return Response({"status": "ok"})
```

然后在 `benchmark_app/urls.py` 中添加路由：

```python
path('new-type/', views.NewTypeView.as_view(), name='new_type'),
```

## 生产环境部署

### 使用 Supervisor

1. 复制配置文件：

```bash
# 复制 Supervisor 配置
sudo cp deploy/supervisor/*.conf /etc/supervisor/conf.d/

# 设置环境变量
export VENV_PATH=/path/to/venv
export PROJECT_DIR=/path/to/project
export LOG_DIR=/var/log/benchmark
export RUN_USER=www-data
export DAPHNE_PORT=8001
export GUNICORN_PORT=8002
export GUNICORN_WORKERS=4
```

2. 启动服务：

```bash
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start all
```

### Nginx 反向代理配置（可选）

```nginx
upstream daphne {
    server 127.0.0.1:8001;
}

upstream gunicorn {
    server 127.0.0.1:8002;
}

server {
    listen 80;
    server_name benchmark.example.com;

    location /daphne/ {
        proxy_pass http://daphne/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /gunicorn/ {
        proxy_pass http://gunicorn/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

## 测试结果示例

```
============================================================
COMPARISON SUMMARY
============================================================

No DB (GET):
----------------------------------------------------------------------
Config                           RPS    Avg(ms)    P95(ms)    P99(ms)
----------------------------------------------------------------------
Daphne                       5432.10       9.21      15.32      22.45
Gunicorn+Uvicorn             6123.45       8.17      13.21      19.88

MySQL Read:
----------------------------------------------------------------------
Config                           RPS    Avg(ms)    P95(ms)    P99(ms)
----------------------------------------------------------------------
Daphne                       2345.67      21.33      35.12      48.23
Gunicorn+Uvicorn             2567.89      19.48      32.45      45.67
```

## 注意事项

1. **数据库连接**: 确保 MySQL 连接配置正确，或使用 `USE_SQLITE=True` 进行简单测试
2. **Worker 数量**: Gunicorn worker 数量建议为 `CPU核心数 * 2 + 1`
3. **测试环境**: 生产环境测试时，确保服务器资源充足，避免资源竞争影响结果
4. **预热**: 测试前会自动进行预热请求，确保 JIT 编译和连接池初始化

## License

MIT
