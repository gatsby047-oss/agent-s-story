from __future__ import annotations

import json

from app.models import CharacterProfile, EventRecord, StoryState

ALLOWED_ACTIONS = [
    "investigate",
    "challenge",
    "ally",
    "conceal",
    "explore",
    "cultivate",
]


def build_character_prompts(
    character: CharacterProfile,
    state: StoryState,
    turn: int,
    recent_events: list[EventRecord],
) -> tuple[str, str]:
    relations = [
        {
            "target": relation.to_name,
            "stage": relation.stage,
            "trust": relation.trust,
            "hostility": relation.hostility,
            "dependency": relation.dependency,
            "suspicion": relation.suspicion,
            "closeness": relation.closeness,
            "admiration": relation.admiration,
            "fear": relation.fear,
            "jealousy": relation.jealousy,
            "utility": relation.utility,
            "impression_tags": relation.impression_tags,
            "recent_impression": relation.recent_impression,
            "recent_arc": relation.arc_history[-1].to_dict() if relation.arc_history else None,
        }
        for relation in state.relationships.values()
        if relation.from_name == character.name
    ]
    visible_events = [
        {
            "turn": event.turn,
            "title": event.title,
            "summary": event.summary,
            "actors": event.actors,
            "tags": event.tags,
        }
        for event in recent_events[-6:]
    ]
    available_targets = [name for name in state.characters if name != character.name]

    system_prompt = (
        "你是玄幻叙事引擎中的角色代理。"
        "你必须严格站在该角色视角，只做一步下一回合决策。"
        "保持角色一致性，优先考虑欲望、底线、秘密、关系和当前局势。"
        "输入里的 salient_memories 是此刻最容易被角色想起的记忆，它们应明显影响判断。"
        "growth_state 表示角色当前被经历塑造后的阶段、冲动和动作倾向，你应认真参考。"
        "你还需要给出一条 private inner_thought，写出角色此刻不愿对外说出的真实念头。"
        "如果最近两到三回合已经重复做同一种动作，除非局势出现强烈新证据，否则应主动改变策略。"
        "不要机械重复 ally 或 investigate。"
        "只允许从给定动作中选一个。"
        "只输出 JSON，不要输出 Markdown，不要补充解释。"
    )

    user_payload = {
        "turn": turn,
        "world": {
            "world_name": state.world.world_name,
            "phase": state.world.phase,
            "public_events": state.world.public_events[-5:],
            "hidden_threads": state.world.hidden_threads[-3:],
            "unresolved_hooks": state.world.unresolved_hooks[-5:],
        },
        "character": character.to_dict(),
        "emotion_state": character.emotion_state.to_dict(),
        "growth_state": character.growth_state.to_dict(),
        "growth_notes": character.growth_notes[-4:],
        "recent_inner_thoughts": [
            thought.to_dict() for thought in character.latest_inner_thoughts(limit=3)
        ],
        "recent_action_history": character.action_history[-3:],
        "salient_memories": [
            {
                **memory.to_dict(),
                "recall_score": round(memory.recall_score(turn), 2),
            }
            for memory in character.ranked_memories(current_turn=turn, limit=5)
        ],
        "relations": relations,
        "available_targets": available_targets,
        "recent_events": visible_events,
        "allowed_actions": ALLOWED_ACTIONS,
        "output_schema": {
            "action": "必须是 allowed_actions 之一",
            "target": "目标角色名，若该动作不需要目标则为 null",
            "reason": "1 到 2 句中文，解释角色为什么这样做，并且要能体现记忆、情绪或关系影响",
            "risk_level": "低 / 中 / 高",
            "inner_focus": "角色此刻心里最在意的焦点，例如 名额 / 某人 / 秘密 / 风险",
            "emotional_tone": "例如 压抑 / 警惕 / 动摇 / 期待 / 怒意",
            "inner_thought": "1 到 2 句中文，写出角色不愿公开说出的真实念头",
            "contradiction": "若角色存在明显自我矛盾，则写 1 句；否则可为空字符串",
        },
    }
    return system_prompt, _pretty_json(user_payload)


