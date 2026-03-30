"""
Orchestrator - 故事编排器模块

主编排器模块，负责协调整个叙事引擎的运行流程。

核心流程：
1. 加载场景配置
2. 初始化各组件（角色Agent、导演Agent、世界解析器、小说家）
3. 执行主循环：
   - 收集角色意图
   - 裁定世界事件
   - 导演检查戏剧注入
   - 更新角色心理状态
   - 记录历史
   - 定期生成摘要和章节
4. 输出最终结果

使用示例：
    from pathlib import Path
    from app.orchestrator import StoryOrchestrator

    orchestrator = StoryOrchestrator(
        scenario_path=Path("scenarios/xuanhuan_trial_seed.json"),
        output_dir=Path("data/demo_run"),
        engine="rules",
    )
    result = orchestrator.run(turns=20)
    print(f"完成 {result['turns']} 回合，生成 {result['event_count']} 条事件")
"""

from __future__ import annotations

import logging
import shutil
from collections.abc import Callable
from pathlib import Path
from random import Random
from typing import TYPE_CHECKING, Any

from app.models import EventRecord, InnerThought, Intent, StoryState

if TYPE_CHECKING:
    from app.character_agent import LLMCharacterAgent, RuleCharacterAgent
    from app.director import LLMDramaDirector, RuleDramaDirector
    from app.llm_client import OpenAICompatibleLLMClient
    from app.novelist import LLMNovelist, RuleNovelist
    from app.resolver import WorldResolver

logger = logging.getLogger(__name__)


