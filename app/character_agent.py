from __future__ import annotations

from collections.abc import Callable
from random import Random

from app.llm_client import OpenAICompatibleLLMClient
from app.models import CharacterProfile, EventRecord, Intent, Relationship, StoryState
from app.prompts import ALLOWED_ACTIONS, build_character_prompts

VALID_RISK_LEVELS = {"低", "中", "高"}


class RuleCharacterAgent:
    def __init__(self, rng: Random) -> None:
        self.rng = rng

    def choose_intent(
        self,
        character: CharacterProfile,
        state: StoryState,
        turn: int,
        recent_events: list[EventRecord] | None = None,
    ) -> Intent:
        relations = [
            relation
            for relation in state.relationships.values()
            if relation.from_name == character.name
        ]
        hostile_target = self._pick_hostile_target(relations)
        trusted_target = self._pick_trusted_target(relations)
        action = self._pick_action(character, state, turn, hostile_target, trusted_target)
        action = self._diversify_action(character, action, state, hostile_target, trusted_target)
        target = self._pick_target_for_action(
            character=character,
            action=action,
            state=state,
            hostile_target=hostile_target,
            trusted_target=trusted_target,
        )
        reason = self._build_reason(character, action, target)
        risk_level = self._default_risk(action)
        inner_focus = self._build_inner_focus(character, action, target)
        emotional_tone = self._build_emotional_tone(character, action)
        inner_thought = self._build_inner_thought(character, action, target)
        contradiction = self._build_contradiction(character, action, target)

        return Intent(
            actor=character.name,
            action=action,
            target=self._normalize_target(action, target, character.name, state),
            reason=reason,
            risk_level=risk_level,
            inner_thought=inner_thought,
            inner_focus=inner_focus,
            emotional_tone=emotional_tone,
            contradiction=contradiction,
        )

    def _pick_action(
        self,
        character: CharacterProfile,
        state: StoryState,
        turn: int,
        hostile_target: str | None,
        trusted_target: str | None,
    ) -> str:
        goal_text = character.current_goal + " " + character.desire
        personality = " ".join(character.personality)
        hooks = " ".join(state.world.unresolved_hooks + state.world.hidden_threads)
        growth_action = self._pick_growth_action(character, hostile_target, trusted_target)

        if growth_action is not None:
            return growth_action

        if "内鬼" in hooks and ("机警" in personality or "谨慎" in personality):
            return "investigate"
        if hostile_target and ("争" in goal_text or "名额" in goal_text or turn % 3 == 0):
            return "challenge"
        if trusted_target and ("结盟" in goal_text or "保全" in goal_text):
            return "ally"
        if "秘密" in character.secret or "残魂" in character.secret:
            if self.rng.randint(1, 100) <= 30:
                return "conceal"
        if turn % 4 == 0:
            return "explore"
        if "隐忍" in personality or "沉稳" in personality:
            return "cultivate"
        return self.rng.choice(ALLOWED_ACTIONS)

    def _build_reason(self, character: CharacterProfile, action: str, target: str | None) -> str:
        snippets = {
            "investigate": "他感觉局势背后还藏着未被说破的线索",
            "challenge": "他不愿让竞争者继续占据主动",
            "ally": "他需要暂时借助他人的力量稳住局面",
            "conceal": "他担心自己的秘密在局势升温时提前暴露",
            "explore": "他想赶在众人之前摸到新的机缘",
            "cultivate": "他认为提升实力才是应对风波的根本",
        }
        target_text = f"，并把关注点放在{target}身上" if target else ""
        return (
            f"{character.name}当前处于“{character.growth_state.arc_stage}”，"
            f"当前目标是“{character.current_goal}”，"
            f"{snippets.get(action, '他正顺势做出新的尝试')}{target_text}。"
        )

    def _build_inner_focus(
        self, character: CharacterProfile, action: str, target: str | None
    ) -> str:
        if action == "ally" and target:
            return f"与{target}的合作能否变成真正筹码"
        if action == "challenge" and target:
            return f"如何压住{target}而不先暴露底牌"
        if action == "conceal":
            return "秘密会不会提前失控"
        if action == "explore":
            return "机缘值不值得冒险去抢"
        if action == "investigate":
            return "暗线背后到底是谁"
        return "自己还有没有足够时间积势"

    def _build_emotional_tone(self, character: CharacterProfile, action: str) -> str:
        state = character.emotion_state
        if action == "challenge" or state.anger >= 60:
            return "压抑着的锋芒"
        if action == "conceal" or state.fear >= 60:
            return "紧绷警惕"
        if action == "ally" and state.hope >= 45:
            return "克制中的期待"
        if action == "explore" and state.joy + state.hope >= 80:
            return "冒险前的兴奋"
        if action == "investigate":
            return "冷静警觉"
        return "表面平静，心里在盘算"

    def _build_inner_thought(
        self, character: CharacterProfile, action: str, target: str | None
    ) -> str:
        memory = character.ranked_memories(current_turn=None, limit=1)
        memory_hint = ""
        if memory:
            top = memory[0]
            if top.valence <= -3:
                memory_hint = "他忘不了那股压迫感。"
            elif top.valence >= 3:
                memory_hint = "他还记得那一点来之不易的转机。"
            elif "调查" in top.tags:
                memory_hint = "他总觉得事情还没露出真正的骨头。"

        if action == "ally" and target:
            main = f"若{target}真能站到自己这边，眼下这局棋就还有翻盘空间；可一旦信错人，伤的只会是自己。"
        elif action == "challenge" and target:
            main = f"{target}不能一直站在自己头上，可真把局面逼得太快，先露底牌的人也可能是自己。"
        elif action == "conceal":
            main = "现在还不到把真正底牌亮出来的时候，再忍一忍，也许还能把局势骗过去。"
        elif action == "explore":
            main = "若机缘就在眼前，再犹豫就只会把机会送给别人，可他也知道越早伸手越容易惹祸。"
        elif action == "investigate":
            main = "暗线不查清，谁都可能在关键时刻反手一刀；他宁愿先多看一层，也不愿被人牵着走。"
        else:
            main = "眼下最怕的不是慢一步，而是在还没想清楚前就被迫出手。"

        return f"{main}{memory_hint}".strip()

    def _build_contradiction(
        self, character: CharacterProfile, action: str, target: str | None
    ) -> str:
        if action == "ally" and target and character.growth_state.rivalry_anchor == target:
            return f"他明知{target}危险，却又不得不借对方的力。"
        if action == "ally" and character.biases:
            return "他嘴上不愿轻信别人，心里却开始给这段合作留位置。"
        if action == "challenge" and character.growth_state.trust_anchor:
            return "他想强硬一次，但也担心自己会把少有的合作空间一起推远。"
        if action == "conceal" and character.growth_state.behavior_biases.get("challenge", 0) >= 2:
            return "他其实很想反击，只是现在还不敢把真正的怒意摊开。"
        return ""

    def _diversify_action(
        self,
        character: CharacterProfile,
        action: str,
        state: StoryState,
        hostile_target: str | None,
        trusted_target: str | None,
    ) -> str:
        recent = character.action_history[-2:]
        if len(recent) < 2:
            return action
        if recent[0] != action or recent[1] != action:
            return action
        if action == "ally":
            if hostile_target:
                return "challenge"
            if "机缘" in " ".join(state.world.unresolved_hooks + state.world.public_events):
                return "explore"
            return "investigate"
        if action == "investigate":
            if trusted_target:
                return "ally"
            return "explore"
        if action == "cultivate":
            return "explore"
        if action == "challenge" and character.growth_state.behavior_biases.get("conceal", 0) >= 3:
            return "conceal"
        return action

    def _pick_growth_action(
        self,
        character: CharacterProfile,
        hostile_target: str | None,
        trusted_target: str | None,
    ) -> str | None:
        biases = character.growth_state.behavior_biases
        if not biases:
            return None
        ordered = sorted(biases.items(), key=lambda item: item[1], reverse=True)
        for action, score in ordered:
            if score <= 0:
                return None
            if action == "challenge" and not (
                hostile_target or character.growth_state.rivalry_anchor
            ):
                continue
            if action == "ally" and not (trusted_target or character.growth_state.trust_anchor):
                continue
            return action
        return None

    def _pick_target_for_action(
        self,
        character: CharacterProfile,
        action: str,
        state: StoryState,
        hostile_target: str | None,
        trusted_target: str | None,
    ) -> str | None:
        if action in {"conceal", "explore", "cultivate"}:
            return None
        if action == "challenge":
            anchor = character.growth_state.rivalry_anchor
            if anchor and anchor in state.characters and anchor != character.name:
                return anchor
            return hostile_target or self._pick_other_character(state, character.name)
        if action == "ally":
            anchor = character.growth_state.trust_anchor
            if anchor and anchor in state.characters and anchor != character.name:
                return anchor
            return trusted_target or self._pick_other_character(state, character.name)
        return hostile_target or trusted_target or self._pick_other_character(state, character.name)

    def _pick_hostile_target(self, relations: list[Relationship]) -> str | None:
        if not relations:
            return None
        ordered = sorted(relations, key=lambda item: (item.hostility, item.suspicion), reverse=True)
        if ordered[0].hostility > 0 or ordered[0].suspicion > 1:
            return ordered[0].to_name
        return None

    def _pick_trusted_target(self, relations: list[Relationship]) -> str | None:
        trusted = sorted(relations, key=lambda item: (item.trust, item.dependency), reverse=True)
        if trusted and (trusted[0].trust > 0 or trusted[0].dependency > 0):
            return trusted[0].to_name
        return None

    def _pick_other_character(self, state: StoryState, actor_name: str) -> str | None:
        options = [name for name in state.characters if name != actor_name]
        return self.rng.choice(options) if options else None

    def _default_risk(self, action: str) -> str:
        if action in {"challenge"}:
            return "高"
        if action in {"investigate", "ally", "explore"}:
            return "低"
        return "中"

    def _normalize_target(
        self,
        action: str,
        target: str | None,
        actor_name: str,
        state: StoryState,
    ) -> str | None:
        if action in {"conceal", "explore", "cultivate"}:
            return None
        if target == actor_name:
            return None
        if target and target in state.characters:
            return target
        return self._pick_other_character(state, actor_name)


