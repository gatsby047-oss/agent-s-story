# .github/PULL_REQUEST_TEMPLATE.md
name: Pull Request
description: 提交 Pull Request
title: ""
labels: []
assignees: []
body:

  - type: markdown
    attributes:
      value: |
        ## 📝 Pull Request 信息
        感谢您提交 Pull Request！请填写以下信息帮助我们审核。

  - type: textarea
    id: description
    attributes:
      label: PR 描述
      description: 清晰、简洁地描述这个 PR 做了什么
      placeholder: |
        ## 做了什么
        - 添加了 xxx 功能
        - 改进了 xxx 算法
        - 修复了 xxx Bug

        ## 为什么做
        解决/改进了什么问题

        ## 如何测试
        描述如何验证这个更改
    validations:
      required: true

  - type: input
    id: issue
    attributes:
      label: 关联的 Issue (如果有)
      placeholder: "例如: Closes #123"
    validations:
      required: false

  - type: dropdown
    id: type
    attributes:
      label: PR 类型
      options:
        - feat - 新功能
        - fix - Bug 修复
        - docs - 文档更新
        - style - 代码格式（不影响功能）
        - refactor - 重构
        - perf - 性能优化
        - test - 测试相关
        - chore - 构建/工具相关
    validations:
      required: true

  - type: dropdown
    id: scope
    attributes:
      label: 影响范围
      options:
        - core - 核心逻辑 (models, orchestrator)
        - agent - Agent 相关 (character_agent, director)
        - output - 输出相关 (novelist, historian)
        - web - Web 服务 (web.py)
        - ui - 前端界面
        - tests - 测试
        - docs - 文档
        - ci - CI/CD
    validations:
      required: true

  - type: textarea
    id: checklist
    attributes:
      label: 检查清单
      description: 在提交前请确保完成以下检查
      placeholder: |
        - [ ] 代码遵循项目代码规范
        - [ ] 添加了必要的测试
        - [ ] 所有测试通过
        - [ ] 更新了相关文档
        - [ ] 添加了合理的 commit message

  - type: textarea
    id: breaking
    attributes:
      label: 破坏性更改 (如果有)
      placeholder: |
        描述任何破坏性更改以及如何迁移

  - type: textarea
    id: screenshots
    attributes:
      label: 截图/预览 (如果是 UI 更改)
      placeholder: 请在此处添加截图或 GIF
---

## 📝 Pull Request

### 基本信息

- **分支**: 从 `xxx` 到 `xxx`
- **Commits 数量**: N 个

### 审核清单

- [ ] 代码风格检查通过 (`black`, `ruff`, `isort`)
- [ ] 类型检查通过 (`mypy`)
- [ ] 所有测试通过 (`pytest`)
- [ ] 测试覆盖率没有下降
- [ ] 文档已更新（如有必要）
- [ ] Commit message 符合规范

### 相关资源

- [ ] 相关 Issue: #
- [ ] 相关讨论: [链接]
- [ ] 参考文档: [链接]
