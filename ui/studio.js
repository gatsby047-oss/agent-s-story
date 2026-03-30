import {
  applyStarterPack,
  compactObject,
  createEmptyBeat,
  createEmptyCharacter,
  createEmptyRelationship,
  ensureArray,
  escapeAttr,
  escapeHtml,
  fetchJSON,
  fingerprintConnection,
  formatTransportSuffix,
  getByPath,
  getMissingConnectionFields,
  normalizeBlank,
  normalizeScenarioPayload,
  parseInputValue,
  postJSON,
  providerLabel,
  renderEditorField,
  renderEmotionEditor,
  renderNumberEditor,
  renderRecentRuns,
  setByPath,
  setInputValue,
  setStatus,
  updateLastRunConnection,
} from "./shared.js";

const SIMPLE_MODE_STORAGE_KEY = "tasy_studio_simple";

const state = {
  bootstrap: null,
  editorPayload: null,
  activeEditorSection: "world",
  lastRunConnection: null,
  connectionCheck: {
    status: "idle",
    note: "",
    signature: null,
    transport: null,
    provider: null,
    model: null,
  },
};

function isSimpleMode() {
  return document.body.classList.contains("studio-simple");
}

document.addEventListener("DOMContentLoaded", () => {
  initSimpleMode();
  bindEvents();
  loadBootstrap();
});

function initSimpleMode() {
  const simpleOn = localStorage.getItem(SIMPLE_MODE_STORAGE_KEY) !== "0";
  document.body.classList.toggle("studio-simple", simpleOn);
  const toggle = document.getElementById("simple-mode-toggle");
  if (!toggle) {
    return;
  }
  toggle.checked = simpleOn;
  toggle.addEventListener("change", () => {
    const on = toggle.checked;
    document.body.classList.toggle("studio-simple", on);
    localStorage.setItem(SIMPLE_MODE_STORAGE_KEY, on ? "1" : "0");
    if (on) {
      const hiddenInSimple = new Set(["characters", "relationships", "beats", "advanced"]);
      if (hiddenInSimple.has(state.activeEditorSection || "world")) {
        setEditorSection("world");
        return;
      }
    }
    syncEditorSection();
  });
}

function bindEvents() {
  document.getElementById("run-form")?.addEventListener("submit", onRunSubmit);
  document.getElementById("quick-run-default")?.addEventListener("click", () => runQuickStart("default"));
  document.getElementById("quick-run-three-party")?.addEventListener("click", () => runQuickStart("three-party"));
  document.getElementById("quick-run-sect-rivalry")?.addEventListener("click", () => runQuickStart("sect-rivalry"));
  document.getElementById("scenario")?.addEventListener("change", async () => {
    await loadScenarioPreview();
    await loadSelectedScenarioIntoEditor();
  });
  document.getElementById("engine")?.addEventListener("change", onEngineChange);
  document.querySelectorAll("[data-engine-value]").forEach((button) => {
    button.addEventListener("click", () => setEngineValue(button.dataset.engineValue || "rules"));
  });
  document.querySelectorAll("[data-provider-value]").forEach((button) => {
    button.addEventListener("click", () => setProviderValue(button.dataset.providerValue || "bailian"));
  });
  document.querySelectorAll("[data-turns-value]").forEach((button) => {
    button.addEventListener("click", () => setTurnsValue(button.dataset.turnsValue || "10"));
  });
  document.getElementById("turns")?.addEventListener("input", syncTurnPresets);
  document.getElementById("load-scenario-preview")?.addEventListener("click", loadScenarioPreview);
  document.getElementById("load-scenario-into-editor")?.addEventListener("click", loadSelectedScenarioIntoEditor);
  document.getElementById("load-outline-example")?.addEventListener("click", loadOutlineExample);
  document.getElementById("refresh-bootstrap")?.addEventListener("click", loadBootstrap);
  document.getElementById("starter-three-party")?.addEventListener("click", () => applyStarterAndRender("three-party"));
  document.getElementById("starter-sect-rivalry")?.addEventListener("click", () => applyStarterAndRender("sect-rivalry"));
  document.getElementById("starter-clear-cast")?.addEventListener("click", clearStarterCast);
  document.getElementById("add-character")?.addEventListener("click", () => {
    ensureEditorPayload();
    state.editorPayload.characters.push(createEmptyCharacter());
    setEditorSection(isSimpleMode() ? "world" : "characters");
    renderEditor();
  });
  document.getElementById("add-relationship")?.addEventListener("click", () => {
    ensureEditorPayload();
    state.editorPayload.relationships.push(createEmptyRelationship());
    setEditorSection(isSimpleMode() ? "world" : "relationships");
    renderEditor();
  });
  document.getElementById("add-beat")?.addEventListener("click", () => {
    ensureEditorPayload();
    state.editorPayload.director_state.outline_beats.push(createEmptyBeat());
    setEditorSection(isSimpleMode() ? "world" : "beats");
    renderEditor();
  });
  document.getElementById("export-scenario")?.addEventListener("click", exportScenario);
  document.getElementById("story-editor")?.addEventListener("input", onEditorInput);
  document.getElementById("story-editor")?.addEventListener("click", onEditorClick);
  document.getElementById("editor-tabs")?.addEventListener("click", onEditorTabClick);
  document.getElementById("test-connection")?.addEventListener("click", testConnection);
  document.getElementById("clear-api-key")?.addEventListener("click", clearApiKey);
  document.getElementById("preflight-back")?.addEventListener("click", closePreflightModal);
  document.getElementById("preflight-switch-rules")?.addEventListener("click", runWithRulesFallback);

  for (const id of ["provider", "region", "model", "base_url", "api_key"]) {
    const element = document.getElementById(id);
    if (element) {
      element.addEventListener("input", renderConnectionPanel);
      element.addEventListener("change", renderConnectionPanel);
    }
  }
}

