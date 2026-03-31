# 项目导览

如果想在 3 到 5 分钟内快速理解仓库，可以按这个顺序看：

1. [README](../README.md)
2. [运行截图](#运行截图)
3. 核心代码：
   - `app/orchestrator.py`
   - `app/models.py`
   - `app/llm_client.py`
   - `app/web.py`

## 这个仓库重点展示什么

这个项目不是一次性 prompt 生成小说的 demo，而是一个有持续状态的 multi-agent 叙事系统原型。

它重点展示的是：

- 多 Agent 的职责拆分
- rules / llm 双引擎设计
- 持续世界状态、记忆、关系和事件流
- 结构化产物落盘
- Web 控制台与后端编排联动
- 可验证、可演示、可回放的 AI 应用工程实现

## 2026-03-31 本地验证结果

当前仓库在 2026-03-31 做了下面这些验证：

- 测试命令：`python -m pytest tests`
- 测试结果：`73 passed`
- 样例运行命令：`python main.py --engine rules --turns 10 --output data/demo_run --no-progress`
- 样例运行结果：`54` 条事件、`2` 份摘要、`1` 章草稿
- Web 页面检查：首页、创作页、观察页均可正常加载
- 浏览器运行检查：截图时未捕获前端 `console error` / `pageerror`

## 运行截图

下面三张图来自本地运行中的真实页面，而不是静态设计稿。

### 首页

![首页运行图](./screenshots/home-local.png)

### 创作页

![创作页运行图](./screenshots/studio-local.png)

### 观察页

![观察页运行图](./screenshots/observatory-local.png)

## 为什么截图不是 Docker 容器页面

仓库本身包含：

- `Dockerfile`
- `docker-compose.yml`
- `render.yaml`

也就是说，这个仓库本身已经包含容器化和部署入口。

但在本次验证环境里，Docker 构建阶段拉取 `python:3.11-slim` 时遇到了外部网络访问失败，无法从 Docker Hub 拉下基础镜像。因此文档里保留的是本地 Python 运行截图，而不是 Docker 容器截图。

这不是项目代码失败，而是镜像拉取阶段的网络限制。仓库仍然保留了 Docker 入口文件，网络条件正常时可以直接按 Docker 路径验证。

## 值得继续深挖的问题

- 为什么要拆成多 Agent，而不是单 Agent
- 为什么保留 rules 模式
- 如何处理 LLM 输出不稳定和 JSON 结构化失败
- 为什么当前用文件产物，而不是数据库
- 如果继续做下去，如何增加评估体系和实验面板

## 快速复现

### 跑测试

```bash
python -m pytest tests
```

### 跑一轮规则样例

```bash
python main.py --engine rules --turns 10 --output data/demo_run
```

### 启动 Web UI

```bash
python main.py --ui
```

### 尝试 Docker

```bash
docker compose up -d --build
```

如果外部网络允许正常拉取基础镜像，Docker 路径应该可以直接工作。
