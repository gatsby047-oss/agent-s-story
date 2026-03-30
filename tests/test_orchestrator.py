"""Tests for orchestrator.py StoryOrchestrator."""

import json
import shutil
from random import Random

import pytest

from app.models import (
    CharacterProfile,
    DirectorState,
    StoryState,
    WorldState,
)
from app.orchestrator import StoryOrchestrator
from app.scenario_loader import load_scenario


class TestStoryOrchestrator:
    """Test StoryOrchestrator core functionality."""

    @pytest.fixture
    def temp_output_dir(self, tmp_path):
        """Create a temporary output directory."""
        output_dir = tmp_path / "test_output"
        output_dir.mkdir()
        yield output_dir
        # Cleanup
        if output_dir.exists():
            shutil.rmtree(output_dir)

    @pytest.fixture
    def minimal_scenario(self, tmp_path):
        """Create a minimal test scenario JSON."""
        scenario = {
            "world": {
                "world_name": "TestWorld",
                "phase": "test",
                "time_tick": 0,
                "public_events": [],
                "hidden_threads": [],
                "rules": {"max_power": 100},
            },
            "characters": [
                {
                    "name": "Hero",
                    "identity": "Tester",
                    "realm": "Qi Refining",
                    "personality": ["brave", "curious"],
                    "desire": "Test things",
                    "bottom_line": "Never give up",
                    "secret": "Is actually powerful",
                    "current_goal": "Complete test",
                    "resources": ["test_kit"],
                    "emotion_state": {"joy": 10, "anger": 5, "fear": 10, "stress": 10, "hope": 20},
                },
                {
                    "name": "Rival",
                    "identity": "Competitor",
                    "realm": "Qi Refining",
                    "personality": ["aggressive", "proud"],
                    "desire": "Beat Hero",
                    "bottom_line": "Never lose",
                    "secret": "Cheats sometimes",
                    "current_goal": "Win competition",
                    "resources": ["cheat_sheet"],
                    "emotion_state": {"joy": 10, "anger": 15, "fear": 5, "stress": 10, "hope": 20},
                },
            ],
            "relationships": [
                {"from": "Hero", "to": "Rival", "hostility": 3, "suspicion": 2},
                {"from": "Rival", "to": "Hero", "hostility": 4, "suspicion": 1},
            ],
            "locations": ["TestArena", "TrainingGround"],
            "chapter_style": {"tone": "dramatic"},
            "meta": {"version": "test"},
        }
        scenario_file = tmp_path / "test_scenario.json"
        scenario_file.write_text(json.dumps(scenario), encoding="utf-8")
        return scenario_file

    def test_orchestrator_initialization(self, minimal_scenario, temp_output_dir):
        """Test that orchestrator initializes correctly."""
        orchestrator = StoryOrchestrator(
            scenario_path=minimal_scenario,
            output_dir=temp_output_dir,
            engine="rules",
            seed=42,
        )
        assert orchestrator.scenario_path == minimal_scenario
        assert orchestrator.output_dir == temp_output_dir
        assert orchestrator.engine == "rules"
        assert isinstance(orchestrator.rng, Random)

    def test_orchestrator_run_basic(self, minimal_scenario, temp_output_dir):
        """Test running the orchestrator for a few turns."""
        orchestrator = StoryOrchestrator(
            scenario_path=minimal_scenario,
            output_dir=temp_output_dir,
            engine="rules",
            seed=42,
        )
        result = orchestrator.run(turns=3)

        assert result["engine"] == "rules"
        assert result["turns"] == 3
        assert result["event_count"] > 0
        assert temp_output_dir.exists()

    def test_orchestrator_run_generates_files(self, minimal_scenario, temp_output_dir):
        """Test that running generates expected output files."""
        orchestrator = StoryOrchestrator(
            scenario_path=minimal_scenario,
            output_dir=temp_output_dir,
            engine="rules",
            seed=42,
        )
        orchestrator.run(turns=5)

        # Check core output files exist
        assert (temp_output_dir / "world_state.json").exists()
        assert (temp_output_dir / "characters.json").exists()
        assert (temp_output_dir / "relationships.json").exists()
        assert (temp_output_dir / "turn_events.jsonl").exists()
        assert (temp_output_dir / "run_config.json").exists()

    def test_orchestrator_with_director_mode(self, minimal_scenario, temp_output_dir):
        """Test orchestrator with different director modes."""
        for mode in ["outline", "hybrid", "free"]:
            output_dir = temp_output_dir / f"run_{mode}"
            orchestrator = StoryOrchestrator(
                scenario_path=minimal_scenario,
                output_dir=output_dir,
                engine="rules",
                seed=42,
                director_mode=mode,
            )
            result = orchestrator.run(turns=2)
            assert result["turns"] == 2

    def test_orchestrator_progress_callback(self, minimal_scenario, temp_output_dir):
        """Test that progress callback receives messages."""
        progress_messages = []

        def callback(msg: str):
            progress_messages.append(msg)

        orchestrator = StoryOrchestrator(
            scenario_path=minimal_scenario,
            output_dir=temp_output_dir,
            engine="rules",
            seed=42,
            progress_callback=callback,
        )
        orchestrator.run(turns=2)

        assert len(progress_messages) > 0
        assert any("开始运行" in msg for msg in progress_messages)

    def test_orchestrator_generates_summaries(self, minimal_scenario, temp_output_dir):
        """Test that summaries are generated every 5 turns."""
        orchestrator = StoryOrchestrator(
            scenario_path=minimal_scenario,
            output_dir=temp_output_dir,
            engine="rules",
            seed=42,
        )
        result = orchestrator.run(turns=10)

        # Should have generated summaries at turns 5 and 10
        assert result["summary_count"] == 2
        assert (temp_output_dir / "summaries").exists()


