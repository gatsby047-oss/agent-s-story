"""Simple test runner that doesn't require pytest."""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from app.models import CharacterProfile, EmotionState, MemoryEntry


def test_emotion_state():
    """Test EmotionState."""
    state = EmotionState()
    assert state.joy == 0
    state.apply_delta(joy=50, anger=20)
    assert state.joy == 50
    assert state.anger == 20
    # Test clamping
    state.apply_delta(joy=200)
    assert state.joy == 100
    print("✓ EmotionState tests passed")


def test_memory_entry():
    """Test MemoryEntry."""
    memory = MemoryEntry(
        layer="short",
        memory_type="event",
        content="Test",
        importance=5,
        emotion="joy",
        actors=["Alice"],
        turn=1,
    )
    score = memory.recall_score(current_turn=5)
    assert score > 0
    # Test reinforcement
    memory.reinforce(current_turn=5)
    assert memory.times_recalled == 1
    print("✓ MemoryEntry tests passed")


def test_character_profile():
    """Test CharacterProfile."""
    char = CharacterProfile(
        name="TestHero",
        identity="Tester",
        realm="Test",
        personality=["brave"],
        desire="Test",
        bottom_line="Test",
        secret="Test",
        current_goal="Test",
        resources=[],
    )
    memory = MemoryEntry(
        layer="short",
        memory_type="event",
        content="Battle",
        importance=7,
        emotion="joy",
        actors=["TestHero"],
        turn=1,
    )
    char.add_memory(memory)
    assert len(char.short_term_memories) == 1
    print("✓ CharacterProfile tests passed")


if __name__ == "__main__":
    print("Running basic tests...")
    test_emotion_state()
    test_memory_entry()
    test_character_profile()
    print("\n✅ All tests passed!")
