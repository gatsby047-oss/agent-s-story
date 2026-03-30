const state = {
  bootstrap: null,
  activeJobId: null,
  pollTimer: null,
  initialized: false,
  activeEditorSection: "world",
  activeReaderSection: "overview",
  editorPayload: null,
  lastRunConnection: null,
  pendingRunPayload: null,
  connectionCheck: {
    status: "idle",
    note: "",
    signature: null,
    transport: null,
    provider: null,
    model: null,
  },
};

document.addEventListener("DOMContentLoaded", () => {
  bindEvents();
  loadBootstrap();
});

function bindEvents() {
  document.getElementById("run-form").addEventListener("submit", onRunSubmit);
  document.getElementById("quick-run-default").addEventListener("click", () => runQuickStart("default"));
  document.getElementById("quick-run-three-party").addEventListener("click", () => runQuickStart("three-party"));
  document.getElementById("quick-run-sect-rivalry").addEventListener("click", () => runQuickStart("sect-rivalry"));
  document.getElementById("engine").addEventListener("change", onEngineChange);
  document.querySelectorAll("[data-engine-value]").forEach((button) => {
    button.addEventListener("click", () => setEngineValue(button.dataset.engineValue || "rules"));
  });
  document.querySelectorAll("[data-provider-value]").forEach((button) => {
    button.addEventListener("click", () => setProviderValue(button.dataset.providerValue || "bailian"));
  });
  document.querySelectorAll("[data-turns-value]").forEach((button) => {
    button.addEventListener("click", () => setTurnsValue(button.dataset.turnsValue || "10"));
  });
  document.getElementById("scenario").addEventListener("change", loadScenarioPreview);
  document.getElementById("turns").addEventListener("input", syncTurnPresets);
  document.getElementById("load-outline-example").addEventListener("click", loadOutlineExample);
  document.getElementById("load-scenario-preview").addEventListener("click", loadScenarioPreview);
  document.getElementById("load-scenario-into-editor").addEventListener("click", loadSelectedScenarioIntoEditor);
  document.getElementById("refresh-bootstrap").addEventListener("click", loadBootstrap);
  document.getElementById("starter-three-party").addEventListener("click", () => applyStarterPack("three-party"));
  document.getElementById("starter-sect-rivalry").addEventListener("click", () => applyStarterPack("sect-rivalry"));
  document.getElementById("starter-clear-cast").addEventListener("click", clearStarterCast);
  document.getElementById("add-character").addEventListener("click", () => {
    ensureEditorPayload();
    state.editorPayload.characters.push(createEmptyCharacter());
    renderEditor();
  });
  document.getElementById("add-relationship").addEventListener("click", () => {
    ensureEditorPayload();
    state.editorPayload.relationships.push(createEmptyRelationship());
    renderEditor();
  });
  document.getElementById("add-beat").addEventListener("click", () => {
    ensureEditorPayload();
    state.editorPayload.director_state.outline_beats.push(createEmptyBeat());
    renderEditor();
  });
  document.getElementById("export-scenario").addEventListener("click", exportScenario);
  document.getElementById("story-editor").addEventListener("input", onEditorInput);
  document.getElementById("story-editor").addEventListener("click", onEditorClick);
  document.getElementById("editor-tabs").addEventListener("click", onEditorTabClick);
  document.getElementById("reader-tabs").addEventListener("click", onReaderTabClick);

  for (const id of ["provider", "region", "model", "base_url", "api_key"]) {
    const element = document.getElementById(id);
    element.addEventListener("input", markConnectionDirty);
    element.addEventListener("change", markConnectionDirty);
  }

  document.getElementById("test-connection").addEventListener("click", testConnection);
  document.getElementById("clear-api-key").addEventListener("click", clearApiKey);
  document.getElementById("preflight-back").addEventListener("click", closePreflightModal);
  document.getElementById("preflight-switch-rules").addEventListener("click", runWithRulesFallback);
}

async function loadBootstrap() {
  const firstLoad = !state.initialized;
  try {
    setServerStatus("正在连接", "running", "正在拉取场景列表与最近运行。");
    const payload = await fetchJSON("/api/bootstrap");
    state.bootstrap = payload;

    populateScenarioOptions(payload.scenarios || []);
    if (firstLoad) {
      populateDefaults(payload.defaults || {});
    }
    renderRecentRuns(payload.recent_runs || []);
    await hydrateLastRunConnection(payload.recent_runs || []);

    if (firstLoad) {
      state.initialized = true;
      await loadSelectedScenarioIntoEditor();
      await loadScenarioPreview();
    }

    renderConnectionPanel();
    setServerStatus("观测台已就绪", "completed", "先编辑世界，再配置模型，然后启动观测。");
  } catch (error) {
    renderConnectionPanel();
    setServerStatus("连接失败", "failed", error.message);
  }
}

function populateScenarioOptions(scenarios) {
  const select = document.getElementById("scenario");
  const previous = select.value;
  select.innerHTML = "";

  for (const scenario of scenarios) {
    const option = document.createElement("option");
    option.value = scenario.path;
    option.textContent = `${scenario.name} · ${scenario.path}`;
    select.appendChild(option);
  }

  if (previous && Array.from(select.options).some((option) => option.value === previous)) {
    select.value = previous;
  }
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
  syncReaderSection();
  renderConnectionPanel();
}

async function hydrateLastRunConnection(runs) {
  if (!runs.length) {
    state.lastRunConnection = null;
    return;
  }

  try {
    const latest = runs[0];
    const snapshot = await fetchJSON(`/api/runs/load?output_dir=${encodeURIComponent(latest.output_dir)}`);
    updateLastRunConnection(snapshot.run_config || {});
  } catch (error) {
    state.lastRunConnection = "最近一次运行信息暂时无法读取。";
  }
}

function onEngineChange() {
  closePreflightModal();
  syncEngineToggle();
  renderConnectionPanel();
}

