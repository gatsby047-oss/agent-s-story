from __future__ import annotations

from collections import defaultdict
from random import Random

from app.models import CharacterProfile, EventRecord, Intent, MemoryEntry, Relationship, StoryState


class WorldResolver:
    def __init__(self, rng: Random) -> None:
        self.rng = rng

    def resolve_turn(
        self, turn: int, intents: list[Intent], state: StoryState
    ) -> list[EventRecord]:
        events: list[EventRecord] = []
        for intent in intents:
            actor = state.characters[intent.actor]
            target_name = intent.target
            target = state.characters.get(target_name) if target_name else None
            location = self.rng.choice(state.locations)
            event = self._resolve_intent(turn, actor, target, intent, location, state)
            events.append(event)
        return self._merge_similar_conflicts(events)

    def _resolve_intent(
        self,
        turn: int,
        actor: CharacterProfile,
        target: CharacterProfile | None,
        intent: Intent,
        location: str,
        state: StoryState,
    ) -> EventRecord:
        if intent.action == "investigate":
            return self._resolve_investigation(turn, actor, target, location, state)
        if intent.action == "challenge":
            return self._resolve_challenge(turn, actor, target, location, state)
        if intent.action == "ally":
            return self._resolve_alliance(turn, actor, target, location, state)
        if intent.action == "conceal":
            return self._resolve_concealment(turn, actor, location, state)
        if intent.action == "explore":
            return self._resolve_explore(turn, actor, location, state)
        return self._resolve_cultivation(turn, actor, location, state)

    def _resolve_investigation(
        self,
        turn: int,
        actor: CharacterProfile,
        target: CharacterProfile | None,
        location: str,
        state: StoryState,
    ) -> EventRecord:
        hook = self._peek_hook(state)
        summary = f"{actor.name}在{location}暗中查探，察觉到与“{hook}”有关的异常痕迹。"
        actor.private_memory.append(summary)
        actor.emotion_state.apply_delta(stress=4, hope=3)
        self._remember(
            actor,
            turn=turn,
            memory_type="event",
            content=summary,
            importance=6,
            emotion="警觉",
            actors=[actor.name] + ([target.name] if target else []),
            valence=1,
            tags=["调查", "暗线"],
        )
        state.world.drama_score += 1
        if target:
            relation = self._ensure_relationship(state, actor.name, target.name)
            relation.suspicion += 1
            relation.utility += 1
            relation.recent_impression = f"{target.name}身上可能藏着与暗线有关的线索。"
            target.emotion_state.apply_delta(stress=2)
            self._remember(
                target,
                turn=turn,
                memory_type="relationship",
                content=f"{actor.name}似乎在暗中留意自己的一举一动。",
                importance=5,
                emotion="戒备",
                actors=[actor.name, target.name],
                valence=-1,
                tags=["被观察", "调查"],
            )
        return EventRecord(
            turn=turn,
            title=f"{actor.name}追查暗线",
            actors=[actor.name] + ([target.name] if target else []),
            location=location,
            summary=summary,
            effects={
                "relationships": (
                    [self._relationship_change(actor.name, target.name, suspicion_delta=1)]
                    if target
                    else []
                ),
                "world_flags": [hook],
            },
            secrets_revealed=[],
            open_questions=[f"{hook}背后真正的推动者是谁？"],
            tags=["调查", "暗线"],
        )

    def _resolve_challenge(
        self,
        turn: int,
        actor: CharacterProfile,
        target: CharacterProfile | None,
        location: str,
        state: StoryState,
    ) -> EventRecord:
        opponent = target.name if target else "某位同门"
        summary = f"{actor.name}在{location}公开向{opponent}施压，围绕秘境资格与立场问题爆发锋芒。"
        state.world.drama_score += 2
        state.world.public_events.append(f"{actor.name}与{opponent}之间的矛盾升级")
        relation = self._ensure_relationship(state, actor.name, opponent)
        relation.hostility += 2
        relation.fear += 1
        relation.jealousy += 1
        relation.recent_impression = f"{opponent}是必须压制的竞争者。"
        if target:
            reverse = self._ensure_relationship(state, target.name, actor.name)
            reverse.hostility += 1
            reverse.fear += 2
            reverse.recent_impression = f"{actor.name}当众施压，逼迫自己提前应对。"
        actor.status = "锋芒毕露"
        actor.emotion_state.apply_delta(anger=4, stress=2, hope=2)
        self._remember(
            actor,
            turn=turn,
            memory_type="event",
            content=summary,
            importance=7,
            emotion="压迫",
            actors=[actor.name, opponent],
            valence=-1,
            tags=["冲突", "竞争"],
        )
        if target:
            target.status = "受到压力"
            target.emotion_state.apply_delta(anger=5, fear=3, stress=5)
            self._remember(
                target,
                turn=turn,
                memory_type="event",
                content=f"{actor.name}在{location}当众向自己施压，逼迫自己表态。",
                importance=8,
                emotion="屈辱",
                actors=[actor.name, target.name],
                valence=-4,
                tags=["冲突", "屈辱"],
            )
        return EventRecord(
            turn=turn,
            title="名额争端升级",
            actors=[actor.name, opponent],
            location=location,
            summary=summary,
            effects={
                "relationships": [
                    self._relationship_change(actor.name, opponent, hostility_delta=2),
                    self._relationship_change(actor.name, opponent, fear_delta=1, jealousy_delta=1),
                    self._relationship_change(
                        opponent, actor.name, hostility_delta=1, fear_delta=2
                    ),
                ],
                "world_flags": [f"{location}的紧张气氛迅速蔓延"],
            },
            secrets_revealed=[],
            open_questions=[f"{opponent}会如何回应{actor.name}的试探与挑衅？"],
            tags=["冲突", "竞争"],
        )

    def _resolve_alliance(
        self,
        turn: int,
        actor: CharacterProfile,
        target: CharacterProfile | None,
        location: str,
        state: StoryState,
    ) -> EventRecord:
        partner = target.name if target else "一位暂时可靠的同伴"
        summary = f"{actor.name}在{location}试图与{partner}交换情报，双方形成了一层脆弱同盟。"
        actor.private_memory.append(f"与{partner}达成暂时同盟。")
        self._append_hook_if_missing(state, f"{actor.name}与{partner}之间的同盟能否经受秘境考验")
        relation = self._ensure_relationship(state, actor.name, partner)
        relation.trust += 2
        relation.dependency += 1
        relation.closeness += 2
        relation.utility += 2
        relation.recent_impression = f"{partner}暂时值得合作，但仍需保留底牌。"
        actor.emotion_state.apply_delta(joy=4, hope=5, stress=-2)
        self._remember(
            actor,
            turn=turn,
            memory_type="relationship",
            content=f"{partner}与自己在{location}交换情报，形成暂时同盟。",
            importance=7,
            emotion="谨慎信任",
            actors=[actor.name, partner],
            valence=4,
            tags=["结盟", "信任"],
        )
        if target:
            reverse = self._ensure_relationship(state, target.name, actor.name)
            reverse.trust += 1
            reverse.closeness += 1
            reverse.utility += 2
            reverse.recent_impression = f"{actor.name}暂时可以合作，但不能完全交底。"
            target.emotion_state.apply_delta(hope=3, stress=-1)
            self._remember(
                target,
                turn=turn,
                memory_type="relationship",
                content=f"{actor.name}主动与自己交换情报，合作可能带来转机。",
                importance=6,
                emotion="试探性信任",
                actors=[actor.name, target.name],
                valence=3,
                tags=["结盟", "试探"],
            )
        return EventRecord(
            turn=turn,
            title="临时结盟",
            actors=[actor.name, partner],
            location=location,
            summary=summary,
            effects={
                "relationships": [
                    self._relationship_change(
                        actor.name,
                        partner,
                        trust_delta=2,
                        dependency_delta=1,
                        closeness_delta=2,
                        utility_delta=2,
                    )
                ],
                "world_flags": [f"{actor.name}与{partner}开始共享部分情报"],
            },
            secrets_revealed=[],
            open_questions=[f"{partner}会不会在关键时刻反手出卖{actor.name}？"],
            tags=["结盟", "试探"],
        )

    def _resolve_concealment(
        self,
        turn: int,
        actor: CharacterProfile,
        location: str,
        state: StoryState,
    ) -> EventRecord:
        summary = f"{actor.name}在{location}刻意压下自身异样，试图让真正的底牌继续潜伏。"
        actor.status = "隐藏锋芒"
        self._append_hook_if_missing(state, f"{actor.name}的秘密尚未完全显形")
        actor.emotion_state.apply_delta(fear=3, stress=4, hope=-1)
        self._remember(
            actor,
            turn=turn,
            memory_type="secret",
            content=f"自己在{location}强行压下异样，避免秘密提前暴露。",
            importance=7,
            emotion="紧绷",
            actors=[actor.name],
            valence=-2,
            tags=["秘密", "自控"],
        )
        return EventRecord(
            turn=turn,
            title="秘密被压下",
            actors=[actor.name],
            location=location,
            summary=summary,
            effects={"relationships": [], "world_flags": [f"{actor.name}仍在隐藏真正底牌"]},
            secrets_revealed=[],
            open_questions=[f"{actor.name}究竟在隐瞒什么？"],
            tags=["秘密", "伏笔"],
        )

    def _resolve_explore(
        self,
        turn: int,
        actor: CharacterProfile,
        location: str,
        state: StoryState,
    ) -> EventRecord:
        clue = self.rng.choice(
            [
                "一枚残缺秘境令牌",
                "一段不完整的禁制纹路",
                "某位长老私下出行的痕迹",
                "埋在废弃洞府中的传讯符",
            ]
        )
        actor.resources.append(clue)
        state.world.drama_score += 1
        summary = f"{actor.name}在{location}冒险探路，意外得到{clue}。"
        actor.emotion_state.apply_delta(joy=5, hope=6, stress=1)
        self._remember(
            actor,
            turn=turn,
            memory_type="event",
            content=summary,
            importance=8 if "令牌" in clue or "传讯符" in clue else 6,
            emotion="兴奋",
            actors=[actor.name],
            valence=5,
            tags=["机缘", "探索"],
        )
        return EventRecord(
            turn=turn,
            title="探路得线索",
            actors=[actor.name],
            location=location,
            summary=summary,
            effects={"relationships": [], "world_flags": [f"{actor.name}掌握了新的机缘线索"]},
            secrets_revealed=[],
            open_questions=[f"{clue}会将{actor.name}引向机缘，还是灾祸？"],
            tags=["机缘", "探索"],
        )

    def _resolve_cultivation(
        self,
        turn: int,
        actor: CharacterProfile,
        location: str,
        state: StoryState,
    ) -> EventRecord:
        actor.status = "气机稳固"
        summary = f"{actor.name}在{location}闭门稳固修为，为即将到来的秘境争夺做准备。"
        state.world.drama_score += 1
        actor.emotion_state.apply_delta(stress=-2, hope=2)
        self._remember(
            actor,
            turn=turn,
            memory_type="self_state",
            content=f"自己在{location}静修蓄势，试图稳住气机与心境。",
            importance=4,
            emotion="沉静",
            actors=[actor.name],
            valence=2,
            tags=["修炼", "蓄势"],
        )
        return EventRecord(
            turn=turn,
            title="静修蓄势",
            actors=[actor.name],
            location=location,
            summary=summary,
            effects={"relationships": [], "world_flags": [f"{actor.name}的气息比之前更沉稳"]},
            secrets_revealed=[],
            open_questions=[f"{actor.name}何时会把积蓄的力量真正用出来？"],
            tags=["修炼", "蓄势"],
        )

    def _merge_similar_conflicts(self, events: list[EventRecord]) -> list[EventRecord]:
        buckets: dict[tuple[int, str], list[EventRecord]] = defaultdict(list)
        for event in events:
            key = (event.turn, "conflict") if "冲突" in event.tags else (event.turn, event.title)
            buckets[key].append(event)

        merged: list[EventRecord] = []
        for key, items in buckets.items():
            if key[1] != "conflict" or len(items) == 1:
                merged.extend(items)
                continue

            actors: list[str] = []
            locations: list[str] = []
            world_flags: list[str] = []
            questions: list[str] = []
            for item in items:
                actors.extend(item.actors)
                locations.append(item.location)
                world_flags.extend(item.effects.get("world_flags", []))
                questions.extend(item.open_questions)

            merged.append(
                EventRecord(
                    turn=items[0].turn,
                    title="多方冲突同时升温",
                    actors=list(dict.fromkeys(actors)),
                    location="、".join(dict.fromkeys(locations)),
                    summary="数位角色在同一回合相继发难，使宗门内部关于秘境名额与立场的紧张局势明显升级。",
                    effects={
                        "relationships": [],
                        "world_flags": list(dict.fromkeys(world_flags)),
                    },
                    secrets_revealed=[],
                    open_questions=list(dict.fromkeys(questions))[:3],
                    tags=["冲突", "升级"],
                )
            )
        return merged

    def _ensure_relationship(self, state: StoryState, from_name: str, to_name: str) -> Relationship:
        key = (from_name, to_name)
        if key not in state.relationships:
            state.relationships[key] = Relationship(from_name=from_name, to_name=to_name)
        return state.relationships[key]

    def _relationship_change(
        self,
        from_name: str,
        to_name: str,
        trust_delta: int = 0,
        hostility_delta: int = 0,
        dependency_delta: int = 0,
        suspicion_delta: int = 0,
        closeness_delta: int = 0,
        admiration_delta: int = 0,
        fear_delta: int = 0,
        jealousy_delta: int = 0,
        utility_delta: int = 0,
    ) -> dict[str, int | str]:
        payload: dict[str, int | str] = {"from": from_name, "to": to_name}
        if trust_delta:
            payload["trust_delta"] = trust_delta
        if hostility_delta:
            payload["hostility_delta"] = hostility_delta
        if dependency_delta:
            payload["dependency_delta"] = dependency_delta
        if suspicion_delta:
            payload["suspicion_delta"] = suspicion_delta
        if closeness_delta:
            payload["closeness_delta"] = closeness_delta
        if admiration_delta:
            payload["admiration_delta"] = admiration_delta
        if fear_delta:
            payload["fear_delta"] = fear_delta
        if jealousy_delta:
            payload["jealousy_delta"] = jealousy_delta
        if utility_delta:
            payload["utility_delta"] = utility_delta
        return payload

    def _peek_hook(self, state: StoryState) -> str:
        if state.world.hidden_threads:
            return state.world.hidden_threads[0]
        if state.world.unresolved_hooks:
            return state.world.unresolved_hooks[0]
        return "秘境异动"

    def _append_hook_if_missing(self, state: StoryState, hook: str) -> None:
        if hook not in state.world.unresolved_hooks:
            state.world.unresolved_hooks.append(hook)

    def _remember(
        self,
        character: CharacterProfile,
        turn: int,
        memory_type: str,
        content: str,
        importance: int,
        emotion: str,
        actors: list[str],
        valence: int,
        tags: list[str],
        emotional_intensity: int | None = None,
    ) -> None:
        resolved_intensity = emotional_intensity or self._infer_emotional_intensity(
            character=character,
            emotion=emotion,
            memory_type=memory_type,
            valence=valence,
        )
        resolved_importance = self._adjust_importance_by_intensity(
            importance, resolved_intensity, memory_type
        )
        memory = MemoryEntry(
            layer="short",
            memory_type=memory_type,
            content=content,
            importance=resolved_importance,
            emotion=emotion,
            actors=actors,
            turn=turn,
            valence=valence,
            emotional_intensity=resolved_intensity,
            tags=tags,
        )
        character.add_memory(memory)
        self._update_growth_notes(character)

    def _update_growth_notes(self, character: CharacterProfile) -> None:
        notes: list[str] = []
        if character.emotion_state.stress >= 70:
            notes.append("近期压力极高，决策会更保守且更容易记住羞辱与威胁。")
        if character.emotion_state.anger >= 70:
            notes.append("近期怒意积压，面对敌手时更容易升级冲突。")
        if character.emotion_state.joy >= 60 or character.emotion_state.hope >= 60:
            notes.append("近期获得强烈正反馈，会更牢牢记住带来喜悦、希望和信任的事件。")
        if notes:
            merged = list(dict.fromkeys(character.growth_notes + notes))
            character.growth_notes = merged[-5:]

    def _infer_emotional_intensity(
        self,
        character: CharacterProfile,
        emotion: str,
        memory_type: str,
        valence: int,
    ) -> int:
        state = character.emotion_state
        emotion_focus = {
            "兴奋": max(state.joy, state.hope),
            "喜悦": max(state.joy, state.hope),
            "谨慎信任": max(state.hope, state.joy),
            "试探性信任": max(state.hope, state.joy),
            "沉静": max(0, 100 - state.stress),
            "警觉": max(state.stress, state.fear),
            "戒备": max(state.stress, state.fear),
            "紧绷": max(state.stress, state.fear),
            "压迫": max(state.anger, state.stress),
            "屈辱": max(state.anger, state.stress, state.fear),
        }.get(emotion, max(state.stress, state.joy, state.anger, state.fear, state.hope))

        baseline = max(2, abs(valence) * 2)
        intensity = max(baseline, max(1, emotion_focus // 15))
        if emotion in {"兴奋", "屈辱", "压迫", "谨慎信任"}:
            intensity += 1
        if memory_type in {"relationship", "secret"}:
            intensity += 1
        return max(1, min(10, intensity))

    def _adjust_importance_by_intensity(
        self,
        importance: int,
        emotional_intensity: int,
        memory_type: str,
    ) -> int:
        adjusted = importance
        if emotional_intensity >= 8:
            adjusted += 2
        elif emotional_intensity >= 6:
            adjusted += 1
        if memory_type == "secret":
            adjusted += 1
        return max(1, min(10, adjusted))