class TestScenarioLoading:
    """Test scenario loading functionality."""

    @pytest.fixture
    def valid_scenario_file(self, tmp_path):
        """Create a valid scenario file."""
        scenario = {
            "world": {
                "world_name": "Test",
                "phase": "test",
                "time_tick": 0,
                "public_events": [],
                "hidden_threads": [],
                "rules": {},
            },
            "characters": [
                {
                    "name": "TestChar",
                    "identity": "Tester",
                    "realm": "Test",
                    "personality": ["testy"],
                    "desire": "Test",
                    "bottom_line": "Test",
                    "secret": "Test",
                    "current_goal": "Test",
                    "resources": [],
                    "emotion_state": {"joy": 10, "anger": 5, "fear": 10, "stress": 10, "hope": 20},
                }
            ],
            "relationships": [],
            "locations": ["TestLoc"],
            "chapter_style": {},
            "meta": {},
        }
        scenario_file = tmp_path / "scenario.json"
        scenario_file.write_text(json.dumps(scenario), encoding="utf-8")
        return scenario_file

    def test_load_scenario(self, valid_scenario_file):
        """Test loading a valid scenario file."""
        state = load_scenario(valid_scenario_file)
        assert isinstance(state, StoryState)
        assert "TestChar" in state.characters
        assert state.world.world_name == "Test"


class TestStoryState:
    """Test StoryState snapshot functionality."""

    def test_to_snapshot(self):
        """Test that StoryState can be converted to snapshot."""
        world = WorldState(
            world_name="SnapshotTest",
            phase="test",
            time_tick=5,
            public_events=["Event1"],
            hidden_threads=[],
            rules={},
        )
        char = CharacterProfile(
            name="SnapshotChar",
            identity="Tester",
            realm="Test",
            personality=["testy"],
            desire="Test",
            bottom_line="Test",
            secret="Test",
            current_goal="Test",
            resources=[],
        )
        state = StoryState(
            world=world,
            characters={"SnapshotChar": char},
            relationships={},
            locations=["Loc1"],
            chapter_style={},
            meta={},
            director_state=DirectorState(),
        )

        snapshot = state.to_snapshot()
        assert snapshot["world"]["world_name"] == "SnapshotTest"
        assert "SnapshotChar" in snapshot["characters"]
        assert snapshot["world"]["time_tick"] == 5
