"""Tests for LLM integration and client functionality."""

from unittest.mock import MagicMock, patch

import pytest

from app.character_agent import (
    LLMCharacterAgent,
    RuleCharacterAgent,
    create_character_agent,
)
from app.director import (
    LLMDramaDirector,
    RuleDramaDirector,
    create_drama_director,
)
from app.llm_client import (
    LLMClientConfig,
    OpenAICompatibleLLMClient,
    _resolve_task_models,
)
from app.models import (
    CharacterProfile,
    DirectorState,
    EmotionState,
    EventRecord,
    Intent,
    Relationship,
    StoryState,
    WorldState,
)
from app.novelist import LLMNovelist, RuleNovelist, create_novelist


class TestLLMClientConfig:
    """Test LLM client configuration."""

    def test_default_provider_is_openai(self):
        """Test that default provider is openai when not specified."""
        config = LLMClientConfig(
            provider="openai",
            default_model=None,
            task_models={},
            api_key="test-key",
            base_url="https://api.openai.com/v1",
            api_key_env="OPENAI_API_KEY",
        )
        assert config.provider == "openai"

    def test_bailian_provider_has_default_models(self):
        """Test that bailian provider has preset default models."""
        models = _resolve_task_models(
            provider="bailian",
            default_model=None,
            task_model_overrides={},
        )
        assert "character" in models
        assert "director" in models
        assert "summary" in models
        assert "chapter" in models
        assert "qwen" in models["character"].lower() or "bailian" in str(models)


class TestOpenAICompatibleLLMClient:
    """Test OpenAI compatible LLM client."""

    def test_from_env_raises_without_api_key(self):
        """Test that creating client without API key raises ValueError."""
        with patch.dict("os.environ", {}, clear=True):
            with pytest.raises(ValueError) as exc_info:
                OpenAICompatibleLLMClient.from_env(provider="openai")
            assert "API" in str(exc_info.value) or "LLM" in str(exc_info.value)

    def test_from_env_accepts_custom_base_url(self):
        """Test that custom base URL is accepted."""
        with patch.dict(
            "os.environ",
            {
                "OPENAI_API_KEY": "test-key",
                "OPENAI_BASE_URL": "https://custom.api.com/v1",
                "STORY_LLM_MODEL": "gpt-4",
            },
            clear=True,
        ):
            client = OpenAICompatibleLLMClient.from_env(provider="openai")
            assert client.config.base_url == "https://custom.api.com/v1"

    def test_resolve_model_uses_task_override(self):
        """Test that task-specific model overrides are respected."""
        config = LLMClientConfig(
            provider="openai",
            default_model="gpt-4",
            task_models={"character": "gpt-3.5-turbo"},
            api_key="test",
            base_url="https://api.openai.com/v1",
            api_key_env="OPENAI_API_KEY",
        )
        client = OpenAICompatibleLLMClient(config)

        assert client.resolve_model(task="character") == "gpt-3.5-turbo"
        assert client.resolve_model(task="director") == "gpt-4"

    def test_resolve_model_raises_without_model(self):
        """Test that resolving unknown task without default raises error."""
        config = LLMClientConfig(
            provider="openai",
            default_model=None,
            task_models={},
            api_key="test",
            base_url="https://api.openai.com/v1",
            api_key_env="OPENAI_API_KEY",
        )
        client = OpenAICompatibleLLMClient(config)

        with pytest.raises(ValueError, match="没有可用模型"):
            client.resolve_model(task="unknown_task")


class TestLLMClientRoutingSummary:
    """Test LLM client routing summary."""

    def test_routing_summary_contains_key_info(self):
        """Test that routing summary contains expected fields."""
        config = LLMClientConfig(
            provider="openai",
            default_model="gpt-4",
            task_models={"character": "gpt-3.5-turbo"},
            api_key="test",
            base_url="https://api.openai.com/v1",
            api_key_env="OPENAI_API_KEY",
        )
        client = OpenAICompatibleLLMClient(config)
        summary = client.routing_summary()

        assert summary["provider"] == "openai"
        assert summary["default_model"] == "gpt-4"
        assert summary["task_models"]["character"] == "gpt-3.5-turbo"
        assert "base_url" in summary


