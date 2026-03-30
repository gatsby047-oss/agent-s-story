# Tasy Reviewer Guide

这份文档是给第一次看仓库的面试官或技术审阅者准备的。

如果你只有 3 到 5 分钟，推荐按这个顺序看：

1. [README](../README.md)
2. [面试讲稿](./interview-notes.md)
3. [运行截图](#运行截图)
4. 核心代码：
   - `app/orchestrator.py`
   - `app/models.py`
   - `app/llm_client.py`
   - `app/web.py`

## 这个仓库重点想展示什么

Tasy 不是一次性 prompt 生成小说的 demo，而是一个有持续状态的 multi-agent 叙事系统原型。

它重点展示的是：

- 多 Agent 的职责拆分
- rules / llm 双引擎设计
- 持续世界状态、记忆、关系和事件流
- 结构化产物落盘
- Web 控制台与后端编排联动
- 可验证、可演示、可回放的 AI 应用工程实现

## 2026-03-31 本地验证结果

本次 GitHub 审阅版本在导出前做了下面这些验证：

- 测试命令：`python -m pytest tests`
- 测试结果：`73 passed`
- 样例运行命令：`python main.py --engine rules --turns 10 --output data/reviewer_demo --no-progress`
- 样例运行结果：`54` 条事件、`2` 份摘要、`1` 章草稿
- Web 页面检查：首页、创作页、观察页均可正常加载
- 浏览器运行检查：截图时未捕获前端 console error / pageerror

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

也就是说，这份项目本来就带了容器化和部署入口。

但在当前这台导出机器上，Docker 构建阶段拉取 `python:3.11-slim` 时遇到了外部网络访问失败，无法从 Docker Hub 拉下基础镜像。因此这次提交到 GitHub 的审阅截图，采用的是本地 Python 运行版本，而不是 Docker 容器版本。

这不是项目代码失败，而是导出环境的网络限制。为了保证仓库里放的是“真实可运行截图”而不是空口说明，我保留了本地运行图，并把 Docker 入口文件一并保留给后续审阅者自行验证。

## 推荐追问方向

如果你是技术面试官，最值得追问的点是：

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
