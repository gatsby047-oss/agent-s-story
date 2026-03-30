from __future__ import annotations

import importlib
import json
import os
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from shutil import which
from typing import Any, cast
from urllib import error, request


def _load_openai_client_factory() -> Any | None:
    try:
        openai_module = importlib.import_module("openai")
    except ImportError:
        return None
    return getattr(openai_module, "OpenAI", None)


OPENAI_CLIENT_FACTORY = _load_openai_client_factory()


BAILIAN_COMPATIBLE_BASE_URLS = {
    "beijing": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "us": "https://dashscope-us.aliyuncs.com/compatible-mode/v1",
    "intl": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
}

TASK_DEFAULT_MODELS = {
    "openai": {},
    "bailian": {
        "character": "qwen3-coder-plus",
        "director": "qwen3-coder-plus",
        "summary": "qwen3.5-plus",
        "chapter": "qwen3.5-plus",
    },
}


@dataclass
class LLMClientConfig:
    provider: str
    default_model: str | None
    task_models: dict[str, str]
    api_key: str
    base_url: str
    api_key_env: str
    region: str | None = None
    transport: str = "urllib"
    timeout_seconds: int = 90


class OpenAICompatibleLLMClient:
    def __init__(self, config: LLMClientConfig) -> None:
        self.config = config
        self.sdk_client = self._build_sdk_client()
        self.last_transport_used = config.transport

    @classmethod
    def from_env(
        cls,
        provider: str | None = None,
        region: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        api_key_env: str | None = None,
        base_url: str | None = None,
        task_model_overrides: Mapping[str, str | None] | None = None,
        timeout_seconds: int = 90,
    ) -> OpenAICompatibleLLMClient:
        resolved_provider = (
            (provider or os.getenv("STORY_LLM_PROVIDER") or "openai").strip().lower()
        )
        if resolved_provider not in {"openai", "bailian"}:
            raise ValueError(
                f"不支持的 provider: {resolved_provider}。当前仅支持 openai 和 bailian。"
            )

        resolved_region = (region or os.getenv("BAILIAN_REGION") or "beijing").strip().lower()
        resolved_model = model or os.getenv("STORY_LLM_MODEL") or os.getenv("OPENAI_MODEL")
        task_models = _resolve_task_models(
            resolved_provider,
            resolved_model,
            task_model_overrides=task_model_overrides or {},
        )
        resolved_api_key_env = api_key_env or _default_api_key_env(resolved_provider)
        resolved_api_key = api_key or os.getenv(resolved_api_key_env)
        resolved_base_url = (
            base_url
            or os.getenv("OPENAI_BASE_URL")
            or _default_base_url(resolved_provider, resolved_region)
        )

        if not resolved_model and not task_models:
            raise ValueError(
                "LLM 模式需要模型名称。请设置 STORY_LLM_MODEL，或为各任务设置 STORY_LLM_MODEL_CHARACTER / DIRECTOR / SUMMARY / CHAPTER。"
            )
        if not resolved_api_key:
            raise ValueError(f"LLM 模式需要 API Key。请设置 {resolved_api_key_env}。")

        return cls(
            LLMClientConfig(
                provider=resolved_provider,
                default_model=resolved_model,
                task_models=task_models,
                api_key=resolved_api_key,
                base_url=resolved_base_url,
                api_key_env=resolved_api_key_env,
                region=resolved_region if resolved_provider == "bailian" else None,
                transport="openai_sdk" if OPENAI_CLIENT_FACTORY is not None else "urllib",
                timeout_seconds=timeout_seconds,
            )
        )

    def chat_text(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.8,
        task: str | None = None,
        model: str | None = None,
    ) -> str:
        payload = {
            "model": self.resolve_model(task=task, model=model),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
        }
        response = self._post_json(payload)
        return self._extract_text(response)

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.8,
        task: str | None = None,
        model: str | None = None,
    ) -> dict[str, Any]:
        raw_text = self.chat_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            task=task,
            model=model,
        )
        return self._extract_json_object(raw_text)

    def resolve_model(self, task: str | None = None, model: str | None = None) -> str:
        if model:
            return model
        if task and task in self.config.task_models:
            return self.config.task_models[task]
        if self.config.default_model:
            return self.config.default_model
        raise ValueError(
            f"任务 {task or 'default'} 没有可用模型。请设置 STORY_LLM_MODEL 或对应的 STORY_LLM_MODEL_* 环境变量。"
        )

    def _post_json(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            if self.sdk_client is not None:
                return self._post_json_via_sdk(payload)
            return self._post_json_via_urllib(payload)
        except Exception as exc:
            if self._should_try_curl_fallback(exc):
                return self._post_json_via_curl(payload)
            raise

    def _post_json_via_sdk(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.sdk_client is None:
            raise RuntimeError("OpenAI SDK client is not available.")

        response = self.sdk_client.chat.completions.create(
            model=payload["model"],
            messages=payload["messages"],
            temperature=payload.get("temperature", 0.8),
        )
        self.last_transport_used = "openai_sdk"
        response_payload = response.model_dump()
        if not isinstance(response_payload, dict):
            raise ValueError("OpenAI SDK 响应格式不正确。")
        return cast(dict[str, Any], response_payload)

    def _post_json_via_urllib(self, payload: dict[str, Any]) -> dict[str, Any]:
        base_url = self.config.base_url.rstrip("/")
        endpoint = f"{base_url}/chat/completions"
        body = json.dumps(payload).encode("utf-8")

        http_request = request.Request(
            endpoint,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            },
        )

        try:
            with request.urlopen(http_request, timeout=self.config.timeout_seconds) as response:
                self.last_transport_used = "urllib"
                response_payload = json.loads(response.read().decode("utf-8"))
                if not isinstance(response_payload, dict):
                    raise ValueError("LLM HTTP 响应不是 JSON 对象。")
                return cast(dict[str, Any], response_payload)
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"LLM 请求失败，HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"LLM 网络请求失败: {exc.reason}") from exc

    def _post_json_via_curl(self, payload: dict[str, Any]) -> dict[str, Any]:
        curl_path = which("curl.exe") or which("curl")
        if not curl_path:
            raise RuntimeError("curl 不可用，无法使用 curl fallback。")

        base_url = self.config.base_url.rstrip("/")
        endpoint = f"{base_url}/chat/completions"
        body = json.dumps(payload, ensure_ascii=False)
        args = [
            curl_path,
            "--silent",
            "--show-error",
            "--location",
            "--request",
            "POST",
            endpoint,
            "--header",
            f"Authorization: Bearer {self.config.api_key}",
            "--header",
            "Content-Type: application/json",
            "--data-binary",
            "@-",
            "--write-out",
            "\n%{http_code}",
        ]
        completed = subprocess.run(
            args,
            input=body,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=self.config.timeout_seconds,
        )
        if completed.returncode != 0:
            detail = completed.stderr.strip() or completed.stdout.strip() or "unknown curl error"
            raise RuntimeError(f"LLM curl fallback 失败: {detail}")

        raw_output = completed.stdout
        response_text, status_code = self._split_curl_output(raw_output)
        if status_code >= 400:
            raise RuntimeError(f"LLM 请求失败，HTTP {status_code}: {response_text}")

        self.last_transport_used = "curl"
        response_payload = json.loads(response_text)
        if not isinstance(response_payload, dict):
            raise ValueError("LLM curl 响应不是 JSON 对象。")
        return cast(dict[str, Any], response_payload)

    def _extract_text(self, payload: dict[str, Any]) -> str:
        choices = payload.get("choices") or []
        if not choices:
            raise ValueError("LLM 响应中缺少 choices。")

        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            texts: list[str] = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    texts.append(str(item.get("text", "")))
            if texts:
                return "\n".join(texts).strip()

        raise ValueError("无法从 LLM 响应中提取文本内容。")

    def _extract_json_object(self, text: str) -> dict[str, Any]:
        stripped = text.strip()
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

        if stripped.startswith("```"):
            stripped = _strip_code_fence(stripped)
            try:
                parsed = json.loads(stripped)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass

        start = stripped.find("{")
        end = stripped.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError(f"LLM 没有返回合法 JSON：{text}")

        candidate = stripped[start : end + 1]
        parsed = json.loads(candidate)
        if not isinstance(parsed, dict):
            raise ValueError(f"LLM 返回的 JSON 不是对象：{text}")
        return parsed

    def routing_summary(self) -> dict[str, Any]:
        return {
            "provider": self.config.provider,
            "region": self.config.region,
            "base_url": self.config.base_url,
            "api_key_env": self.config.api_key_env,
            "default_model": self.config.default_model,
            "task_models": dict(self.config.task_models),
            "transport": self.config.transport,
            "last_transport_used": self.last_transport_used,
        }

    def healthcheck(self, task: str = "summary") -> dict[str, Any]:
        system_prompt = "你是连接性检查助手。请只回复 OK。"
        user_prompt = "请只输出 OK"
        reply = self.chat_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0,
            task=task,
        )
        return {
            "task": task,
            "provider": self.config.provider,
            "base_url": self.config.base_url,
            "model": self.resolve_model(task=task),
            "transport": self.last_transport_used,
            "reply": reply,
        }

    def _build_sdk_client(self) -> Any | None:
        if OPENAI_CLIENT_FACTORY is None:
            return None
        return OPENAI_CLIENT_FACTORY(
            api_key=self.config.api_key,
            base_url=self.config.base_url,
            timeout=self.config.timeout_seconds,
            max_retries=1,
        )

    def _should_try_curl_fallback(self, exc: Exception) -> bool:
        message_chain = self._flatten_exception_messages(exc)
        ssl_markers = [
            "UNEXPECTED_EOF_WHILE_READING",
            "EOF occurred in violation of protocol",
            "Connection error.",
        ]
        return any(marker in message_chain for marker in ssl_markers)

    def _flatten_exception_messages(self, exc: Exception) -> str:
        messages = [str(exc)]
        current = getattr(exc, "__cause__", None)
        while current is not None:
            messages.append(str(current))
            current = getattr(current, "__cause__", None)
        return " | ".join(messages)

    def _split_curl_output(self, output: str) -> tuple[str, int]:
        lines = output.splitlines()
        if not lines:
            raise RuntimeError("curl 没有返回任何内容。")
        status_line = lines[-1].strip()
        if not status_line.isdigit():
            raise RuntimeError(f"无法解析 curl 返回的状态码：{output}")
        body = "\n".join(lines[:-1]).strip()
        return body, int(status_line)


