from __future__ import annotations

from collections.abc import Callable
from random import Random

from app.llm_client import OpenAICompatibleLLMClient
from app.models import EventRecord, StoryState
from app.prompts import build_director_prompts


class RuleDramaDirector:
    def __init__(self, rng: Random) -> None:
        self.rng = rng

    def maybe_inject(
        self,
        turn: int,
        recent_events: list[EventRecord],
        state: StoryState,
    ) -> EventRecord | None:
        recent_conflicts = sum(
            1 for event in recent_events[-4:] if "冲突" in event.tags or "升级" in event.tags
        )
        if self._should_push_outline(turn, state, recent_events):
            return self._inject_outline_beat(turn, state)
        if recent_conflicts == 0 or turn in {4, 8, 12}:
            return self._inject_event(turn, state)
        return None

    def _should_push_outline(
        self,
        turn: int,
        state: StoryState,
        recent_events: list[EventRecord],
    ) -> bool:
        if state.director_state.mode not in {"outline", "hybrid"}:
            return False
        if state.director_state.next_pending_beat(turn) is None:
            return False
        recent_progress = any(
            "关系弧" in event.tags or "外部事件" in event.tags for event in recent_events[-3:]
        )
        return turn in {3, 6, 9, 12} or not recent_progress

    def _inject_outline_beat(self, turn: int, state: StoryState) -> EventRecord | None:
        beat = state.director_state.next_pending_beat(turn)
        if beat is None:
            return None
        location = self.rng.choice(state.locations)
        summary = beat.guidance or f"{beat.title}开始真正压进宗门局势，迫使各方重新调整站位。"
        question = f"{beat.title}落地之后，谁会被迫先亮出真正底牌？"
        tag = beat.tags[0] if beat.tags else "大纲"
        state.world.public_events.append(beat.title)
        if question not in state.world.unresolved_hooks:
            state.world.unresolved_hooks.append(question)
        state.world.drama_score += 2
        state.director_state.mark_beat_used(beat.title, turn)
        state.director_state.remember_injection(beat.title, turn)
        return EventRecord(
            turn=turn,
            title=beat.title,
            actors=["导演Agent"],
            location=location,
            summary=summary,
            effects={"relationships": [], "world_flags": [beat.title]},
            secrets_revealed=[],
            open_questions=[question],
            tags=["外部事件", tag, "大纲推动"],
        )

    def _inject_event(self, turn: int, state: StoryState) -> EventRecord:
        location = self.rng.choice(state.locations)
        focus_text = " ".join(
            [
                state.director_state.current_focus,
                state.director_state.guiding_question,
                " ".join(state.world.unresolved_hooks[-3:]),
            ]
        )
        templates = [
            (
                "秘境提前异动",
                "玄月秘境的禁制突然提前震颤，意味着真正的试炼可能比所有人预计得更早开始。",
                "谁提前得知了秘境异动的消息？",
                "异动",
            ),
            (
                "内鬼线索浮现",
                "宗门执事堂流出一条未经证实的消息，暗示有人正向外界出售秘境路径情报。",
                "出售情报的人究竟是外门弟子、内门弟子，还是高层人物？",
                "阴谋",
            ),
            (
                "长老态度转变",
                "一位原本沉默的长老忽然公开表态，使几名角色原本脆弱的平衡瞬间被打破。",
                "这位长老究竟是出于公心，还是另有布局？",
                "权力",
            ),
            (
                "同盟代价浮出水面",
                "几名原本只是私下交换情报的角色，忽然因为彼此牵连而不得不共同承担风险。",
                "这段合作究竟会把谁先拖下水？",
                "关系",
            ),
            (
                "秘密气息被人察觉",
                "某股不该出现的异常气息在宗门一角短暂泄露，让少数人开始怀疑有人在隐藏真正底牌。",
                "最先察觉异常的人，会不会顺藤摸瓜碰到真正的秘密？",
                "秘密",
            ),
        ]
        prioritized = self._prioritize_templates(templates, focus_text)
        title, summary, question, tag = self._pick_unused_template(prioritized, state)
        state.world.public_events.append(title)
        if question not in state.world.unresolved_hooks:
            state.world.unresolved_hooks.append(question)
        state.world.drama_score += 2
        state.director_state.remember_injection(title, turn)
        return EventRecord(
            turn=turn,
            title=title,
            actors=["天道局势"],
            location=location,
            summary=summary,
            effects={"relationships": [], "world_flags": [title]},
            secrets_revealed=[],
            open_questions=[question],
            tags=["外部事件", tag],
        )

    def _prioritize_templates(
        self,
        templates: list[tuple[str, str, str, str]],
        focus_text: str,
    ) -> list[tuple[str, str, str, str]]:
        if any(keyword in focus_text for keyword in ("同盟", "关系", "合作")):
            priority = {"关系": 0, "秘密": 1, "权力": 2, "异动": 3, "阴谋": 4}
        elif any(keyword in focus_text for keyword in ("秘密", "底牌", "失守")):
            priority = {"秘密": 0, "阴谋": 1, "异动": 2, "关系": 3, "权力": 4}
        elif any(keyword in focus_text for keyword in ("名额", "长老", "权力")):
            priority = {"权力": 0, "阴谋": 1, "关系": 2, "异动": 3, "秘密": 4}
        else:
            priority = {"异动": 0, "阴谋": 1, "权力": 2, "关系": 3, "秘密": 4}
        return sorted(templates, key=lambda item: priority.get(item[3], 99))

    def _pick_unused_template(
        self,
        templates: list[tuple[str, str, str, str]],
        state: StoryState,
    ) -> tuple[str, str, str, str]:
        used = set(state.director_state.used_event_titles)
        for template in templates:
            if template[0] not in used:
                return template
        return templates[0]


