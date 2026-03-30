from __future__ import annotations

import json
from pathlib import Path

from app.models import (
    CharacterProfile,
    DirectorState,
    EmotionState,
    GrowthState,
    InnerThought,
    MemoryEntry,
    Relationship,
    RelationshipArc,
    StoryBeat,
    StoryState,
    WorldState,
)


def load_scenario(path: Path) -> StoryState:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return load_scenario_payload(payload)


def load_scenario_payload(payload: dict) -> StoryState:
    normalized = json.loads(json.dumps(payload, ensure_ascii=False))

    world_payload = normalized["world"].copy()
    world_payload.setdefault("time_tick", 0)
    world_payload.setdefault("public_events", [])
    world_payload.setdefault("hidden_threads", [])
    world_payload.setdefault("rules", {})
    world_payload.setdefault("drama_score", 0)
    world_payload.setdefault("unresolved_hooks", [])

    world = WorldState(**world_payload)
    director_payload = normalized.get("director_state", {}) or {}
    outline_payload = director_payload.get("outline_beats", []) or []
    director_state = DirectorState(
        mode=director_payload.get("mode", "hybrid"),
        premise=director_payload.get("premise", ""),
        guiding_question=director_payload.get("guiding_question", ""),
        writer_brief=director_payload.get("writer_brief", ""),
        outline_beats=[StoryBeat(**beat) for beat in outline_payload],
        memory_notes=director_payload.get("memory_notes", []),
        used_event_titles=director_payload.get("used_event_titles", []),
        current_focus=director_payload.get("current_focus", ""),
        last_injected_turn=director_payload.get("last_injected_turn", 0),
    )
    characters = {}
    for character_payload in normalized["characters"]:
        item = dict(character_payload)
        emotion_payload = item.pop("emotion_state", {}) or {}
        short_term_payload = item.pop("short_term_memories", []) or []
        long_term_payload = item.pop("long_term_memories", []) or []
        growth_payload = item.pop("growth_state", {}) or {}
        inner_thoughts_payload = item.pop("inner_thoughts", []) or []
        item.setdefault("fear", "")
        item.setdefault("biases", [])
        item.setdefault("growth_notes", [])
        item["emotion_state"] = EmotionState(**emotion_payload)
        item["short_term_memories"] = [
            _memory_from_payload(memory, "short") for memory in short_term_payload
        ]
        item["long_term_memories"] = [
            _memory_from_payload(memory, "long") for memory in long_term_payload
        ]
        item["growth_state"] = GrowthState(**growth_payload) if growth_payload else GrowthState()
        item["inner_thoughts"] = [InnerThought(**thought) for thought in inner_thoughts_payload]
        character = CharacterProfile(**item)
        characters[character.name] = character

    relationships: dict[tuple[str, str], Relationship] = {}
    for item in normalized["relationships"]:
        relation = Relationship(
            from_name=item["from"],
            to_name=item["to"],
            trust=item.get("trust", 0),
            hostility=item.get("hostility", 0),
            dependency=item.get("dependency", 0),
            suspicion=item.get("suspicion", 0),
            closeness=item.get("closeness", 0),
            admiration=item.get("admiration", 0),
            fear=item.get("fear", 0),
            jealousy=item.get("jealousy", 0),
            utility=item.get("utility", 0),
            recent_impression=item.get("recent_impression", ""),
            stage=item.get("stage", "关系未定"),
            impression_tags=item.get("impression_tags", []),
            last_updated_turn=item.get("last_updated_turn", 0),
            arc_history=[
                RelationshipArc(
                    turn=arc.get("turn", 0),
                    from_name=arc.get("from", item["from"]),
                    to_name=arc.get("to", item["to"]),
                    from_stage=arc.get("from_stage", "关系未定"),
                    to_stage=arc.get("to_stage", arc.get("stage", "关系未定")),
                    summary=arc.get("summary", ""),
                    trigger_tags=arc.get("trigger_tags", []),
                )
                for arc in item.get("arc_history", [])
            ],
        )
        relationships[(relation.from_name, relation.to_name)] = relation

    return StoryState(
        world=world,
        characters=characters,
        relationships=relationships,
        locations=normalized["locations"],
        chapter_style=normalized["chapter_style"],
        meta=normalized["meta"],
        director_state=director_state,
    )


def apply_director_overrides(
    state: StoryState,
    outline_path: Path | None = None,
    outline_payload: dict | None = None,
    director_mode: str | None = None,
    guiding_question: str | None = None,
    writer_brief: str | None = None,
) -> StoryState:
    payload = outline_payload
    if outline_path is not None:
        payload = json.loads(outline_path.read_text(encoding="utf-8"))

    if payload is not None:
        state.director_state = _director_state_from_payload(
            payload, base_state=state.director_state
        )
    if director_mode:
        state.director_state.mode = director_mode
    if guiding_question:
        state.director_state.guiding_question = guiding_question
    if writer_brief:
        state.director_state.writer_brief = writer_brief
    return state


def _memory_from_payload(payload: dict, default_layer: str) -> MemoryEntry:
    item = dict(payload)
    memory_type = str(item.get("type") or item.get("memory_type") or "event")
    return MemoryEntry(
        layer=item.get("layer", default_layer),
        memory_type=memory_type,
        content=item["content"],
        importance=item.get("importance", 5),
        emotion=item.get("emotion", "复杂"),
        actors=item.get("actors", []),
        turn=item.get("turn", 0),
        valence=item.get("valence", 0),
        emotional_intensity=item.get(
            "emotional_intensity",
            min(10, max(1, item.get("importance", 5) + abs(item.get("valence", 0)) // 2)),
        ),
        times_recalled=item.get("times_recalled", 0),
        last_recalled_turn=item.get("last_recalled_turn"),
        tags=item.get("tags", []),
    )


def _director_state_from_payload(
    payload: dict, base_state: DirectorState | None = None
) -> DirectorState:
    source = payload.get("director_state", payload)
    beats_payload = source.get("outline_beats", []) or []
    prior = base_state or DirectorState()
    return DirectorState(
        mode=source.get("mode", prior.mode),
        premise=source.get("premise", prior.premise),
        guiding_question=source.get("guiding_question", prior.guiding_question),
        writer_brief=source.get("writer_brief", prior.writer_brief),
        outline_beats=[StoryBeat(**beat) for beat in beats_payload] or prior.outline_beats,
        memory_notes=source.get("memory_notes", prior.memory_notes),
        used_event_titles=source.get("used_event_titles", prior.used_event_titles),
        current_focus=source.get("current_focus", prior.current_focus),
        last_injected_turn=source.get("last_injected_turn", prior.last_injected_turn),
    )
