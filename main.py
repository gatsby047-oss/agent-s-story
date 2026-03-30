from pathlib import Path
import argparse

from app.llm_client import OpenAICompatibleLLMClient
from app.orchestrator import StoryOrchestrator


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the xuanhuan multi-agent story prototype.")
    parser.add_argument(
        "--scenario",
        default="scenarios/xuanhuan_trial_seed.json",
        help="Path to the scenario seed JSON file.",
    )
    parser.add_argument(
        "--turns",
        type=int,
        default=10,
        help="Number of turns to simulate.",
    )
    parser.add_argument(
        "--output",
        default="data/demo_run",
        help="Directory where runtime outputs will be written.",
    )
    parser.add_argument(
        "--outline",
        default=None,
        help="Optional path to a user-provided outline/director JSON file.",
    )
    parser.add_argument(
        "--engine",
        choices=["rules", "llm"],
        default="rules",
        help="Execution backend for character/director/novelist agents.",
    )
    parser.add_argument(
        "--director-mode",
        choices=["outline", "hybrid", "free"],
        default=None,
        help="Override director mode. outline=prefer outline beats, hybrid=outline plus free play, free=fully improvise.",
    )
    parser.add_argument(
        "--guiding-question",
        default=None,
        help="Override the director's guiding dramatic question.",
    )
    parser.add_argument(
        "--writer-brief",
        default=None,
        help="Override the writer/director brief used for summaries and chapter generation.",
    )
    parser.add_argument(
        "--provider",
        choices=["openai", "bailian"],
        default=None,
        help="LLM provider preset. Defaults to STORY_LLM_PROVIDER or openai.",
    )
    parser.add_argument(
        "--region",
        choices=["beijing", "us", "intl"],
        default=None,
        help="Region preset for bailian provider. Defaults to BAILIAN_REGION or beijing.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Model name for llm mode. Can also come from STORY_LLM_MODEL.",
    )
    parser.add_argument(
        "--model-character",
        default=None,
        help="Override model for character decisions.",
    )
    parser.add_argument(
        "--model-director",
        default=None,
        help="Override model for drama director decisions.",
    )
    parser.add_argument(
        "--model-summary",
        default=None,
        help="Override model for summary generation.",
    )
    parser.add_argument(
        "--model-chapter",
        default=None,
        help="Override model for chapter generation.",
    )
    parser.add_argument(
        "--api-key-env",
        default=None,
        help="Environment variable name that stores the API key. Defaults by provider.",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="OpenAI-compatible API base URL. Defaults to OPENAI_BASE_URL or official OpenAI.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for deterministic rule-based fallbacks.",
    )
    parser.add_argument(
        "--check-llm",
        action="store_true",
        help="Validate LLM connectivity and exit without running the story loop.",
    )
    parser.add_argument(
        "--no-progress",
        action="store_true",
        help="Disable live progress output during story execution.",
    )
    parser.add_argument(
        "--ui",
        action="store_true",
        help="Launch the local web UI instead of running a single CLI story session.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host for the local web UI server.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port for the local web UI server.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.ui:
        _launch_ui(host=args.host, port=args.port)
        return

    llm_client = None
    if args.engine == "llm":
        try:
            llm_client = OpenAICompatibleLLMClient.from_env(
                provider=args.provider,
                region=args.region,
                model=args.model,
                api_key_env=args.api_key_env,
                base_url=args.base_url,
                task_model_overrides={
                    "character": args.model_character,
                    "director": args.model_director,
                    "summary": args.model_summary,
                    "chapter": args.model_chapter,
                },
            )
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc
        if args.check_llm:
            try:
                result = llm_client.healthcheck(task="summary")
            except Exception as exc:
                raise SystemExit(f"LLM 健康检查失败: {exc}") from exc
            print("LLM 健康检查通过")
            print(f"Provider: {result['provider']}")
            print(f"Base URL: {result['base_url']}")
            print(f"Task: {result['task']}")
            print(f"Model: {result['model']}")
            print(f"Reply: {result['reply']}")
            return

    orchestrator = StoryOrchestrator(
        scenario_path=Path(args.scenario),
        output_dir=Path(args.output),
        engine=args.engine,
        llm_client=llm_client,
        seed=args.seed,
        progress_callback=None if args.no_progress else _build_progress_callback(args.engine),
        outline_path=Path(args.outline) if args.outline else None,
        director_mode=args.director_mode,
        guiding_question=args.guiding_question,
        writer_brief=args.writer_brief,
    )
    result = orchestrator.run(turns=args.turns)
    print(f"引擎: {result['engine']}")
    if llm_client is not None:
        print(f"Provider: {llm_client.config.provider}")
        print(f"Base URL: {llm_client.config.base_url}")
        print(f"默认模型: {llm_client.config.default_model or '(未设置，全靠任务模型)'}")
        print(f"角色模型: {llm_client.resolve_model(task='character')}")
        print(f"导演模型: {llm_client.resolve_model(task='director')}")
        print(f"摘要模型: {llm_client.resolve_model(task='summary')}")
        print(f"章节模型: {llm_client.resolve_model(task='chapter')}")
    print(f"已完成 {result['turns']} 回合。")
    print(f"输出目录: {Path(args.output).resolve()}")
    print(f"事件数: {result['event_count']}")
    print(f"摘要数: {result['summary_count']}")
    print(f"章节数: {result['chapter_count']}")

def _build_progress_callback(engine: str):
    if engine != "llm":
        return None

    def report(message: str) -> None:
        print(message, flush=True)

    return report


def _launch_ui(host: str, port: int) -> None:
    try:
        import uvicorn
    except ImportError as exc:
        raise SystemExit("UI 模式需要安装 uvicorn。请先安装项目依赖。") from exc

    from app.web import create_app

    print(f"UI 已启动：http://{host}:{port}")
    uvicorn.run(create_app(), host=host, port=port)


if __name__ == "__main__":
    main()
