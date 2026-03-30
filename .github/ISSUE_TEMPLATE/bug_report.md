# .github/ISSUE_TEMPLATE/bug_report.md
name: Bug Report 🐛
description: 报告一个 Bug 帮助我们改进
title: "[Bug] "
labels: ["bug"]
assignees: []
body:
  - type: markdown
    attributes:
      value: |
        ## 🐛 Bug 描述
        请清晰描述您遇到的 Bug。

  - type: textarea
    id: description
    attributes:
      label: Bug 描述
      placeholder: 详细描述您遇到的问题...
    validations:
      required: true

  - type: textarea
    id: steps
    attributes:
      label: 复现步骤
      placeholder: |
        1. Go to '...'
        2. Click on '....'
        3. Scroll down to '....'
        4. See error
    validations:
      required: true

  - type: input
    id: expected
    attributes:
      label: 预期行为
      placeholder: 您期望发生什么...

  - type: input
    id: actual
    attributes:
      label: 实际行为
      placeholder: 实际发生了什么...

  - type: dropdown
    id: engine
    attributes:
      label: 运行引擎
      options:
        - rules
        - llm (OpenAI)
        - llm (Bailian)
      multiple: true
    validations:
      required: true

  - type: input
    id: version
    attributes:
      label: 版本
      placeholder: "例如: v0.1.0"

  - type: textarea
    id: logs
    attributes:
      label: 相关日志/错误信息
      placeholder: 请粘贴相关错误日志...

  - type: checkboxes
    id: terms
    attributes:
      label: 行为准则
      options:
        - label: 我已阅读并理解项目的行为准则
          required: true
---

## 🐛 Bug 报告

感谢您报告这个 Bug！请提供尽可能多的细节帮助我们快速定位和修复问题。

### 环境信息

- **操作系统**: [您的操作系统]
- **Python 版本**: [Python 版本]
- **运行模式**: [rules / llm]

### 相关文件

如果您知道问题所在，请列出相关文件：
- `app/xxx.py`
- `ui/xxx.js`