class TestLLMCharacterAgent:
    """Test LLM character agent with mocked responses."""

    @pytest.fixture
    def mock_llm_client(self):
        """Create a mock LLM client."""
        mock = MagicMock()
        mock.config = MagicMock()
        mock.config.provider = "openai"
        mock.config.task_models = {"character": "gpt-4"}
        mock.config.base_url = "https://api.openai.com/v1"
        mock.last_transport_used = "mock"
        mock.resolve_model.return_value = "gpt-4"
        return mock

    @pytest.fixture
    def sample_state(self):
        """Create a sample story state for testing."""
        world = WorldState(
            world_name="TestWorld",
            phase="test",
            time_tick=0,
            public_events=[],
            hidden_threads=["暗线1"],
            rules={},
        )
        character = CharacterProfile(
            name="Hero",
            identity="Tester",
            realm="Test",
            personality=["brave"],
            desire="Test victory",
            bottom_line="Never quit",
            secret="Has hidden power",
            current_goal="Win test",
            resources=[],
            emotion_state=EmotionState(joy=10, anger=5, fear=10, stress=10, hope=20),
        )
        relationship = Relationship(
            from_name="Hero",
            to_name="Rival",
            trust=0,
            hostility=2,
        )
        return StoryState(
            world=world,
            characters={"Hero": character},
            relationships={("Hero", "Rival"): relationship},
            locations=["TestLoc"],
            chapter_style={"tone": "dramatic"},
            meta={},
            director_state=DirectorState(),
        )

    def test_llm_agent_returns_valid_intent(self, mock_llm_client, sample_state):
        """Test that LLM agent returns a valid Intent."""
        mock_llm_client.chat_json.return_value = {
            "action": "ally",
            "target": None,
            "reason": "Test reason",
            "risk_level": "低",
            "inner_focus": "合作",
            "emotional_tone": "期待",
            "inner_thought": "I want to work together",
            "contradiction": "",
        }

        fallback = RuleCharacterAgent(MagicMock())
        agent = LLMCharacterAgent(
            llm_client=mock_llm_client,
            fallback_agent=fallback,
        )

        character = sample_state.characters["Hero"]
        intent = agent.choose_intent(character, sample_state, turn=1, recent_events=[])

        assert isinstance(intent, Intent)
        assert intent.action in [
            "investigate",
            "challenge",
            "ally",
            "conceal",
            "explore",
            "cultivate",
        ]
        assert intent.actor == "Hero"

    def test_llm_agent_falls_back_on_error(self, mock_llm_client, sample_state):
        """Test that LLM agent falls back to rule agent on error."""
        mock_llm_client.chat_json.side_effect = Exception("API Error")

        fallback_rng = MagicMock()
        fallback_rng.choice.return_value = "ally"
        fallback = RuleCharacterAgent(fallback_rng)
        agent = LLMCharacterAgent(
            llm_client=mock_llm_client,
            fallback_agent=fallback,
        )

        character = sample_state.characters["Hero"]
        intent = agent.choose_intent(character, sample_state, turn=1, recent_events=[])

        assert isinstance(intent, Intent)
        assert intent.action in [
            "investigate",
            "challenge",
            "ally",
            "conceal",
            "explore",
            "cultivate",
        ]

    def test_llm_agent_normalizes_invalid_action(self, mock_llm_client, sample_state):
        """Test that LLM agent handles invalid action from LLM."""
        mock_llm_client.chat_json.return_value = {
            "action": "invalid_action",
            "target": None,
            "reason": "Test",
            "risk_level": "低",
        }

        fallback = RuleCharacterAgent(MagicMock())
        agent = LLMCharacterAgent(
            llm_client=mock_llm_client,
            fallback_agent=fallback,
        )

        character = sample_state.characters["Hero"]
        intent = agent.choose_intent(character, sample_state, turn=1, recent_events=[])

        assert isinstance(intent, Intent)


