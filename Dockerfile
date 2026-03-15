# 图纸参数提取与MSOP自动生成系统 - Docker镜像
# 使用多阶段构建优化镜像大小

# ==================== 构建阶段 ====================
FROM python:3.11-slim as builder

# 设置工作目录
WORKDIR /app

# 安装构建依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装Python依赖到用户目录
RUN pip install --user --no-cache-dir -r requirements.txt

# ==================== 运行阶段 ====================
FROM python:3.11-slim

# 设置标签信息
LABEL maintainer="MSOP Team"
LABEL description="图纸参数提取与MSOP自动生成系统"
LABEL version="1.0.0"

# 设置工作目录
WORKDIR /app

# 安装运行时系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Tesseract OCR及其语言包
    tesseract-ocr \
    tesseract-ocr-chi-sim \
    tesseract-ocr-chi-tra \
    tesseract-ocr-eng \
    # OpenCV依赖
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    # 其他工具
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# 验证Tesseract安装
RUN tesseract --version && \
    tesseract --list-langs | grep -E '(chi_sim|eng)'

# 从构建阶段复制Python包
COPY --from=builder /root/.local /root/.local

# 复制应用代码
COPY . .

# 创建必要目录并设置权限
RUN mkdir -p uploads outputs logs data && \
    chmod -R 755 uploads outputs logs data

# 设置环境变量
ENV PATH=/root/.local/bin:$PATH
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV FLASK_APP=app.py
ENV FLASK_ENV=production

# Tesseract环境变量
ENV TESSDATA_PREFIX=/usr/share/tesseract-ocr/4.00/tessdata

# 应用配置环境变量
ENV LOG_LEVEL=INFO
ENV MAX_CONTENT_LENGTH=16777216
ENV UPLOAD_FOLDER=uploads
ENV OUTPUT_FOLDER=outputs

# 暴露应用端口
EXPOSE 5000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "
import sys
try:
    from src.core.pipeline import create_pipeline
    pipeline = create_pipeline()
    print('Health check passed')
    sys.exit(0)
except Exception as e:
    print(f'Health check failed: {e}')
    sys.exit(1)
" || exit 1

# 启动命令
# 生产环境建议使用Gunicorn
CMD ["python", "-m", "flask", "run", "--host=0.0.0.0", "--port=5000"]

# 使用Gunicorn的替代启动命令（取消注释以使用）
# CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "--timeout", "300", "--access-logfile", "-", "--error-logfile", "-", "app:app"]
