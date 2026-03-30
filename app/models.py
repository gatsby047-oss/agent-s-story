from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from typing import Any

STORY_ACTIONS = ("investigate", "challenge", "ally", "conceal", "explore", "cultivate")


@dataclass
class WorldState:
    world_name: str
    phase: str
    time_tick: int
    public_events: list[str]
    hidden_threads: list[str]
    rules: dict[str, Any]
    drama_score: int = 0
    unresolved_hooks: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EmotionState:
    joy: int = 0
    anger: int = 0
    fear: int = 0
    stress: int = 0
    hope: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def apply_delta(
        self,
        joy: int = 0,
        anger: int = 0,
        fear: int = 0,
        stress: int = 0,
        hope: int = 0,
    ) -> None:
        self.joy = _clamp_emotion(self.joy + joy)
        self.anger = _clamp_emotion(self.anger + anger)
        self.fear = _clamp_emotion(self.fear + fear)
        self.stress = _clamp_emotion(self.stress + stress)
        self.hope = _clamp_emotion(self.hope + hope)


@dataclass
class MemoryEntry:
    layer: str
    memory_type: str
    content: str
    importance: int
    emotion: str
    actors: list[str]
    turn: int
    valence: int = 0
    emotional_intensity: int = 0
    times_recalled: int = 0
    last_recalled_turn: int | None = None
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["type"] = data.pop("memory_type")
        return data

    def recall_score(self, current_turn: int | None = None) -> float:
        anchor_bonus = 1.5 if self.memory_type in {"relationship", "secret"} else 0.0
        age = 0 if current_turn is None else max(0, current_turn - self.turn)
        decay = 0.65 if self.layer == "short" else 0.2
        rehearsal_bonus = min(3.0, self.times_recalled * 0.45)
        freshness_bonus = 0.0
        if current_turn is not None and self.last_recalled_turn is not None:
            freshness_bonus = max(0.0, 1.8 - (current_turn - self.last_recalled_turn) * 0.3)
        return (
            self.importance * 1.8
            + self.emotional_intensity * 1.5
            + abs(self.valence) * 1.2
            + anchor_bonus
            + rehearsal_bonus
            + freshness_bonus
            - age * decay
        )

    def should_be_long_term(self) -> bool:
        return (
            self.importance >= 7
            or self.emotional_intensity >= 7
            or abs(self.valence) >= 4
            or self.memory_type in {"relationship", "secret"}
        )

    def reinforce(self, current_turn: int) -> None:
        self.times_recalled += 1
        self.last_recalled_turn = current_turn
        if self.times_recalled >= 2 and self.layer == "short" and self.importance >= 5:
            self.layer = "long"
        if self.times_recalled >= 3 and self.importance < 10:
            self.importance += 1


@dataclass
class GrowthState:
    arc_stage: str = "谨慎观望期"
    dominant_impulse: str = "先看清局势，再决定是否下注。"
    pressure_response: str = "倾向克制自保。"
    trust_anchor: str = ""
    rivalry_anchor: str = ""
    behavior_biases: dict[str, int] = field(default_factory=lambda: dict.fromkeys(STORY_ACTIONS, 0))
    updated_turn: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RelationshipArc:
    turn: int
    from_name: str
    to_name: str
    from_stage: str
    to_stage: str
    summary: str
    trigger_tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["from"] = data.pop("from_name")
        data["to"] = data.pop("to_name")
        return data


