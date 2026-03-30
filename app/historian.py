"""
Historian - 历史记录器模块

负责将叙事引擎的运行结果持久化到文件系统。

功能：
- 保存世界状态快照（JSON）
- 保存角色档案（JSON）
- 保存关系网络（JSON）
- 保存事件流（JSONL 格式）
- 保存剧情摘要（Markdown）
- 保存章节草稿（Markdown）
- 保存 LLM 调用追踪日志（JSONL）

典型的输出目录结构：
    output_dir/
    ├── world_state.json      # 世界状态快照
    ├── director_state.json   # 导演状态
    ├── characters.json       # 所有角色档案
    ├── relationships.json    # 关系网络
    ├── turn_events.jsonl     # 事件流 (JSONL)
    ├── llm_trace.jsonl       # LLM 调用追踪
    ├── summaries/
    │   └── summary_turn_001.md
    └── chapters/
        └── chapter_001.md

使用示例：
    from pathlib import Path
    from app.historian import Historian

    historian = Historian(Path("data/my_run"))
    historian.prepare()
    historian.write_state(state)
    historian.append_events(events)
    historian.write_summary(5, "# 第5回合摘要...")
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models import EventRecord, StoryState

logger = logging.getLogger(__name__)


class Historian:
    """
    历史记录器 - 负责将叙事引擎的输出持久化。

    Attributes:
        output_dir: 输出目录路径
        summaries_dir: 摘要子目录
        chapters_dir: 章节子目录
    """

    def __init__(self, output_dir: Path) -> None:
        """
        初始化历史记录器。

        Args:
            output_dir: 输出目录的根路径
        """
        self.output_dir = output_dir
        self.summaries_dir = output_dir / "summaries"
        self.chapters_dir = output_dir / "chapters"

    def prepare(self) -> None:
        """创建输出目录结构。"""
        logger.info("准备输出目录: %s", self.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.summaries_dir.mkdir(parents=True, exist_ok=True)
        self.chapters_dir.mkdir(parents=True, exist_ok=True)

    def write_state(self, state: StoryState) -> None:
        """
        保存完整的世界状态快照。

        Args:
            state: 故事状态对象
        """
        logger.debug("保存世界状态到: %s", self.output_dir / "world_state.json")
        (self.output_dir / "world_state.json").write_text(
            json.dumps(state.world.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (self.output_dir / "director_state.json").write_text(
            json.dumps(state.director_state.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (self.output_dir / "characters.json").write_text(
            json.dumps(
                [character.to_dict() for character in state.characters.values()],
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        (self.output_dir / "relationships.json").write_text(
            json.dumps(
                [relation.to_dict() for relation in state.relationships.values()],
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    def append_events(self, events: list[EventRecord]) -> None:
        """
        追加事件到事件流文件（JSONL 格式）。

        Args:
            events: 事件记录列表
        """
        path = self.output_dir / "turn_events.jsonl"
        count = 0
        with path.open("a", encoding="utf-8") as handle:
            for event in events:
                handle.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")
                count += 1
        logger.debug("追加 %d 条事件到: %s", count, path)

    def write_summary(self, turn: int, content: str) -> None:
        """
        保存剧情摘要。

        Args:
            turn: 回合编号
            content: Markdown 格式的摘要内容
        """
        path = self.summaries_dir / f"summary_turn_{turn:03d}.md"
        path.write_text(content, encoding="utf-8")
        logger.info("保存摘要回合 %d 到: %s", turn, path)

    def write_chapter(self, chapter_number: int, content: str) -> None:
        """
        保存章节草稿。

        Args:
            chapter_number: 章节编号
            content: Markdown 格式的章节内容
        """
        path = self.chapters_dir / f"chapter_{chapter_number:03d}.md"
        path.write_text(content, encoding="utf-8")
        logger.info("保存章节 %d 到: %s", chapter_number, path)

    def write_run_metadata(self, metadata: dict) -> None:
        """
        保存运行元数据配置。

        Args:
            metadata: 包含运行配置的字典
        """
        path = self.output_dir / "run_config.json"
        path.write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.debug("保存运行元数据到: %s", path)

    def append_trace_event(self, event: dict) -> None:
        """
        追加 LLM 调用追踪事件。

        Args:
            event: 追踪事件字典
        """
        path = self.output_dir / "llm_trace.jsonl"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
        logger.debug("追加 LLM 追踪事件到: %s", path)
