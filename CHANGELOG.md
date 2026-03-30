# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2024-01-01

### Added

- **Multi-Agent Architecture**: Core engine with Character Agent, Director Agent, and World Resolver
- **Dual Engine Mode**: Support for both rules-based and LLM-powered engines
- **Memory System**: Dual-layer (short-term/long-term) memory with decay and reinforcement
- **Relationship System**: 9-dimensional relationship tracking with dynamic stage transitions
- **Director Scheduling**: Three modes (outline/hybrid/free) for narrative control
- **Web UI**: Three-page design with Home, Studio, and Observatory
- **Output Generation**: Automatic generation of summaries and chapter drafts
- **LLM Client**: Multi-provider support for OpenAI and Alibaba Bailian
- **Docker Support**: Dockerfile and docker-compose.yml for containerized deployment
- **CI/CD**: GitHub Actions workflow for automated testing and deployment
- **Documentation**: Comprehensive README, CONTRIBUTING guide, and API documentation
- **Example Scenarios**: Three pre-built scenarios (xuanhuan, wuxia, campus)

### Features

- Character decision-making with 6 action types (investigate, challenge, ally, conceal, explore, cultivate)
- Emotion state tracking (joy, anger, fear, stress, hope)
- Growth state system with behavior biases
- Relationship arc tracking and transition events
- World event resolution from multiple character intents
- Drama injection by director agent
- Structured JSON/Markdown output

### Technical

- Python 3.11+ with type hints
- FastAPI for web service
- Pydantic for data validation
- pytest for unit testing
- Comprehensive docstrings and logging

---

## [Unreleased]

### Planned

- [ ] Support for more LLM providers (Claude, Gemini, local models)
- [ ] WebSocket support for real-time progress updates
- [ ] Enhanced visualization for relationship networks
- [ ] Scenario editor with visual UI
- [ ] Export to various novel formats (EPUB, PDF)
- [ ] Multi-language support (English scenario templates)
- [ ] Performance optimizations for large scenarios
- [ ] Collaborative editing features