@dataclass
class StoryBeat:
    title: str
    guidance: str = ""
    source: str = "outline"
    status: str = "pending"
    target_turn: int = 0
    resolved_turn: int = 0
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DirectorState:
    mode: str = "hybrid"
    premise: str = ""
    guiding_question: str = ""
    writer_brief: str = ""
    outline_beats: list[StoryBeat] = field(default_factory=list)
    memory_notes: list[str] = field(default_factory=list)
    used_event_titles: list[str] = field(default_factory=list)
    current_focus: str = ""
    last_injected_turn: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "premise": self.premise,
            "guiding_question": self.guiding_question,
            "writer_brief": self.writer_brief,
            "outline_beats": [beat.to_dict() for beat in self.outline_beats],
            "memory_notes": self.memory_notes,
            "used_event_titles": self.used_event_titles,
            "current_focus": self.current_focus,
            "last_injected_turn": self.last_injected_turn,
        }

    def pending_beats(self) -> list[StoryBeat]:
        return [beat for beat in self.outline_beats if beat.status == "pending"]

    def next_pending_beat(self, turn: int, allow_future: bool = False) -> StoryBeat | None:
        for beat in self.pending_beats():
            if beat.target_turn <= 0 or turn >= beat.target_turn:
                return beat
        pending = self.pending_beats()
        return pending[0] if allow_future and pending else None

    def record_turn(self, turn: int, events: list[EventRecord], world: WorldState) -> None:
        important = [
            event
            for event in events
            if {"关系弧", "冲突", "秘密", "机缘", "外部事件"} & set(event.tags)
        ] or events[-2:]
        for event in important[-3:]:
            note = f"第{turn}回合：{event.title} - {event.summary}"
            if note not in self.memory_notes:
                self.memory_notes.append(note)
        self.memory_notes = self.memory_notes[-12:]
        next_beat = self.next_pending_beat(turn, allow_future=self.mode != "free")
        if self.mode != "free" and next_beat is not None:
            self.current_focus = next_beat.title
        elif world.unresolved_hooks:
            self.current_focus = world.unresolved_hooks[-1]
        elif not self.current_focus:
            self.current_focus = "继续加深人物关系与暗线冲突"

    def mark_beat_used(self, beat_title: str, turn: int) -> None:
        for beat in self.outline_beats:
            if beat.title == beat_title and beat.status == "pending":
                beat.status = "used"
                beat.resolved_turn = turn
                break
        next_beat = self.next_pending_beat(turn, allow_future=True)
        self.current_focus = next_beat.title if next_beat is not None else self.current_focus

    def remember_injection(self, title: str, turn: int) -> None:
        if title not in self.used_event_titles:
            self.used_event_titles.append(title)
        self.used_event_titles = self.used_event_titles[-12:]
        self.last_injected_turn = turn