def _default_api_key_env(provider: str) -> str:
    if provider == "bailian":
        return "DASHSCOPE_API_KEY"
    return "OPENAI_API_KEY"


def _default_base_url(provider: str, region: str) -> str:
    if provider == "bailian":
        if region not in BAILIAN_COMPATIBLE_BASE_URLS:
            supported = ", ".join(BAILIAN_COMPATIBLE_BASE_URLS)
            raise ValueError(f"不支持的百炼地域: {region}。可选值：{supported}。")
        return BAILIAN_COMPATIBLE_BASE_URLS[region]
    return "https://api.openai.com/v1"


def _resolve_task_models(
    provider: str,
    default_model: str | None,
    task_model_overrides: Mapping[str, str | None] | None,
) -> dict[str, str]:
    task_models = dict(TASK_DEFAULT_MODELS.get(provider, {}))
    env_mapping = {
        "character": "STORY_LLM_MODEL_CHARACTER",
        "director": "STORY_LLM_MODEL_DIRECTOR",
        "summary": "STORY_LLM_MODEL_SUMMARY",
        "chapter": "STORY_LLM_MODEL_CHAPTER",
    }
    for task, env_name in env_mapping.items():
        env_value = os.getenv(env_name)
        if env_value:
            task_models[task] = env_value

    if task_model_overrides is not None:
        for task, model_name in task_model_overrides.items():
            if model_name:
                task_models[task] = model_name

    if default_model:
        task_models.setdefault("character", default_model)
        task_models.setdefault("director", default_model)
        task_models.setdefault("summary", default_model)
        task_models.setdefault("chapter", default_model)
    return task_models


def _strip_code_fence(text: str) -> str:
    stripped = text.strip()
    if not stripped.startswith("```"):
        return stripped
    lines = stripped.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()
