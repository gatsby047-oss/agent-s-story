export function ensureArray(value) {
  return Array.isArray(value) ? value.slice() : [];
}

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function escapeAttr(value) {
  return escapeHtml(value);
}

export function normalizeBlank(value) {
  const trimmed = String(value ?? "").trim();
  return trimmed ? trimmed : null;
}

export function splitList(text) {
  return String(text ?? "")
    .split(/[\n,]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

export function linesToArray(text) {
  return String(text ?? "")
    .split("\n")
    .map((item) => item.trim())
    .filter(Boolean);
}

export function parseInputValue(element) {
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

export function compactObject(payload) {
  return Object.fromEntries(
    Object.entries(payload).filter(([, value]) => value !== null && value !== "" && value !== undefined),
  );
}

export function setInputValue(id, value) {
  const element = document.getElementById(id);
  if (!element || value === undefined || value === null) {
    return;
  }
  element.value = value;
}

export function getByPath(source, path) {
  return path.split(".").reduce((current, part) => current?.[part], source);
}

export function setByPath(source, path, value) {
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

export function lastItem(items) {
  return items.length ? items[items.length - 1] : null;
}

export async function fetchJSON(url, options = {}) {
  const response = await fetch(url, options);
  const text = await response.text();
  const payload = text ? JSON.parse(text) : {};
  if (!response.ok) {
    throw new Error(payload.detail || "请求失败。");
  }
  return payload;
}

export function postJSON(url, payload) {
  return fetchJSON(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function normalizeCharacter(character = {}) {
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

export function normalizeRelationship(relation = {}) {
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

export function normalizeBeat(beat = {}) {
  return {
    title: beat.title || "",
    guidance: beat.guidance || "",
    source: beat.source || "outline",
    status: beat.status || "pending",
    target_turn: Number(beat.target_turn ?? 0),
    tags: ensureArray(beat.tags),
  };
}

export function normalizeScenarioPayload(payload = {}) {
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
    characters: ensureArray(payload.characters).map(normalizeCharacter),
    relationships: ensureArray(payload.relationships).map(normalizeRelationship),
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
      outline_beats: ensureArray(directorState.outline_beats).map(normalizeBeat),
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

export function createEmptyCharacter() {
  return normalizeCharacter({});
}

export function createEmptyRelationship() {
  return normalizeRelationship({});
}

export function createEmptyBeat() {
  return normalizeBeat({});
}

export function applyStarterPack(kind, currentPayload = {}) {
  const payload = normalizeScenarioPayload(currentPayload);

  if (kind === "three-party") {
    payload.characters = [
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
        secret: "她早就怀疑长老席里有人做局",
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

    payload.relationships = [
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

    payload.director_state.outline_beats = [
      normalizeBeat({
        title: "名额风波",
        target_turn: 3,
        guidance: "让秘境名额争议公开化，逼三个人第一次正面碰撞。",
        tags: ["名额", "对立"],
      }),
      normalizeBeat({
        title: "暗线露头",
        target_turn: 6,
        guidance: "抛出一条足以让苏晚照重新判断局势的内部线索。",
        tags: ["暗线", "怀疑"],
      }),
    ];

    payload.meta.seed_note = "已套用三人局新手模板";
    return payload;
  }

  if (kind === "sect-rivalry") {
    payload.characters = [
      normalizeCharacter({
        name: "林霄",
        identity: "外门弟子",
        realm: "炼气九层",
        personality: ["隐忍", "机警", "记仇"],
        desire: "进入秘境，拿到改变命运的机缘",
        fear: "在成长前被当成棋子抹掉",
        secret: "残魂会在危急时影响他的判断",
        current_goal: "保住资格，摸清谁在布局",
      }),
      normalizeCharacter({
        name: "顾沉舟",
        identity: "外门首席",
        realm: "炼气圆满",
        personality: ["骄傲", "锋利", "极重胜负"],
        desire: "守住首席地位，拿下唯一最好的秘境机缘",
        fear: "被人公开踩过头顶",
        secret: "他知道一点长老席不愿外传的消息",
        current_goal: "逼林霄出手，让所有人重新站队",
      }),
      normalizeCharacter({
        name: "苏晚照",
        identity: "内门弟子",
        realm: "筑基初期",
        personality: ["冷静", "谨慎", "不轻易表态"],
        desire: "找出宗门内部真正的风险源",
        fear: "被卷入派系斗争后失去主动权",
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

    payload.relationships = [
      normalizeRelationship({
        from: "林霄",
        to: "顾沉舟",
        trust: -4,
        hostility: 7,
        suspicion: 4,
        recent_impression: "台面上的死对头",
      }),
      normalizeRelationship({
        from: "林霄",
        to: "苏晚照",
        trust: 3,
        utility: 3,
        recent_impression: "目前最像盟友的人",
      }),
      normalizeRelationship({
        from: "苏晚照",
        to: "裴九川",
        suspicion: 5,
        utility: 2,
        recent_impression: "表面无害，实际上像知道太多",
      }),
      normalizeRelationship({
        from: "顾沉舟",
        to: "裴九川",
        trust: 1,
        utility: 4,
        recent_impression: "能用，但不能真信",
      }),
    ];

    payload.director_state.outline_beats = [
      normalizeBeat({
        title: "演武场挑衅",
        target_turn: 2,
        guidance: "让顾沉舟在公开场合逼林霄表态。",
        tags: ["冲突"],
      }),
      normalizeBeat({
        title: "长老席异动",
        target_turn: 5,
        guidance: "抛出一条会让裴九川紧张的异常消息。",
        tags: ["暗线"],
      }),
      normalizeBeat({
        title: "秘境提前开启",
        target_turn: 8,
        guidance: "打乱所有人的预期，让合作和背刺都更早发生。",
        tags: ["升级"],
      }),
    ];

    payload.meta.seed_note = "已套用宗门对手局新手模板";
  }

  return payload;
}

export function providerLabel(provider) {
  if (provider === "bailian") {
    return "百炼";
  }
  if (provider === "openai") {
    return "OpenAI";
  }
  return provider || "未知服务";
}

export function pickRunModel(llmConfig) {
  if (!llmConfig) {
    return "";
  }
  if (llmConfig.default_model) {
    return llmConfig.default_model;
  }
  const taskModels = llmConfig.task_models || {};
  return taskModels.chapter || taskModels.summary || taskModels.character || taskModels.director || "";
}

export function updateLastRunConnection(targetState, runConfig) {
  if (!runConfig) {
    return;
  }

  if (runConfig.engine === "llm" && runConfig.llm) {
    const provider = providerLabel(runConfig.llm.provider);
    const model = pickRunModel(runConfig.llm);
    targetState.lastRunConnection = model ? `上次运行使用的是 ${provider} / ${model}` : `上次运行使用的是 ${provider}`;
    return;
  }

  if (runConfig.engine === "rules") {
    targetState.lastRunConnection = "上次运行使用的是本机快速试跑";
  }
}

export function getMissingConnectionFields(engine, config) {
  if (engine !== "llm") {
    return [];
  }

  const missing = [];
  if (!config.api_key) {
    missing.push("访问密钥");
  }
  if (!config.model) {
    missing.push("模型名称");
  }
  if (config.provider === "bailian" && !config.region) {
    missing.push("接入地域");
  }
  return missing;
}

export function fingerprintConnection(config) {
  return JSON.stringify({
    provider: config.provider,
    region: config.region,
    model: config.model,
    base_url: config.base_url,
    api_key_tail: config.api_key ? config.api_key.slice(-6) : "",
    has_key: Boolean(config.api_key),
  });
}

const TRANSPORT_LABELS = {
  openai_sdk: "官方 SDK",
  urllib: "标准 HTTP",
  curl: "备用通道",
};

export function formatTransportSuffix(transport) {
  if (!transport) {
    return "";
  }
  const label = TRANSPORT_LABELS[transport] || transport;
  return `（连接方式：${label}）`;
}

export function renderTags(tags) {
  if (!tags.length) {
    return "";
  }
  return `<div class="tag-list">${tags.map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("")}</div>`;
}

export function renderBulletItems(items, fallback) {
  if (!items.length) {
    return `<li>${escapeHtml(fallback)}</li>`;
  }
  return items.map((item) => `<li>${escapeHtml(item)}</li>`).join("");
}

export function renderMemoryItems(memories) {
  if (!memories.length) {
    return "<li>暂无高权重记忆。</li>";
  }

  return memories
    .map(
      (memory) =>
        `<li>${escapeHtml(memory.content || "")}<div class="doc-meta">强度 ${escapeHtml(
          String(memory.emotional_intensity ?? "-"),
        )} / ${escapeHtml(memory.emotion || "复杂")}</div></li>`,
    )
    .join("");
}

export function renderArcItems(arcs) {
  if (!arcs.length) {
    return "<li>暂时还没有关系转折。</li>";
  }

  return arcs
    .map(
      (arc) =>
        `<li>第 ${escapeHtml(String(arc.turn || "-"))} 回合：${escapeHtml(arc.from_stage || "未知")} → ${escapeHtml(
          arc.to_stage || "未知",
        )}。${escapeHtml(arc.summary || "")}</li>`,
    )
    .join("");
}

export function renderRelationMetric(label, value) {
  return `
    <div class="kv-item">
      <span class="kv-label">${escapeHtml(label)}</span>
      <div class="kv-value">${escapeHtml(String(value ?? 0))}</div>
    </div>
  `;
}

export function renderEmotionRow(label, value) {
  const amount = Math.max(0, Math.min(100, Number(value ?? 0)));
  return `
    <div class="emotion-row">
      <span>${escapeHtml(label)}</span>
      <div class="emotion-track"><div class="emotion-fill" style="width:${amount}%"></div></div>
      <strong>${escapeHtml(String(amount))}</strong>
    </div>
  `;
}

export function renderBeatCard(beat) {
  return `
    <article class="doc-card beat-card">
      <div class="doc-title">${escapeHtml(beat.title || "未命名拍点")}</div>
      <div class="doc-meta">第 ${escapeHtml(String(beat.target_turn || "-"))} 回合 / ${escapeHtml(beat.status || "pending")}</div>
      <div class="document-content">${escapeHtml(beat.guidance || "暂无说明")}</div>
      ${renderTags(beat.tags || [])}
    </article>
  `;
}

export function renderEditorField(label, collection, index, field, value, kind = "input", format = "text") {
  const attrs = `data-collection="${collection}" data-index="${index}" data-field="${field}" data-format="${format}"`;
  if (kind === "textarea") {
    const body = format === "csv" ? escapeHtml(ensureArray(value).join("\n")) : escapeHtml(value || "");
    return `
      <label>
        <span>${escapeHtml(label)}</span>
        <textarea ${attrs} rows="3">${body}</textarea>
      </label>
    `;
  }

  const body = format === "csv" ? ensureArray(value).join(", ") : String(value || "");
  return `
    <label>
      <span>${escapeHtml(label)}</span>
      <input ${attrs} type="text" value="${escapeAttr(body)}" />
    </label>
  `;
}

export function renderEmotionEditor(label, field, value, index) {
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

export function renderNumberEditor(label, collection, index, field, value) {
  return `
    <label>
      <span>${escapeHtml(label)}</span>
      <input data-collection="${collection}" data-index="${index}" data-field="${field}" type="number" value="${escapeAttr(value ?? 0)}" />
    </label>
  `;
}

export function renderRecentRuns(container, runs, onSelect, actionLabel = "查看") {
  if (!container) {
    return;
  }

  if (!runs.length) {
    container.className = "recent-runs empty-state";
    container.textContent = "还没有历史结果。先跑一轮，之后这里就能一键回看。";
    return;
  }

  container.className = "recent-runs";
  container.innerHTML = runs
    .map(
      (run) => {
        const engineLabel = run.engine === "llm" ? "真实模型" : "规则引擎";
        const scenarioName = run.scenario_name || "未命名场景";
        const turnsStr = run.turns ? `${run.turns} 回合` : "";
        const metaLine = [scenarioName, turnsStr, engineLabel].filter(Boolean).join(" · ");

        return `
        <article class="recent-run">
          <div>
            <div class="recent-run-meta">${escapeHtml(metaLine)}</div>
            <div class="doc-meta">${escapeHtml(run.updated_at)}</div>
          </div>
          <button class="ghost-button recent-run-action" type="button" data-output="${escapeAttr(run.output_dir)}">${escapeHtml(actionLabel)}</button>
        </article>
      `;
      },
    )
    .join("");

  container.querySelectorAll("button[data-output]").forEach((button) => {
    button.addEventListener("click", () => {
      const outputDir = button.getAttribute("data-output");
      if (outputDir) {
        onSelect(outputDir, button);
      }
    });
  });
}

export function getQueryValue(key) {
  return new URLSearchParams(window.location.search).get(key);
}

export function setQueryValues(values) {
  const params = new URLSearchParams(window.location.search);
  Object.entries(values).forEach(([key, value]) => {
    if (value === null || value === undefined || value === "") {
      params.delete(key);
    } else {
      params.set(key, value);
    }
  });

  const next = `${window.location.pathname}${params.toString() ? `?${params}` : ""}`;
  window.history.replaceState({}, "", next);
}

export function setStatus(chipId, noteId, title, tone, note) {
  const chip = document.getElementById(chipId);
  const noteNode = document.getElementById(noteId);

  if (chip) {
    chip.textContent = title;
    chip.className = `status-chip ${tone || ""}`.trim();
  }

  if (noteNode) {
    noteNode.textContent = note || "";
  }
}