async function loadBootstrap() {
  try {
    setStatus("server-status", "run-status-note", "正在载入", "running", "正在读取场景列表、默认选项与最近运行。");
    const payload = await fetchJSON("/api/bootstrap");
    state.bootstrap = payload;
    populateScenarioOptions(payload.scenarios || []);
    populateDefaults(payload.defaults || {});
    await hydrateLastRunConnection(payload.recent_runs || []);
    renderRecentRuns(
      document.getElementById("recent-runs"),
      payload.recent_runs || [],
      (outputDir, button) => {
        button.disabled = true;
        window.location.href = `/observatory?output_dir=${encodeURIComponent(outputDir)}`;
      },
      "打开",
    );
    await loadSelectedScenarioIntoEditor();
    await loadScenarioPreview();
    renderConnectionPanel();
    setStatus("server-status", "run-status-note", "已就绪", "completed", "可编辑世界与角色，再从左侧启动一轮。");
  } catch (error) {
    renderConnectionPanel();
    setStatus("server-status", "run-status-note", "加载失败", "failed", error.message);
  }
}

function populateScenarioOptions(scenarios) {
  const select = document.getElementById("scenario");
  const previous = select.value;
  select.innerHTML = "";

  for (const scenario of scenarios) {
    const option = document.createElement("option");
    option.value = scenario.path;
    option.textContent = `${scenario.name} / ${scenario.path}`;
    select.appendChild(option);
  }

  if (previous && Array.from(select.options).some((option) => option.value === previous)) {
    select.value = previous;
  }

  renderScenarioList(scenarios);
}

function renderScenarioList(scenarios) {
  const container = document.getElementById("scenario-list");
  if (!container) {
    return;
  }

  const currentPath = document.getElementById("scenario")?.value || "";

  container.innerHTML = scenarios
    .map(
      (scenario) => `
        <article class="scenario-card ${scenario.path === currentPath ? "is-selected" : ""}" data-scenario-path="${escapeAttr(scenario.path)}">
          <div class="scenario-card__title">${escapeHtml(scenario.theme || scenario.name)}</div>
          <div class="scenario-card__meta">
            <span class="scenario-card__badge">${scenario.character_count || 0} 人</span>
          </div>
          ${scenario.seed_note ? `<p class="scenario-card__desc">${escapeHtml(scenario.seed_note)}</p>` : ""}
        </article>
      `,
    )
    .join("");

  container.querySelectorAll(".scenario-card").forEach((card) => {
    card.addEventListener("click", async () => {
      const path = card.dataset.scenarioPath;
      const select = document.getElementById("scenario");
      if (select) {
        select.value = path;
      }
      container.querySelectorAll(".scenario-card").forEach((c) => c.classList.remove("is-selected"));
      card.classList.add("is-selected");
      await loadScenarioPreview();
      await loadSelectedScenarioIntoEditor();
      showToast("已载入，可直接开跑");
    });
  });
}

function showToast(message) {
  const existing = document.getElementById("toast-notification");
  if (existing) {
    existing.remove();
  }
  const toast = document.createElement("div");
  toast.id = "toast-notification";
  toast.className = "toast-notification";
  toast.textContent = message;
  toast.style.cssText = `
    position: fixed;
    bottom: 24px;
    left: 50%;
    transform: translateX(-50%);
    padding: 12px 24px;
    background: #25563b;
    color: white;
    border-radius: 999px;
    font-family: var(--font-display);
    font-size: 0.92rem;
    box-shadow: 0 4px 20px rgba(0,0,0,0.2);
    z-index: 10000;
    animation: toastFadeIn 0.3s ease;
  `;
  document.body.appendChild(toast);
  setTimeout(() => {
    toast.style.animation = "toastFadeOut 0.3s ease forwards";
    setTimeout(() => toast.remove(), 300);
  }, 2000);
}

