# .github/ISSUE_TEMPLATE/feature_request.md
name: Feature Request ✨
description: 提出一个新功能或改进建议
title: "[Feature] "
labels: ["enhancement"]
assignees: []
body:
  - type: markdown
    attributes:
      value: |
        ## ✨ 功能建议
        请描述您希望添加的功能或改进。

  - type: textarea
    id: description
    attributes:
      label: 功能描述
      placeholder: 清晰、简洁地描述您希望添加的功能...
    validations:
      required: true

  - type: textarea
    id: motivation
    attributes:
      label: 动机/使用场景
      placeholder: |
        这个功能对您有什么帮助？您想解决什么问题？
        请描述您的具体使用场景。
    validations:
      required: true

  - type: textarea
    id: solution
    attributes:
      label: 建议的解决方案
      placeholder: |
        您希望这个功能如何实现？
        是否有具体的 API 设计或界面设计想法？

  - type: textarea
    id: alternatives
    attributes:
      label: 替代方案
      placeholder: |
        您考虑过其他替代方案吗？
        它们有哪些优缺点？

  - type: textarea
    id: additional
    attributes:
      label: 其他信息
      placeholder: |
        其他上下文、截图、参考链接等

  - type: checkboxes
    id: terms
    attributes:
      label: 行为准则
      options:
        - label: 我已阅读并理解项目的行为准则
          required: true
---

## ✨ 功能建议

感谢您提出这个功能建议！我们非常重视社区的反馈。

### 功能分类

- [ ] 新功能 (Feature)
- [ ] 代码改进 (Refactor)
- [ ] 性能优化 (Performance)
- [ ] 用户界面改进 (UI/UX)
- [ ] 文档改进 (Documentation)
- [ ] 测试改进 (Testing)

### 优先级

- [ ] P0 - 关键功能 (项目无法正常工作)
- [ ] P1 - 高优先级 (核心功能缺失)
- [ ] P2 - 中优先级 (重要但非必需)
- [ ] P3 - 低优先级 (nice to have)

### 相关组件

请勾选与该功能相关的组件：
- [ ] app/models.py
- [ ] app/character_agent.py
- [ ] app/director.py
- [ ] app/orchestrator.py
- [ ] app/resolver.py
- [ ] app/novelist.py
- [ ] app/llm_client.py
- [ ] app/web.py
- [ ] ui/ (前端)
- [ ] scenarios/ (场景配置)
- [ ] 文档 (docs/)