function setEngineValue(value) {
  const select = document.getElementById("engine");
  if (select.value === value) {
    syncEngineToggle();
    return;
  }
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
  const select = document.getElementById("provider");
  if (select.value === value) {
    syncProviderToggle();
    renderConnectionPanel();
    return;
  }
  select.value = value;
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

function onEditorTabClick(event) {
  const button = event.target.closest("[data-editor-section-target]");
  if (!button) {
    return;
  }
  setEditorSection(button.dataset.editorSectionTarget || "world");
}

function setEditorSection(section) {
  state.activeEditorSection = section || "world";
  syncEditorSection();
}

function syncEditorSection() {
  const current = state.activeEditorSection || "world";
  document.querySelectorAll("[data-editor-section-target]").forEach((button) => {
    const active = button.dataset.editorSectionTarget === current;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  });

  document.querySelectorAll("[data-editor-section]").forEach((section) => {
    section.classList.toggle("hidden", section.dataset.editorSection !== current);
  });

  const copy = document.getElementById("editor-tab-copy");
  if (copy) {
    copy.textContent = editorSectionCopy(current);
  }
}

function onReaderTabClick(event) {
  const button = event.target.closest("[data-reader-section-target]");
  if (!button) {
    return;
  }
  setReaderSection(button.dataset.readerSectionTarget || "overview");
}

function setReaderSection(section) {
  state.activeReaderSection = section || "overview";
  syncReaderSection();
}

function syncReaderSection() {
  const current = state.activeReaderSection || "overview";
  document.querySelectorAll("[data-reader-section-target]").forEach((button) => {
    const active = button.dataset.readerSectionTarget === current;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  });

  document.querySelectorAll("[data-reader-section]").forEach((section) => {
    section.classList.toggle("hidden", section.dataset.readerSection !== current);
  });

  const copy = document.getElementById("reader-tab-copy");
  if (copy) {
    copy.textContent = readerSectionCopy(current);
  }
}

function markConnectionDirty() {
  renderConnectionPanel();
}

function clearApiKey() {
  document.getElementById("api_key").value = "";
  renderConnectionPanel();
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
      note: "当前是 rules 模式，无需测试连接。",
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
      note: `还缺少：${missing.join("、")}`,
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
      note: `连接通过，已拿到 ${providerLabel(result.provider)} 响应。`,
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

function collectConnectionConfig() {
  return {
    provider: document.getElementById("provider").value || "bailian",
    region: document.getElementById("region").value || "",
    model: document.getElementById("model").value.trim(),
    base_url: document.getElementById("base_url").value.trim(),
    api_key: document.getElementById("api_key").value.trim(),
  };
}

function fingerprintConnection(config) {
  return JSON.stringify({
    provider: config.provider,
    region: config.region,
    model: config.model,
    base_url: config.base_url,
    api_key_tail: config.api_key ? config.api_key.slice(-6) : "",
    has_key: Boolean(config.api_key),
  });
}

function getMissingConnectionFields(engine, config) {
  if (engine !== "llm") {
    return [];
  }

  const missing = [];
  if (!config.api_key) {
    missing.push("API Key");
  }
  if (!config.model) {
    missing.push("默认模型");
  }
  if (config.provider === "bailian" && !config.region) {
    missing.push("Region");
  }
  return missing;
}

function computeConnectionState(engine, config) {
  if (engine !== "llm") {
    return "rules_ready";
  }

  const missing = getMissingConnectionFields(engine, config);
  const hasMeaningfulInput = Boolean(config.api_key || config.model || config.base_url);
  if (!hasMeaningfulInput) {
    return "llm_unconfigured";
  }
  if (missing.length) {
    return "llm_partial";
  }
  return "llm_ready";
}

function renderConnectionPanel() {
  const engine = document.getElementById("engine").value;
  const config = collectConnectionConfig();
  const uiState = computeConnectionState(engine, config);
  const missing = getMissingConnectionFields(engine, config);
  const body = document.getElementById("api-body");
  const regionGroup = document.getElementById("region-group");
  const chip = document.getElementById("api-status-chip");
  const title = document.getElementById("api-status-title");
  const note = document.getElementById("api-status-note");
  const lastRun = document.getElementById("api-last-run");
  const launchCopy = document.getElementById("launch-mode-copy");
  const launchNote = document.getElementById("launch-note-copy");
  const signature = fingerprintConnection(config);
  const sameCheck = state.connectionCheck.signature === signature;

  body.classList.toggle("hidden", engine !== "llm");
  regionGroup.classList.toggle("hidden", engine !== "llm" || config.provider !== "bailian");
  syncProviderToggle();
  syncTurnPresets();
  lastRun.textContent = state.lastRunConnection || "尚未记录最近一次模型运行。";

  if (engine !== "llm") {
    chip.textContent = "当前无需 API";
    chip.className = "api-chip state-rules";
    title.textContent = "当前模式无需 API";
    note.textContent = "切换到真实模型后，这里才需要填写 API Key 和默认模型。";
    launchCopy.textContent = "当前是快速试玩模式，不需要任何 API。";
    launchNote.textContent = "如果你只是想先看看剧情怎么推进，现在就可以直接启动。";
    return;
  }

  launchCopy.textContent =
    uiState === "llm_ready"
      ? "当前是真实模型模式，已经可以启动。"
      : "当前是真实模型模式，启动前还需要补全连接。";
  launchNote.textContent =
    uiState === "llm_ready"
      ? "建议先点一次“先测一下连接”，确认模型服务能正常响应。"
      : "普通使用只要填模型服务、默认模型和 API Key 三项。";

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

  if (uiState === "llm_unconfigured") {
    chip.textContent = "未配置";
    chip.className = "api-chip state-empty";
    title.textContent = "未配置";
    note.textContent = "先选模型服务，再填默认模型和 API Key。";
    return;
  }

  if (uiState === "llm_partial") {
    chip.textContent = "配置不完整";
    chip.className = "api-chip state-partial";
    title.textContent = "配置不完整";
    note.textContent = `还缺少：${missing.join("、")}。补齐后就能启动。`;
    return;
  }

  chip.textContent = "已填写，未校验";
  chip.className = "api-chip state-ready";
  title.textContent = "已填写，未校验";
  note.textContent = "配置已齐。你可以先测连接，也可以直接启动。";
}

function formatTransportSuffix(transport) {
  if (!transport) {
    return "";
  }
  return ` 当前传输方式：${transport}。`;
}

function updateLastRunConnection(runConfig) {
  if (!runConfig) {
    return;
  }

  if (runConfig.engine === "llm" && runConfig.llm) {
    const provider = providerLabel(runConfig.llm.provider);
    const model = pickRunModel(runConfig.llm);
    state.lastRunConnection = model ? `上次运行使用的是 ${provider} · ${model}` : `上次运行使用的是 ${provider}`;
  } else if (runConfig.engine === "rules") {
    state.lastRunConnection = "上次运行使用的是 rules 模式";
  }
}

function pickRunModel(llmConfig) {
  if (!llmConfig) {
    return "";
  }
  if (llmConfig.default_model) {
    return llmConfig.default_model;
  }
  const taskModels = llmConfig.task_models || {};
  return taskModels.chapter || taskModels.summary || taskModels.character || taskModels.director || "";
}

function providerLabel(provider) {
  if (provider === "bailian") {
    return "百炼";
  }
  if (provider === "openai") {
    return "OpenAI";
  }
  return provider || "未知 Provider";
}

function openPreflightModal(missing) {
  document.getElementById("preflight-mode-copy").textContent =
    "你正在使用 LLM 模式，本次运行需要模型连接。";
  document.getElementById("preflight-missing-list").innerHTML = missing
    .map((item) => `<li>${escapeHtml(`缺少 ${item}`)}</li>`)
    .join("");
  document.getElementById("preflight-modal").classList.remove("hidden");
  document.body.classList.add("modal-open");
}

function closePreflightModal() {
  document.getElementById("preflight-modal").classList.add("hidden");
  document.body.classList.remove("modal-open");
}

async function runWithRulesFallback() {
  closePreflightModal();
  document.getElementById("engine").value = "rules";
  syncEngineToggle();
  renderConnectionPanel();
  const payload = buildRunPayload({ engineOverride: "rules" });
  await submitRun(payload);
}

async function loadOutlineExample() {
  if (!state.bootstrap?.outline_example) {
    return;
  }
  document.getElementById("outline_json").value = state.bootstrap.outline_example;
}

async function loadScenarioPreview() {
  const scenarioPath = document.getElementById("scenario").value;
  const preview = document.getElementById("scenario-preview");
  if (!scenarioPath) {
    preview.textContent = "当前没有可预览的场景。";
    return;
  }

  preview.textContent = "正在读取场景种子...";
  try {
    const payload = await fetchJSON(`/api/scenario?path=${encodeURIComponent(scenarioPath)}`);
    preview.textContent = payload.content || "当前场景文件为空。";
  } catch (error) {
    preview.textContent = `读取失败：${error.message}`;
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
    setServerStatus("载入失败", "failed", error.message);
  }
}

function ensureEditorPayload() {
  if (!state.editorPayload) {
    state.editorPayload = normalizeScenarioPayload({});
  }
}

function normalizeScenarioPayload(payload) {
  const world = payload.world || {};
  const rules = world.rules || {};
  const chapterStyle = payload.chapter_style || {};
  const directorState = payload.director_state || {};

  return {
    world: {
      world_name: world.world_name || "青岚宗",
      phase: world.phase || "秘境开启前",
      time_tick: Number(world.time_tick ?? 0),
      public_events: ensureArray(world.public_events),
      hidden_threads: ensureArray(world.hidden_threads),
      rules: {
        realm_order: ensureArray(rules.realm_order),
        forbidden_actions: ensureArray(rules.forbidden_actions),
      },
      drama_score: Number(world.drama_score ?? 0),
      unresolved_hooks: ensureArray(world.unresolved_hooks),
    },
    characters: (payload.characters || []).map(normalizeCharacter),
    relationships: (payload.relationships || []).map(normalizeRelationship),
    locations: ensureArray(payload.locations),
    chapter_style: {
      genre: chapterStyle.genre || "玄幻",
      tone: chapterStyle.tone || "",
      focus: chapterStyle.focus || "",
    },
    director_state: {
      mode: directorState.mode || "hybrid",
      premise: directorState.premise || "",
      guiding_question: directorState.guiding_question || "",
      writer_brief: directorState.writer_brief || "",
      outline_beats: (directorState.outline_beats || []).map(normalizeBeat),
      memory_notes: ensureArray(directorState.memory_notes),
      used_event_titles: ensureArray(directorState.used_event_titles),
      current_focus: directorState.current_focus || "",
      last_injected_turn: Number(directorState.last_injected_turn ?? 0),
    },
    meta: {
      theme: payload.meta?.theme || "",
      seed_note: payload.meta?.seed_note || "",
    },
  };
}

function normalizeCharacter(character) {
  return {
    name: character.name || "",
    identity: character.identity || "",
    realm: character.realm || "",
    personality: ensureArray(character.personality),
    desire: character.desire || "",
    fear: character.fear || "",
    bottom_line: character.bottom_line || "",
    secret: character.secret || "",
    current_goal: character.current_goal || "",
    resources: ensureArray(character.resources),
    biases: ensureArray(character.biases),
    emotion_state: {
      joy: Number(character.emotion_state?.joy ?? 0),
      anger: Number(character.emotion_state?.anger ?? 0),
      fear: Number(character.emotion_state?.fear ?? 0),
      stress: Number(character.emotion_state?.stress ?? 0),
      hope: Number(character.emotion_state?.hope ?? 0),
    },
  };
}

function normalizeRelationship(relation) {
  return {
    from: relation.from || "",
    to: relation.to || "",
    trust: Number(relation.trust ?? 0),
    hostility: Number(relation.hostility ?? 0),
    dependency: Number(relation.dependency ?? 0),
    suspicion: Number(relation.suspicion ?? 0),
    closeness: Number(relation.closeness ?? 0),
    admiration: Number(relation.admiration ?? 0),
    fear: Number(relation.fear ?? 0),
    jealousy: Number(relation.jealousy ?? 0),
    utility: Number(relation.utility ?? 0),
    recent_impression: relation.recent_impression || "",
  };
}

function normalizeBeat(beat) {
  return {
    title: beat.title || "",
    guidance: beat.guidance || "",
    source: beat.source || "outline",
    status: beat.status || "pending",
    target_turn: Number(beat.target_turn ?? 0),
    tags: ensureArray(beat.tags),
  };
}

function createEmptyCharacter() {
  return normalizeCharacter({});
}

function createEmptyRelationship() {
  return normalizeRelationship({});
}

function createEmptyBeat() {
  return normalizeBeat({});
}

function applyStarterPack(kind) {
  ensureEditorPayload();

  if (kind === "three-party") {
    state.editorPayload.characters = [
      normalizeCharacter({
        name: "林霄",
        identity: "外门弟子",
        realm: "炼气九层",
        personality: ["隐忍", "机警", "嘴上不多"],
        desire: "拿到秘境名额，改命",
        fear: "在真正变强前就被踩死",
        secret: "体内藏着不知来历的残魂",
        current_goal: "先稳住名额，再查清谁在暗中针对自己",
      }),
      normalizeCharacter({
        name: "苏晚照",
        identity: "内门女弟子",
        realm: "筑基初期",
        personality: ["冷静", "克制", "观察很准"],
        desire: "找到宗门里真正不对劲的人",
        fear: "站错队后被一起拖下水",
        secret: "她早就怀疑长老殿里有人做局",
        current_goal: "先与可信的人共享线索，再决定押哪一边",
      }),
      normalizeCharacter({
        name: "顾沉舟",
        identity: "外门首席",
        realm: "炼气圆满",
        personality: ["强势", "爱面子", "不肯服输"],
        desire: "证明自己才是最该进秘境的人",
        fear: "被突然冒出来的人踩掉名声",
        secret: "他私下也在查秘境名额背后的黑手",
        current_goal: "公开压制林霄，同时逼出幕后之人",
      }),
    ];

    state.editorPayload.relationships = [
      normalizeRelationship({
        from: "林霄",
        to: "苏晚照",
        trust: 3,
        closeness: 2,
        suspicion: 1,
        utility: 3,
        recent_impression: "能合作，但还不能完全交底",
      }),
      normalizeRelationship({
        from: "林霄",
        to: "顾沉舟",
        trust: -3,
        hostility: 6,
        suspicion: 4,
        recent_impression: "公开对手，对方一直在逼自己暴露底牌",
      }),
      normalizeRelationship({
        from: "顾沉舟",
        to: "林霄",
        hostility: 5,
        admiration: 2,
        jealousy: 4,
        recent_impression: "讨厌他，却也不得不承认他比一般外门弟子危险",
      }),
    ];

    state.editorPayload.director_state.outline_beats = [
      normalizeBeat({
        title: "名额风波",
        target_turn: 3,
        guidance: "让秘境名额争议公开化，逼三个人第一次正面碰撞。",
        tags: ["名额", "对立"],
      }),
      normalizeBeat({
        title: "暗线露头",
        target_turn: 6,
        guidance: "抛出一条足以让苏晚照重新判断局势的内鬼线索。",
        tags: ["暗线", "怀疑"],
      }),
    ];
  } else if (kind === "sect-rivalry") {
    state.editorPayload.characters = [
      normalizeCharacter({
        name: "林霄",
        identity: "外门弟子",
        realm: "炼气九层",
        personality: ["隐忍", "机警", "记仇"],
        desire: "进入秘境，拿到改变命运的机缘",
        fear: "在成长前被大人物当成棋子抹掉",
        secret: "残魂会在危急时影响他的判断",
        current_goal: "保住资格，摸清谁在布局",
      }),
      normalizeCharacter({
        name: "顾沉舟",
        identity: "外门首席",
        realm: "炼气圆满",
        personality: ["骄傲", "锋利", "极重胜负"],
        desire: "守住首席地位，拿下唯一最好的秘境机缘",
        fear: "被人公开踩过自己头顶",
        secret: "他知道一点长老殿不愿外传的消息",
        current_goal: "逼林霄出手，让所有人重新站队",
      }),
      normalizeCharacter({
        name: "苏晚照",
        identity: "内门弟子",
        realm: "筑基初期",
        personality: ["冷静", "谨慎", "不轻易表态"],
        desire: "找出宗门内部真正的风险源",
        fear: "被卷进派系斗争后失去主动权",
        secret: "她曾在夜里见过不该出现的人影",
        current_goal: "观察两边谁更值得下注",
      }),
      normalizeCharacter({
        name: "裴九川",
        identity: "执事弟子",
        realm: "筑基初期",
        personality: ["圆滑", "会做人", "心思深"],
        desire: "借这次秘境乱局往上爬",
        fear: "暗中站错人后被当替罪羊",
        secret: "他替某位长老传过一次见不得光的口信",
        current_goal: "一边维持表面秩序，一边推局势往自己有利的方向滑",
      }),
    ];

    state.editorPayload.relationships = [
      normalizeRelationship({ from: "林霄", to: "顾沉舟", trust: -4, hostility: 7, suspicion: 4, recent_impression: "台面上的死对头" }),
      normalizeRelationship({ from: "林霄", to: "苏晚照", trust: 3, utility: 3, recent_impression: "目前最像盟友的人" }),
      normalizeRelationship({ from: "苏晚照", to: "裴九川", suspicion: 5, utility: 2, recent_impression: "表面无害，实际像知道太多" }),
      normalizeRelationship({ from: "顾沉舟", to: "裴九川", trust: 1, utility: 4, recent_impression: "能用，但不能真信" }),
    ];

    state.editorPayload.director_state.outline_beats = [
      normalizeBeat({ title: "演武场挑衅", target_turn: 2, guidance: "让顾沉舟在公开场合逼林霄表态。", tags: ["冲突"] }),
      normalizeBeat({ title: "长老殿异动", target_turn: 5, guidance: "抛出一条会让裴九川紧张的异常消息。", tags: ["暗线"] }),
      normalizeBeat({ title: "秘境提前开启", target_turn: 8, guidance: "打乱所有人的预期，让合作和背刺都更早发生。", tags: ["升级"] }),
    ];
  }

  state.editorPayload.meta.seed_note = kind === "three-party" ? "已套用三人局新手模板" : "已套用宗门对手局新手模板";
  setEditorSection("characters");
  renderEditor();
}

function clearStarterCast() {
  ensureEditorPayload();
  state.editorPayload.characters = [];
  state.editorPayload.relationships = [];
  state.editorPayload.director_state.outline_beats = [];
  state.editorPayload.meta.seed_note = "已清空人物、关系与拍点";
  setEditorSection("characters");
  renderEditor();
}

async function runQuickStart(kind) {
  closePreflightModal();
  if (kind === "three-party") {
    applyStarterPack("three-party");
  } else if (kind === "sect-rivalry") {
    applyStarterPack("sect-rivalry");
  } else {
    ensureEditorPayload();
    renderEditor();
  }

  setEngineValue("rules");
  document.getElementById("turns").value = "5";
  syncTurnPresets();
  document.getElementById("output_dir").value = "";

  const payload = buildRunPayload({ engineOverride: "rules" });
  await submitRun(payload);
}

function renderEditor() {
  ensureEditorPayload();
  renderBoundFields();
  renderCharacterEditors();
  renderRelationshipEditors();
  renderBeatEditors();
  renderEditorPreview();
  syncEditorSection();
}

function renderBoundFields() {
  for (const element of document.querySelectorAll("[data-bind]")) {
    const value = getByPath(state.editorPayload, element.dataset.bind);
    const format = element.dataset.format || "text";
    if (format === "lines") {
      element.value = ensureArray(value).join("\n");
    } else {
      element.value = value ?? "";
    }
  }
}

function renderCharacterEditors() {
  const container = document.getElementById("character-editor-list");
  container.innerHTML = state.editorPayload.characters
    .map((character, index) => `
      <article class="editor-card">
        <div class="editor-card-head">
          <div>
            <div class="editor-card-title">角色 ${index + 1} · ${escapeHtml(character.name || "未命名")}</div>
            <div class="doc-meta">${escapeHtml(character.identity || "身份未填")} · ${escapeHtml(character.current_goal || "目标未填")}</div>
          </div>
          <button class="remove-button" type="button" data-action="remove-character" data-index="${index}">删除</button>
        </div>

        <div class="editor-card-intro">普通模式下，先把这个人是谁、想要什么、怕什么写出来就够了。</div>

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

        <details class="card-details">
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
    `)
    .join("");
}

function renderRelationshipEditors() {
  const container = document.getElementById("relationship-editor-list");
  container.innerHTML = state.editorPayload.relationships
    .map((relation, index) => `
      <article class="editor-card">
        <div class="editor-card-head">
          <div>
            <div class="editor-card-title">关系 ${index + 1}</div>
            <div class="doc-meta">${escapeHtml(relation.from || "起点未填")} → ${escapeHtml(relation.to || "终点未填")}</div>
          </div>
          <button class="remove-button" type="button" data-action="remove-relationship" data-index="${index}">删除</button>
        </div>

        <div class="editor-card-intro">先想清楚这两个人现在到底是什么感觉，再决定要不要微调数值。</div>

        <div class="editor-grid editor-grid-2">
          ${renderEditorField("从", "relationships", index, "from", relation.from)}
          ${renderEditorField("到", "relationships", index, "to", relation.to)}
        </div>

        ${renderEditorField("一句话描述这段关系", "relationships", index, "recent_impression", relation.recent_impression, "textarea")}

        <details class="card-details">
          <summary>展开关系细节数值</summary>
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
    `)
    .join("");
}

function renderBeatEditors() {
  const container = document.getElementById("beat-editor-list");
  const beats = state.editorPayload.director_state.outline_beats || [];
  container.innerHTML = beats
    .map((beat, index) => `
      <article class="editor-card">
        <div class="editor-card-head">
          <div>
            <div class="editor-card-title">拍点 ${index + 1} · ${escapeHtml(beat.title || "未命名拍点")}</div>
            <div class="doc-meta">第 ${escapeHtml(String(beat.target_turn || 0))} 回合 · ${escapeHtml(beat.status || "pending")}</div>
          </div>
          <button class="remove-button" type="button" data-action="remove-beat" data-index="${index}">删除</button>
        </div>

        <div class="editor-card-intro">拍点不用写复杂。你只要告诉系统“第几回合左右，希望发生什么”，就已经很够用了。</div>

        <div class="editor-grid editor-grid-2">
          ${renderEditorField("标题", "beats", index, "title", beat.title)}
          ${renderNumberEditor("目标回合", "beats", index, "target_turn", beat.target_turn)}
        </div>

        <div class="editor-grid">
          ${renderEditorField("拍点说明", "beats", index, "guidance", beat.guidance, "textarea")}
        </div>

        <details class="card-details">
          <summary>展开更多拍点设置</summary>
          <div class="details-body">
            <div class="editor-grid editor-grid-2">
              ${renderEditorField("来源", "beats", index, "source", beat.source)}
              ${renderEditorField("状态", "beats", index, "status", beat.status)}
            </div>
            <div class="editor-grid">
              ${renderEditorField("标签（每行或逗号一项）", "beats", index, "tags", beat.tags, "textarea", "csv")}
            </div>
          </div>
        </details>
      </article>
    `)
    .join("");
}

function renderEditorField(label, collection, index, field, value, kind = "input", format = "text") {
  const attrs = `data-collection="${collection}" data-index="${index}" data-field="${field}" data-format="${format}"`;
  if (kind === "textarea") {
    const body = format === "csv" ? ensureArray(value).join("\n") : escapeHtml(value || "");
    return `
      <label>
        <span>${escapeHtml(label)}</span>
        <textarea ${attrs} rows="3">${body}</textarea>
      </label>
    `;
  }

  const body = format === "csv" ? ensureArray(value).join(", ") : escapeAttr(value || "");
  return `
    <label>
      <span>${escapeHtml(label)}</span>
      <input ${attrs} type="text" value="${body}" />
    </label>
  `;
}

function renderNumberEditor(label, collection, index, field, value) {
  return `
    <label>
      <span>${escapeHtml(label)}</span>
      <input data-collection="${collection}" data-index="${index}" data-field="${field}" type="number" value="${escapeAttr(value ?? 0)}" />
    </label>
  `;
}

function renderEmotionEditor(label, field, value, index) {
  return `
    <label>
      <span>${escapeHtml(label)}</span>
      <input
        data-collection="characters"
        data-index="${index}"
        data-parent="emotion_state"
        data-field="${field}"
        type="number"
        min="0"
        max="100"
        value="${escapeAttr(value ?? 0)}"
      />
    </label>
  `;
}

function renderEditorPreview() {
  document.getElementById("editor-json-preview").textContent = JSON.stringify(state.editorPayload, null, 2);
}

function onEditorInput(event) {
  const target = event.target;
  ensureEditorPayload();

  if (target.dataset.bind) {
    setByPath(state.editorPayload, target.dataset.bind, parseInputValue(target));
    renderEditorPreview();
    return;
  }

  const collection = target.dataset.collection;
  if (!collection) {
    return;
  }

  const index = Number(target.dataset.index);
  const item =
    collection === "beats"
      ? state.editorPayload.director_state.outline_beats[index]
      : state.editorPayload[collection]?.[index];
  if (!item) {
    return;
  }

  if (target.dataset.parent) {
    item[target.dataset.parent][target.dataset.field] = parseInputValue(target);
  } else {
    item[target.dataset.field] = parseInputValue(target);
  }

  renderEditorPreview();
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

async function onRunSubmit(event) {
  event.preventDefault();
  closePreflightModal();
  const payload = buildRunPayload();
  const connectionConfig = collectConnectionConfig();
  const missing = getMissingConnectionFields(payload.engine, connectionConfig);

  if (payload.engine === "llm" && missing.length) {
    state.pendingRunPayload = payload;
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
  runButton.textContent = "运行中...";
  renderLogs(["任务已提交，等待叙事引擎接管。"]);
  setServerStatus("任务创建中", "running", "设定已送入后端，正在启动本次运行。");

  try {
    const response = await postJSON("/api/run", payload);
    state.activeJobId = response.job_id;
    startPolling(response.job_id);
  } catch (error) {
    runButton.disabled = false;
    runButton.textContent = "启动观测";
    setServerStatus("启动失败", "failed", error.message);
    renderLogs([`启动失败：${error.message}`]);
  }
}

function startPolling(jobId) {
  stopPolling();
  pollJob(jobId);
  state.pollTimer = window.setInterval(() => pollJob(jobId), 1200);
}

function stopPolling() {
  if (state.pollTimer) {
    window.clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
}

async function pollJob(jobId) {
  try {
    const payload = await fetchJSON(`/api/run/${jobId}`);
    renderLogs(payload.logs || []);
    setStatusFromJob(payload);

    if (payload.snapshot) {
      renderSnapshot(payload.snapshot);
    }

    if (payload.status === "completed" || payload.status === "failed") {
      stopPolling();
      const runButton = document.getElementById("run-button");
      runButton.disabled = false;
      runButton.textContent = "启动观测";
      await loadBootstrap();
      setStatusFromJob(payload);
    }
  } catch (error) {
    stopPolling();
    setServerStatus("轮询失败", "failed", error.message);
  }
}

function setStatusFromJob(job) {
  const note = job.error
    ? job.error
    : job.output_dir
      ? `输出目录：${job.output_dir}`
      : "任务正在运行。";

  if (job.status === "completed") {
    setServerStatus("运行完成", "completed", note);
  } else if (job.status === "failed") {
    setServerStatus("运行失败", "failed", note);
  } else if (job.status === "running") {
    setServerStatus("运行中", "running", note);
  } else {
    setServerStatus("排队中", "running", note);
  }
}

function setServerStatus(title, tone, note) {
  const chip = document.getElementById("server-status");
  chip.textContent = title;
  chip.className = `status-chip ${tone || ""}`.trim();
  document.getElementById("run-status-note").textContent = note || "";
}

function renderLogs(logs) {
  const container = document.getElementById("progress-log");
  if (!logs.length) {
    container.className = "log-view empty-state";
    container.textContent = "还没有后台进度。启动后，这里会按回合告诉你系统正在推进什么。";
    return;
  }

  container.className = "log-view";
  container.textContent = logs.join("\n");
  container.scrollTop = container.scrollHeight;
}

function renderSnapshot(snapshot) {
  document.getElementById("snapshot-meta").textContent = snapshot.output_dir || "本地运行";
  document.getElementById("storyline-note").textContent = buildStorylineNote(snapshot);
  updateLastRunConnection(snapshot.run_config || {});
  renderConnectionPanel();
  renderMetrics(snapshot);
  renderDirector(snapshot.director_state, snapshot.world_state);
  renderCharacters(snapshot.characters || []);
  renderRelationships(snapshot.relationships || []);
  renderEvents(snapshot.events || []);
  renderDocuments("summary-list", snapshot.summaries || [], "暂无剧情摘要。");
  renderDocuments("chapter-list", snapshot.chapters || [], "暂无章节草稿。");
  syncReaderSection();
}

function renderMetrics(snapshot) {
  const config = snapshot.run_config || {};
  const metrics = [
    { label: "已推进回合", value: config.turns ?? "-" },
    { label: "剧情节点", value: config.event_count ?? snapshot.events?.length ?? 0 },
    { label: "阶段摘要", value: config.summary_count ?? snapshot.summaries?.length ?? 0 },
    { label: "小说草稿", value: config.chapter_count ?? snapshot.chapters?.length ?? 0 },
  ];

  document.getElementById("metric-grid").innerHTML = metrics
    .map(
      (item) => `
        <article class="metric-card">
          <span class="metric-label">${escapeHtml(item.label)}</span>
          <strong class="metric-value">${escapeHtml(String(item.value))}</strong>
        </article>
      `,
    )
    .join("");
}

function renderDirector(directorState, worldState) {
  const container = document.getElementById("director-view");
  if (!directorState) {
    container.className = "director-view empty-state";
    container.textContent = "这轮还没有导演视角。等系统真正跑起来后，这里会告诉你它在盯哪条线。";
    return;
  }

  const notes = directorState.memory_notes || [];
  const beats = directorState.outline_beats || [];
  const hooks = worldState?.unresolved_hooks || [];
  container.className = "director-view";
  container.innerHTML = `
    <div class="kv-grid">
      <div class="kv-item">
        <span class="kv-label">导演模式</span>
        <div class="kv-value">${escapeHtml(directorState.mode || "-")}</div>
      </div>
      <div class="kv-item">
        <span class="kv-label">当前焦点</span>
        <div class="kv-value">${escapeHtml(directorState.current_focus || "暂无")}</div>
      </div>
      <div class="kv-item">
        <span class="kv-label">戏剧问题</span>
        <div class="kv-value">${escapeHtml(directorState.guiding_question || "暂无")}</div>
      </div>
      <div class="kv-item">
        <span class="kv-label">编剧提示</span>
        <div class="kv-value">${escapeHtml(directorState.writer_brief || "暂无")}</div>
      </div>
    </div>
    <div class="doc-card">
      <div class="doc-title">故事前提</div>
      <div class="document-content">${escapeHtml(directorState.premise || "暂无")}</div>
    </div>
    <div class="doc-card">
      <div class="doc-title">未解钩子</div>
      <ul class="bullet-list">${renderBulletItems(hooks, "当前没有未解钩子。")}</ul>
    </div>
    <div class="doc-card">
      <div class="doc-title">导演记忆</div>
      <ul class="bullet-list">${renderBulletItems(notes, "当前还没有导演记忆。")}</ul>
    </div>
    <div class="document-list">
      ${beats.length ? beats.map(renderBeatCard).join("") : `<div class="empty-state">当前没有拍点。</div>`}
    </div>
  `;
}

function renderBeatCard(beat) {
  return `
    <article class="doc-card">
      <div class="doc-title">${escapeHtml(beat.title || "未命名拍点")}</div>
      <div class="doc-meta">第 ${escapeHtml(String(beat.target_turn || "-"))} 回合 · ${escapeHtml(beat.status || "pending")}</div>
      <div class="document-content">${escapeHtml(beat.guidance || "暂无说明")}</div>
      ${renderTags(beat.tags || [])}
    </article>
  `;
}

function renderCharacters(characters) {
  const container = document.getElementById("character-grid");
  if (!characters.length) {
    container.className = "character-grid empty-state";
    container.textContent = "这轮还没有人物内心数据。正常运行后，这里会出现角色最在意的事和他们没说出口的话。";
    return;
  }

  container.className = "character-grid";
  container.innerHTML = characters
    .map((character) => {
      const latestThought = lastItem(character.inner_thoughts || []);
      const memories = (character.short_term_memories || []).slice(0, 3);
      const growth = character.growth_state || {};
      return `
        <article class="character-card">
          <div class="character-head">
            <div>
              <div class="character-name">${escapeHtml(character.name || "未命名角色")}</div>
              <div class="character-meta">${escapeHtml(character.identity || "")} · ${escapeHtml(character.realm || "")}</div>
            </div>
            ${renderTags(character.personality || [])}
          </div>

          <div class="kv-grid">
            <div class="kv-item">
              <span class="kv-label">当前目标</span>
              <div class="kv-value">${escapeHtml(character.current_goal || "暂无")}</div>
            </div>
            <div class="kv-item">
              <span class="kv-label">状态</span>
              <div class="kv-value">${escapeHtml(character.status || "未知")}</div>
            </div>
          </div>

          <div class="emotion-bars">
            ${renderEmotionRow("喜", character.emotion_state?.joy)}
            ${renderEmotionRow("怒", character.emotion_state?.anger)}
            ${renderEmotionRow("惧", character.emotion_state?.fear)}
            ${renderEmotionRow("压", character.emotion_state?.stress)}
            ${renderEmotionRow("望", character.emotion_state?.hope)}
          </div>

          <div class="doc-card">
            <div class="doc-title">最近心声</div>
            <div class="document-content">${escapeHtml(latestThought?.content || "暂无心声")}</div>
            <div class="doc-meta">${escapeHtml(latestThought?.emotional_tone || "")}</div>
          </div>

          <div class="doc-card">
            <div class="doc-title">成长阶段</div>
            <div class="document-content">${escapeHtml(growth.arc_stage || "暂无")}</div>
            <div class="doc-meta">${escapeHtml(growth.dominant_impulse || "")}</div>
          </div>

          <div class="doc-card">
            <div class="doc-title">近期高权重记忆</div>
            <ul class="memory-list">${renderMemoryItems(memories)}</ul>
          </div>
        </article>
      `;
    })
    .join("");
}

function renderRelationships(relationships) {
  const container = document.getElementById("relationship-grid");
  if (!relationships.length) {
    container.className = "relationship-grid empty-state";
    container.textContent = "这轮还没有关系变化。等角色真正开始互动后，这里会显示谁在靠近、谁在提防。";
    return;
  }

  const featured = relationships.filter((item) => item.stage !== "关系未定" || (item.arc_history || []).length > 0);
  const list = featured.length ? featured : relationships;

  container.className = "relationship-grid";
  container.innerHTML = list
    .map((relation) => `
      <article class="relationship-card">
        <div class="relationship-head">
          <div>
            <div class="relationship-title">${escapeHtml(relation.from || "-")} → ${escapeHtml(relation.to || "-")}</div>
            <div class="relationship-stage">${escapeHtml(relation.stage || "关系未定")}</div>
          </div>
          ${renderTags(relation.impression_tags || [])}
        </div>
        <p>${escapeHtml(relation.recent_impression || "暂无主观印象。")}</p>
        <div class="kv-grid">
          ${renderRelationMetric("信任", relation.trust)}
          ${renderRelationMetric("敌意", relation.hostility)}
          ${renderRelationMetric("怀疑", relation.suspicion)}
          ${renderRelationMetric("亲近", relation.closeness)}
          ${renderRelationMetric("敬佩", relation.admiration)}
          ${renderRelationMetric("利用", relation.utility)}
        </div>
        <div class="doc-card">
          <div class="doc-title">关系弧历史</div>
          <ul class="arc-list">${renderArcItems(relation.arc_history || [])}</ul>
        </div>
      </article>
    `)
    .join("");
}

function renderEvents(events) {
  const container = document.getElementById("event-timeline");
  if (!events.length) {
    container.className = "timeline empty-state";
    container.textContent = "这轮还没有故事时间线。运行后，这里会按顺序展示关键事件。";
    return;
  }

  container.className = "timeline";
  container.innerHTML = events
    .map((event) => `
      <article class="event-card">
        <div class="event-title">第 ${escapeHtml(String(event.turn || "-"))} 回合 · ${escapeHtml(event.title || "未命名事件")}</div>
        <div class="event-meta">${escapeHtml(event.location || "未知地点")} · ${escapeHtml((event.actors || []).join("、"))}</div>
        <p>${escapeHtml(event.summary || "暂无摘要")}</p>
        ${renderTags(event.tags || [])}
      </article>
    `)
    .join("");
}

function renderDocuments(containerId, items, emptyText) {
  const container = document.getElementById(containerId);
  if (!items.length) {
    container.className = "document-list empty-state";
    container.textContent = emptyText;
    return;
  }

  container.className = "document-list";
  container.innerHTML = items
    .map(
      (item) => `
        <article class="doc-card">
          <div class="doc-title">${escapeHtml(item.name || item.title || "未命名文档")}</div>
          <div class="document-content">${escapeHtml(item.content || "")}</div>
        </article>
      `,
    )
    .join("");
}

function renderRecentRuns(runs) {
  const container = document.getElementById("recent-runs");
  if (!runs.length) {
    container.className = "recent-runs empty-state";
    container.textContent = "你还没有历史结果。先跑一轮，之后这里就能一键回看。";
    return;
  }

  container.className = "recent-runs";
  container.innerHTML = runs
    .map(
      (run) => `
        <div class="recent-run">
          <div>
            <div>${escapeHtml(run.output_dir)}</div>
            <div class="doc-meta">${escapeHtml(run.updated_at)}</div>
          </div>
          <button type="button" data-output="${escapeAttr(run.output_dir)}">载入</button>
        </div>
      `,
    )
    .join("");

  container.querySelectorAll("button[data-output]").forEach((button) => {
    button.addEventListener("click", async () => {
      const outputDir = button.getAttribute("data-output");
      if (!outputDir) {
        return;
      }

      button.disabled = true;
      try {
        const snapshot = await fetchJSON(`/api/runs/load?output_dir=${encodeURIComponent(outputDir)}`);
        renderSnapshot(snapshot);
        setServerStatus("已载入历史结果", "completed", `当前查看：${outputDir}`);
      } catch (error) {
        setServerStatus("载入失败", "failed", error.message);
      } finally {
        button.disabled = false;
      }
    });
  });
}

function renderMemoryItems(memories) {
  if (!memories.length) {
    return "<li>暂无高权重记忆。</li>";
  }
  return memories
    .map(
      (memory) =>
        `<li>${escapeHtml(memory.content || "")}<div class="doc-meta">强度 ${escapeHtml(String(memory.emotional_intensity ?? "-"))} · ${escapeHtml(memory.emotion || "复杂")}</div></li>`,
    )
    .join("");
}

function renderArcItems(arcs) {
  if (!arcs.length) {
    return "<li>暂时还没有关系转折。</li>";
  }
  return arcs
    .map(
      (arc) =>
        `<li>第 ${escapeHtml(String(arc.turn || "-"))} 回合：${escapeHtml(arc.from_stage || "未知")} → ${escapeHtml(arc.to_stage || "未知")}。${escapeHtml(arc.summary || "")}</li>`,
    )
    .join("");
}

function renderRelationMetric(label, value) {
  return `
    <div class="kv-item">
      <span class="kv-label">${escapeHtml(label)}</span>
      <div class="kv-value">${escapeHtml(String(value ?? 0))}</div>
    </div>
  `;
}

function renderEmotionRow(label, value) {
  const amount = Number(value ?? 0);
  return `
    <div class="emotion-row">
      <span>${escapeHtml(label)}</span>
      <div class="emotion-track"><div class="emotion-fill" style="width:${Math.max(0, Math.min(100, amount))}%"></div></div>
      <strong>${escapeHtml(String(amount))}</strong>
    </div>
  `;
}

function buildStorylineNote(snapshot) {
  const turns = Number(snapshot.run_config?.turns ?? snapshot.events?.length ?? 0);
  const events = Number(snapshot.run_config?.event_count ?? snapshot.events?.length ?? 0);
  const summaries = Number(snapshot.run_config?.summary_count ?? snapshot.summaries?.length ?? 0);
  const chapters = Number(snapshot.run_config?.chapter_count ?? snapshot.chapters?.length ?? 0);

  if (!events) {
    return "这轮还没有形成有效故事片段，可以继续推进几回合再回来读。";
  }

  if (chapters > 0) {
    return `这一轮已经推进 ${turns} 回合，形成了 ${events} 个剧情节点，并且产出了可读的小说草稿。`;
  }

  if (summaries > 0) {
    return `这一轮已经推进 ${turns} 回合，局势开始成形。你可以先读摘要，再决定要不要继续推进到章节。`;
  }

  return `这一轮已经推进 ${turns} 回合，出现了 ${events} 个剧情节点。再往后推几回合，更容易读到成形的故事。`;
}

function editorSectionCopy(section) {
  const copyMap = {
    world: "当前在编辑世界舞台。先把故事发生的地方、局势和文风定下来。",
    director: "当前在编辑导演推动。这里决定系统会围绕什么问题去推动剧情。",
    characters: "当前在编辑人物卡。先把人物想要什么、害怕什么写清楚，故事会活很多。",
    relationships: "当前在编辑人物关系。先用一句话定义关系，再按需要展开细节。",
    beats: "当前在编辑关键拍点。你只要告诉系统什么时候附近该发生什么就够了。",
    advanced: "当前在看高级预览。普通使用可以完全跳过这一块。",
  };
  return copyMap[section] || copyMap.world;
}

function readerSectionCopy(section) {
  const copyMap = {
    overview: "当前在看故事速览。先确认这轮有没有真正把局势推起来。",
    characters: "当前在看人物内心。这里最适合判断角色是不是开始像活人，而不是模板。",
    relationships: "当前在看人物关系。先观察谁在靠近谁、谁在提防谁，再看这段关系值不值得继续写。",
    timeline: "当前在看故事时间线。这里能最快看出这轮事件有没有因果、有无重复。",
    documents: "当前在看摘要与草稿。前面的角色和关系都成立时，这里才会更像小说。",
  };
  return copyMap[section] || copyMap.overview;
}

function renderBulletItems(items, fallback) {
  if (!items.length) {
    return `<li>${escapeHtml(fallback)}</li>`;
  }
  return items.map((item) => `<li>${escapeHtml(item)}</li>`).join("");
}

function renderTags(tags) {
  if (!tags.length) {
    return "";
  }
  return `<div class="tag-list">${tags.map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("")}</div>`;
}

function exportScenario() {
  ensureEditorPayload();
  const blob = new Blob([JSON.stringify(state.editorPayload, null, 2)], {
    type: "application/json;charset=utf-8",
  });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "story_scenario.json";
  anchor.click();
  URL.revokeObjectURL(url);
}

function parseInputValue(element) {
  const format = element.dataset.format || "text";
  if (element.type === "number") {
    const parsed = Number(element.value);
    return Number.isFinite(parsed) ? parsed : 0;
  }
  if (format === "lines") {
    return linesToArray(element.value);
  }
  if (format === "csv") {
    return splitList(element.value);
  }
  return element.value;
}

function splitList(text) {
  return String(text || "")
    .split(/[\n,]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function linesToArray(text) {
  return String(text || "")
    .split("\n")
    .map((item) => item.trim())
    .filter(Boolean);
}

function ensureArray(value) {
  return Array.isArray(value) ? value.slice() : [];
}

function normalizeBlank(value) {
  const trimmed = (value || "").trim();
  return trimmed ? trimmed : null;
}

function compactObject(payload) {
  return Object.fromEntries(
    Object.entries(payload).filter(([, value]) => value !== null && value !== "" && value !== undefined),
  );
}

function setInputValue(id, value) {
  const element = document.getElementById(id);
  if (!element || value === undefined || value === null) {
    return;
  }
  element.value = value;
}

function getByPath(source, path) {
  return path.split(".").reduce((current, part) => current?.[part], source);
}

function setByPath(source, path, value) {
  const parts = path.split(".");
  let current = source;
  for (let index = 0; index < parts.length - 1; index += 1) {
    const part = parts[index];
    if (current[part] === undefined || current[part] === null) {
      current[part] = {};
    }
    current = current[part];
  }
  current[parts[parts.length - 1]] = value;
}

function lastItem(items) {
  return items.length ? items[items.length - 1] : null;
}

async function fetchJSON(url, options = {}) {
  const response = await fetch(url, options);
  const text = await response.text();
  const payload = text ? JSON.parse(text) : {};
  if (!response.ok) {
    throw new Error(payload.detail || "请求失败。");
  }
  return payload;
}

async function postJSON(url, payload) {
  return fetchJSON(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function escapeAttr(value) {
  return escapeHtml(value);
}

// ============================================
// UI OPTIMIZATION ENHANCEMENTS
// Added for improved UX and user-friendliness
// ============================================

// --- P0: Form Validation Feedback ---
function showInputFeedback(input, type, message) {
  if (!input) return;
  clearInputFeedback(input);
  
  input.classList.add(type === "error" ? "input-error" : "input-success");
  
  if (message && input.parentElement) {
    const errorMsg = document.createElement("span");
    errorMsg.className = "input-error-message";
    errorMsg.textContent = message;
    input.parentElement.appendChild(errorMsg);
  }
}

function clearInputFeedback(input) {
  if (!input) return;
  input.classList.remove("input-error", "input-success");
  
  const existingMsg = input.parentElement?.querySelector(".input-error-message");
  if (existingMsg) existingMsg.remove();
}

function validateInputOnBlur(event) {
  const target = event.target;
  if (!target.matches("input, textarea, select")) return;
  
  const value = target.value.trim();
  const isRequired = target.hasAttribute("required");
  const id = target.id;
  
  if (id === "api_key" || id === "model") {
    if (document.getElementById("engine").value === "llm") {
      if (!value) {
        showInputFeedback(target, "error", "此项为必填项");
      } else {
        showInputFeedback(target, "success");
      }
    }
  }
}

// Bind validation to blur events
document.addEventListener("blur", validateInputOnBlur, true);

// --- P1: Toast Notification System ---
const toastContainer = document.createElement("div");
toastContainer.className = "toast-container";
document.body.appendChild(toastContainer);

let toastIdCounter = 0;

function showToast(title, message, type = "info", duration = 4000) {
  const id = ++toastIdCounter;
  
  const icons = {
    success: "✓",
    error: "✕",
    warning: "⚠",
    info: "ℹ"
  };

  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.id = `toast-${id}`;
  toast.innerHTML = `
    <div class="toast-icon">${icons[type] || icons.info}</div>
    <div class="toast-content">
      ${title ? `<div class="toast-title">${escapeHtml(title)}</div>` : ""}
      <div class="toast-message">${escapeHtml(message)}</div>
    </div>
    <button class="toast-close" type="button" aria-label="关闭">✕</button>
  `;

  toastContainer.appendChild(toast);

  // Close button handler
  toast.querySelector(".toast-close").addEventListener("click", () => {
    removeToast(id);
  });

  // Auto-remove
  if (duration > 0) {
    setTimeout(() => {
      removeToast(id);
    }, duration);
  }

  return id;
}

function removeToast(id) {
  const toast = document.getElementById(`toast-${id}`);
  if (toast) {
    toast.classList.add("toast-exit");
    setTimeout(() => {
      toast.remove();
    }, 300);
  }
}

// --- P1: Progress Bar ---
let progressBarElement = null;
let currentProgress = 0;

function initProgressBar(containerId, totalTurns) {
  const container = document.getElementById(containerId);
  if (!container) return;

  const progressBarHTML = `
    <div class="progress-bar-container" id="progress-bar-wrapper">
      <div class="progress-bar-label">
        <span id="progress-bar-text">准备就绪</span>
        <span id="progress-bar-percent">0%</span>
      </div>
      <div class="progress-bar-track">
        <div class="progress-bar-fill" id="progress-bar-fill" style="width: 0%"></div>
      </div>
    </div>
  `;

  container.insertAdjacentHTML("afterbegin", progressBarHTML);
  progressBarElement = {
    wrapper: document.getElementById("progress-bar-wrapper"),
    text: document.getElementById("progress-bar-text"),
    percent: document.getElementById("progress-bar-percent"),
    fill: document.getElementById("progress-bar-fill")
  };

  return progressBarElement;
}

function updateProgressBar(currentTurns, totalTurns, statusText) {
  if (!progressBarElement) return;
  
  const percent = totalTurns > 0 ? Math.min(100, Math.round((currentTurns / totalTurns) * 100)) : 0;
  currentProgress = percent;
  
  progressBarElement.fill.style.width = `${percent}%`;
  progressBarElement.percent.textContent = `${percent}%`;
  
  if (statusText) {
    progressBarElement.text.textContent = statusText;
  } else {
    progressBarElement.text.textContent = `正在推进剧情... ${currentTurns}/${totalTurns} 回合`;
  }

  if (percent >= 100) {
    progressBarElement.text.textContent = "运行完成！";
    progressBarElement.wrapper.style.borderColor = "rgba(125, 160, 141, 0.5)";
  }
}

function resetProgressBar() {
  if (!progressBarElement) return;
  progressBarElement.fill.style.width = "0%";
  progressBarElement.percent.textContent = "0%";
  progressBarElement.text.textContent = "准备就绪";
  progressBarElement.wrapper.style.borderColor = "rgba(195, 155, 84, 0.14)";
  currentProgress = 0;
}

// Initialize progress bar in the progress-log section
function ensureProgressBarInitialized() {
  if (!document.getElementById("progress-bar-wrapper")) {
    initProgressBar("progress-log");
  }
}

// --- P1: Enhanced Button Loading State ---
function setButtonLoading(button, isLoading, originalText) {
  if (!button) return;
  
  if (isLoading) {
    button.disabled = true;
    button.dataset.originalText = button.textContent;
    button.innerHTML = `
      <span class="spinner"></span>
      <span>${escapeHtml(originalText || "处理中...")}</span>
    `;
    button.classList.add("button-with-spinner");
  } else {
    button.disabled = false;
    button.textContent = button.dataset.originalText || originalText || "确定";
    button.classList.remove("button-with-spinner");
    const spinner = button.querySelector(".spinner");
    if (spinner) spinner.remove();
  }
}

// --- P2: Enhanced API Connection Test with Toast ---
const originalTestConnection = testConnection;
testConnection = async function() {
  ensureProgressBarInitialized();
  const button = document.getElementById("test-connection");
  const originalText = button.textContent;
  setButtonLoading(button, true, originalText);

  try {
    await originalTestConnection();
    
    // Show toast based on result
    if (state.connectionCheck.status === "success") {
      showToast("连接成功", state.connectionCheck.note, "success");
    } else if (state.connectionCheck.status === "failure") {
      showToast("连接失败", state.connectionCheck.note, "error");
    }
  } catch (error) {
    showToast("测试出错", error.message, "error");
  } finally {
    setButtonLoading(button, false, originalText);
  }
};

// --- P2: Enhanced Submit Run with Progress ---
const originalSubmitRun = submitRun;
submitRun = async function(payload) {
  ensureProgressBarInitialized();
  resetProgressBar();
  
  const totalTurns = payload.turns || 10;
  updateProgressBar(0, totalTurns, "任务已提交，正在启动...");
  
  try {
    await originalSubmitRun(payload);
  } catch (error) {
    showToast("启动失败", error.message, "error");
    resetProgressBar();
  }
};

// Enhance pollJob to update progress bar
const originalPollJob = pollJob;
pollJob = async function(jobId) {
  await originalPollJob(jobId);
  
  // Estimate progress based on logs
  const logElement = document.getElementById("progress-log");
  if (logElement && logElement.textContent) {
    const logText = logElement.textContent;
    const turnMatch = logText.match(/第\s*(\d+)\s*回合|回合\s*(\d+)/g);
    
    if (turnMatch) {
      const lastMatch = turnMatch[turnMatch.length - 1];
      const currentTurn = parseInt(lastMatch.match(/\d+/)?.[0] || "0", 10);
      const totalTurns = parseInt(document.getElementById("turns")?.value || "10", 10);
      updateProgressBar(currentTurn, totalTurns);
    }
  }
};

// --- P3: Editor Completion Indicator ---
function renderEditorCompletionIndicator() {
  ensureEditorPayload();
  const payload = state.editorPayload;
  
  const worldComplete = Boolean(payload?.world?.world_name);
  const directorComplete = Boolean(payload?.director_state?.premise || payload?.director_state?.guiding_question);
  const characterCount = payload?.characters?.length || 0;
  const relationshipCount = payload?.relationships?.length || 0;
  const beatCount = payload?.director_state?.outline_beats?.length || 0;

  const steps = [
    { id: "world", label: "世界设定", completed: worldComplete, active: !worldComplete },
    { id: "director", label: "导演推动", completed: directorComplete, active: !directorComplete && worldComplete },
    { id: "characters", label: `人物 ${characterCount}/3`, completed: characterCount >= 1, active: characterCount < 1 },
    { id: "relationships", label: `关系 ${relationshipCount}`, completed: relationshipCount >= 1, active: relationshipCount < 1 && characterCount >= 1 },
    { id: "beats", label: `拍点 ${beatCount}`, completed: beatCount >= 1, active: beatCount < 1 && relationshipCount >= 1 }
  ];

  const indicatorHTML = `
    <div class="completion-indicator" id="editor-completion-indicator">
      ${steps.map((step, index) => `
        ${index > 0 ? '<div class="completion-divider"></div>' : ''}
        <div class="completion-step ${step.completed ? 'completed' : step.active ? 'active' : 'pending'}">
          ${step.completed ? '✓' : step.active ? '●' : '○'} ${escapeHtml(step.label)}
        </div>
      `).join('')}
    </div>
  `;

  // Insert before editor tabs
  const tabsShell = document.querySelector(".editor-tabs-shell");
  if (tabsShell) {
    const existingIndicator = document.getElementById("editor-completion-indicator");
    if (existingIndicator) {
      existingIndicator.outerHTML = indicatorHTML;
    } else {
      tabsShell.insertAdjacentHTML("beforebegin", indicatorHTML);
    }
  }
}

// --- P3: Side Drawer for Quick Preview ---
let drawerOpen = false;

function openDrawer(title, content) {
  const existingBackdrop = document.querySelector(".drawer-backdrop");
  const existingDrawer = document.querySelector(".drawer");
  
  if (existingBackdrop) existingBackdrop.remove();
  if (existingDrawer) existingDrawer.remove();

  const backdrop = document.createElement("div");
  backdrop.className = "drawer-backdrop";
  backdrop.addEventListener("click", closeDrawer);

  const drawer = document.createElement("div");
  drawer.className = "drawer";
  drawer.innerHTML = `
    <div class="drawer-header">
      <div class="drawer-title">${escapeHtml(title)}</div>
      <button class="drawer-close" type="button" aria-label="关闭预览">✕</button>
    </div>
    <div class="drawer-body">
      <div class="drawer-content">${escapeHtml(content)}</div>
    </div>
  `;

  drawer.querySelector(".drawer-close").addEventListener("click", closeDrawer);
  
  document.body.appendChild(backdrop);
  document.body.appendChild(drawer);
  
  // Trigger reflow for animation
  requestAnimationFrame(() => {
    backdrop.classList.add("open");
    drawer.classList.add("open");
  });

  drawerOpen = true;
  document.body.classList.add("modal-open");
}

function closeDrawer() {
  const backdrop = document.querySelector(".drawer-backdrop");
  const drawer = document.querySelector(".drawer");
  
  if (backdrop) {
    backdrop.classList.remove("open");
    backdrop.remove();
  }
  
  if (drawer) {
    drawer.classList.remove("open");
    setTimeout(() => drawer.remove(), 350);
  }

  drawerOpen = false;
  document.body.classList.remove("modal-open");
}

// Listen for Escape key to close drawer
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && drawerOpen) {
    closeDrawer();
  }
});

// --- Enhance renderEditor to include completion indicator ---
const originalRenderEditor = renderEditor;
renderEditor = function() {
  originalRenderEditor();
  renderEditorCompletionIndicator();
};

// Initialize on load
document.addEventListener("DOMContentLoaded", () => {
  // Initial render of completion indicator after bootstrap
  setTimeout(() => {
    if (state.editorPayload) {
      renderEditorCompletionIndicator();
    }
  }, 500);
});