function populateDefaults(defaults) {
  setInputValue("scenario", defaults.scenario);
  setInputValue("engine", defaults.engine || "rules");
  setInputValue("turns", defaults.turns ?? 10);
  setInputValue("seed", defaults.seed ?? 42);
  setInputValue("director_mode", defaults.director_mode || "");
  setInputValue("provider", defaults.provider || "bailian");
  setInputValue("region", defaults.region || "beijing");
  setInputValue("model", defaults.model || "");
  setInputValue("base_url", defaults.base_url || "");
  setInputValue("api_key", "");
  syncEngineToggle();
  syncProviderToggle();
  syncTurnPresets();
  syncEditorSection();
}

async function hydrateLastRunConnection(runs) {
  if (!runs.length) {
    state.lastRunConnection = null;
    return;
  }

  try {
    const latest = runs[0];
    const snapshot = await fetchJSON(`/api/runs/load?output_dir=${encodeURIComponent(latest.output_dir)}`);
    updateLastRunConnection(state, snapshot.run_config || {});
  } catch {
    state.lastRunConnection = "最近一次模型运行信息暂时无法读取。";
  }
}

async function loadSelectedScenarioIntoEditor() {
  const scenarioPath = document.getElementById("scenario").value;
  if (!scenarioPath) {
    return;
  }

  try {
    const payload = await fetchJSON(`/api/scenario?path=${encodeURIComponent(scenarioPath)}`);
    state.editorPayload = normalizeScenarioPayload(payload.json || {});
    renderEditor();
  } catch (error) {
    setStatus("server-status", "run-status-note", "载入失败", "failed", error.message);
  }
}

async function loadScenarioPreview() {
  const scenarioPath = document.getElementById("scenario").value;
  const preview = document.getElementById("scenario-preview");
  const simpleBody = document.getElementById("scenario-preview-simple-body");
  const infoCard = document.getElementById("scenario-info-card");
  const infoTitle = document.getElementById("scenario-info-title");
  const infoCharCount = document.getElementById("scenario-info-char-count");
  const infoPremise = document.getElementById("scenario-info-premise");
  const infoBody = document.getElementById("scenario-preview-simple-body-alt");
  const select = document.getElementById("scenario");
  const optionLabel = select?.options[select.selectedIndex]?.textContent?.trim() || scenarioPath;

  if (!scenarioPath) {
    if (preview) {
      preview.textContent = "当前没有可预览的场景。";
    }
    if (simpleBody) {
      simpleBody.textContent = "请先在下拉框里选择一个场景。";
    }
    if (infoCard) {
      infoCard.classList.add("hidden");
    }
    return;
  }

  if (preview) {
    preview.textContent = "正在读取场景种子...";
  }
  if (simpleBody) {
    simpleBody.textContent = "正在读取…";
  }

  try {
    const payload = await fetchJSON(`/api/scenario?path=${encodeURIComponent(scenarioPath)}`);
    if (preview) {
      preview.textContent = payload.content || "当前场景文件为空。";
    }

    let summary = `${optionLabel}\n\n`;
    let theme = "";
    let charCount = 0;
    let premise = "";

    try {
      const json = payload.json ?? JSON.parse(payload.content || "{}");
      const w = json.world || {};
      theme = json.meta?.theme || "";
      if (w.world_name) {
        summary += `世界：${w.world_name}\n`;
      }
      if (w.phase) {
        summary += `阶段：${w.phase}\n`;
      }
      const pe = Array.isArray(w.public_events) ? w.public_events[0] : null;
      if (pe) {
        summary += `\n开局：${pe}\n`;
        premise = pe;
      }
      const ch = json.characters;
      if (Array.isArray(ch) && ch.length) {
        charCount = ch.length;
        const names = ch.slice(0, 5).map((c) => c.name).filter(Boolean);
        if (names.length) {
          summary += `\n已有角色：${names.join("、")}`;
          if (ch.length > names.length) {
            summary += " 等";
          }
        }
      }
      const directorPremise = json.director_state?.premise;
      if (directorPremise) {
        premise = directorPremise;
      }
    } catch {
      summary += "（摘要解析失败时，可关闭「简单模式」查看原文。）";
    }

    if (simpleBody) {
      simpleBody.textContent = summary.trim();
    }

    if (infoCard && infoTitle && infoCharCount && infoPremise) {
      infoTitle.textContent = theme || optionLabel;
      infoCharCount.textContent = `${charCount} 人`;
      infoPremise.textContent = premise || "暂无剧情说明";
      if (infoBody) {
        infoBody.textContent = summary.trim();
      }
      infoCard.classList.remove("hidden");
    }
  } catch (error) {
    const msg = `读取失败：${error.message}`;
    if (preview) {
      preview.textContent = msg;
    }
    if (simpleBody) {
      simpleBody.textContent = msg;
    }
    if (infoCard) {
      infoCard.classList.add("hidden");
    }
  }
}

