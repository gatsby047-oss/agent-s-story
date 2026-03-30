from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect, sync_playwright


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a browser-level smoke test against the local story UI in llm mode.",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8014)
    parser.add_argument("--provider", choices=["bailian", "openai"], default="bailian")
    parser.add_argument("--region", choices=["beijing", "us", "intl"], default="beijing")
    parser.add_argument("--model", required=True, help="Global model name to fill in the UI.")
    parser.add_argument(
        "--api-key-env",
        default="DASHSCOPE_API_KEY",
        help="Environment variable name containing the API key.",
    )
    parser.add_argument("--base-url", default="", help="Optional OpenAI-compatible base URL override.")
    parser.add_argument("--turns", type=int, default=2)
    parser.add_argument(
        "--output-dir",
        default="data/ui_llm_browser_smoke",
        help="Directory for screenshots and JSON results.",
    )
    parser.add_argument(
        "--skip-connection-check",
        action="store_true",
        help="Skip clicking the UI connection test button before running.",
    )
    return parser.parse_args()


def wait_for_health(base_url: str, timeout_seconds: int = 30) -> None:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/api/health", timeout=2) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if payload.get("status") == "ok":
                return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("UI server did not become ready in time.")


def wait_for_completed(page, timeout_seconds: int = 60) -> None:
    deadline = time.time() + timeout_seconds
    locator = page.locator("#server-status")
    while time.time() < deadline:
        classes = locator.get_attribute("class") or ""
        if "completed" in classes:
            return
        if "failed" in classes:
            note = page.locator("#run-status-note").text_content() or ""
            raise RuntimeError(f"Run failed in UI: {note}")
        time.sleep(0.5)
    raise RuntimeError("Timed out waiting for the run to complete.")


def main() -> None:
    args = parse_args()
    api_key = os.environ.get(args.api_key_env)
    if not api_key:
        raise SystemExit(f"Missing required environment variable: {args.api_key_env}")

    output_dir = (PROJECT_ROOT / args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    base_url = f"http://{args.host}:{args.port}"

    server = subprocess.Popen(
        [sys.executable, "main.py", "--ui", "--host", args.host, "--port", str(args.port)],
        cwd=str(PROJECT_ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        wait_for_health(base_url)

        result = {
            "provider": args.provider,
            "region": args.region,
            "model": args.model,
            "turns": args.turns,
            "connection_test_passed": False,
            "llm_run_completed": False,
            "history_loadable": False,
        }

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 2200})
            page.goto(base_url, wait_until="networkidle")

            page.select_option("#engine", "llm")
            page.fill("#model", args.model)
            page.fill("#api_key", api_key)
            if args.provider == "bailian":
                page.select_option("#provider", "bailian")
                page.select_option("#region", args.region)
            else:
                page.select_option("#provider", "openai")
            page.fill("#base_url", args.base_url)

            page.screenshot(path=str(output_dir / "01-llm-config.png"), full_page=True)

            if not args.skip_connection_check:
                page.locator("#test-connection").click()
                expect(page.locator("#api-status-chip")).to_have_text("连接通过", timeout=45000)
                result["connection_test_passed"] = True
                page.screenshot(path=str(output_dir / "02-connection-ok.png"), full_page=True)

            page.fill("#turns", str(args.turns))
            page.locator("#run-button").click()
            wait_for_completed(page)
            result["llm_run_completed"] = True
            page.screenshot(path=str(output_dir / "03-llm-run-complete.png"), full_page=True)

            recent_buttons = page.locator("#recent-runs button")
            if recent_buttons.count() > 0:
                before = page.locator("#snapshot-meta").text_content() or ""
                target_index = 1 if recent_buttons.count() > 1 else 0
                recent_buttons.nth(target_index).click()
                deadline = time.time() + 10
                while time.time() < deadline:
                    current = page.locator("#snapshot-meta").text_content() or ""
                    if current.strip() and current != before:
                        result["history_loadable"] = True
                        break
                    time.sleep(0.5)
                page.screenshot(path=str(output_dir / "04-history-load.png"), full_page=True)

            browser.close()

        (output_dir / "result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except PlaywrightTimeoutError as exc:
        raise SystemExit(f"Browser smoke failed: {exc}") from exc
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except Exception:
            server.kill()


if __name__ == "__main__":
    main()
