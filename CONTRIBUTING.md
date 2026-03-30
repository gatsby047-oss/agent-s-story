# 贡献指南

感谢您对 Tasy 玄幻多 Agent 叙事引擎的兴趣！我们欢迎各种形式的贡献，包括但不限于：

- 🐛 Bug 修复
- ✨ 新功能开发
- 📚 文档改进
- 🎨 场景创作
- 🔧 代码优化
- 💡 创意建议

## 开发环境设置

### 前置要求

- Python 3.11+
- Git

### 克隆并安装

```bash
# 1. Fork 项目
# 2. 克隆你的 Fork
git clone <your-fork-url> agentstory
cd agentstory

# 3. 创建虚拟环境
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# 或
.\.venv\Scripts\activate   # Windows

# 4. 安装开发依赖
python -m pip install -e ".[dev]"

# 5. 安装 pre-commit 钩子
pre-commit install
```

### 开发依赖

项目使用以下开发工具：

- `pytest` - 单元测试
- `pytest-cov` - 测试覆盖率
- `black` - 代码格式化
- `isort` - import 排序
- `mypy` - 类型检查
- `ruff` - 代码 linting

## 开发流程

### 1. 创建功能分支

```bash
# 从 main 创建分支
git switch main
git pull --ff-only origin main
git switch -c feature/your-feature-name
# 或
git switch -c fix/your-bug-fix
```

### 2. 开发与测试

```bash
# 运行测试
python -m pytest tests/ -v

# 运行特定测试
python -m pytest tests/test_orchestrator.py -v

# 检查代码格式
python -m black app/ tests/
python -m isort app/ tests/

# 类型检查
python -m mypy app/

# linting
python -m ruff check app/ tests/
```

### 3. 提交代码

我们使用 Conventional Commits 规范：

```
<type>(<scope>): <subject>

[optional body]

[optional footer]
```

类型 (type):
- `feat`: 新功能
- `fix`: Bug 修复
- `docs`: 文档更新
- `style`: 代码格式（不影响功能）
- `refactor`: 重构
- `perf`: 性能优化
- `test`: 测试相关
- `chore`: 构建/工具相关

示例：

```bash
git commit -m "feat(character): 添加角色成长状态系统"
git commit -m "fix(director): 修复导演模式切换时的状态丢失问题"
git commit -m "docs: 更新 README 中的架构图"
```

### 4. 推送并创建 PR

```bash
# 推送分支
git push origin feature/your-feature-name

# 在 GitHub 上创建 Pull Request
```

## 代码规范

### Python 代码风格

- 遵循 PEP 8
- 使用类型注解
- 编写清晰的 docstrings
- 保持函数简短（建议 < 50 行）

### 命名规范

- 类名: `CamelCase`
- 函数/变量: `snake_case`
- 常量: `UPPER_SNAKE_CASE`
- 私有成员: 前缀 `_`

### 文档要求

- 所有公共类/函数必须有 docstrings
- 复杂逻辑需要添加注释
- 更新相关文档

## 测试要求

- 新功能必须包含测试
- Bug 修复需要添加回归测试
- 保持测试覆盖率 > 80%

## 项目结构说明

```
app/
├── models.py          # 数据模型 - 定义核心数据结构
├── character_agent.py # 角色决策 - 角色如何做决策
├── director.py        # 导演调度 - 控制叙事节奏
├── orchestrator.py    # 编排器 - 主循环逻辑
├── resolver.py        # 世界解析 - 事件生成
├── novelist.py       # 小说家 - 输出生成
├── historian.py      # 历史学家 - 文件 I/O
├── scenario_loader.py # 场景加载
├── prompts.py        # Prompt 构建
└── llm_client.py     # LLM 客户端
```

## 常见问题

### Q: 如何添加新的角色行为类型？

1. 在 `app/models.py` 的 `STORY_ACTIONS` 中添加
2. 在 `app/character_agent.py` 中实现对应逻辑
3. 在 `app/resolver.py` 中添加事件解析
4. 添加相应测试

### Q: 如何添加新的 LLM Provider？

1. 在 `app/llm_client.py` 中添加 Provider 类
2. 更新工厂函数
3. 更新命令行参数
4. 添加测试

## 行为准则

- 尊重所有贡献者
- 使用友好、包容的语言
- 接受建设性的批评
- 专注于对项目最有利的事情

## 许可证

通过贡献代码，您同意将您的作品以 MIT 许可证发布。

---

再次感谢您的贡献！ 🎉