function loadOutlineExample() {
  if (state.bootstrap?.outline_example) {
    document.getElementById("outline_json").value = state.bootstrap.outline_example;
  }
}

function ensureEditorPayload() {
  if (!state.editorPayload) {
    state.editorPayload = normalizeScenarioPayload({});
  }
}

function applyStarterAndRender(kind) {
  ensureEditorPayload();
  state.editorPayload = applyStarterPack(kind, state.editorPayload);
  setEditorSection(isSimpleMode() ? "world" : "characters");
  renderEditor();
}

function clearStarterCast() {
  ensureEditorPayload();
  state.editorPayload.characters = [];
  state.editorPayload.relationships = [];
  state.editorPayload.director_state.outline_beats = [];
  state.editorPayload.meta.seed_note = "已清空人物、关系与拍点";
  setEditorSection(isSimpleMode() ? "world" : "characters");
  renderEditor();
}

function renderEditor() {
  ensureEditorPayload();
  renderBoundFields();
  renderCharacterEditors();
  renderRelationshipEditors();
  renderBeatEditors();
  document.getElementById("editor-json-preview").textContent = JSON.stringify(state.editorPayload, null, 2);
  renderCompletionIndicator();
  syncEditorSection();
}

function renderBoundFields() {
  for (const element of document.querySelectorAll("[data-bind]")) {
    const value = getByPath(state.editorPayload, element.dataset.bind);
    const format = element.dataset.format || "text";
    element.value = format === "lines" ? ensureArray(value).join("\n") : value ?? "";
  }
}

function renderCharacterEditors() {
  const container = document.getElementById("character-editor-list");
  container.innerHTML = state.editorPayload.characters
    .map(
      (character, index) => `
        <article class="editor-card">
          <div class="editor-card-head">
            <div>
              <div class="editor-card-title">角色 ${index + 1} / ${escapeHtml(character.name || "未命名")}</div>
              <div class="doc-meta">${escapeHtml(character.identity || "身份未填")} / ${escapeHtml(character.current_goal || "目标未填")}</div>
            </div>
            <button class="remove-button" type="button" data-action="remove-character" data-index="${index}">删除</button>
          </div>
          <div class="editor-grid editor-grid-2">
            ${renderEditorField("名字", "characters", index, "name", character.name)}
            ${renderEditorField("身份", "characters", index, "identity", character.identity)}
          </div>
          <div class="editor-grid editor-grid-2">
            ${renderEditorField("当前目标", "characters", index, "current_goal", character.current_goal)}
            ${renderEditorField("欲望", "characters", index, "desire", character.desire)}
          </div>
          <div class="editor-grid editor-grid-2">
            ${renderEditorField("恐惧", "characters", index, "fear", character.fear)}
            ${renderEditorField("秘密", "characters", index, "secret", character.secret)}
          </div>
          ${renderEditorField("性格关键词（每行或逗号一项）", "characters", index, "personality", character.personality, "textarea", "csv")}
          <details class="details-card">
            <summary>展开更多人物细节</summary>
            <div class="details-body">
              <div class="editor-grid editor-grid-2">
                ${renderEditorField("境界", "characters", index, "realm", character.realm)}
                ${renderEditorField("底线", "characters", index, "bottom_line", character.bottom_line)}
              </div>
              <div class="editor-grid editor-grid-2">
                ${renderEditorField("资源（每行或逗号一项）", "characters", index, "resources", character.resources, "textarea", "csv")}
                ${renderEditorField("偏见（每行或逗号一项）", "characters", index, "biases", character.biases, "textarea", "csv")}
              </div>
              <div class="editor-grid editor-grid-5">
                ${renderEmotionEditor("喜", "joy", character.emotion_state.joy, index)}
                ${renderEmotionEditor("怒", "anger", character.emotion_state.anger, index)}
                ${renderEmotionEditor("惧", "fear", character.emotion_state.fear, index)}
                ${renderEmotionEditor("压", "stress", character.emotion_state.stress, index)}
                ${renderEmotionEditor("望", "hope", character.emotion_state.hope, index)}
              </div>
            </div>
          </details>
        </article>
      `,
    )
    .join("");
}