class StoryOrchestrator:
    """
    故事编排器 - 协调整个叙事引擎的运行。

    管理角色决策、事件解析、导演调度和输出生成的完整流程。

    Attributes:
        scenario_path: 场景配置文件路径
        output_dir: 输出目录路径
        engine: 运行引擎模式 ("rules" 或 "llm")
        llm_client: LLM 客户端（LLM 模式必需）
        seed: 随机种子
    """

    def __init__(
        self,
        scenario_path: Path,
        output_dir: Path,
        engine: str = "rules",
        llm_client: OpenAICompatibleLLMClient | None = None,
        seed: int = 42,
        progress_callback: Callable[[str], None] | None = None,
        scenario_payload: dict[str, Any] | None = None,
        outline_path: Path | None = None,
        outline_payload: dict[str, Any] | None = None,
        director_mode: str | None = None,
        guiding_question: str | None = None,
        writer_brief: str | None = None,
    ) -> None:
        """
        初始化编排器。

        Args:
            scenario_path: 场景配置文件路径
            output_dir: 输出目录路径
            engine: 运行引擎模式 ("rules" 或 "llm")
            llm_client: LLM 客户端（LLM 模式必需）
            seed: 随机种子，用于规则引擎
            progress_callback: 进度回调函数
            scenario_payload: 内联场景数据（优先级高于 scenario_path）
            outline_path: 导演大纲配置文件路径
            outline_payload: 内联大纲数据
            director_mode: 导演模式覆盖
            guiding_question: 导演问题覆盖
            writer_brief: 导演写作简报覆盖
        """
        logger.info("初始化叙事编排器")
        logger.debug("场景: %s, 引擎: %s, 回合: ?", scenario_path, engine)

        self.scenario_path = scenario_path
        self.output_dir = output_dir
        self.engine = engine
        self.llm_client = llm_client
        self.rng = Random(seed)
        self.progress_callback = progress_callback
        self.scenario_payload = scenario_payload
        self.outline_path = outline_path
        self.outline_payload = outline_payload
        self.director_mode = director_mode
        self.guiding_question = guiding_question
        self.writer_brief = writer_brief

        from app.character_agent import create_character_agent
        from app.director import create_drama_director
        from app.historian import Historian
        from app.novelist import create_novelist
        from app.resolver import WorldResolver

        self.historian = Historian(output_dir)
        trace_callback = self.historian.append_trace_event if engine == "llm" else None
        self.character_agent: RuleCharacterAgent | LLMCharacterAgent = create_character_agent(
            engine=engine,
            rng=self.rng,
            llm_client=llm_client,
            trace_callback=trace_callback,
        )
        self.resolver: WorldResolver = WorldResolver(self.rng)
        self.director: RuleDramaDirector | LLMDramaDirector = create_drama_director(
            engine=engine,
            rng=self.rng,
            llm_client=llm_client,
            trace_callback=trace_callback,
        )
        self.novelist: RuleNovelist | LLMNovelist = create_novelist(
            engine=engine,
            llm_client=llm_client,
            trace_callback=trace_callback,
        )

    def run(self, turns: int) -> dict[str, int | str]:
        """
        执行叙事引擎主循环。

        Args:
            turns: 要执行的回合数

        Returns:
            包含运行结果的字典：
            - engine: 使用的引擎模式
            - turns: 执行的回合数
            - event_count: 生成的事件总数
            - summary_count: 生成的摘要数
            - chapter_count: 生成的章节数
        """
        logger.info("开始叙事引擎运行，共 %d 回合", turns)

        from app.scenario_loader import (
            apply_director_overrides,
            load_scenario,
            load_scenario_payload,
        )

        if self.scenario_payload is not None:
            state = load_scenario_payload(self.scenario_payload)
        else:
            state = load_scenario(self.scenario_path)
        state = apply_director_overrides(
            state=state,
            outline_path=self.outline_path,
            outline_payload=self.outline_payload,
            director_mode=self.director_mode,
            guiding_question=self.guiding_question,
            writer_brief=self.writer_brief,
        )
        all_events: list[EventRecord] = []
        summary_count = 0
        chapter_count = 0

        if self.output_dir.exists():
            logger.info("清理已有输出目录: %s", self.output_dir)
            shutil.rmtree(self.output_dir)
        self.historian.prepare()
        self.historian.write_run_metadata(self._build_run_metadata(turns))
        self.historian.write_state(state)
        self._progress(f"开始运行，共 {turns} 回合。")

        for turn in range(1, turns + 1):
            state.world.time_tick = turn
            self._progress(f"[Turn {turn}/{turns}] 开始角色决策")
            intents = self._collect_intents(state, turn, all_events)
            self._progress(f"[Turn {turn}/{turns}] 裁定世界事件")
            turn_events = self.resolver.resolve_turn(turn, intents, state)
            self._progress(f"[Turn {turn}/{turns}] 导演检查戏剧注入")
            injected = self.director.maybe_inject(turn, all_events + turn_events, state)
            if injected is not None:
                turn_events.append(injected)
                self._progress(f"[Turn {turn}/{turns}] 导演注入事件：{injected.title}")

            all_events.extend(turn_events)
            self._refresh_character_minds(state, turn, prepare_decision=False)
            relation_arc_events = self._build_relationship_arc_events(state, turn)
            if relation_arc_events:
                turn_events.extend(relation_arc_events)
                all_events.extend(relation_arc_events)
                self._progress(
                    f"[Turn {turn}/{turns}] 关系弧新增 {len(relation_arc_events)} 条转折事件"
                )
            state.director_state.record_turn(turn, turn_events, state.world)
            self.historian.append_events(turn_events)
            self.historian.write_state(state)
            self._progress(f"[Turn {turn}/{turns}] 已记录 {len(turn_events)} 条事件")

            if turn % 5 == 0:
                self._progress(f"[Turn {turn}/{turns}] 生成剧情摘要")
                summary = self.novelist.build_summary(turn, all_events, state)
                self.historian.write_summary(turn, summary)
                summary_count += 1

            if turn % 10 == 0:
                chapter_count += 1
                self._progress(f"[Turn {turn}/{turns}] 生成章节草稿")
                chapter = self.novelist.build_chapter(chapter_count, all_events, state)
                self.historian.write_chapter(chapter_count, chapter)

        self.historian.write_run_metadata(
            self._build_run_metadata(
                turns=turns,
                event_count=len(all_events),
                summary_count=summary_count,
                chapter_count=chapter_count,
            )
        )

        logger.info(
            "叙事引擎运行完成: %d 回合, %d 事件, %d 摘要, %d 章节",
            turns,
            len(all_events),
            summary_count,
            chapter_count,
        )

        return {
            "engine": self.engine,
            "turns": turns,
            "event_count": len(all_events),
            "summary_count": summary_count,
            "chapter_count": chapter_count,
        }

    def _build_run_metadata(
        self,
        turns: int,
        event_count: int = 0,
        summary_count: int = 0,
        chapter_count: int = 0,
    ) -> dict[str, object]:
        """构建运行元数据。"""
        payload: dict[str, object] = {
            "engine": self.engine,
            "scenario_path": str(self.scenario_path),
            "inline_scenario_provided": self.scenario_payload is not None,
            "output_dir": str(self.output_dir),
            "turns": turns,
            "event_count": event_count,
            "summary_count": summary_count,
            "chapter_count": chapter_count,
            "outline_path": str(self.outline_path) if self.outline_path is not None else None,
            "inline_outline_provided": self.outline_payload is not None,
            "director_mode_override": self.director_mode,
            "guiding_question_override": self.guiding_question,
            "writer_brief_override": self.writer_brief,
        }
        if self.llm_client is not None:
            payload["llm"] = self.llm_client.routing_summary()
        return payload

    def _collect_intents(
        self,
        state: StoryState,
        turn: int,
        all_events: list[EventRecord],
    ) -> list[Intent]:
        """收集所有角色的意图。"""
        intents: list[Intent] = []
        recent_events = all_events[-6:]
        for character in state.characters.values():
            self._progress(f"[Turn {turn}] 角色决策中：{character.name}")
            self._refresh_character_mind(character, state, turn, prepare_decision=True)
            intent = self.character_agent.choose_intent(character, state, turn, recent_events)
            character.add_inner_thought(
                InnerThought(
                    turn=turn,
                    focus=intent.inner_focus,
                    content=intent.inner_thought,
                    emotional_tone=intent.emotional_tone,
                    target=intent.target or "",
                    contradiction=intent.contradiction,
                )
            )
            character.action_history.append(intent.action)
            if len(character.action_history) > 6:
                character.action_history = character.action_history[-6:]
            intents.append(intent)
        return intents

    def _refresh_character_minds(
        self, state: StoryState, turn: int, prepare_decision: bool
    ) -> None:
        """刷新所有角色的心理状态。"""
        for character in state.characters.values():
            self._refresh_character_mind(character, state, turn, prepare_decision=prepare_decision)

    def _refresh_character_mind(
        self,
        character,
        state: StoryState,
        turn: int,
        prepare_decision: bool,
    ) -> None:
        """刷新单个角色的心理状态。"""
        if prepare_decision:
            character.decay_memories(turn)
            character.reinforce_memories(turn, limit=5)
        relations = [
            relation
            for relation in state.relationships.values()
            if relation.from_name == character.name
        ]
        character.refresh_growth_state(turn, relations)
        character.refresh_relationship_impressions(turn, relations, record_arc=not prepare_decision)

    def _build_relationship_arc_events(self, state: StoryState, turn: int) -> list[EventRecord]:
        """构建关系弧变化事件。"""
        arc_events: list[EventRecord] = []
        seen_pairs: set[tuple[str, ...]] = set()
        for relation in state.relationships.values():
            recent_arcs = [arc for arc in relation.arc_history if arc.turn == turn]
            for arc in recent_arcs:
                pair_key = tuple(sorted((arc.from_name, arc.to_name))) + (arc.to_stage,)
                if pair_key in seen_pairs:
                    continue
                counterpart = state.relationships.get((arc.to_name, arc.from_name))
                counterpart_arc = None
                if counterpart is not None:
                    counterpart_arc = next(
                        (
                            item
                            for item in counterpart.arc_history
                            if item.turn == turn and item.to_stage == arc.to_stage
                        ),
                        None,
                    )
                event = self._relationship_arc_to_event(arc, counterpart_arc)
                arc_events.append(event)
                seen_pairs.add(pair_key)
        return arc_events

    def _relationship_arc_to_event(self, arc, counterpart_arc) -> EventRecord:
        """将关系弧转换为事件记录。"""
        pair = [arc.from_name, arc.to_name]
        if counterpart_arc is not None:
            pair = list(
                dict.fromkeys(
                    [arc.from_name, arc.to_name, counterpart_arc.from_name, counterpart_arc.to_name]
                )
            )

        if arc.to_stage == "稳固盟友":
            title = "同盟关系定型"
            summary = f"{arc.from_name}与{arc.to_name}之间的合作不再只是权宜之计，彼此都开始把对方视为真正可押注的人。"
            tags = ["关系弧", "同盟"]
            question = "这段刚刚稳固下来的同盟，能否扛过下一次更大的试炼？"
        elif arc.to_stage == "危险同盟":
            title = "同盟暗流浮现"
            summary = f"{arc.from_name}与{arc.to_name}之间虽然仍在合作，但戒备和利益心已经悄悄压进这段关系里。"
            tags = ["关系弧", "暗流"]
            question = "这段合作会先兑现价值，还是先迎来背刺？"
        elif arc.to_stage == "公开对手":
            title = "关系正式对立"
            summary = f"{arc.from_name}与{arc.to_name}之间的冲突已经从暗流走上台面，接下来的碰撞只会越来越难回头。"
            tags = ["关系弧", "对立"]
            question = "下一次正面对上时，谁会先逼出对方真正的底牌？"
        elif arc.to_stage == "暗中提防":
            title = "疑心开始成形"
            summary = (
                f"{arc.from_name}对{arc.to_name}的警惕不再只是直觉，而开始变成持续存在的提防。"
            )
            tags = ["关系弧", "怀疑"]
            question = "这份提防会让他先一步避险，还是错过真正的盟友？"
        else:
            title = "关系判断发生偏转"
            summary = arc.summary
            tags = ["关系弧", "变化"]
            question = f"{arc.from_name}与{arc.to_name}之间的下一次互动，会继续加深这种变化吗？"

        return EventRecord(
            turn=arc.turn,
            title=title,
            actors=pair,
            location="人际暗流",
            summary=summary,
            effects={
                "relationships": [],
                "world_flags": [arc.summary],
            },
            secrets_revealed=[],
            open_questions=[question],
            tags=tags,
        )

    def _progress(self, message: str) -> None:
        """输出进度消息。"""
        if self.progress_callback is not None:
            self.progress_callback(message)