def build_director_prompts(
    turn: int,
    recent_events: list[EventRecord],
    state: StoryState,
) -> tuple[str, str]:
    system_prompt = (
        "你是玄幻叙事引擎中的导演 Agent。"
        "你的职责是判断剧情是否需要额外注入一个自然且带戏剧性的外部事件。"
        "默认应当克制。只有当局势停滞、缺乏推进、或需要明确升级时才注入事件。"
        "避免每回合都注入事件，避免标题和含义重复。"
        "如果不需要注入，就明确返回 should_inject=false。"
        "如果需要注入，事件必须符合玄幻宗门试炼语境，且不能无缘无故扭曲世界规则。"
        "如果 director_state.mode 是 outline 或 hybrid，且仍有 pending outline_beats，应优先考虑推进大纲拍点。"
        "如果没有大纲可用，或 mode 是 free，则可以自由发挥，但要尊重已发生的事件与导演记忆。"
        "优先选择能改变人物关系、暴露秘密、打断既有计划的事件。"
        "只输出 JSON。"
    )

    user_payload = {
        "turn": turn,
        "world": state.world.to_dict(),
        "director_state": state.director_state.to_dict(),
        "locations": state.locations,
        "recent_events": [
            {
                "turn": event.turn,
                "title": event.title,
                "summary": event.summary,
                "tags": event.tags,
            }
            for event in recent_events[-8:]
        ],
        "output_schema": {
            "should_inject": "true or false",
            "title": "事件标题",
            "summary": "事件内容摘要，1 到 2 句中文",
            "question": "这个事件留下的悬念问题",
            "tag": "例如 异动 / 阴谋 / 权力 / 机缘",
            "location": "必须从 locations 中选择一个，若 should_inject=false 可为 null",
            "source_mode": "outline / free / hybrid",
            "beat_title": "若本次推进了某个 outline_beats，则填入对应标题；否则为空字符串",
        },
    }
    return system_prompt, _pretty_json(user_payload)


def build_summary_prompts(
    turn: int,
    events: list[EventRecord],
    state: StoryState,
) -> tuple[str, str]:
    system_prompt = (
        "你是玄幻故事的剧情整理者。"
        "请根据输入事件生成一份简洁、清晰、中文 Markdown 的剧情摘要。"
        "必须包含四个二级标题：当前局势、近五回合关键事件、关系变化观察、尚未解决的冲突与伏笔。"
        "角色的 inner_thoughts 代表他们不对外说出的真实想法，可以用来判断局势中的潜在张力。"
    )
    user_payload = {
        "turn": turn,
        "world": state.world.to_dict(),
        "director_state": state.director_state.to_dict(),
        "characters": [character.to_dict() for character in state.characters.values()],
        "relationships": [item.to_dict() for item in state.relationships.values()],
        "recent_events": [event.to_dict() for event in events[-5:]],
    }
    return system_prompt, _pretty_json(user_payload)


def build_chapter_prompts(
    chapter_number: int,
    events: list[EventRecord],
    state: StoryState,
) -> tuple[str, str]:
    system_prompt = (
        "你是玄幻小说写作代理。"
        "请根据输入事件写成一段可读的章节草稿，保持克制、紧张、带伏笔的中文玄幻风格。"
        "characters 中的 inner_thoughts 是角色不对外公开的心声，你可以把它们转译成更自然的心理描写。"
        "输出必须是 Markdown，并包含三个二级标题：主视角、章节正文、伏笔。"
        "不要解释你的写作过程。"
    )
    user_payload = {
        "chapter_number": chapter_number,
        "style": state.chapter_style,
        "director_state": state.director_state.to_dict(),
        "world": {
            "world_name": state.world.world_name,
            "phase": state.world.phase,
            "unresolved_hooks": state.world.unresolved_hooks[-5:],
        },
        "characters": [character.to_dict() for character in state.characters.values()],
        "events": [event.to_dict() for event in events[-8:]],
    }
    return system_prompt, _pretty_json(user_payload)


def _pretty_json(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)