function renderRelationshipEditors() {
  const container = document.getElementById("relationship-editor-list");
  container.innerHTML = state.editorPayload.relationships
    .map(
      (relation, index) => `
        <article class="editor-card">
          <div class="editor-card-head">
            <div>
              <div class="editor-card-title">关系 ${index + 1}</div>
              <div class="doc-meta">${escapeHtml(relation.from || "起点未填")} → ${escapeHtml(relation.to || "终点未填")}</div>
            </div>
            <button class="remove-button" type="button" data-action="remove-relationship" data-index="${index}">删除</button>
          </div>
          <div class="editor-grid editor-grid-2">
            ${renderEditorField("从", "relationships", index, "from", relation.from)}
            ${renderEditorField("到", "relationships", index, "to", relation.to)}
          </div>
          ${renderEditorField("一句话描述这段关系", "relationships", index, "recent_impression", relation.recent_impression, "textarea")}
          <details class="details-card">
            <summary>展开关系数值</summary>
            <div class="details-body">
              <div class="editor-grid editor-grid-5">
                ${renderNumberEditor("信任", "relationships", index, "trust", relation.trust)}
                ${renderNumberEditor("敌意", "relationships", index, "hostility", relation.hostility)}
                ${renderNumberEditor("怀疑", "relationships", index, "suspicion", relation.suspicion)}
                ${renderNumberEditor("亲近", "relationships", index, "closeness", relation.closeness)}
                ${renderNumberEditor("利用", "relationships", index, "utility", relation.utility)}
              </div>
              <div class="editor-grid editor-grid-4">
                ${renderNumberEditor("依赖", "relationships", index, "dependency", relation.dependency)}
                ${renderNumberEditor("敬佩", "relationships", index, "admiration", relation.admiration)}
                ${renderNumberEditor("惧怕", "relationships", index, "fear", relation.fear)}
                ${renderNumberEditor("嫉妒", "relationships", index, "jealousy", relation.jealousy)}
              </div>
            </div>
          </details>
        </article>
      `,
    )
    .join("");
}

function renderBeatEditors() {
  const container = document.getElementById("beat-editor-list");
  const beats = state.editorPayload.director_state.outline_beats || [];
  container.innerHTML = beats
    .map(
      (beat, index) => `
        <article class="editor-card">
          <div class="editor-card-head">
            <div>
              <div class="editor-card-title">拍点 ${index + 1} / ${escapeHtml(beat.title || "未命名拍点")}</div>
              <div class="doc-meta">第 ${escapeHtml(String(beat.target_turn || 0))} 回合 / ${escapeHtml(beat.status || "pending")}</div>
            </div>
            <button class="remove-button" type="button" data-action="remove-beat" data-index="${index}">删除</button>
          </div>
          <div class="editor-grid editor-grid-2">
            ${renderEditorField("标题", "beats", index, "title", beat.title)}
            ${renderNumberEditor("目标回合", "beats", index, "target_turn", beat.target_turn)}
          </div>
          ${renderEditorField("拍点说明", "beats", index, "guidance", beat.guidance, "textarea")}
          <details class="details-card">
            <summary>展开更多拍点设置</summary>
            <div class="details-body">
              <div class="editor-grid editor-grid-2">
                ${renderEditorField("来源", "beats", index, "source", beat.source)}
                ${renderEditorField("状态", "beats", index, "status", beat.status)}
              </div>
              ${renderEditorField("标签（每行或逗号一项）", "beats", index, "tags", beat.tags, "textarea", "csv")}
            </div>
          </details>
        </article>
      `,
    )
    .join("");
}

function renderCompletionIndicator() {
  const payload = state.editorPayload;
  const steps = [
    { label: "世界", completed: Boolean(payload?.world?.world_name) },
    { label: "导演", completed: Boolean(payload?.director_state?.premise || payload?.director_state?.guiding_question) },
    { label: `角色 ${payload?.characters?.length || 0}`, completed: (payload?.characters?.length || 0) > 0 },
    { label: `关系 ${payload?.relationships?.length || 0}`, completed: (payload?.relationships?.length || 0) > 0 },
    { label: `拍点 ${payload?.director_state?.outline_beats?.length || 0}`, completed: (payload?.director_state?.outline_beats?.length || 0) > 0 },
  ];

  document.getElementById("completion-indicator").innerHTML = steps
    .map((step) => `<span class="completion-step ${step.completed ? "is-complete" : ""}">${step.completed ? "已完成" : "待补充"} / ${escapeHtml(step.label)}</span>`)
    .join("");
}