class LLMCharacterAgent:
    def __init__(
        self,
        llm_client: OpenAICompatibleLLMClient,
        fallback_agent: RuleCharacterAgent,
        trace_callback: Callable[[dict], None] | None = None,
    ) -> None:
        self.llm_client = llm_client
        self.fallback_agent = fallback_agent
        self.trace_callback = trace_callback

    def choose_intent(
        self,
        character: CharacterProfile,
        state: StoryState,
        turn: int,
        recent_events: list[EventRecord] | None = None,
    ) -> Intent:
        recent_events = recent_events or []
        system_prompt, user_prompt = build_character_prompts(
            character=character,
            state=state,
            turn=turn,
            recent_events=recent_events,
        )

        try:
            payload = self.llm_client.chat_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.9,
                task="character",
            )
            payload_action = str(payload.get("action", "")).strip()
            if self._should_diversify(character, payload_action):
                payload["action"] = self._select_alternative_action(
                    character, state, payload_action
                )
            self._trace(
                {
                    "component": "character",
                    "status": "llm_success",
                    "turn": turn,
                    "actor": character.name,
                    "provider": self.llm_client.config.provider,
                    "model": self.llm_client.resolve_model(task="character"),
                    "transport": self.llm_client.last_transport_used,
                    "action": payload.get("action"),
                }
            )
            return self._normalize_payload(character, state, payload)
        except Exception as exc:
            self._trace(
                {
                    "component": "character",
                    "status": "fallback",
                    "turn": turn,
                    "actor": character.name,
                    "provider": self.llm_client.config.provider,
                    "model": self.llm_client.resolve_model(task="character"),
                    "transport": self.llm_client.last_transport_used,
                    "error": str(exc),
                }
            )
            return self.fallback_agent.choose_intent(character, state, turn, recent_events)

    def _normalize_payload(
        self,
        character: CharacterProfile,
        state: StoryState,
        payload: dict,
    ) -> Intent:
        action = str(payload.get("action", "")).strip()
        if action not in ALLOWED_ACTIONS:
            raise ValueError(f"未知动作: {action}")

        raw_target = payload.get("target")
        target = raw_target if isinstance(raw_target, str) else None
        target = self.fallback_agent._normalize_target(action, target, character.name, state)

        reason = str(payload.get("reason", "")).strip()
        if not reason:
            reason = self.fallback_agent._build_reason(character, action, target)

        risk_level = str(payload.get("risk_level", "")).strip()
        if risk_level not in VALID_RISK_LEVELS:
            risk_level = self.fallback_agent._default_risk(action)

        return Intent(
            actor=character.name,
            action=action,
            target=target,
            reason=reason,
            risk_level=risk_level,
            inner_focus=str(payload.get("inner_focus", "")).strip()
            or self.fallback_agent._build_inner_focus(character, action, target),
            emotional_tone=str(payload.get("emotional_tone", "")).strip()
            or self.fallback_agent._build_emotional_tone(character, action),
            inner_thought=str(payload.get("inner_thought", "")).strip()
            or self.fallback_agent._build_inner_thought(character, action, target),
            contradiction=str(payload.get("contradiction", "")).strip()
            or self.fallback_agent._build_contradiction(character, action, target),
        )

    def _should_diversify(self, character: CharacterProfile, action: str) -> bool:
        recent = character.action_history[-2:]
        if len(recent) < 2:
            return False
        return (
            recent[0] == action
            and recent[1] == action
            and action in {"ally", "investigate", "cultivate"}
        )

    def _select_alternative_action(
        self,
        character: CharacterProfile,
        state: StoryState,
        action: str,
    ) -> str:
        recent = [
            relation
            for relation in state.relationships.values()
            if relation.from_name == character.name
        ]
        hostile_target = self.fallback_agent._pick_hostile_target(recent)
        trusted_target = self.fallback_agent._pick_trusted_target(recent)
        return self.fallback_agent._diversify_action(
            character, action, state, hostile_target, trusted_target
        )

    def _trace(self, payload: dict) -> None:
        if self.trace_callback is not None:
            self.trace_callback(payload)


def create_character_agent(
    engine: str,
    rng: Random,
    llm_client: OpenAICompatibleLLMClient | None = None,
    trace_callback: Callable[[dict], None] | None = None,
) -> RuleCharacterAgent | LLMCharacterAgent:
    rule_agent = RuleCharacterAgent(rng)
    if engine == "llm":
        if llm_client is None:
            raise ValueError("LLM 模式缺少 llm_client。")
        return LLMCharacterAgent(
            llm_client=llm_client,
            fallback_agent=rule_agent,
            trace_callback=trace_callback,
        )
    return rule_agent


CharacterAgent = RuleCharacterAgent
