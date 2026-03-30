# Tasy 玄幻多 Agent 叙事引擎 Dockerfile

FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 设置环境变量
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8000

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 复制项目文件
COPY pyproject.toml README.md LICENSE ./
COPY app ./app
COPY ui ./ui
COPY scenarios ./scenarios
COPY app_server.py ./
COPY main.py ./

# 安装 Python 依赖
RUN pip install --no-cache-dir .

# 暴露端口
EXPOSE 8000

# 运行命令
CMD ["python", "main.py", "--ui", "--host", "0.0.0.0", "--port", "8000"]