function onEditorInput(event) {
  const target = event.target;
  ensureEditorPayload();

  if (target.dataset.bind) {
    setByPath(state.editorPayload, target.dataset.bind, parseInputValue(target));
    document.getElementById("editor-json-preview").textContent = JSON.stringify(state.editorPayload, null, 2);
    renderCompletionIndicator();
    return;
  }

  const collection = target.dataset.collection;
  if (!collection) {
    return;
  }

  const index = Number(target.dataset.index);
  const item = collection === "beats" ? state.editorPayload.director_state.outline_beats[index] : state.editorPayload[collection]?.[index];
  if (!item) {
    return;
  }

  if (target.dataset.parent) {
    item[target.dataset.parent][target.dataset.field] = parseInputValue(target);
  } else {
    item[target.dataset.field] = parseInputValue(target);
  }

  document.getElementById("editor-json-preview").textContent = JSON.stringify(state.editorPayload, null, 2);
  renderCompletionIndicator();
}

function onEditorClick(event) {
  const button = event.target.closest("button[data-action]");
  if (!button) {
    return;
  }

  ensureEditorPayload();
  const index = Number(button.dataset.index);
  const action = button.dataset.action;

  if (action === "remove-character") {
    state.editorPayload.characters.splice(index, 1);
  } else if (action === "remove-relationship") {
    state.editorPayload.relationships.splice(index, 1);
  } else if (action === "remove-beat") {
    state.editorPayload.director_state.outline_beats.splice(index, 1);
  }

  renderEditor();
}

function onEditorTabClick(event) {
  const button = event.target.closest("[data-editor-section-target]");
  if (button) {
    if (isSimpleMode() && button.dataset.simpleHide === "1") {
      return;
    }
    setEditorSection(button.dataset.editorSectionTarget || "world");
  }
}

function setEditorSection(section) {
  state.activeEditorSection = section || "world";
  syncEditorSection();
}

function syncEditorSection() {
  const hiddenInSimple = new Set(["characters", "relationships", "beats", "advanced"]);
  let current = state.activeEditorSection || "world";
  if (isSimpleMode() && hiddenInSimple.has(current)) {
    state.activeEditorSection = "world";
    current = "world";
  }

  document.querySelectorAll("[data-editor-section-target]").forEach((button) => {
    const active = button.dataset.editorSectionTarget === current;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  });
  document.querySelectorAll("[data-editor-section]").forEach((section) => {
    section.classList.toggle("hidden", section.dataset.editorSection !== current);
  });

  const copyMap = {
    world: "先把世界舞台、地点和未解钩子定清楚，后面的角色行为才会更有因果。",
    director: "这里像编剧手册，用来告诉系统要围绕什么问题推进戏剧。",
    characters: "人物先写动机、恐惧和秘密，再补资源与情绪，人会更像真人。",
    relationships: "先写主观印象，再看数值，关系冲突会比纯属性表更好用。",
    beats: "拍点只要写到“什么时候发生什么”，系统就知道如何往前推剧情。",
    advanced: "这里是当前设定的全文预览，导出或分享前可最后核对。",
  };

  const copyMapSimple = {
    world: "用白话填世界名、阶段、几条「发生了什么」和地点即可；角色一般由场景模板带好。",
    director: "用一两段话写故事背景和最想追问的问题，系统会按这个方向推进。",
    characters: copyMap.characters,
    relationships: copyMap.relationships,
    beats: copyMap.beats,
    advanced: copyMap.advanced,
  };

  const map = isSimpleMode() ? copyMapSimple : copyMap;
  const hint = document.getElementById("editor-tab-copy");
  if (hint) {
    hint.textContent = map[current] || copyMap.world;
  }
}

function onEngineChange() {
  closePreflightModal();
  syncEngineToggle();
  renderConnectionPanel();
}

function setEngineValue(value) {
  const select = document.getElementById("engine");
  select.value = value;
  onEngineChange();
}

function syncEngineToggle() {
  const current = document.getElementById("engine").value;
  document.querySelectorAll("[data-engine-value]").forEach((button) => {
    const active = button.dataset.engineValue === current;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  });
}

function setProviderValue(value) {
  document.getElementById("provider").value = value;
  syncProviderToggle();
  renderConnectionPanel();
}

function syncProviderToggle() {
  const current = document.getElementById("provider").value;
  document.querySelectorAll("[data-provider-value]").forEach((button) => {
    const active = button.dataset.providerValue === current;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  });
}

function setTurnsValue(value) {
  document.getElementById("turns").value = value;
  syncTurnPresets();
}

