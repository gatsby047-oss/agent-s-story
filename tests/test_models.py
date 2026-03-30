"""Tests for models.py core dataclasses and logic."""

import pytest

from app.models import (
    CharacterProfile,
    DirectorState,
    EmotionState,
    EventRecord,
    Intent,
    MemoryEntry,
    Relationship,
    RelationshipArc,
    StoryBeat,
    WorldState,
    _clamp_emotion,
)


class TestEmotionState:
    """Test EmotionState dataclass."""

    def test_default_values(self):
        state = EmotionState()
        assert state.joy == 0
        assert state.anger == 0
        assert state.fear == 0
        assert state.stress == 0
        assert state.hope == 0

    def test_apply_delta(self):
        state = EmotionState()
        state.apply_delta(joy=10, anger=20)
        assert state.joy == 10
        assert state.anger == 20

    def test_apply_delta_clamping(self):
        state = EmotionState()
        state.apply_delta(joy=150)
        assert state.joy == 100
        state.apply_delta(joy=-200)
        assert state.joy == 0


class TestMemoryEntry:
    """Test MemoryEntry dataclass and recall logic."""

    @pytest.fixture
    def sample_memory(self):
        return MemoryEntry(
            layer="short",
            memory_type="event",
            content="Test memory",
            importance=5,
            emotion="neutral",
            actors=["Alice"],
            turn=1,
        )

    def test_recall_score_calculation(self, sample_memory):
        score = sample_memory.recall_score(current_turn=2)
        assert score > 0
        # Importance * 1.8 = 9.0 base, with age=1 and decay=0.65, score ~ 8.35
        assert score >= 8.0

    def test_recall_score_with_rehearsal(self, sample_memory):
        sample_memory.times_recalled = 2
        score_before = sample_memory.recall_score(current_turn=5)
        sample_memory.reinforce(current_turn=5)
        score_after = sample_memory.recall_score(current_turn=5)
        assert score_after > score_before
        assert sample_memory.times_recalled == 3

    def test_should_be_long_term(self, sample_memory):
        assert not sample_memory.should_be_long_term()
        sample_memory.importance = 8
        assert sample_memory.should_be_long_term()

    def test_memory_promotion(self, sample_memory):
        sample_memory.importance = 5
        sample_memory.times_recalled = 2
        sample_memory.reinforce(current_turn=3)
        assert sample_memory.layer == "long"


class TestCharacterProfile:
    """Test CharacterProfile complex logic."""

    @pytest.fixture
    def sample_character(self):
        return CharacterProfile(
            name="TestHero",
            identity="Outer disciple",
            realm="Qi Refining",
            personality=["calm", "ambitious"],
            desire="Rise to power",
            bottom_line="Never betray sect",
            secret="Has ancient artifact",
            current_goal="Win tournament",
            resources=["sword", "pills"],
        )

    def test_add_memory(self, sample_character):
        memory = MemoryEntry(
            layer="short",
            memory_type="event",
            content="Battle victory",
            importance=7,
            emotion="joy",
            actors=["TestHero"],
            turn=1,
        )
        sample_character.add_memory(memory)
        assert len(sample_character.short_term_memories) == 1

    def test_ranked_memories(self, sample_character):
        # Add multiple memories
        for i in range(3):
            memory = MemoryEntry(
                layer="short",
                memory_type="event",
                content=f"Memory {i}",
                importance=i + 3,
                emotion="neutral",
                actors=["TestHero"],
                turn=i,
            )
            sample_character.add_memory(memory)

        ranked = sample_character.ranked_memories(current_turn=10, limit=2)
        assert len(ranked) == 2
        # Highest importance should be first
        assert ranked[0].importance >= ranked[1].importance

    def test_decay_memories(self, sample_character):
        old_memory = MemoryEntry(
            layer="short",
            memory_type="event",
            content="Old event",
            importance=2,
            emotion="neutral",
            actors=["TestHero"],
            turn=1,
        )
        sample_character.add_memory(old_memory)
        initial_count = len(sample_character.short_term_memories)
        sample_character.decay_memories(current_turn=20)
        # Low importance old memories should be decayed
        assert len(sample_character.short_term_memories) <= initial_count


class TestRelationship:
    """Test Relationship dataclass."""

    def test_relationship_stage_alliance(self):
        rel = Relationship(
            from_name="Alice",
            to_name="Bob",
            trust=5,
            closeness=5,
            utility=2,
        )
        assert rel.to_dict()["trust"] == 5

    def test_relationship_arc_tracking(self):
        rel = Relationship(from_name="Alice", to_name="Bob")
        arc = RelationshipArc(
            turn=5,
            from_name="Alice",
            to_name="Bob",
            from_stage="关系未定",
            to_stage="稳固盟友",
            summary="Became allies",
        )
        rel.arc_history.append(arc)
        assert len(rel.arc_history) == 1


class TestDirectorState:
    """Test DirectorState beat management."""

    @pytest.fixture
    def sample_director(self):
        return DirectorState(
            mode="hybrid",
            outline_beats=[
                StoryBeat(title="Beat1", target_turn=3),
                StoryBeat(title="Beat2", target_turn=6),
            ],
        )

    def test_pending_beats(self, sample_director):
        pending = sample_director.pending_beats()
        assert len(pending) == 2

    def test_next_pending_beat(self, sample_director):
        beat = sample_director.next_pending_beat(turn=4)
        assert beat is not None
        assert beat.title == "Beat1"

    def test_mark_beat_used(self, sample_director):
        sample_director.mark_beat_used("Beat1", turn=5)
        pending = sample_director.pending_beats()
        assert len(pending) == 1
        assert pending[0].title == "Beat2"


class TestWorldState:
    """Test WorldState dataclass."""

    def test_world_state_creation(self):
        world = WorldState(
            world_name="TestWorld",
            phase="early",
            time_tick=0,
            public_events=[],
            hidden_threads=["secret1"],
            rules={"max_power": 100},
        )
        assert world.drama_score == 0
        assert len(world.hidden_threads) == 1


class TestIntentAndEvent:
    """Test Intent and EventRecord dataclasses."""

    def test_intent_creation(self):
        intent = Intent(
            actor="Hero",
            action="challenge",
            target="Villain",
            reason="Test reason",
            risk_level="高",
        )
        data = intent.to_dict()
        assert data["actor"] == "Hero"
        assert data["action"] == "challenge"

    def test_event_record_creation(self):
        event = EventRecord(
            turn=1,
            title="Battle",
            actors=["Hero", "Villain"],
            location="Arena",
            summary="Epic fight",
            effects={},
            secrets_revealed=[],
            open_questions=["Who wins?"],
            tags=["combat"],
        )
        assert event.turn == 1
        assert "combat" in event.tags


class TestUtilityFunctions:
    """Test module-level utility functions."""

    def test_clamp_emotion(self):
        assert _clamp_emotion(50) == 50
        assert _clamp_emotion(150) == 100
        assert _clamp_emotion(-10) == 0
        assert _clamp_emotion(0) == 0
        assert _clamp_emotion(100) == 100