@dataclass
class InnerThought:
    turn: int
    focus: str
    content: str
    emotional_tone: str
    target: str = ""
    contradiction: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CharacterProfile:
    name: str
    identity: str
    realm: str
    personality: list[str]
    desire: str
    bottom_line: str
    secret: str
    current_goal: str
    resources: list[str]
    fear: str = ""
    biases: list[str] = field(default_factory=list)
    status: str = "平稳"
    private_memory: list[str] = field(default_factory=list)
    action_history: list[str] = field(default_factory=list)
    emotion_state: EmotionState = field(default_factory=EmotionState)
    short_term_memories: list[MemoryEntry] = field(default_factory=list)
    long_term_memories: list[MemoryEntry] = field(default_factory=list)
    growth_notes: list[str] = field(default_factory=list)
    growth_state: GrowthState = field(default_factory=GrowthState)
    inner_thoughts: list[InnerThought] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "identity": self.identity,
            "realm": self.realm,
            "personality": self.personality,
            "desire": self.desire,
            "fear": self.fear,
            "bottom_line": self.bottom_line,
            "secret": self.secret,
            "current_goal": self.current_goal,
            "resources": self.resources,
            "biases": self.biases,
            "status": self.status,
            "private_memory": self.private_memory,
            "action_history": self.action_history,
            "emotion_state": self.emotion_state.to_dict(),
            "short_term_memories": [memory.to_dict() for memory in self.short_term_memories],
            "long_term_memories": [memory.to_dict() for memory in self.long_term_memories],
            "growth_notes": self.growth_notes,
            "growth_state": self.growth_state.to_dict(),
            "inner_thoughts": [thought.to_dict() for thought in self.inner_thoughts],
        }

    def add_memory(self, memory: MemoryEntry) -> None:
        self.short_term_memories = self._merge_memories(self.short_term_memories + [memory])[-10:]
        if memory.should_be_long_term():
            promoted = replace(memory, layer="long")
            self.long_term_memories = self._merge_memories(self.long_term_memories + [promoted])[
                -12:
            ]

    def ranked_memories(self, current_turn: int | None = None, limit: int = 5) -> list[MemoryEntry]:
        combined = self._merge_memories(self.long_term_memories + self.short_term_memories)
        combined.sort(
            key=lambda item: (item.recall_score(current_turn), item.turn),
            reverse=True,
        )
        return combined[:limit]

    def add_inner_thought(self, thought: InnerThought) -> None:
        self.inner_thoughts.append(thought)
        self.inner_thoughts = self.inner_thoughts[-8:]

    def latest_inner_thoughts(self, limit: int = 3) -> list[InnerThought]:
        return self.inner_thoughts[-limit:]

    def reinforce_memories(self, current_turn: int, limit: int = 4) -> list[MemoryEntry]:
        selected = self.ranked_memories(current_turn=current_turn, limit=limit)
        selected_keys = {(memory.memory_type, memory.content) for memory in selected}
        self.short_term_memories = self._reinforce_selected(
            self.short_term_memories, selected_keys, current_turn
        )
        self.long_term_memories = self._reinforce_selected(
            self.long_term_memories, selected_keys, current_turn
        )
        self._normalize_memory_layers()
        return self.ranked_memories(current_turn=current_turn, limit=limit)

    def decay_memories(self, current_turn: int) -> None:
        self.short_term_memories = self._decay_pool(
            memories=self.short_term_memories,
            current_turn=current_turn,
            minimum_score=7.5,
            keep_limit=8,
        )
        retained_long = self._decay_pool(
            memories=self.long_term_memories,
            current_turn=current_turn,
            minimum_score=8.5,
            keep_limit=12,
            allow_fading=False,
        )
        self.long_term_memories = [
            replace(memory, layer="long") if memory.layer != "long" else memory
            for memory in retained_long
        ]
        self._normalize_memory_layers()

    def refresh_growth_state(self, current_turn: int, relationships: list[Relationship]) -> None:
        memories = self.ranked_memories(current_turn=current_turn, limit=6)
        biases = dict.fromkeys(STORY_ACTIONS, 0)

        trust_anchor_relation = self._best_relation(
            relationships,
            lambda item: item.trust
            + item.closeness
            + item.utility
            + item.admiration
            - item.suspicion,
            threshold=2,
        )
        rivalry_anchor_relation = self._best_relation(
            relationships,
            lambda item: item.hostility + item.fear + item.jealousy + item.suspicion,
            threshold=3,
        )

        humiliations = [
            memory
            for memory in memories
            if memory.emotion in {"屈辱", "压迫"}
            or (memory.valence <= -3 and "冲突" in memory.tags)
        ]
        bond_memories = [
            memory
            for memory in memories
            if memory.memory_type == "relationship" and memory.valence >= 3
        ]
        secret_pressure = [
            memory for memory in memories if memory.memory_type == "secret" or "秘密" in memory.tags
        ]
        opportunity_memories = [
            memory for memory in memories if "机缘" in memory.tags or "探索" in memory.tags
        ]

        stage = "谨慎观望期"
        impulse = "先看清局势，再决定是否下注。"
        pressure = "倾向克制自保。"

        if (self.emotion_state.stress >= 72 or self.emotion_state.fear >= 65) and self.secret:
            stage = "秘密自保期"
            impulse = "先守住底牌，避免在局势最乱的时候暴露。"
            pressure = "遇到压迫时更愿意隐藏、绕开和试探。"
            biases["conceal"] += 3
            biases["investigate"] += 2
            biases["cultivate"] += 1
        elif len(bond_memories) >= 2 and trust_anchor_relation is not None:
            stage = "试探结盟期"
            impulse = f"愿意围绕{trust_anchor_relation.to_name}押一次合作。"
            pressure = "压力上来时更愿意保护少数可信的人。"
            biases["ally"] += 3
            biases["investigate"] += 1
        elif (
            len(humiliations) >= 2 or self.emotion_state.anger >= 68
        ) and rivalry_anchor_relation is not None:
            stage = "锋芒反击期"
            impulse = f"想把积累的羞辱和怒意还给{rivalry_anchor_relation.to_name}。"
            pressure = "遇到压迫时更容易主动碰撞。"
            biases["challenge"] += 3
            biases["investigate"] += 1
        elif opportunity_memories and (
            self.emotion_state.joy >= 48 or self.emotion_state.hope >= 52
        ):
            stage = "逐机冒险期"
            impulse = "想抢在众人之前摸到新的机缘。"
            pressure = "会为了先手优势承担更多风险。"
            biases["explore"] += 3
            biases["challenge"] += 1
        else:
            stage = "谨慎积势期"
            impulse = "维持观察与积累，等待更清晰的突破口。"
            pressure = "更倾向于先调查、再出手。"
            biases["investigate"] += 2
            biases["cultivate"] += 1

        if secret_pressure and stage != "秘密自保期":
            biases["conceal"] += 1
        if trust_anchor_relation is not None:
            biases["ally"] += 1
        if rivalry_anchor_relation is not None:
            biases["challenge"] += 1

        self.growth_state = GrowthState(
            arc_stage=stage,
            dominant_impulse=impulse,
            pressure_response=pressure,
            trust_anchor=trust_anchor_relation.to_name if trust_anchor_relation else "",
            rivalry_anchor=rivalry_anchor_relation.to_name if rivalry_anchor_relation else "",
            behavior_biases=biases,
            updated_turn=current_turn,
        )

    def refresh_relationship_impressions(
        self,
        current_turn: int,
        relationships: list[Relationship],
        record_arc: bool = False,
    ) -> None:
        memories = self.ranked_memories(current_turn=current_turn, limit=10)
        for relation in relationships:
            previous_stage = relation.stage
            related_memories = [memory for memory in memories if relation.to_name in memory.actors]
            stage = self._derive_relationship_stage(relation)
            tags = self._derive_relationship_tags(relation, related_memories, current_turn)
            relation.stage = stage
            relation.impression_tags = tags[:4]
            relation.recent_impression = self._build_relationship_impression(
                relation=relation,
                stage=stage,
                memories=related_memories,
                current_turn=current_turn,
            )
            if record_arc and stage != previous_stage and stage != "关系未定":
                relation.arc_history.append(
                    RelationshipArc(
                        turn=current_turn,
                        from_name=relation.from_name,
                        to_name=relation.to_name,
                        from_stage=previous_stage,
                        to_stage=stage,
                        summary=self._build_relationship_arc_summary(
                            relation=relation,
                            from_stage=previous_stage,
                            to_stage=stage,
                        ),
                        trigger_tags=tags[:3],
                    )
                )
                relation.arc_history = relation.arc_history[-8:]
            relation.last_updated_turn = current_turn

    def _merge_memories(self, memories: list[MemoryEntry]) -> list[MemoryEntry]:
        merged: dict[tuple[str, str], MemoryEntry] = {}
        for memory in memories:
            key = (memory.memory_type, memory.content)
            current = merged.get(key)
            if current is None or self._memory_priority(memory) >= self._memory_priority(current):
                merged[key] = memory
        return list(merged.values())

    def _memory_priority(self, memory: MemoryEntry) -> tuple[float, int]:
        return (memory.recall_score(memory.turn), memory.turn)

    def _reinforce_selected(
        self,
        memories: list[MemoryEntry],
        selected_keys: set[tuple[str, str]],
        current_turn: int,
    ) -> list[MemoryEntry]:
        updated: list[MemoryEntry] = []
        for memory in memories:
            item = replace(memory)
            if (item.memory_type, item.content) in selected_keys:
                item.reinforce(current_turn)
            updated.append(item)
        return updated

    def _decay_pool(
        self,
        memories: list[MemoryEntry],
        current_turn: int,
        minimum_score: float,
        keep_limit: int,
        allow_fading: bool = True,
    ) -> list[MemoryEntry]:
        decayed: list[MemoryEntry] = []
        for memory in self._merge_memories(memories):
            item = replace(memory)
            age = max(0, current_turn - item.turn)
            unrecalled_turns = (
                age
                if item.last_recalled_turn is None
                else max(0, current_turn - item.last_recalled_turn)
            )
            if allow_fading and age >= 3 and unrecalled_turns >= 2 and item.importance > 1:
                item.importance -= 1
            if allow_fading and age >= 4 and unrecalled_turns >= 3 and item.emotional_intensity > 1:
                item.emotional_intensity -= 1
            score = item.recall_score(current_turn)
            if score >= minimum_score or item.should_be_long_term():
                decayed.append(item)
        decayed.sort(key=lambda item: (item.recall_score(current_turn), item.turn), reverse=True)
        return decayed[:keep_limit]

    def _normalize_memory_layers(self) -> None:
        promoted = [
            replace(memory, layer="long")
            for memory in self.short_term_memories
            if memory.layer == "long" or memory.should_be_long_term()
        ]
        short_candidates = [
            replace(memory, layer="short") if memory.layer != "short" else memory
            for memory in self.short_term_memories
            if memory.layer == "short" and not memory.should_be_long_term()
        ]
        self.long_term_memories = self._merge_memories(self.long_term_memories + promoted)
        long_keys = {(memory.memory_type, memory.content) for memory in self.long_term_memories}
        self.short_term_memories = [
            memory
            for memory in self._merge_memories(short_candidates)
            if (memory.memory_type, memory.content) not in long_keys
        ][-10:]
        self.long_term_memories = self._merge_memories(self.long_term_memories)[-12:]

    def _best_relation(
        self,
        relationships: list[Relationship],
        score_fn,
        threshold: int,
    ) -> Relationship | None:
        if not relationships:
            return None
        ordered = sorted(relationships, key=score_fn, reverse=True)
        if score_fn(ordered[0]) < threshold:
            return None
        return ordered[0]

    def _derive_relationship_stage(self, relation: Relationship) -> str:
        support_score = relation.trust + relation.closeness + relation.utility + relation.admiration
        threat_score = relation.hostility + relation.fear + relation.jealousy + relation.suspicion
        if support_score >= 8 and threat_score <= 4:
            return "稳固盟友"
        if support_score >= 6 and threat_score >= 5:
            return "危险同盟"
        if threat_score >= 10:
            return "公开对手"
        if relation.suspicion >= 4 and relation.trust <= 1:
            return "暗中提防"
        if relation.utility >= 4 and support_score < 6:
            return "利益试探"
        if relation.admiration >= 3 and relation.hostility <= 2:
            return "谨慎认可"
        return "关系未定"

    def _derive_relationship_tags(
        self,
        relation: Relationship,
        memories: list[MemoryEntry],
        current_turn: int,
    ) -> list[str]:
        tags: list[str] = []
        if relation.trust > 0 or relation.closeness > 0:
            tags.append("可合作")
        if relation.utility >= 3:
            tags.append("值得利用")
        if relation.hostility >= 3 or relation.fear >= 3:
            tags.append("危险")
        if relation.suspicion >= 3:
            tags.append("需提防")
        if relation.admiration >= 3:
            tags.append("值得高看")
        if relation.jealousy >= 3:
            tags.append("容易失衡")
        if memories:
            top_memory = max(memories, key=lambda item: item.recall_score(current_turn))
            if top_memory.valence >= 3:
                tags.append("记着好处")
            elif top_memory.valence <= -3:
                tags.append("记着伤害")
        return list(dict.fromkeys(tags))

    def _build_relationship_impression(
        self,
        relation: Relationship,
        stage: str,
        memories: list[MemoryEntry],
        current_turn: int,
    ) -> str:
        target = relation.to_name
        stage_text = {
            "稳固盟友": f"{target}目前是少数能并肩的人，但仍不能把所有底牌都交出去。",
            "危险同盟": f"{target}可以合作，却随时可能因利益改口，必须留后手。",
            "公开对手": f"{target}已经是摆到台面上的对手，下一次碰面多半还会升级。",
            "暗中提防": f"{target}知道得太多，表面平静，实则必须一直盯着。",
            "利益试探": f"{target}有利用价值，但关系仍停在试探层，不能交心。",
            "谨慎认可": f"{target}的能力值得高看，但还没到能放心靠近的地步。",
            "关系未定": f"{target}仍在观察期，暂时不能太早下定论。",
        }[stage]

        memory_text = ""
        if memories:
            top_memory = max(memories, key=lambda item: item.recall_score(current_turn))
            if top_memory.valence >= 3:
                memory_text = "他记得对方曾给过自己一点转机。"
            elif top_memory.valence <= -3:
                memory_text = "他记得对方带来的压迫和不适。"
            elif top_memory.memory_type == "secret":
                memory_text = "他隐约觉得对方已经碰到了自己的秘密边缘。"
            elif "调查" in top_memory.tags:
                memory_text = "他总觉得对方在观察什么。"

        anchor_text = ""
        if self.growth_state.trust_anchor == target:
            anchor_text = "这是他当前最愿意押一次合作的人。"
        elif self.growth_state.rivalry_anchor == target:
            anchor_text = "这也是他现在最在意的竞争对手。"

        return "".join(part for part in [stage_text, memory_text, anchor_text] if part)

    def _build_relationship_arc_summary(
        self,
        relation: Relationship,
        from_stage: str,
        to_stage: str,
    ) -> str:
        target = relation.to_name
        if to_stage == "稳固盟友":
            return f"对{target}的判断从“{from_stage}”转向“稳固盟友”，合作意愿明显定型。"
        if to_stage == "危险同盟":
            return f"对{target}的判断从“{from_stage}”滑向“危险同盟”，合作与提防开始并存。"
        if to_stage == "公开对手":
            return f"对{target}的判断从“{from_stage}”升级为“公开对手”，关系已很难退回暗流状态。"
        if to_stage == "暗中提防":
            return f"对{target}的判断从“{from_stage}”转成“暗中提防”，警惕心已经压过善意。"
        if to_stage == "利益试探":
            return f"对{target}的判断从“{from_stage}”变成“利益试探”，开始更多从筹码角度衡量对方。"
        if to_stage == "谨慎认可":
            return f"对{target}的判断从“{from_stage}”走向“谨慎认可”，能力被真正看在眼里。"
        return f"对{target}的关系判断从“{from_stage}”变成“{to_stage}”。"


