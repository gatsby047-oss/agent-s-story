# 玄幻多 Agent 叙事引擎

<p align="center">
  <img src="docs/logo.svg" alt="Project Logo" width="108" />
</p>

<p align="center">
  <strong>一个本地可运行、可观测、可回放的状态化 Multi-Agent 叙事实验系统</strong><br />
  用角色 Agent、导演 Agent、世界裁定和结构化产物，把“写故事”做成持续状态系统，而不是一次性 prompt demo。<br />
  当前版本是迈向多 Agent 互动式小说创作系统的一次雏形验证：先用玄幻题材测试角色状态、关系演化与多回合剧情推进，后续可扩展到更多题材与类型。
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.11%2B-3776AB" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/backend-FastAPI-009688" alt="FastAPI" />
  <img src="https://img.shields.io/badge/engine-rules%20%2B%20llm-7A4E2D" alt="Rules and LLM" />
  <img src="https://img.shields.io/badge/tests-73%20passing-2E7D32" alt="73 tests passing" />
  <img src="https://img.shields.io/badge/reviewer-ready-C58B45" alt="Reviewer ready" />
</p>

> 面试官快速判断：这个项目重点展示的是“持续世界状态 + 多 Agent 分工 + rules/llm 双引擎 + Web 控制台 + 结构化落盘”，而不是文案生成演示。

## 审阅入口

- [3 分钟审阅指南](./docs/reviewer-guide.md)
- [观察页运行截图](./docs/screenshots/observatory-local.png)
- 核心代码：[orchestrator](./app/orchestrator.py)、[models](./app/models.py)、[llm_client](./app/llm_client.py)、[web](./app/web.py)

## 三句话看完

- 这不是一次性 prompt 出文本的 demo，而是一个会维护角色、关系、记忆、导演状态和事件流的 `stateful agent system`。
- 项目同时支持 `rules` 和 `llm` 两套执行路径：前者用于机制验证和稳定演示，后者用于接入真实模型验证 agent 行为与写作质量。
- 这份 GitHub 审阅副本在导出前已通过 `73` 个测试，并附上了本地真实运行截图，方便面试官快速判断实现深度。

## 产品预览

这是 2026-03-31 本地真实运行时抓取的观察页截图，不是静态设计图：

![Observatory Preview](./docs/screenshots/observatory-local.png)

## 它是什么

这个项目是一个玄幻题材的多 Agent 叙事原型，目标不是“给一句提示词，直接吐一段小说”，而是把故事拆成一套可持续运行的系统：

- 角色 Agent 根据目标、恐惧、记忆、关系和成长状态做决策
- 导演 Agent 根据大纲拍点、当前戏剧问题和世界局势决定是否注入事件
- 世界解析器把多角色意图裁定成真实事件
- 小说家把事件流整理成摘要和章节草稿
- Web UI 把创作、启动和观察拆成三个页面，形成完整操作闭环

这让项目更像一个 `stateful agent system`，而不是普通的 prompt demo。

## 工程亮点

- **状态化 orchestration**：主循环会维护世界状态、关系网、角色内心、导演记忆和输出落盘，而不是单轮生成后全部丢失。
- **双引擎设计**：`rules` 模式用于快速验证机制和本地演示，`llm` 模式接入真实模型验证 agent 行为与写作质量。
- **多 provider 路由与回退**：支持 OpenAI-compatible 和阿里百炼，按任务路由模型，并在失败时 fallback 到规则实现。
- **结构化产物**：每次运行都会输出 `world_state.json`、`turn_events.jsonl`、摘要、章节和可选 `llm_trace.jsonl`，便于回看和调试。
- **产品化界面**：不是只有 CLI；首页、创作页、观察页分别承担试跑、编辑和阅读/观测职责。
- **自动化验证**：仓库包含针对模型层、编排层、Web API 与页面路由的 pytest 测试，以及 CI 工作流。

## 系统流程

![Architecture](docs/architecture.svg)

1. 场景种子加载为 `StoryState`
2. 角色 Agent 逐个产出 `Intent`
3. 世界解析器把意图裁定为 `EventRecord`
4. 导演 Agent 根据局势和大纲选择是否注入外部事件
5. 角色记忆、关系印象与成长状态刷新
6. Historian 将状态与事件写盘
7. Novelist 定期产出 Markdown 摘要与章节

## 这个项目能证明什么

如果你把它当 AI 工程作品集项目，它主要证明的是：

- 你能把 LLM 从一次性调用做成有状态、有边界、有降级路径的系统
- 你能设计 agent 之间的职责拆分，而不是把所有能力塞进一个大 prompt
- 你能把后端编排、Web 控制台、文件产物和测试联成一套完整 demo
- 你能在“规则可验证性”和“LLM 生成能力”之间做工程折中

## 核心能力

| 模块 | 现在已经能做什么 |
|------|------------------|
| 角色系统 | 维护人物属性、情绪、短期/长期记忆、行为偏置和内心活动 |
| 关系系统 | 追踪 9 维关系属性，自动判断关系阶段并生成关系弧事件 |
| 导演系统 | 支持 `outline / hybrid / free` 三种模式，围绕当前戏剧问题推动剧情 |
| 写作系统 | 每 5 回合生成摘要，每 10 回合生成章节草稿 |
| 模型系统 | 支持 OpenAI-compatible / Bailian，支持按任务切换模型 |
| Web UI | 首页快速试跑，创作页编辑场景，观察页阅读运行结果 |

## 快速开始

### 环境要求

- Python 3.11+
- 可选：`OPENAI_API_KEY` 或 `DASHSCOPE_API_KEY`

### 安装