function syncTurnPresets() {
  const current = document.getElementById("turns").value;
  document.querySelectorAll("[data-turns-value]").forEach((button) => {
    button.classList.toggle("is-active", button.dataset.turnsValue === current);
  });
}

function collectConnectionConfig() {
  return {
    provider: document.getElementById("provider").value || "bailian",
    region: document.getElementById("region").value || "",
    model: document.getElementById("model").value.trim(),
    base_url: document.getElementById("base_url").value.trim(),
    api_key: document.getElementById("api_key").value.trim(),
  };
}

function renderConnectionPanel() {
  const engine = document.getElementById("engine").value;
  const config = collectConnectionConfig();
  const missing = getMissingConnectionFields(engine, config);
  const signature = fingerprintConnection(config);
  const sameCheck = state.connectionCheck.signature === signature;
  const body = document.getElementById("api-body");
  const regionGroup = document.getElementById("region-group");
  const chip = document.getElementById("api-status-chip");
  const title = document.getElementById("api-status-title");
  const note = document.getElementById("api-status-note");
  const lastRun = document.getElementById("api-last-run");
  const launchCopy = document.getElementById("launch-mode-copy");
  const launchNote = document.getElementById("launch-note-copy");

  body.classList.toggle("hidden", engine !== "llm");
  regionGroup.classList.toggle("hidden", engine !== "llm" || config.provider !== "bailian");
  lastRun.textContent = state.lastRunConnection || "尚未记录最近一次使用联网模型的运行。";

  if (engine !== "llm") {
    chip.textContent = "无需联网";
    chip.className = "api-chip state-rules";
    title.textContent = "本模式不接外部模型";
    note.textContent = "若改用「真实模型」，再在这里填写访问密钥与模型名称。";
    launchCopy.textContent = "当前为快速试跑，不调用外部模型。";
    launchNote.textContent = "想先看剧情走向，现在就可以启动。";
    return;
  }

  launchCopy.textContent = missing.length ? "已选择真实模型，请先补全下方连接信息。" : "已选择真实模型，连接信息已就绪。";
  launchNote.textContent = missing.length ? `还缺：${missing.join("、")}。` : "可先点「先测一下连接」，确认服务正常再启动。";

  if (sameCheck && state.connectionCheck.status === "testing") {
    chip.textContent = "测试中";
    chip.className = "api-chip state-testing";
    title.textContent = "正在测试连接";
    note.textContent = state.connectionCheck.note;
    return;
  }

  if (sameCheck && state.connectionCheck.status === "success") {
    chip.textContent = "连接通过";
    chip.className = "api-chip state-valid";
    title.textContent = "连接通过";
    note.textContent = `${state.connectionCheck.note}${formatTransportSuffix(state.connectionCheck.transport)}`;
    return;
  }

  if (sameCheck && state.connectionCheck.status === "failure") {
    chip.textContent = "连接失败";
    chip.className = "api-chip state-error";
    title.textContent = "测试未通过";
    note.textContent = state.connectionCheck.note;
    return;
  }

  if (!config.api_key && !config.model && !config.base_url) {
    chip.textContent = "未配置";
    chip.className = "api-chip state-empty";
    title.textContent = "尚未填写";
    note.textContent = "请先选择模型服务商，再填写模型名称与访问密钥。";
    return;
  }

  if (missing.length) {
    chip.textContent = "配置不完整";
    chip.className = "api-chip state-partial";
    title.textContent = "配置不完整";
    note.textContent = `还缺：${missing.join("、")}。补齐后即可启动。`;
    return;
  }

  chip.textContent = "待校验";
  chip.className = "api-chip state-ready";
  title.textContent = "信息已填，尚未校验";
  note.textContent = "可先测试连接，或直接尝试启动。";
}