@dataclass
class Relationship:
    from_name: str
    to_name: str
    trust: int = 0
    hostility: int = 0
    dependency: int = 0
    suspicion: int = 0
    closeness: int = 0
    admiration: int = 0
    fear: int = 0
    jealousy: int = 0
    utility: int = 0
    recent_impression: str = ""
    stage: str = "关系未定"
    impression_tags: list[str] = field(default_factory=list)
    last_updated_turn: int = 0
    arc_history: list[RelationshipArc] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["arc_history"] = [arc.to_dict() for arc in self.arc_history]
        data["from"] = data.pop("from_name")
        data["to"] = data.pop("to_name")
        return data


@dataclass
class Intent:
    actor: str
    action: str
    target: str | None
    reason: str
    risk_level: str
    inner_thought: str = ""
    inner_focus: str = ""
    emotional_tone: str = ""
    contradiction: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EventRecord:
    turn: int
    title: str
    actors: list[str]
    location: str
    summary: str
    effects: dict[str, Any]
    secrets_revealed: list[str]
    open_questions: list[str]
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class StoryState:
    world: WorldState
    characters: dict[str, CharacterProfile]
    relationships: dict[tuple[str, str], Relationship]
    locations: list[str]
    chapter_style: dict[str, Any]
    meta: dict[str, Any]
    director_state: DirectorState = field(default_factory=DirectorState)

    def to_snapshot(self) -> dict[str, Any]:
        return {
            "world": self.world.to_dict(),
            "characters": {
                name: character.to_dict() for name, character in self.characters.items()
            },
            "relationships": [
                relationship.to_dict() for relationship in self.relationships.values()
            ],
            "locations": self.locations,
            "chapter_style": self.chapter_style,
            "meta": self.meta,
            "director_state": self.director_state.to_dict(),
        }


def _clamp_emotion(value: int) -> int:
    return max(0, min(100, value))