```bash
git clone <your-repo-url> agentstory
cd agentstory

python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

python -m pip install -e .

# 如果你需要 lint / mypy / pytest-cov
python -m pip install -e ".[dev]"
```

### 最快体验：规则模式

```bash
python main.py --engine rules --turns 10 --output data/demo_run
```

这会在本地直接跑一轮，不依赖任何外部模型。

### 启动 Web UI

```bash
python main.py --ui
```

默认访问地址：

- `http://127.0.0.1:8000/`
- `http://127.0.0.1:8000/studio`
- `http://127.0.0.1:8000/observatory`

### 使用真实模型

OpenAI-compatible：

```bash
# Windows PowerShell
$env:OPENAI_API_KEY="your-api-key"

python main.py --engine llm --provider openai --model your-model-name --check-llm
python main.py --engine llm --provider openai --model your-model-name --turns 10
```

阿里百炼：

```bash
# Windows PowerShell
$env:DASHSCOPE_API_KEY="your-api-key"

python main.py --engine llm --provider bailian --region beijing --check-llm
python main.py --engine llm --provider bailian --region beijing --turns 10
```

你也可以按任务覆盖模型：

```bash
python main.py --engine llm \
  --provider openai \
  --model-summary your-summary-model \
  --model-character your-character-model \
  --model-director your-director-model \
  --model-chapter your-chapter-model
```

## Web 界面分工

- **首页**：快速试跑、选择模板、查看最近运行
- **创作页**：编辑世界、角色、关系、导演问题和模型连接配置
- **观察页**：查看运行进度、角色内心、关系变化、事件时间线、摘要与章节

这三页一起构成了“创作台 + 观测台”的最小闭环。

## 本地运行截图 2026-03-31

下面的截图来自这份仓库的真实运行界面，方便第一次访问仓库的人快速理解产品形态。

### 首页

![首页运行图](./docs/screenshots/home-local.png)

### 创作页

![创作页运行图](./docs/screenshots/studio-local.png)

### 观察页

![观察页运行图](./docs/screenshots/observatory-local.png)

## 内置场景

当前仓库内置了几份可直接启动的种子：

- `scenarios/xuanhuan_trial_seed.json`
- `scenarios/campus_awakening_seed.json`
- `scenarios/wuxia_tournament_seed.json`

另有运行时大纲示例：

- `scenarios/user_outline_example.json`

## 输出产物

每次运行会在 `data/<run_id>/` 下生成一组可读、可调试的产物：

```text
data/demo_run/
├── world_state.json
├── director_state.json
├── characters.json
├── relationships.json
├── turn_events.jsonl
├── run_config.json
├── summaries/
│   ├── summary_turn_005.md
│   └── summary_turn_010.md
├── chapters/
│   └── chapter_001.md
└── llm_trace.jsonl          # 仅 LLM 模式下生成
```

这些文件会被观察页直接读取，也可以单独用于评审、回放和 debug。

## 项目结构

```text
agentstory/
├── app/
│   ├── models.py            # 状态模型：人物、关系、记忆、事件、导演状态
│   ├── character_agent.py   # 角色决策（rules / llm）
│   ├── director.py          # 导演注入（rules / llm）
│   ├── resolver.py          # 世界裁定
│   ├── novelist.py          # 摘要/章节生成
│   ├── historian.py         # 文件输出
│   ├── llm_client.py        # provider 配置、路由与 fallback
│   ├── orchestrator.py      # 主循环
│   └── web.py               # FastAPI 服务
├── ui/                      # 三页前端界面
├── scenarios/               # 场景与大纲种子
├── tests/                   # pytest 测试
├── docs/                    # logo、架构图、UI 预览与审阅文档
├── main.py                  # CLI / UI 启动入口
└── pyproject.toml
```

## 测试与质量

```bash
python -m pytest tests
python -m pytest tests --cov=app --cov-report=html
python -m ruff check app tests
python -m mypy app
```

仓库同时带有 GitHub Actions 工作流：

- lint
- black / isort 检查
- mypy
- pytest
- Docker build & push（仅在配置 `DOCKERHUB_USERNAME` 和 `DOCKERHUB_TOKEN` 后启用）
- Render deploy 触发（仅在配置 `RENDER_SERVICE_ID` 和 `RENDER_API_KEY` 后启用）

## API 概览

| 端点 | 方法 | 作用 |
|------|------|------|
| `/api/health` | GET | 健康检查 |
| `/api/bootstrap` | GET | 读取场景列表、默认值、最近运行 |
| `/api/scenario` | GET | 读取场景文件内容 |
| `/api/llm/check` | POST | 校验模型连接 |
| `/api/run` | POST | 创建一次运行任务 |
| `/api/run/{job_id}` | GET | 查询运行进度 |
| `/api/runs/load` | GET | 加载历史运行产物 |

## 当前边界

这是一个认真打磨中的原型，但还不是生产级创作平台。当前边界包括：

- 默认是本地文件落盘，没有数据库或分布式任务队列
- 规则模式更偏“机制验证”，不是追求最佳文风
- LLM 模式质量仍然取决于场景种子、prompt 设计和所选模型
- 观察页是本地调试和阅读控制台，不是多人协作后台

这些边界是刻意保留的，因为当前重点是验证“持续世界状态 + 多 Agent 分工 + 可观测产物”这条路线。

## 相关文件

- [架构图](./docs/architecture.svg)
- [UI 预览](./docs/ui-preview.svg)
- [审阅指南](./docs/reviewer-guide.md)
- [变更日志](./CHANGELOG.md)
- [贡献指南](./CONTRIBUTING.md)
- [部署说明](./CLAUDE.md)

## 许可证

[MIT](./LICENSE)
