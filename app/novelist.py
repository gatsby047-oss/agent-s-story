"""
Novelist - 小说家模块

负责生成可读的剧情摘要和章节草稿。

功能：
- 生成结构化的剧情摘要（Markdown）
- 生成章节草稿（Markdown）
- 支持规则引擎和 LLM 两种模式

摘要内容：
- 当前世界局势
- 近回合关键事件
- 关系变化观察
- 未解决的冲突与伏笔
- 导演记忆

章节结构：
- 主视角角色
- 章节正文（基于事件和角色心理）
- 伏笔提示

使用示例：
    from app.novelist import create_novelist

    novelist = create_novelist(engine="rules")
    summary = novelist.build_summary(turn=5, events=events, state=state)
    chapter = novelist.build_chapter(chapter_number=1, events=events, state=state)
"""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Callable
from typing import TYPE_CHECKING

from app.prompts import build_chapter_prompts, build_summary_prompts

if TYPE_CHECKING:
    from app.llm_client import OpenAICompatibleLLMClient
    from app.models import EventRecord, StoryState

logger = logging.getLogger(__name__)


class RuleNovelist:
    """
    基于规则的小说家 - 使用模板和启发式方法生成摘要和章节。

    适用于离线测试或快速原型验证。
    """

    def build_summary(self, turn: int, events: list[EventRecord], state: StoryState) -> str:
        """
        生成回合剧情摘要。

        Args:
            turn: 当前回合编号
            events: 事件记录列表
            state: 故事状态

        Returns:
            Markdown 格式的剧情摘要
        """
        logger.debug("生成第 %d 回合摘要", turn)
        recent = self._latest_unique_events(events, limit=5)
        relationship_lines = self._top_relationship_changes(state)
        key_events = "\n".join(f"- {event.summary}" for event in recent)
        unique_hooks = self._latest_unique_hooks(state.world.unresolved_hooks, limit=4)
        hooks = "\n".join(f"- {hook}" for hook in unique_hooks) or "- 暂无"
        director_focus = state.director_state.current_focus or "继续加深人物关系与暗线"
        director_memory = (
            "\n".join(f"- {note}" for note in state.director_state.memory_notes[-3:]) or "- 暂无"
        )

        return f"""# 第 {turn} 回合剧情摘要

## 当前局势

- 世界阶段：{state.world.phase}
- 宗门/世界：{state.world.world_name}
- 戏剧张力：{state.world.drama_score}
- 已公开事件数：{len(state.world.public_events)}
- 导演当前关注：{director_focus}

## 近五回合关键事件

{key_events}

## 关系变化观察

{relationship_lines}

## 尚未解决的冲突与伏笔

{hooks}

## 导演记忆

{director_memory}
"""

    def build_chapter(
        self, chapter_number: int, events: list[EventRecord], state: StoryState
    ) -> str:
        chapter_events = self._latest_unique_events(events[-10:], limit=5)
        pov = self._pick_pov(chapter_events)
        title = self._build_title(chapter_number, chapter_events)
        body = self._build_body(pov, chapter_events, state)
        foreshadow = (
            "\n".join(
                f"- {hook}"
                for hook in self._latest_unique_hooks(state.world.unresolved_hooks, limit=3)
            )
            or "- 暂无"
        )

        return f"""# 第{chapter_number}章 {title}

## 主视角

{pov}

## 章节正文

{body}

## 伏笔

{foreshadow}
"""

    def _pick_pov(self, events: list[EventRecord]) -> str:
        counter: Counter[str] = Counter()
        for event in events:
            for actor in event.actors:
                if actor not in {"天道局势", "导演Agent"}:
                    counter[actor] += 1
        return counter.most_common(1)[0][0] if counter else "林霄"

    def _build_title(self, chapter_number: int, events: list[EventRecord]) -> str:
        tags = Counter(tag for event in events for tag in event.tags)
        if tags["冲突"] >= 2:
            return "风波乍起"
        if tags["阴谋"] >= 1:
            return "暗线浮光"
        if tags["机缘"] >= 1:
            return "秘意初现"
        return f"玄月试炼卷·{chapter_number}"

    def _build_body(self, pov: str, events: list[EventRecord], state: StoryState) -> str:
        paragraphs: list[str] = []
        pov_character = state.characters.get(pov)
        latest_thought = (
            pov_character.latest_inner_thoughts(limit=1)[0]
            if pov_character and pov_character.latest_inner_thoughts(limit=1)
            else None
        )
        director_focus = state.director_state.current_focus or "局势尚未真正落定"
        paragraphs.append(
            f"{state.world.world_name}的风声比往日更冷，{pov}很清楚，"
            f"秘境开启前的平静只是表象。真正决定命运的，不只是修为高低，"
            f"还有谁先看穿局势、谁先一步落子。"
        )
        if state.director_state.writer_brief:
            paragraphs.append(
                f"在旁人看不见的地方，真正缠住众人的，是{self._normalize_writer_brief(state.director_state.writer_brief)}"
            )
        else:
            paragraphs.append(f"此刻压在众人心头的一件事，是{director_focus}。")
        if latest_thought is not None:
            paragraphs.append(f"{pov}心里一直压着一个念头：{latest_thought.content}")

        reactions = [
            "这让局势的表面平衡又薄了一层。",
            "这一步落子，比任何明面上的交锋都更值得警惕。",
            "在旁人看来只是试探，在他眼里却已经是刀锋出鞘前的回响。",
            "从这一刻起，风波便不可能再退回原处。",
        ]
        for index, event in enumerate(events[:4]):
            if pov in event.actors:
                paragraphs.append(f"{event.summary}{reactions[index % len(reactions)]}")
            else:
                paragraphs.append(
                    f"{event.summary}{pov}虽然未必亲眼所见，却很快从风声中嗅到了局势变化。"
                )

        if latest_thought is not None and latest_thought.contradiction:
            paragraphs.append(f"他自己也知道，{latest_thought.contradiction}")

        closing_hook = (
            state.world.unresolved_hooks[-1]
            if state.world.unresolved_hooks
            else "真正的风暴尚未到来"
        )
        if closing_hook.endswith("？"):
            paragraphs.append(
                f"当夜色沉到最深处时，{pov}忽然意识到，眼前这些争端也许都只是外壳。"
                f"{closing_hook}这个问题像一根刺一样扎在他心里，所以下一次出手，便再不是试探。"
            )
        else:
            paragraphs.append(
                f"当夜色沉到最深处时，{pov}忽然意识到，眼前这些争端也许都只是外壳。"
                f"若{closing_hook}，那么下一次出手，便再不是试探。"
            )
        return "\n\n".join(paragraphs)

    def _top_relationship_changes(self, state: StoryState) -> str:
        relations = sorted(
            state.relationships.values(),
            key=lambda item: (
                item.hostility
                + item.suspicion
                + item.fear
                + item.jealousy
                + item.closeness
                + item.utility,
                item.trust + item.admiration,
            ),
            reverse=True,
        )[:4]
        if not relations:
            return "- 暂无明显变化"

        lines = []
        for relation in relations:
            tag_text = (
                f"，标签 {'/'.join(relation.impression_tags[:3])}"
                if relation.impression_tags
                else ""
            )
            lines.append(
                f"- {relation.from_name} -> {relation.to_name}："
                f"{relation.stage}，信任 {relation.trust}，亲近 {relation.closeness}，敌意 {relation.hostility}，"
                f"怀疑 {relation.suspicion}，敬佩 {relation.admiration}，畏惧 {relation.fear}{tag_text}"
            )
        return "\n".join(lines)

    def _latest_unique_events(self, events: list[EventRecord], limit: int) -> list[EventRecord]:
        seen: set[str] = set()
        picked: list[EventRecord] = []
        for event in reversed(events):
            if event.summary in seen:
                continue
            picked.append(event)
            seen.add(event.summary)
            if len(picked) == limit:
                break
        return list(reversed(picked))

    def _latest_unique_hooks(self, hooks: list[str], limit: int) -> list[str]:
        seen: set[str] = set()
        picked: list[str] = []
        for hook in reversed(hooks):
            if hook in seen:
                continue
            picked.append(hook)
            seen.add(hook)
            if len(picked) == limit:
                break
        return list(reversed(picked))

    def _normalize_writer_brief(self, brief: str) -> str:
        cleaned = brief.strip()
        prefixes = ["重点写出", "重点描写", "需要写出", "重点表现"]
        for prefix in prefixes:
            if cleaned.startswith(prefix):
                return cleaned[len(prefix) :]
        return cleaned


