from __future__ import annotations

import json
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.llm_client import OpenAICompatibleLLMClient
from app.orchestrator import StoryOrchestrator

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCENARIOS_DIR = PROJECT_ROOT / "scenarios"
DATA_DIR = PROJECT_ROOT / "data"
UI_DIR = PROJECT_ROOT / "ui"

JOBS: dict[str, RunJob] = {}
JOBS_LOCK = threading.Lock()


class RunRequest(BaseModel):
    scenario: str = Field(default="scenarios/xuanhuan_trial_seed.json")
    scenario_payload: dict[str, Any] | None = None
    turns: int = Field(default=10, ge=1, le=100)
    output_dir: str | None = None
    engine: Literal["rules", "llm"] = "rules"
    seed: int = 42
    outline_json: str | None = None
    director_mode: Literal["outline", "hybrid", "free"] | None = None
    guiding_question: str | None = None
    writer_brief: str | None = None
    provider: Literal["openai", "bailian"] | None = None
    region: Literal["beijing", "us", "intl"] | None = None
    model: str | None = None
    model_character: str | None = None
    model_director: str | None = None
    model_summary: str | None = None
    model_chapter: str | None = None
    api_key_env: str | None = None
    api_key: str | None = None
    base_url: str | None = None


class LLMCheckRequest(BaseModel):
    provider: Literal["openai", "bailian"] | None = None
    region: Literal["beijing", "us", "intl"] | None = None
    model: str | None = None
    api_key_env: str | None = None
    api_key: str | None = None
    base_url: str | None = None


@dataclass
class RunJob:
    job_id: str
    status: str = "queued"
    logs: list[str] = field(default_factory=list)
    output_dir: str | None = None
    error: str | None = None
    result: dict[str, Any] | None = None
    snapshot: dict[str, Any] | None = None
    started_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    finished_at: str | None = None

    def append_log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.logs.append(f"[{timestamp}] {message}")
        if len(self.logs) > 200:
            self.logs = self.logs[-200:]

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "status": self.status,
            "logs": list(self.logs),
            "output_dir": self.output_dir,
            "error": self.error,
            "result": self.result,
            "snapshot": self.snapshot,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }


def create_app() -> FastAPI:
    app = FastAPI(
        title="Xuanhuan Story Observatory",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
    )
    app.mount("/static", StaticFiles(directory=UI_DIR), name="static")

    @app.get("/")
    def home_page() -> FileResponse:
        return _page_response("index.html")

    @app.get("/studio")
    def studio_page() -> FileResponse:
        return _page_response("studio.html")

    @app.get("/observatory")
    def observatory_page() -> FileResponse:
        return _page_response("observatory.html")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/bootstrap")
    def bootstrap() -> dict[str, Any]:
        return {
            "project_root": str(PROJECT_ROOT),
            "scenarios": _list_scenarios(),
            "recent_runs": _list_recent_runs(),
            "outline_example": _read_text_if_exists(SCENARIOS_DIR / "user_outline_example.json"),
            "defaults": {
                "scenario": "scenarios/xuanhuan_trial_seed.json",
                "engine": "rules",
                "turns": 10,
                "seed": 42,
                "director_mode": "hybrid",
                "provider": "bailian",
                "region": "beijing",
                "model": "",
            },
        }

    @app.get("/api/scenario")
    def get_scenario(path: str = Query(...)) -> dict[str, Any]:
        scenario_path = _resolve_project_path(path)
        if not scenario_path.exists():
            raise HTTPException(status_code=404, detail="场景文件不存在。")
        return {
            "path": _project_relative(scenario_path),
            "content": _read_text_if_exists(scenario_path),
            "json": _read_json_if_exists(scenario_path),
        }

    @app.post("/api/llm/check")
    def check_llm(request: LLMCheckRequest) -> dict[str, Any]:
        try:
            client = OpenAICompatibleLLMClient.from_env(
                provider=request.provider,
                region=request.region,
                model=request.model,
                api_key=request.api_key,
                api_key_env=request.api_key_env,
                base_url=request.base_url,
            )
            result = client.healthcheck(task="summary")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"模型连接测试失败：{exc}") from exc

        return {
            "provider": result["provider"],
            "base_url": result["base_url"],
            "model": result["model"],
            "transport": result["transport"],
            "reply": result["reply"],
        }

    @app.get("/api/runs/load")
    def load_run(output_dir: str = Query(...)) -> dict[str, Any]:
        run_dir = _resolve_project_path(output_dir)
        if not run_dir.exists():
            raise HTTPException(status_code=404, detail="输出目录不存在。")
        return _load_run_snapshot(run_dir)

    @app.post("/api/run")
    def create_run(request: RunRequest) -> dict[str, str]:
        scenario_path = _resolve_project_path(request.scenario)
        if request.scenario_payload is None and not scenario_path.exists():
            raise HTTPException(status_code=404, detail="场景文件不存在。")

        outline_payload = _parse_outline_payload(request.outline_json)
        output_dir = _resolve_output_dir(request.output_dir)
        output_dir.parent.mkdir(parents=True, exist_ok=True)

        job = RunJob(job_id=uuid.uuid4().hex)
        job.output_dir = _project_relative(output_dir)
        job.append_log("任务已创建，准备启动叙事引擎。")

        with JOBS_LOCK:
            JOBS[job.job_id] = job

        worker = threading.Thread(
            target=_run_story_job,
            kwargs={
                "job_id": job.job_id,
                "request": request,
                "scenario_path": scenario_path,
                "output_dir": output_dir,
                "outline_payload": outline_payload,
            },
            daemon=True,
        )
        worker.start()
        return {"job_id": job.job_id}

    @app.get("/api/run/{job_id}")
    def get_run(job_id: str) -> dict[str, Any]:
        with JOBS_LOCK:
            job = JOBS.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="运行任务不存在。")
        return job.to_dict()

    return app


def _page_response(filename: str) -> FileResponse:
    return FileResponse(UI_DIR / filename)


def _run_story_job(
    job_id: str,
    request: RunRequest,
    scenario_path: Path,
    output_dir: Path,
    outline_payload: dict[str, Any] | None,
) -> None:
    job = _get_job(job_id)
    job.status = "running"
    job.append_log("叙事引擎启动。")

    try:
        llm_client = None
        if request.engine == "llm":
            job.append_log("正在初始化 LLM 路由。")
            llm_client = OpenAICompatibleLLMClient.from_env(
                provider=request.provider,
                region=request.region,
                model=request.model,
                api_key=request.api_key,
                api_key_env=request.api_key_env,
                base_url=request.base_url,
                task_model_overrides={
                    "character": request.model_character,
                    "director": request.model_director,
                    "summary": request.model_summary,
                    "chapter": request.model_chapter,
                },
            )

        orchestrator = StoryOrchestrator(
            scenario_path=scenario_path,
            output_dir=output_dir,
            engine=request.engine,
            llm_client=llm_client,
            seed=request.seed,
            progress_callback=job.append_log,
            scenario_payload=request.scenario_payload,
            outline_payload=outline_payload,
            director_mode=request.director_mode,
            guiding_question=request.guiding_question,
            writer_brief=request.writer_brief,
        )
        result = orchestrator.run(turns=request.turns)
        snapshot = _load_run_snapshot(output_dir)
        job.status = "completed"
        job.result = result
        job.snapshot = snapshot
        job.append_log("本次运行完成，结果已载入观察页。")
    except Exception as exc:
        job.status = "failed"
        job.error = str(exc)
        job.append_log(f"运行失败：{exc}")
    finally:
        job.finished_at = datetime.now().isoformat(timespec="seconds")