class LLMDramaDirector:
    def __init__(
        self,
        rng: Random,
        llm_client: OpenAICompatibleLLMClient,
        fallback_director: RuleDramaDirector,
        trace_callback: Callable[[dict], None] | None = None,
    ) -> None:
        self.rng = rng
        self.llm_client = llm_client
        self.fallback_director = fallback_director
        self.trace_callback = trace_callback

    def maybe_inject(
        self,
        turn: int,
        recent_events: list[EventRecord],
        state: StoryState,
    ) -> EventRecord | None:
        if self._is_on_cooldown(turn, recent_events):
            self._trace(
                {
                    "component": "director",
                    "status": "skipped",
                    "turn": turn,
                    "provider": self.llm_client.config.provider,
                    "model": self.llm_client.resolve_model(task="director"),
                    "transport": self.llm_client.last_transport_used,
                    "reason": "cooldown",
                }
            )
            return None

        system_prompt, user_prompt = build_director_prompts(turn, recent_events, state)
        try:
            payload = self.llm_client.chat_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.8,
                task="director",
            )
            self._trace(
                {
                    "component": "director",
                    "status": "llm_success",
                    "turn": turn,
                    "provider": self.llm_client.config.provider,
                    "model": self.llm_client.resolve_model(task="director"),
                    "transport": self.llm_client.last_transport_used,
                    "should_inject": payload.get("should_inject"),
                    "title": payload.get("title"),
                }
            )
        except Exception as exc:
            self._trace(
                {
                    "component": "director",
                    "status": "fallback",
                    "turn": turn,
                    "provider": self.llm_client.config.provider,
                    "model": self.llm_client.resolve_model(task="director"),
                    "transport": self.llm_client.last_transport_used,
                    "error": str(exc),
                }
            )
            return self.fallback_director.maybe_inject(turn, recent_events, state)

        should_inject = bool(payload.get("should_inject"))
        if not should_inject:
            return None

        title = str(payload.get("title", "")).strip()
        summary = str(payload.get("summary", "")).strip()
        question = str(payload.get("question", "")).strip()
        tag = str(payload.get("tag", "")).strip() or "异动"
        raw_location = payload.get("location")
        location = (
            raw_location
            if isinstance(raw_location, str) and raw_location in state.locations
            else self.rng.choice(state.locations)
        )

        if not title or not summary or not question:
            return self.fallback_director.maybe_inject(turn, recent_events, state)
        if self._looks_redundant(title, recent_events, state):
            self._trace(
                {
                    "component": "director",
                    "status": "skipped",
                    "turn": turn,
                    "provider": self.llm_client.config.provider,
                    "model": self.llm_client.resolve_model(task="director"),
                    "transport": self.llm_client.last_transport_used,
                    "reason": f"redundant_title:{title}",
                }
            )
            return None

        state.world.public_events.append(title)
        if question not in state.world.unresolved_hooks:
            state.world.unresolved_hooks.append(question)
        state.world.drama_score += 2
        beat_title = str(payload.get("beat_title", "")).strip()
        if beat_title:
            state.director_state.mark_beat_used(beat_title, turn)
        state.director_state.remember_injection(title, turn)

        return EventRecord(
            turn=turn,
            title=title,
            actors=["导演Agent"],
            location=location,
            summary=summary,
            effects={"relationships": [], "world_flags": [title]},
            secrets_revealed=[],
            open_questions=[question],
            tags=["外部事件", tag],
        )

    def _trace(self, payload: dict) -> None:
        if self.trace_callback is not None:
            self.trace_callback(payload)

    def _is_on_cooldown(self, turn: int, recent_events: list[EventRecord]) -> bool:
        recent_external_turns = [
            event.turn for event in recent_events[-4:] if "外部事件" in event.tags
        ]
        if not recent_external_turns:
            return False
        return turn - recent_external_turns[-1] < 2

    def _looks_redundant(
        self,
        title: str,
        recent_events: list[EventRecord],
        state: StoryState,
    ) -> bool:
        normalized = title.replace(" ", "")
        used_titles = [item.replace(" ", "") for item in state.director_state.used_event_titles]
        if normalized in used_titles:
            return True
        recent_titles = [
            event.title.replace(" ", "") for event in recent_events[-6:] if "外部事件" in event.tags
        ]
        if normalized in recent_titles:
            return True
        keywords = ["异动", "提前开启", "真相", "血雾", "传音符"]
        normalized_hit = {word for word in keywords if word in normalized}
        if not normalized_hit:
            return False
        for old_title in recent_titles:
            if normalized_hit & {word for word in keywords if word in old_title}:
                return True
        return False


def create_drama_director(
    engine: str,
    rng: Random,
    llm_client: OpenAICompatibleLLMClient | None = None,
    trace_callback: Callable[[dict], None] | None = None,
) -> RuleDramaDirector | LLMDramaDirector:
    rule_director = RuleDramaDirector(rng)
    if engine == "llm":
        if llm_client is None:
            raise ValueError("LLM 模式缺少 llm_client。")
        return LLMDramaDirector(
            rng=rng,
            llm_client=llm_client,
            fallback_director=rule_director,
            trace_callback=trace_callback,
        )
    return rule_director


DramaDirector = RuleDramaDirector