class LLMNovelist:
    """
    基于 LLM 的小说家 - 使用大语言模型生成更自然的摘要和章节。

    提供 fallback 到规则小说家的机制，确保在 LLM 调用失败时仍能生成输出。

    Attributes:
        llm_client: LLM 客户端实例
        fallback_novelist: 回退使用的规则小说家
        trace_callback: 追踪回调函数
    """

    def __init__(
        self,
        llm_client: OpenAICompatibleLLMClient,
        fallback_novelist: RuleNovelist,
        trace_callback: Callable[[dict], None] | None = None,
    ) -> None:
        """
        初始化 LLM 小说家。

        Args:
            llm_client: LLM 客户端实例
            fallback_novelist: 回退使用的规则小说家
            trace_callback: 可选的追踪回调
        """
        self.llm_client = llm_client
        self.fallback_novelist = fallback_novelist
        self.trace_callback = trace_callback

    def build_summary(self, turn: int, events: list[EventRecord], state: StoryState) -> str:
        """
        使用 LLM 生成回合剧情摘要。

        Args:
            turn: 当前回合编号
            events: 事件记录列表
            state: 故事状态

        Returns:
            Markdown 格式的剧情摘要
        """
        logger.debug("使用 LLM 生成第 %d 回合摘要", turn)
        system_prompt, user_prompt = build_summary_prompts(turn, events, state)
        try:
            content = self.llm_client.chat_text(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.5,
                task="summary",
            )
            self._trace(
                {
                    "component": "summary",
                    "status": "llm_success",
                    "turn": turn,
                    "provider": self.llm_client.config.provider,
                    "model": self.llm_client.resolve_model(task="summary"),
                    "transport": self.llm_client.last_transport_used,
                }
            )
            return content
        except Exception as exc:
            logger.warning("LLM 摘要生成失败，回退到规则引擎: %s", exc)
            self._trace(
                {
                    "component": "summary",
                    "status": "fallback",
                    "turn": turn,
                    "provider": self.llm_client.config.provider,
                    "model": self.llm_client.resolve_model(task="summary"),
                    "transport": self.llm_client.last_transport_used,
                    "error": str(exc),
                }
            )
            return self.fallback_novelist.build_summary(turn, events, state)

    def build_chapter(
        self, chapter_number: int, events: list[EventRecord], state: StoryState
    ) -> str:
        """
        使用 LLM 生成章节草稿。

        Args:
            chapter_number: 章节编号
            events: 事件记录列表
            state: 故事状态

        Returns:
            Markdown 格式的章节内容
        """
        logger.debug("使用 LLM 生成第 %d 章", chapter_number)
        system_prompt, user_prompt = build_chapter_prompts(chapter_number, events, state)
        try:
            content = self.llm_client.chat_text(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.9,
                task="chapter",
            )
            self._trace(
                {
                    "component": "chapter",
                    "status": "llm_success",
                    "chapter_number": chapter_number,
                    "provider": self.llm_client.config.provider,
                    "model": self.llm_client.resolve_model(task="chapter"),
                    "transport": self.llm_client.last_transport_used,
                }
            )
            return content
        except Exception as exc:
            logger.warning("LLM 章节生成失败，回退到规则引擎: %s", exc)
            self._trace(
                {
                    "component": "chapter",
                    "status": "fallback",
                    "chapter_number": chapter_number,
                    "provider": self.llm_client.config.provider,
                    "model": self.llm_client.resolve_model(task="chapter"),
                    "transport": self.llm_client.last_transport_used,
                    "error": str(exc),
                }
            )
            return self.fallback_novelist.build_chapter(chapter_number, events, state)

    def _trace(self, payload: dict) -> None:
        """内部追踪方法。"""
        if self.trace_callback is not None:
            self.trace_callback(payload)


def create_novelist(
    engine: str,
    llm_client: OpenAICompatibleLLMClient | None = None,
    trace_callback: Callable[[dict], None] | None = None,
) -> RuleNovelist | LLMNovelist:
    rule_novelist = RuleNovelist()
    if engine == "llm":
        if llm_client is None:
            raise ValueError("LLM 模式缺少 llm_client。")
        return LLMNovelist(
            llm_client=llm_client,
            fallback_novelist=rule_novelist,
            trace_callback=trace_callback,
        )
    return rule_novelist


Novelist = RuleNovelist