def _get_job(job_id: str) -> RunJob:
    with JOBS_LOCK:
        job = JOBS[job_id]
    return job


def _parse_outline_payload(outline_json: str | None) -> dict[str, Any] | None:
    if outline_json is None or not outline_json.strip():
        return None
    try:
        payload = json.loads(outline_json)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"大纲 JSON 解析失败：{exc}") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="大纲 JSON 必须是对象。")
    return payload


def _resolve_output_dir(raw_output_dir: str | None) -> Path:
    if raw_output_dir:
        return _resolve_project_path(raw_output_dir)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return (DATA_DIR / "ui_runs" / f"run_{stamp}").resolve()


def _resolve_project_path(raw_path: str) -> Path:
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate
    resolved = candidate.resolve()
    if not resolved.is_relative_to(PROJECT_ROOT):
        raise HTTPException(status_code=400, detail="路径必须位于项目目录内。")
    return resolved


def _project_relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(path.resolve())


def _list_scenarios() -> list[dict[str, Any]]:
    scenarios = []
    for path in sorted(SCENARIOS_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        meta = data.get("meta", {})
        scenarios.append(
            {
                "path": _project_relative(path),
                "name": path.stem,
                "theme": meta.get("theme", ""),
                "seed_note": meta.get("seed_note", ""),
                "character_count": len(data.get("characters", [])),
            }
        )
    return scenarios


def _list_recent_runs(limit: int = 8) -> list[dict[str, Any]]:
    if not DATA_DIR.exists():
        return []

    run_files = sorted(
        DATA_DIR.glob("**/run_config.json"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )

    recent: list[dict[str, Any]] = []
    for config_path in run_files[:limit]:
        config = _read_json_if_exists(config_path.parent / "run_config.json") or {}
        meta = config.get("meta", {}) if isinstance(config, dict) else {}
        recent.append(
            {
                "output_dir": _project_relative(config_path.parent),
                "updated_at": datetime.fromtimestamp(config_path.stat().st_mtime).isoformat(
                    timespec="seconds"
                ),
                "scenario_path": config.get("scenario", ""),
                "scenario_name": meta.get("theme", "")
                or _extract_scenario_name(config.get("scenario", "")),
                "turns": config.get("turns", 0),
                "engine": config.get("engine", "rules"),
            }
        )
    return recent


def _extract_scenario_name(path: str) -> str:
    if not path:
        return "未命名场景"
    name = Path(path).stem
    if name.endswith("_seed"):
        name = name[:-5]
    return name


def _load_run_snapshot(output_dir: Path) -> dict[str, Any]:
    summaries_dir = output_dir / "summaries"
    chapters_dir = output_dir / "chapters"
    return {
        "output_dir": _project_relative(output_dir),
        "run_config": _read_json_if_exists(output_dir / "run_config.json"),
        "world_state": _read_json_if_exists(output_dir / "world_state.json"),
        "director_state": _read_json_if_exists(output_dir / "director_state.json"),
        "characters": _read_json_if_exists(output_dir / "characters.json", default=[]),
        "relationships": _read_json_if_exists(output_dir / "relationships.json", default=[]),
        "events": _read_jsonl_if_exists(output_dir / "turn_events.jsonl"),
        "summaries": _read_markdown_folder(summaries_dir),
        "chapters": _read_markdown_folder(chapters_dir),
        "llm_trace": _read_jsonl_if_exists(output_dir / "llm_trace.jsonl"),
    }


def _read_markdown_folder(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    items: list[dict[str, str]] = []
    for file_path in sorted(path.glob("*.md")):
        items.append(
            {
                "name": file_path.name,
                "title": file_path.stem,
                "content": file_path.read_text(encoding="utf-8"),
            }
        )
    return items


def _read_jsonl_if_exists(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    items: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            items.append(json.loads(line))
    return items


def _read_json_if_exists(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _read_text_if_exists(path: Path) -> str | None:
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")
