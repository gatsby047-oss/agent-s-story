"""Tests for web.py FastAPI application."""

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.web import create_app


@pytest.fixture
def client():
    """Create a test client for the FastAPI app."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


class TestHealthEndpoint:
    """Test /api/health endpoint."""

    def test_health_returns_ok(self, client: TestClient):
        """Test that health check returns ok status."""
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"


class TestBootstrapEndpoint:
    """Test /api/bootstrap endpoint."""

    def test_bootstrap_returns_config(self, client: TestClient):
        """Test that bootstrap returns initial configuration."""
        response = client.get("/api/bootstrap")
        assert response.status_code == 200
        data = response.json()

        assert "project_root" in data
        assert "scenarios" in data
        assert "recent_runs" in data
        assert "defaults" in data

    def test_bootstrap_has_default_values(self, client: TestClient):
        """Test that bootstrap includes expected default values."""
        response = client.get("/api/bootstrap")
        data = response.json()

        defaults = data["defaults"]
        assert defaults["scenario"] == "scenarios/xuanhuan_trial_seed.json"
        assert defaults["engine"] == "rules"
        assert defaults["turns"] == 10
        assert defaults["director_mode"] == "hybrid"


class TestScenarioEndpoint:
    """Test /api/scenario endpoint."""

    def test_get_existing_scenario(self, client: TestClient):
        """Test loading an existing scenario file."""
        response = client.get("/api/scenario?path=scenarios/xuanhuan_trial_seed.json")
        assert response.status_code == 200
        data = response.json()

        assert "path" in data
        assert "content" in data
        assert "json" in data
        assert data["json"]["world"]["world_name"] == "青岚宗"

    def test_get_nonexistent_scenario_returns_404(self, client: TestClient):
        """Test that requesting a nonexistent scenario returns 404."""
        response = client.get("/api/scenario?path=scenarios/nonexistent.json")
        assert response.status_code == 404


class TestLLMCheckEndpoint:
    """Test /api/llm/check endpoint."""

    def test_llm_check_missing_key_returns_400(self, client: TestClient):
        """Test that LLM check without API key returns 400."""
        response = client.post(
            "/api/llm/check",
            json={"provider": "openai"},
        )
        assert response.status_code == 400


class TestRunEndpoints:
    """Test story run API endpoints."""

    def test_create_run_requires_scenario(self, client: TestClient):
        """Test that creating a run requires a valid scenario."""
        response = client.post(
            "/api/run",
            json={
                "scenario": "scenarios/nonexistent.json",
                "turns": 3,
                "engine": "rules",
            },
        )
        assert response.status_code == 404

    def test_create_run_with_valid_scenario(self, client: TestClient):
        """Test creating a run with valid scenario returns job_id."""
        response = client.post(
            "/api/run",
            json={
                "scenario": "scenarios/xuanhuan_trial_seed.json",
                "turns": 2,
                "engine": "rules",
                "seed": 42,
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "job_id" in data

    def test_get_nonexistent_run_returns_404(self, client: TestClient):
        """Test that getting a nonexistent run returns 404."""
        response = client.get("/api/run/nonexistent_job_id")
        assert response.status_code == 404

    def test_run_creates_output(self, client: TestClient):
        """Test that a run creates output directory and files."""
        response = client.post(
            "/api/run",
            json={
                "scenario": "scenarios/xuanhuan_trial_seed.json",
                "turns": 3,
                "engine": "rules",
                "seed": 123,
            },
        )
        assert response.status_code == 200
        job_id = response.json()["job_id"]

        import time
        max_wait = 30
        for _ in range(max_wait):
            status_response = client.get(f"/api/run/{job_id}")
            data = status_response.json()
            if data["status"] in ("completed", "failed"):
                break
            time.sleep(1)

        assert data["status"] == "completed"
        assert "result" in data
        assert data["result"]["turns"] == 3


class TestRunWithPayload:
    """Test run with inline scenario payload."""

    def test_run_with_inline_payload(self, client: TestClient):
        """Test creating a run with inline scenario data."""
        minimal_scenario = {
            "world": {
                "world_name": "TestWorld",
                "phase": "test",
                "time_tick": 0,
                "public_events": [],
                "hidden_threads": [],
                "rules": {},
            },
            "characters": [
                {
                    "name": "Hero",
                    "identity": "Tester",
                    "realm": "Test",
                    "personality": ["brave"],
                    "desire": "Test",
                    "bottom_line": "Never give up",
                    "secret": "Is powerful",
                    "current_goal": "Complete test",
                    "resources": [],
                    "emotion_state": {"joy": 10, "anger": 5, "fear": 10, "stress": 10, "hope": 20},
                },
                {
                    "name": "Villain",
                    "identity": "Antagonist",
                    "realm": "Test",
                    "personality": ["evil"],
                    "desire": "Win",
                    "bottom_line": "Always betray",
                    "secret": "Has dark power",
                    "current_goal": "Defeat hero",
                    "resources": [],
                    "emotion_state": {"joy": 5, "anger": 10, "fear": 5, "stress": 10, "hope": 15},
                },
            ],
            "relationships": [
                {"from": "Hero", "to": "Villain", "hostility": 5, "suspicion": 3},
            ],
            "locations": ["Arena", "TrainingGround"],
            "chapter_style": {"tone": "dramatic"},
            "meta": {"version": "test"},
        }

        response = client.post(
            "/api/run",
            json={
                "scenario": "scenarios/xuanhuan_trial_seed.json",
                "scenario_payload": minimal_scenario,
                "turns": 2,
                "engine": "rules",
                "seed": 999,
            },
        )
        assert response.status_code == 200
        job_id = response.json()["job_id"]

        import time
        for _ in range(20):
            status_response = client.get(f"/api/run/{job_id}")
            data = status_response.json()
            if data["status"] in ("completed", "failed"):
                break
            time.sleep(1)

        assert data["status"] == "completed"


class TestPageRoutes:
    """Test HTML page routes."""

    def test_home_page(self, client: TestClient):
        """Test that home page loads."""
        response = client.get("/")
        assert response.status_code == 200

    def test_studio_page(self, client: TestClient):
        """Test that studio page loads."""
        response = client.get("/studio")
        assert response.status_code == 200

    def test_observatory_page(self, client: TestClient):
        """Test that observatory page loads."""
        response = client.get("/observatory")
        assert response.status_code == 200


class TestStaticFiles:
    """Test static file serving."""

    def test_static_css_served(self, client: TestClient):
        """Test that CSS files are served correctly."""
        response = client.get("/static/base.css")
        assert response.status_code == 200

    def test_static_js_served(self, client: TestClient):
        """Test that JS files are served correctly."""
        response = client.get("/static/home.js")
        assert response.status_code == 200


class TestRunsLoadEndpoint:
    """Test /api/runs/load endpoint."""

    def test_load_nonexistent_run_returns_404(self, client: TestClient):
        """Test that loading a nonexistent run returns 404."""
        response = client.get("/api/runs/load?output_dir=data/nonexistent")
        assert response.status_code == 404


class TestRunWithDirectorMode:
    """Test run with different director modes."""

    @pytest.mark.parametrize("mode", ["outline", "hybrid", "free"])
    def test_run_with_director_mode(self, client: TestClient, mode: str):
        """Test creating runs with different director modes."""
        response = client.post(
            "/api/run",
            json={
                "scenario": "scenarios/xuanhuan_trial_seed.json",
                "turns": 2,
                "engine": "rules",
                "director_mode": mode,
            },
        )
        assert response.status_code == 200
        job_id = response.json()["job_id"]

        import time
        for _ in range(20):
            status_response = client.get(f"/api/run/{job_id}")
            data = status_response.json()
            if data["status"] in ("completed", "failed"):
                break
            time.sleep(1)

        assert data["status"] == "completed"
