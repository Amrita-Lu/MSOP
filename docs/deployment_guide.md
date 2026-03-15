# 图纸参数提取与MSOP自动生成系统 - 部署指南

## 目录
1. [部署概述](#部署概述)
2. [环境要求](#环境要求)
3. [本地部署](#本地部署)
4. [Docker部署](#docker部署)
5. [生产环境部署](#生产环境部署)
6. [配置说明](#配置说明)
7. [监控与日志](#监控与日志)
8. [故障排除](#故障排除)

---

## 部署概述

### 部署方式
系统支持以下部署方式：
- **本地部署**: 直接在服务器上运行Python应用
- **Docker部署**: 使用容器化部署
- **Docker Compose部署**: 多服务编排部署
- **Kubernetes部署**: 云原生部署（高级）

### 系统架构
```
┌─────────────────────────────────────────────────────────┐
│                      用户访问层                           │
│                   (Web浏览器/API客户端)                   │
└─────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                      应用服务层                           │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐  │
│  │   Web服务    │  │  API服务    │  │  批量处理服务    │  │
│  │  (Flask)    │  │  (RESTful)  │  │  (Celery)       │  │
│  └─────────────┘  └─────────────┘  └─────────────────┘  │
└─────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                      核心处理层                           │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐  │
│  │ 图像预处理   │  │  OCR引擎    │  │  参数解析器      │  │
│  │ (OpenCV)    │  │ (Tesseract) │  │  (Regex/ML)     │  │
│  └─────────────┘  └─────────────┘  └─────────────────┘  │
│  ┌─────────────┐                                        │
│  │ MSOP生成器   │                                        │
│  │(python-docx)│                                        │
│  └─────────────┘                                        │
└─────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                      数据存储层                           │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐  │
│  │  上传文件    │  │  输出文档    │  │   日志文件       │  │
│  │  (uploads)  │  │  (outputs)  │  │   (logs)        │  │
│  └─────────────┘  └─────────────┘  └─────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

---

## 环境要求

### 硬件要求

| 环境类型 | CPU | 内存 | 磁盘 | 网络 |
|---------|-----|------|------|------|
| 开发环境 | 2核+ | 4GB+ | 20GB+ | 10Mbps |
| 测试环境 | 4核+ | 8GB+ | 50GB+ | 100Mbps |
| 生产环境 | 8核+ | 16GB+ | 100GB+ | 1Gbps |

### 软件要求

- **操作系统**: 
  - Windows Server 2019/2022
  - Ubuntu 20.04/22.04 LTS
  - CentOS 7/8
  - macOS 12+

- **Python**: 3.8 - 3.11

- **依赖软件**:
  - Tesseract OCR 4.1+
  - OpenCV 4.8+
  - Nginx (生产环境推荐)

---

## 本地部署

### 1. 系统准备

#### Ubuntu/Debian
```bash
# 更新系统
sudo apt-get update
sudo apt-get upgrade -y

# 安装系统依赖
sudo apt-get install -y \
    python3-pip \
    python3-venv \
    tesseract-ocr \
    tesseract-ocr-chi-sim \
    tesseract-ocr-eng \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1

# 验证Tesseract安装
tesseract --version
```

#### CentOS/RHEL
```bash
# 安装EPEL仓库
sudo yum install -y epel-release

# 安装系统依赖
sudo yum install -y \
    python3-pip \
    python3-venv \
    tesseract \
    tesseract-langpack-chi_sim \
    tesseract-langpack-eng \
    mesa-libGL \
    glib2

# 验证安装
tesseract --version
```

#### Windows Server
1. 下载并安装Python 3.8+：
   ```powershell
   # 使用Chocolatey安装
   choco install python
   ```

2. 下载并安装Tesseract：
   - 下载地址：https://github.com/UB-Mannheim/tesseract/wiki
   - 安装中文语言包到 `C:\Program Files\Tesseract-OCR\tessdata`

3. 添加环境变量：
   ```powershell
   [Environment]::SetEnvironmentVariable("Path", $env:Path + ";C:\Program Files\Tesseract-OCR", "Machine")
   ```

### 2. 应用部署

```bash
# 创建应用目录
sudo mkdir -p /opt/msop
cd /opt/msop

# 克隆代码（或使用FTP/SCP上传）
git clone <repository-url> .
# 或解压代码包
# tar -xzf msop-v1.0.0.tar.gz

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install --upgrade pip
pip install -r requirements.txt

# 创建必要目录
mkdir -p uploads outputs logs data

# 配置文件
cp config/config.yaml.example config/config.yaml
# 编辑config.yaml进行配置
nano config/config.yaml
```

### 3. 配置系统服务

#### 使用Systemd (Linux)

创建服务文件 `/etc/systemd/system/msop.service`：

```ini
[Unit]
Description=MSOP Drawing Processing Service
After=network.target

[Service]
Type=simple
User=msop
Group=msop
WorkingDirectory=/opt/msop
Environment="PATH=/opt/msop/venv/bin"
Environment="PYTHONPATH=/opt/msop"
Environment="FLASK_ENV=production"
Environment="FLASK_APP=app.py"
ExecStart=/opt/msop/venv/bin/python -m flask run --host=0.0.0.0 --port=5000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

启用并启动服务：
```bash
# 创建用户
sudo useradd -r -s /bin/false msop
sudo chown -R msop:msop /opt/msop

# 重载systemd
sudo systemctl daemon-reload

# 启用服务
sudo systemctl enable msop

# 启动服务
sudo systemctl start msop

# 查看状态
sudo systemctl status msop

# 查看日志
sudo journalctl -u msop -f
```

#### 使用Windows Service

```powershell
# 使用NSSM创建Windows服务
# 下载NSSM: https://nssm.cc/download

nssm install MSOP
# 在GUI中配置：
# Path: C:\opt\msop\venv\Scripts\python.exe
# Startup directory: C:\opt\msop
# Arguments: -m flask run --host=0.0.0.0 --port=5000

nssm start MSOP
```

---

## Docker部署

### 1. 构建Docker镜像

创建 `Dockerfile`：

```dockerfile
# 使用Python 3.11 slim基础镜像
FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    tesseract-ocr-chi-sim \
    tesseract-ocr-eng \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装Python依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 创建必要目录
RUN mkdir -p uploads outputs logs data

# 设置环境变量
ENV PYTHONPATH=/app
ENV FLASK_APP=app.py
ENV FLASK_ENV=production

# 暴露端口
EXPOSE 5000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:5000/health')" || exit 1

# 启动命令
CMD ["python", "-m", "flask", "run", "--host=0.0.0.0", "--port=5000"]
```

构建镜像：
```bash
# 构建镜像
docker build -t msop:latest .

# 查看镜像
docker images msop

# 运行容器
docker run -d \
    --name msop \
    -p 5000:5000 \
    -v $(pwd)/uploads:/app/uploads \
    -v $(pwd)/outputs:/app/outputs \
    -v $(pwd)/logs:/app/logs \
    -v $(pwd)/config:/app/config \
    msop:latest

# 查看容器状态
docker ps

# 查看日志
docker logs -f msop
```

### 2. 多阶段构建（优化镜像大小）

```dockerfile
# 构建阶段
FROM python:3.11-slim as builder

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt

# 运行阶段
FROM python:3.11-slim

WORKDIR /app

# 安装运行时依赖
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    tesseract-ocr-chi-sim \
    tesseract-ocr-eng \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    && rm -rf /var/lib/apt/lists/*

# 从构建阶段复制Python包
COPY --from=builder /root/.local /root/.local

# 复制应用代码
COPY . .

# 创建必要目录
RUN mkdir -p uploads outputs logs data

# 设置环境变量
ENV PATH=/root/.local/bin:$PATH
ENV PYTHONPATH=/app
ENV FLASK_APP=app.py
ENV FLASK_ENV=production

EXPOSE 5000

CMD ["python", "-m", "flask", "run", "--host=0.0.0.0", "--port=5000"]
```

---

## Docker Compose部署

### 1. 创建docker-compose.yml

```yaml
version: '3.8'

services:
  # 主应用服务
  msop:
    build:
      context: .
      dockerfile: Dockerfile
    image: msop:latest
    container_name: msop-app
    restart: unless-stopped
    ports:
      - "5000:5000"
    volumes:
      - ./uploads:/app/uploads
      - ./outputs:/app/outputs
      - ./logs:/app/logs
      - ./config:/app/config:ro
      - ./data:/app/data
    environment:
      - FLASK_ENV=production
      - FLASK_APP=app.py
      - PYTHONPATH=/app
      - LOG_LEVEL=INFO
    networks:
      - msop-network
    healthcheck:
      test: ["CMD", "python", "-c", "import requests; requests.get('http://localhost:5000/health')"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s

  # Nginx反向代理（可选）
  nginx:
    image: nginx:alpine
    container_name: msop-nginx
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./nginx/ssl:/etc/nginx/ssl:ro
      - ./uploads:/var/www/uploads:ro
      - ./outputs:/var/www/outputs:ro
    depends_on:
      - msop
    networks:
      - msop-network

  # Redis缓存（可选，用于任务队列）
  redis:
    image: redis:7-alpine
    container_name: msop-redis
    restart: unless-stopped
    volumes:
      - redis-data:/data
    networks:
      - msop-network

  # 监控（可选）
  prometheus:
    image: prom/prometheus:latest
    container_name: msop-prometheus
    restart: unless-stopped
    ports:
      - "9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    networks:
      - msop-network

  grafana:
    image: grafana/grafana:latest
    container_name: msop-grafana
    restart: unless-stopped
    ports:
      - "3000:3000"
    volumes:
      - grafana-data:/var/lib/grafana
      - ./monitoring/grafana/dashboards:/etc/grafana/provisioning/dashboards:ro
      - ./monitoring/grafana/datasources:/etc/grafana/provisioning/datasources:ro
    networks:
      - msop-network

networks:
  msop-network:
    driver: bridge

volumes:
  redis-data:
  prometheus-data:
  grafana-data:
```

### 2. Nginx配置

创建 `nginx/nginx.conf`：

```nginx
events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    # 日志格式
    log_format main '$remote_addr - $remote_user [$time_local] "$request" '
                    '$status $body_bytes_sent "$http_referer" '
                    '"$http_user_agent" "$http_x_forwarded_for"';

    access_log /var/log/nginx/access.log main;
    error_log /var/log/nginx/error.log warn;

    # 性能优化
    sendfile on;
    tcp_nopush on;
    tcp_nodelay on;
    keepalive_timeout 65;
    types_hash_max_size 2048;

    # Gzip压缩
    gzip on;
    gzip_vary on;
    gzip_proxied any;
    gzip_comp_level 6;
    gzip_types text/plain text/css text/xml application/json application/javascript application/rss+xml application/atom+xml image/svg+xml;

    # 上传文件大小限制
    client_max_body_size 50M;

    upstream msop {
        server msop:5000;
    }

    server {
        listen 80;
        server_name localhost;

        # 静态文件
        location /static/ {
            alias /var/www/static/;
            expires 1d;
            add_header Cache-Control "public, immutable";
        }

        # 上传文件
        location /uploads/ {
            alias /var/www/uploads/;
            internal;
        }

        # 输出文件
        location /outputs/ {
            alias /var/www/outputs/;
            internal;
        }

        # 代理到Flask应用
        location / {
            proxy_pass http://msop;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection 'upgrade';
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_cache_bypass $http_upgrade;
            proxy_read_timeout 300s;
            proxy_connect_timeout 75s;
        }

        # 健康检查
        location /health {
            access_log off;
            proxy_pass http://msop/health;
        }
    }
}
```

### 3. 部署命令

```bash
# 启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f msop

# 停止服务
docker-compose down

# 停止并删除数据卷
docker-compose down -v

# 重新构建
docker-compose up -d --build

# 扩展服务实例
docker-compose up -d --scale msop=3
```

---

## 生产环境部署

### 1. 安全加固

#### 防火墙配置
```bash
# Ubuntu/Debian (UFW)
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp      # SSH
sudo ufw allow 80/tcp      # HTTP
sudo ufw allow 443/tcp     # HTTPS
sudo ufw enable

# CentOS/RHEL (Firewalld)
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --permanent --add-service=https
sudo firewall-cmd --reload
```

#### SSL/TLS配置
使用Let's Encrypt免费证书：
```bash
# 安装Certbot
sudo apt-get install certbot python3-certbot-nginx

# 获取证书
sudo certbot --nginx -d your-domain.com

# 自动续期
sudo certbot renew --dry-run
```

### 2. 性能优化

#### Gunicorn配置
创建 `gunicorn.conf.py`：

```python
import multiprocessing

# 工作进程数
workers = multiprocessing.cpu_count() * 2 + 1

# 工作模式
worker_class = "sync"

# 绑定地址
bind = "0.0.0.0:5000"

# 超时时间
timeout = 300
keepalive = 5

# 日志配置
accesslog = "/app/logs/gunicorn-access.log"
errorlog = "/app/logs/gunicorn-error.log"
loglevel = "info"

# 进程名称
proc_name = "msop"

# 预加载应用
preload_app = True

# 最大请求数（防止内存泄漏）
max_requests = 1000
max_requests_jitter = 50
```

修改Dockerfile使用Gunicorn：
```dockerfile
CMD ["gunicorn", "-c", "gunicorn.conf.py", "app:app"]
```

### 3. 备份策略

```bash
#!/bin/bash
# backup.sh

BACKUP_DIR="/backup/msop"
DATE=$(date +%Y%m%d_%H%M%S)

# 创建备份目录
mkdir -p $BACKUP_DIR

# 备份配置文件
tar -czf $BACKUP_DIR/config_$DATE.tar.gz config/

# 备份数据
tar -czf $BACKUP_DIR/data_$DATE.tar.gz data/

# 备份上传文件
tar -czf $BACKUP_DIR/uploads_$DATE.tar.gz uploads/

# 保留最近30天的备份
find $BACKUP_DIR -name "*.tar.gz" -mtime +30 -delete

echo "Backup completed: $DATE"
```

添加到crontab：
```bash
# 每天凌晨2点执行备份
0 2 * * * /opt/msop/backup.sh >> /var/log/msop-backup.log 2>&1
```

---

## 配置说明

### 环境变量

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `FLASK_ENV` | Flask环境 | `production` |
| `FLASK_APP` | Flask应用入口 | `app.py` |
| `FLASK_DEBUG` | 调试模式 | `False` |
| `LOG_LEVEL` | 日志级别 | `INFO` |
| `TESSDATA_PREFIX` | Tesseract数据路径 | `/usr/share/tesseract-ocr/4.00/tessdata` |
| `MAX_CONTENT_LENGTH` | 最大上传大小 | `16777216` (16MB) |
| `UPLOAD_FOLDER` | 上传文件夹 | `uploads` |
| `OUTPUT_FOLDER` | 输出文件夹 | `outputs` |

### 配置文件

`config/config.yaml`：

```yaml
# 应用程序配置
app:
  name: "图纸参数提取与MSOP自动生成系统"
  version: "1.0.0"
  debug: false

# Tesseract OCR配置
tesseract:
  path: "/usr/bin/tesseract"
  lang: "chi_sim+eng"
  config: "--psm 6"

# 文件上传配置
upload:
  folder: "uploads"
  max_size: 16777216
  allowed_extensions:
    - ".jpg"
    - ".jpeg"
    - ".png"
    - ".bmp"
    - ".tiff"

# 输出配置
output:
  folder: "outputs"
  default_format: "docx"
  temp_file_ttl: 24

# 图像处理配置
image:
  max_width: 4096
  max_height: 4096
  quality: 95
  enhancement: true

# 日志配置
logging:
  level: "INFO"
  file: "logs/app.log"
  max_size: 10
  backup_count: 5
  console: true
```

---

## 监控与日志

### 1. 日志管理

```bash
# 查看应用日志
tail -f /opt/msop/logs/app.log

# 查看Nginx日志
tail -f /var/log/nginx/access.log
tail -f /var/log/nginx/error.log

# 查看系统日志
journalctl -u msop -f
```

### 2. 健康检查

添加健康检查端点到 `app.py`：

```python
@app.route('/health')
def health_check():
    return {
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0'
    }
```

### 3. 监控指标

使用Prometheus + Grafana监控：
- 请求响应时间
- 处理成功率
- 系统资源使用率
- OCR识别准确率

---

## 故障排除

### 常见问题

#### 1. 容器无法启动
```bash
# 查看容器日志
docker logs msop

# 检查端口占用
sudo netstat -tlnp | grep 5000

# 检查文件权限
ls -la /opt/msop
```

#### 2. OCR识别失败
```bash
# 检查Tesseract安装
tesseract --version

# 检查语言包
ls -la /usr/share/tesseract-ocr/4.00/tessdata/

# 测试OCR
tesseract test.png output -l chi_sim+eng
```

#### 3. 内存不足
```bash
# 查看内存使用
free -h

# 查看容器内存限制
docker stats msop

# 调整Docker内存限制
docker run -m 4g --memory-swap 4g msop:latest
```

#### 4. 权限问题
```bash
# 修复文件权限
sudo chown -R 1000:1000 /opt/msop/uploads
sudo chown -R 1000:1000 /opt/msop/outputs
sudo chown -R 1000:1000 /opt/msop/logs

# SELinux (CentOS/RHEL)
sudo setenforce 0
# 或
sudo chcon -Rt svirt_sandbox_file_t /opt/msop
```

### 调试命令

```bash
# 进入容器调试
docker exec -it msop /bin/bash

# 查看Python环境
docker exec msop python --version
docker exec msop pip list

# 测试应用
docker exec msop python -c "from src.core.pipeline import create_pipeline; print('OK')"

# 网络测试
docker exec msop curl http://localhost:5000/health
```

---

## 升级指南

### 应用升级

```bash
# 1. 备份数据
cp -r /opt/msop /opt/msop-backup-$(date +%Y%m%d)

# 2. 拉取新版本
cd /opt/msop
git pull origin main

# 3. 更新依赖
source venv/bin/activate
pip install -r requirements.txt --upgrade

# 4. 重启服务
sudo systemctl restart msop

# 5. 验证升级
curl http://localhost:5000/health
```

### 数据库迁移（如有）

```bash
# 执行迁移脚本
python migrate.py upgrade
```

---

## 附录

### 端口说明

| 端口 | 服务 | 说明 |
|------|------|------|
| 5000 | Flask应用 | 主应用服务 |
| 80 | Nginx | HTTP服务 |
| 443 | Nginx | HTTPS服务 |
| 9090 | Prometheus | 监控服务 |
| 3000 | Grafana | 可视化面板 |

### 目录结构

```
/opt/msop/
├── app.py                 # 应用入口
├── requirements.txt       # Python依赖
├── config/               # 配置文件
│   └── config.yaml
├── src/                  # 源代码
│   ├── core/            # 核心模块
│   ├── services/        # 服务模块
│   └── utils/           # 工具模块
├── uploads/             # 上传文件
├── outputs/             # 输出文档
├── logs/                # 日志文件
├── data/                # 数据文件
├── tests/               # 测试代码
├── docs/                # 文档
├── nginx/               # Nginx配置
├── monitoring/          # 监控配置
└── Dockerfile           # Docker构建文件
```

### 相关链接

- [用户手册](./user_manual.md)
- [API文档](./api_documentation.md)
- [Tesseract文档](https://github.com/tesseract-ocr/tesseract/wiki)
- [Flask文档](https://flask.palletsprojects.com/)
- [Docker文档](https://docs.docker.com/)