async function testConnection() {
  const engine = document.getElementById("engine").value;
  const config = collectConnectionConfig();
  const missing = getMissingConnectionFields(engine, config);
  const signature = fingerprintConnection(config);
  const button = document.getElementById("test-connection");

  if (engine !== "llm") {
    state.connectionCheck = {
      status: "idle",
      note: "快速试跑无需测试连接。",
      signature: null,
      transport: null,
      provider: null,
      model: null,
    };
    renderConnectionPanel();
    return;
  }

  if (missing.length) {
    state.connectionCheck = {
      status: "idle",
      note: `还缺：${missing.join("、")}`,
      signature,
      transport: null,
      provider: config.provider,
      model: config.model,
    };
    renderConnectionPanel();
    return;
  }

  button.disabled = true;
  state.connectionCheck = {
    status: "testing",
    note: "正在测试模型连接，请稍候。",
    signature,
    transport: null,
    provider: config.provider,
    model: config.model,
  };
  renderConnectionPanel();

  try {
    const result = await postJSON("/api/llm/check", {
      provider: config.provider,
      region: config.region,
      model: config.model,
      api_key: config.api_key,
      base_url: normalizeBlank(config.base_url),
    });
    state.connectionCheck = {
      status: "success",
      note: `已与 ${providerLabel(result.provider)} 成功连通。`,
      signature,
      transport: result.transport || null,
      provider: result.provider || config.provider,
      model: result.model || config.model,
    };
  } catch (error) {
    state.connectionCheck = {
      status: "failure",
      note: error.message,
      signature,
      transport: null,
      provider: config.provider,
      model: config.model,
    };
  } finally {
    button.disabled = false;
    renderConnectionPanel();
  }
}

function clearApiKey() {
  document.getElementById("api_key").value = "";
  renderConnectionPanel();
}

function openPreflightModal(missing) {
  document.getElementById("preflight-mode-copy").textContent = "你选择了「真实模型」，本轮需要可用的模型服务连接才能完成。";
  document.getElementById("preflight-missing-list").innerHTML = missing.map((item) => `<li>请补充：${escapeHtml(item)}</li>`).join("");
  document.getElementById("preflight-modal").classList.remove("hidden");
  document.body.classList.add("modal-open");
}

function closePreflightModal() {
  document.getElementById("preflight-modal").classList.add("hidden");
  document.body.classList.remove("modal-open");
}

async function onRunSubmit(event) {
  event.preventDefault();
  closePreflightModal();
  const payload = buildRunPayload();
  const missing = getMissingConnectionFields(payload.engine, collectConnectionConfig());

  if (payload.engine === "llm" && missing.length) {
    openPreflightModal(missing);
    return;
  }

  await submitRun(payload);
}

function buildRunPayload({ engineOverride } = {}) {
  ensureEditorPayload();
  const engine = engineOverride || document.getElementById("engine").value;
  const payload = compactObject({
    scenario: document.getElementById("scenario").value,
    scenario_payload: state.editorPayload,
    engine,
    turns: Number(document.getElementById("turns").value || 10),
    seed: Number(document.getElementById("seed").value || 42),
    output_dir: normalizeBlank(document.getElementById("output_dir").value),
    director_mode: normalizeBlank(document.getElementById("director_mode").value),
    guiding_question: normalizeBlank(document.getElementById("guiding_question").value),
    writer_brief: normalizeBlank(document.getElementById("writer_brief").value),
    outline_json: normalizeBlank(document.getElementById("outline_json").value),
  });

  if (engine === "llm") {
    Object.assign(
      payload,
      compactObject({
        provider: normalizeBlank(document.getElementById("provider").value) || "bailian",
        region: normalizeBlank(document.getElementById("region").value),
        api_key: normalizeBlank(document.getElementById("api_key").value),
        base_url: normalizeBlank(document.getElementById("base_url").value),
        model: normalizeBlank(document.getElementById("model").value),
      }),
    );
  }

  return payload;
}

async function submitRun(payload) {
  const runButton = document.getElementById("run-button");
  runButton.disabled = true;
  runButton.textContent = "启动中...";
  setStatus("server-status", "run-status-note", "正在启动", "running", "故事已开始推演，即将跳转到观察页。");

  try {
    const response = await postJSON("/api/run", payload);
    window.location.href = `/observatory?job_id=${encodeURIComponent(response.job_id)}`;
  } catch (error) {
    runButton.disabled = false;
    runButton.textContent = "启动并前往观察页";
    setStatus("server-status", "run-status-note", "启动失败", "failed", error.message);
  }
}

async function runWithRulesFallback() {
  closePreflightModal();
  document.getElementById("engine").value = "rules";
  syncEngineToggle();
  renderConnectionPanel();
  await submitRun(buildRunPayload({ engineOverride: "rules" }));
}

async function runQuickStart(kind) {
  closePreflightModal();
  if (kind === "three-party" || kind === "sect-rivalry") {
    applyStarterAndRender(kind);
  } else {
    ensureEditorPayload();
    renderEditor();
  }
  setEngineValue("rules");
  document.getElementById("turns").value = "5";
  syncTurnPresets();
  document.getElementById("output_dir").value = "";
  await submitRun(buildRunPayload({ engineOverride: "rules" }));
}

function exportScenario() {
  ensureEditorPayload();
  const blob = new Blob([JSON.stringify(state.editorPayload, null, 2)], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "story_scenario.json";
  anchor.click();
  URL.revokeObjectURL(url);
}
