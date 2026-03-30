import {
  applyStarterPack,
  fetchJSON,
  normalizeScenarioPayload,
  postJSON,
  renderRecentRuns,
  setStatus,
} from "./shared.js";

const ONBOARDING_KEY = "tasy_onboarding_dismissed";

const state = {
  bootstrap: null,
};

document.addEventListener("DOMContentLoaded", () => {
  bindEvents();
  loadBootstrap();
  maybeShowOnboarding();
});

function bindEvents() {
  document.getElementById("quick-run-default")?.addEventListener("click", () => runQuickStart("default"));
  document.getElementById("quick-run-three-party")?.addEventListener("click", () => runQuickStart("three-party"));
  document.getElementById("quick-run-sect-rivalry")?.addEventListener("click", () => runQuickStart("sect-rivalry"));
  document.getElementById("dismiss-onboarding")?.addEventListener("click", dismissOnboarding);
  document.getElementById("onboarding-start")?.addEventListener("click", () => {
    dismissOnboarding();
    window.location.href = "/studio";
  });
}

async function loadBootstrap() {
  try {
    setStatus("server-status", "run-status-note", "正在连接", "running", "正在载入场景列表与最近运行记录。");
    const payload = await fetchJSON("/api/bootstrap");
    state.bootstrap = payload;

    renderRecentRuns(
      document.getElementById("recent-runs"),
      payload.recent_runs || [],
      (outputDir, button) => {
        button.disabled = true;
        window.location.href = `/observatory?output_dir=${encodeURIComponent(outputDir)}`;
      },
      "查看结果",
    );

    setStatus("server-status", "run-status-note", "已就绪", "completed", "可以试跑一轮，或先去创作页改设定。");
  } catch (error) {
    setStatus("server-status", "run-status-note", "连接失败", "failed", error.message);
  }
}

function maybeShowOnboarding() {
  if (localStorage.getItem(ONBOARDING_KEY) === "1") {
    return;
  }

  const modal = document.getElementById("onboarding-modal");
  if (modal) {
    modal.classList.remove("hidden");
    document.body.classList.add("modal-open");
  }
}

function dismissOnboarding() {
  localStorage.setItem(ONBOARDING_KEY, "1");
  const modal = document.getElementById("onboarding-modal");
  if (modal) {
    modal.classList.add("hidden");
    document.body.classList.remove("modal-open");
  }
}

function buttonLabel(kind) {
  if (kind === "three-party") {
    return "三人局快速试跑";
  }
  if (kind === "sect-rivalry") {
    return "宗门对手局快速试跑";
  }
  return "直接试跑一轮";
}

async function runQuickStart(kind) {
  const button = document.getElementById(
    kind === "default" ? "quick-run-default" : kind === "three-party" ? "quick-run-three-party" : "quick-run-sect-rivalry",
  );

  if (!state.bootstrap) {
    return;
  }

  const scenarioPath = state.bootstrap.defaults?.scenario || state.bootstrap.scenarios?.[0]?.path;
  if (!scenarioPath) {
    setStatus("server-status", "run-status-note", "没有可用场景", "failed", "请先进入创作页加载一个场景。");
    return;
  }

  button.disabled = true;
  button.textContent = "启动中...";
  setStatus("server-status", "run-status-note", "正在创建", "running", "正在为你准备本机试跑，请稍候。");

  try {
    const scenario = await fetchJSON(`/api/scenario?path=${encodeURIComponent(scenarioPath)}`);
    let payload = normalizeScenarioPayload(scenario.json || {});

    if (kind === "three-party" || kind === "sect-rivalry") {
      payload = applyStarterPack(kind, payload);
    }

    const response = await postJSON("/api/run", {
      scenario: scenarioPath,
      scenario_payload: payload,
      engine: "rules",
      turns: 5,
    });

    window.location.href = `/observatory?job_id=${encodeURIComponent(response.job_id)}`;
  } catch (error) {
    button.disabled = false;
    button.textContent = buttonLabel(kind);
    setStatus("server-status", "run-status-note", "启动失败", "failed", error.message);
  }
}