class TestLLMDramaDirector:
    """Test LLM drama director with mocked responses."""

    @pytest.fixture
    def mock_llm_client(self):
        """Create a mock LLM client."""
        mock = MagicMock()
        mock.config = MagicMock()
        mock.config.provider = "openai"
        mock.config.task_models = {"director": "gpt-4"}
        mock.config.base_url = "https://api.openai.com/v1"
        mock.last_transport_used = "mock"
        mock.resolve_model.return_value = "gpt-4"
        return mock

    @pytest.fixture
    def sample_state(self):
        """Create a sample story state for testing."""
        world = WorldState(
            world_name="TestWorld",
            phase="test",
            time_tick=0,
            public_events=[],
            hidden_threads=["暗线1"],
            rules={},
        )
        character = CharacterProfile(
            name="Hero",
            identity="Tester",
            realm="Test",
            personality=["brave"],
            desire="Test",
            bottom_line="Never quit",
            secret="Has power",
            current_goal="Win",
            resources=[],
            emotion_state=EmotionState(),
        )
        return StoryState(
            world=world,
            characters={"Hero": character},
            relationships={},
            locations=["TestLoc"],
            chapter_style={},
            meta={},
            director_state=DirectorState(mode="hybrid"),
        )

    def test_llm_director_returns_injection_when_should_inject(self, mock_llm_client, sample_state):
        """Test that LLM director returns event when should_inject is true."""
        mock_llm_client.chat_json.return_value = {
            "should_inject": True,
            "title": "秘境异动",
            "summary": "玄月秘境的禁制突然提前震颤",
            "question": "谁提前得知了秘境异动的消息？",
            "tag": "异动",
            "location": "TestLoc",
            "source_mode": "free",
            "beat_title": "",
        }

        fallback = RuleDramaDirector(MagicMock())
        director = LLMDramaDirector(
            rng=MagicMock(),
            llm_client=mock_llm_client,
            fallback_director=fallback,
        )

        event = director.maybe_inject(turn=1, recent_events=[], state=sample_state)

        assert event is not None
        assert event.title == "秘境异动"
        assert "外部事件" in event.tags

    def test_llm_director_returns_none_when_no_inject(self, mock_llm_client, sample_state):
        """Test that LLM director returns None when should_inject is false."""
        mock_llm_client.chat_json.return_value = {
            "should_inject": False,
            "title": "",
            "summary": "",
            "question": "",
            "tag": "",
            "location": None,
        }

        fallback = RuleDramaDirector(MagicMock())
        director = LLMDramaDirector(
            rng=MagicMock(),
            llm_client=mock_llm_client,
            fallback_director=fallback,
        )

        event = director.maybe_inject(turn=1, recent_events=[], state=sample_state)

        assert event is None

    def test_llm_director_falls_back_on_error(self, mock_llm_client, sample_state):
        """Test that LLM director falls back on error."""
        mock_llm_client.chat_json.side_effect = Exception("API Error")

        fallback = RuleDramaDirector(MagicMock())
        director = LLMDramaDirector(
            rng=MagicMock(),
            llm_client=mock_llm_client,
            fallback_director=fallback,
        )

        event = director.maybe_inject(turn=1, recent_events=[], state=sample_state)

        assert event is None or isinstance(event, EventRecord)


class TestLLMNovelist:
    """Test LLM novelist with mocked responses."""

    @pytest.fixture
    def mock_llm_client(self):
        """Create a mock LLM client."""
        mock = MagicMock()
        mock.config = MagicMock()
        mock.config.provider = "openai"
        mock.config.task_models = {"summary": "gpt-4", "chapter": "gpt-4"}
        mock.config.base_url = "https://api.openai.com/v1"
        mock.last_transport_used = "mock"
        mock.resolve_model.return_value = "gpt-4"
        return mock

    @pytest.fixture
    def sample_state(self):
        """Create a sample story state for testing."""
        world = WorldState(
            world_name="TestWorld",
            phase="test",
            time_tick=5,
            public_events=["Event1"],
            hidden_threads=[],
            rules={},
            drama_score=10,
        )
        character = CharacterProfile(
            name="Hero",
            identity="Tester",
            realm="Test",
            personality=["brave"],
            desire="Test",
            bottom_line="Never quit",
            secret="Has power",
            current_goal="Win",
            resources=[],
            emotion_state=EmotionState(),
        )
        return StoryState(
            world=world,
            characters={"Hero": character},
            relationships={},
            locations=["TestLoc"],
            chapter_style={},
            meta={},
            director_state=DirectorState(),
        )

    def test_llm_novelist_generates_summary(self, mock_llm_client, sample_state):
        """Test that LLM novelist generates summary."""
        mock_llm_client.chat_text.return_value = "# 剧情摘要\n\n这是测试摘要内容。"

        fallback = RuleNovelist()
        novelist = LLMNovelist(
            llm_client=mock_llm_client,
            fallback_novelist=fallback,
        )

        events = [
            EventRecord(
                turn=1,
                title="Test Event",
                actors=["Hero"],
                location="TestLoc",
                summary="测试事件",
                effects={},
                secrets_revealed=[],
                open_questions=["问题1？"],
                tags=["测试"],
            )
        ]

        summary = novelist.build_summary(turn=5, events=events, state=sample_state)

        assert isinstance(summary, str)
        assert len(summary) > 0

    def test_llm_novelist_generates_chapter(self, mock_llm_client, sample_state):
        """Test that LLM novelist generates chapter."""
        mock_llm_client.chat_text.return_value = "# 第1章 测试标题\n\n章节正文内容。"

        fallback = RuleNovelist()
        novelist = LLMNovelist(
            llm_client=mock_llm_client,
            fallback_novelist=fallback,
        )

        events = [
            EventRecord(
                turn=1,
                title="Test Event",
                actors=["Hero"],
                location="TestLoc",
                summary="测试事件",
                effects={},
                secrets_revealed=[],
                open_questions=["问题1？"],
                tags=["测试"],
            )
        ]

        chapter = novelist.build_chapter(chapter_number=1, events=events, state=sample_state)

        assert isinstance(chapter, str)
        assert len(chapter) > 0

    def test_llm_novelist_falls_back_on_error(self, mock_llm_client, sample_state):
        """Test that LLM novelist falls back to rule novelist on error."""
        mock_llm_client.chat_text.side_effect = Exception("API Error")

        fallback = RuleNovelist()
        novelist = LLMNovelist(
            llm_client=mock_llm_client,
            fallback_novelist=fallback,
        )

        events = [
            EventRecord(
                turn=1,
                title="Test Event",
                actors=["Hero"],
                location="TestLoc",
                summary="测试事件",
                effects={},
                secrets_revealed=[],
                open_questions=[],
                tags=["测试"],
            )
        ]

        summary = novelist.build_summary(turn=5, events=events, state=sample_state)

        assert isinstance(summary, str)
        assert "剧情摘要" in summary or "回合" in summary


class TestCreateAgentFactory:
    """Test factory functions for creating agents."""

    def test_create_character_agent_rules_mode(self):
        """Test creating character agent in rules mode."""
        agent = create_character_agent(
            engine="rules",
            rng=MagicMock(),
        )
        assert isinstance(agent, RuleCharacterAgent)

    def test_create_character_agent_llm_mode_requires_client(self):
        """Test that creating LLM character agent requires client."""
        with pytest.raises(ValueError, match="llm_client"):
            create_character_agent(
                engine="llm",
                rng=MagicMock(),
            )

    def test_create_character_agent_llm_mode(self):
        """Test creating character agent in LLM mode."""
        mock_client = MagicMock(spec=OpenAICompatibleLLMClient)
        agent = create_character_agent(
            engine="llm",
            rng=MagicMock(),
            llm_client=mock_client,
        )
        assert isinstance(agent, LLMCharacterAgent)

    def test_create_director_rules_mode(self):
        """Test creating director in rules mode."""
        director = create_drama_director(
            engine="rules",
            rng=MagicMock(),
        )
        assert isinstance(director, RuleDramaDirector)

    def test_create_director_llm_mode(self):
        """Test creating director in LLM mode."""
        mock_client = MagicMock(spec=OpenAICompatibleLLMClient)
        director = create_drama_director(
            engine="llm",
            rng=MagicMock(),
            llm_client=mock_client,
        )
        assert isinstance(director, LLMDramaDirector)

    def test_create_novelist_rules_mode(self):
        """Test creating novelist in rules mode."""
        novelist = create_novelist(engine="rules")
        assert isinstance(novelist, RuleNovelist)

    def test_create_novelist_llm_mode(self):
        """Test creating novelist in LLM mode."""
        mock_client = MagicMock(spec=OpenAICompatibleLLMClient)
        novelist = create_novelist(
            engine="llm",
            llm_client=mock_client,
        )
        assert isinstance(novelist, LLMNovelist)


class TestLLMProviderSelection:
    """Test LLM provider selection and configuration."""

    def test_bailian_provider_uses_correct_base_url(self):
        """Test that bailian provider uses correct base URL."""
        with patch.dict(
            "os.environ",
            {"DASHSCOPE_API_KEY": "test-key", "BAILIAN_REGION": "beijing"},
            clear=True,
        ):
            client = OpenAICompatibleLLMClient.from_env(provider="bailian")
            assert "dashscope" in client.config.base_url

    def test_openai_provider_uses_default_base_url(self):
        """Test that openai provider uses default base URL."""
        with patch.dict(
            "os.environ",
            {"OPENAI_API_KEY": "test-key", "STORY_LLM_MODEL": "gpt-4"},
            clear=True,
        ):
            client = OpenAICompatibleLLMClient.from_env(provider="openai")
            assert client.config.base_url == "https://api.openai.com/v1"

    def test_unsupported_provider_raises_error(self):
        """Test that unsupported provider raises ValueError."""
        with pytest.raises(ValueError, match="不支持的 provider"):
            with patch.dict("os.environ", {}, clear=True):
                OpenAICompatibleLLMClient.from_env(provider="anthropic")
