import {
  escapeHtml,
  fetchJSON,
  getQueryValue,
  lastItem,
  renderArcItems,
  renderBeatCard,
  renderBulletItems,
  renderEmotionRow,
  renderMemoryItems,
  renderRecentRuns,
  renderRelationMetric,
  renderTags,
  setQueryValues,
  setStatus,
  updateLastRunConnection,
} from "./shared.js";

const state = {
  bootstrap: null,
  activeReaderSection: "overview",
  pollTimer: null,
  lastRunConnection: null,
};

document.addEventListener("DOMContentLoaded", () => {
  bindEvents();
  loadBootstrap();
});

function bindEvents() {
  document.getElementById("reader-tabs")?.addEventListener("click", onReaderTabClick);
  document.getElementById("refresh-current")?.addEventListener("click", loadCurrentContext);
}

async function loadBootstrap() {
  try {
    setStatus("server-status", "run-status-note", "观察页加载中", "running", "正在读取最近运行与当前观察上下文。");
    const payload = await fetchJSON("/api/bootstrap");
    state.bootstrap = payload;

    renderRecentRuns(
      document.getElementById("recent-runs"),
      payload.recent_runs || [],
      async (outputDir, button) => {
        button.disabled = true;
        stopPolling();
        setQueryValues({ output_dir: outputDir, job_id: null });
        await loadSnapshot(outputDir);
      },
      "切换",
    );

    syncReaderSection();
    await loadCurrentContext();
  } catch (error) {
    setStatus("server-status", "run-status-note", "加载失败", "failed", error.message);
  }
}

async function loadCurrentContext() {
  const jobId = getQueryValue("job_id");
  const outputDir = getQueryValue("output_dir");

  if (jobId) {
    startPolling(jobId);
    return;
  }

  if (outputDir) {
    stopPolling();
    await loadSnapshot(outputDir);
    return;
  }

  stopPolling();
  clearSnapshot();
  setStatus("server-status", "run-status-note", "等待选择结果", "", "从创作页启动一轮运行，或从最近运行里打开一个历史结果。");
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
      if (payload.output_dir) {
        setQueryValues({ output_dir: payload.output_dir, job_id: null });
      }
      await refreshRecentRuns();
      setStatusFromJob(payload);
    }
  } catch (error) {
    stopPolling();
    setStatus("server-status", "run-status-note", "轮询失败", "failed", error.message);
  }
}

async function loadSnapshot(outputDir) {
  setStatus("server-status", "run-status-note", "载入历史结果", "running", `正在打开 ${outputDir}`);
  try {
    const snapshot = await fetchJSON(`/api/runs/load?output_dir=${encodeURIComponent(outputDir)}`);
    renderSnapshot(snapshot);
    setStatus("server-status", "run-status-note", "结果已载入", "completed", `当前正在查看：${outputDir}`);
  } catch (error) {
    setStatus("server-status", "run-status-note", "载入失败", "failed", error.message);
  }
}

async function refreshRecentRuns() {
  try {
    const payload = await fetchJSON("/api/bootstrap");
    state.bootstrap = payload;

    renderRecentRuns(
      document.getElementById("recent-runs"),
      payload.recent_runs || [],
      async (outputDir, button) => {
        button.disabled = true;
        stopPolling();
        setQueryValues({ output_dir: outputDir, job_id: null });
        await loadSnapshot(outputDir);
      },
      "切换",
    );
  } catch {
    // Keep current snapshot visible even if refresh fails.
  }
}

function setStatusFromJob(job) {
  const note = job.error ? job.error : job.output_dir ? `输出目录：${job.output_dir}` : "任务正在运行。";
  if (job.status === "completed") {
    setStatus("server-status", "run-status-note", "运行完成", "completed", note);
  } else if (job.status === "failed") {
    setStatus("server-status", "run-status-note", "运行失败", "failed", note);
  } else if (job.status === "running") {
    setStatus("server-status", "run-status-note", "运行中", "running", note);
  } else {
    setStatus("server-status", "run-status-note", "排队中", "running", note);
  }
}

function clearSnapshot() {
  document.getElementById("snapshot-meta").textContent = "尚未选择运行结果";
  document.getElementById("storyline-note").textContent = "从创作页发起运行后，这里会实时接手观察；也可以从最近运行里切换历史结果。";
  document.getElementById("metric-grid").innerHTML = [
    metricCard("已推进回合", "-"),
    metricCard("剧情节点", "-"),
    metricCard("阶段摘要", "-"),
    metricCard("章节草稿", "-"),
  ].join("");
  document.getElementById("director-view").className = "empty-state";
  document.getElementById("director-view").textContent = "还没有可读取的导演视角。";
  document.getElementById("progress-log").className = "log-view empty-state";
  document.getElementById("progress-log").textContent = "开始运行后，这里会按时间流显示后台进度。";
  document.getElementById("character-grid").className = "character-grid empty-state";
  document.getElementById("character-grid").textContent = "还没有人物内心数据。";
  document.getElementById("relationship-grid").className = "relationship-grid empty-state";
  document.getElementById("relationship-grid").textContent = "还没有关系变化数据。";
  document.getElementById("event-timeline").className = "timeline empty-state";
  document.getElementById("event-timeline").textContent = "还没有事件时间线。";
  document.getElementById("summary-list").className = "document-list empty-state";
  document.getElementById("summary-list").textContent = "还没有阶段摘要。";
  document.getElementById("chapter-list").className = "document-list empty-state";
  document.getElementById("chapter-list").textContent = "还没有章节草稿。";
}

function renderSnapshot(snapshot) {
  document.getElementById("snapshot-meta").textContent = snapshot.output_dir || "本地运行";
  document.getElementById("storyline-note").textContent = buildStorylineNote(snapshot);
  updateLastRunConnection(state, snapshot.run_config || {});
  renderMetrics(snapshot);
  renderDirector(snapshot.director_state, snapshot.world_state);
  renderCharacters(snapshot.characters || []);
  renderRelationships(snapshot.relationships || []);
  renderEvents(snapshot.events || []);
  renderDocuments("summary-list", snapshot.summaries || [], "暂无阶段摘要。");
  renderDocuments("chapter-list", snapshot.chapters || [], "暂无章节草稿。");
  syncReaderSection();
}

function metricCard(label, value) {
  return `
    <article class="metric-card">
      <span class="metric-label">${escapeHtml(label)}</span>
      <strong class="metric-value">${escapeHtml(String(value))}</strong>
    </article>
  `;
}

function renderMetrics(snapshot) {
  const config = snapshot.run_config || {};
  const metrics = [
    { label: "已推进回合", value: config.turns ?? "-" },
    { label: "剧情节点", value: config.event_count ?? snapshot.events?.length ?? 0 },
    { label: "阶段摘要", value: config.summary_count ?? snapshot.summaries?.length ?? 0 },
    { label: "章节草稿", value: config.chapter_count ?? snapshot.chapters?.length ?? 0 },
  ];

  document.getElementById("metric-grid").innerHTML = metrics.map((item) => metricCard(item.label, item.value)).join("");
}

function renderDirector(directorState, worldState) {
  const container = document.getElementById("director-view");
  if (!directorState) {
    container.className = "empty-state";
    container.textContent = "当前还没有导演视角。开始运行后，这里会显示导演焦点与拍点推进。";
    return;
  }

  const notes = directorState.memory_notes || [];
  const beats = directorState.outline_beats || [];
  const hooks = worldState?.unresolved_hooks || [];

  container.className = "reader-stack";
  container.innerHTML = `
    <div class="kv-grid">
      <div class="kv-item"><span class="kv-label">导演模式</span><div class="kv-value">${escapeHtml(directorState.mode || "-")}</div></div>
      <div class="kv-item"><span class="kv-label">当前焦点</span><div class="kv-value">${escapeHtml(directorState.current_focus || "暂无")}</div></div>
      <div class="kv-item"><span class="kv-label">戏剧问题</span><div class="kv-value">${escapeHtml(directorState.guiding_question || "暂无")}</div></div>
      <div class="kv-item"><span class="kv-label">编剧提示</span><div class="kv-value">${escapeHtml(directorState.writer_brief || "暂无")}</div></div>
    </div>
    <article class="doc-card">
      <div class="doc-title">故事前提</div>
      <div class="document-content">${escapeHtml(directorState.premise || "暂无")}</div>
    </article>
    <article class="doc-card">
      <div class="doc-title">未解钩子</div>
      <ul class="bullet-list">${renderBulletItems(hooks, "当前没有未解钩子。")}</ul>
    </article>
    <article class="doc-card">
      <div class="doc-title">导演记忆</div>
      <ul class="bullet-list">${renderBulletItems(notes, "当前还没有导演记忆。")}</ul>
    </article>
    <div class="reader-stack">${beats.length ? beats.map(renderBeatCard).join("") : `<div class="empty-state">当前没有拍点。</div>`}</div>
  `;
}

function renderCharacters(characters) {
  const container = document.getElementById("character-grid");
  if (!characters.length) {
    container.className = "character-grid empty-state";
    container.textContent = "这轮还没有人物内心数据。";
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
              <div class="character-meta">${escapeHtml(character.identity || "")} / ${escapeHtml(character.realm || "")}</div>
            </div>
            ${renderTags(character.personality || [])}
          </div>
          <div class="kv-grid">
            <div class="kv-item"><span class="kv-label">当前目标</span><div class="kv-value">${escapeHtml(character.current_goal || "暂无")}</div></div>
            <div class="kv-item"><span class="kv-label">状态</span><div class="kv-value">${escapeHtml(character.status || "未知")}</div></div>
          </div>
          <div class="emotion-bars">
            ${renderEmotionRow("喜", character.emotion_state?.joy)}
            ${renderEmotionRow("怒", character.emotion_state?.anger)}
            ${renderEmotionRow("惧", character.emotion_state?.fear)}
            ${renderEmotionRow("压", character.emotion_state?.stress)}
            ${renderEmotionRow("望", character.emotion_state?.hope)}
          </div>
          <article class="doc-card">
            <div class="doc-title">最近心声</div>
            <div class="document-content">${escapeHtml(latestThought?.content || "暂无心声")}</div>
            <div class="doc-meta">${escapeHtml(latestThought?.emotional_tone || "")}</div>
          </article>
          <article class="doc-card">
            <div class="doc-title">成长阶段</div>
            <div class="document-content">${escapeHtml(growth.arc_stage || "暂无")}</div>
            <div class="doc-meta">${escapeHtml(growth.dominant_impulse || "")}</div>
          </article>
          <article class="doc-card">
            <div class="doc-title">近期高权重记忆</div>
            <ul class="memory-list">${renderMemoryItems(memories)}</ul>
          </article>
        </article>
      `;
    })
    .join("");
}

function renderRelationships(relationships) {
  const container = document.getElementById("relationship-grid");
  if (!relationships.length) {
    container.className = "relationship-grid empty-state";
    container.textContent = "这轮还没有关系变化。";
    return;
  }

  const featured = relationships.filter((item) => item.stage !== "关系未定" || (item.arc_history || []).length > 0);
  const list = featured.length ? featured : relationships;

  container.className = "relationship-grid";
  container.innerHTML = list
    .map(
      (relation) => `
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
          <article class="doc-card">
            <div class="doc-title">关系弧历史</div>
            <ul class="arc-list">${renderArcItems(relation.arc_history || [])}</ul>
          </article>
        </article>
      `,
    )
    .join("");
}

function renderEvents(events) {
  const container = document.getElementById("event-timeline");
  if (!events.length) {
    container.className = "timeline empty-state";
    container.textContent = "这轮还没有故事时间线。";
    return;
  }

  container.className = "timeline";
  container.innerHTML = events
    .map(
      (event) => `
        <article class="event-card">
          <div class="event-title">第 ${escapeHtml(String(event.turn || "-"))} 回合 / ${escapeHtml(event.title || "未命名事件")}</div>
          <div class="event-meta">${escapeHtml(event.location || "未知地点")} / ${escapeHtml((event.actors || []).join("、"))}</div>
          <p>${escapeHtml(event.summary || "暂无摘要")}</p>
          ${renderTags(event.tags || [])}
        </article>
      `,
    )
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
          <div class="doc-title">${escapeHtml(item.name || item.title || "未命名文稿")}</div>
          <div class="document-content">${escapeHtml(item.content || "")}</div>
        </article>
      `,
    )
    .join("");
}

function renderLogs(logs) {
  const container = document.getElementById("progress-log");
  if (!logs.length) {
    container.className = "log-view empty-state";
    container.textContent = "任务启动后，这里会按时间显示后台进度。";
    return;
  }

  container.className = "log-view";
  container.textContent = logs.join("\n");
  container.scrollTop = container.scrollHeight;
}

function onReaderTabClick(event) {
  const button = event.target.closest("[data-reader-section-target]");
  if (!button) {
    return;
  }
  state.activeReaderSection = button.dataset.readerSectionTarget || "overview";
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

  const copyMap = {
    overview: "先看本轮推进和导演视角，确认这次运行到底把局势推到了哪里。",
    characters: "这里最适合判断角色是否开始像“会被经历塑造的人”。",
    relationships: "先看靠近与提防，再看关系弧历史，最容易发现戏剧张力。",
    timeline: "时间线帮你快速验证事件顺序、因果和节奏。",
    documents: "最后再读摘要与章节，确认输出是否已经接近可读小说。",
  };

  document.getElementById("reader-tab-copy").textContent = copyMap[current] || copyMap.overview;
}

function buildStorylineNote(snapshot) {
  const turns = Number(snapshot.run_config?.turns ?? snapshot.events?.length ?? 0);
  const events = Number(snapshot.run_config?.event_count ?? snapshot.events?.length ?? 0);
  const summaries = Number(snapshot.run_config?.summary_count ?? snapshot.summaries?.length ?? 0);
  const chapters = Number(snapshot.run_config?.chapter_count ?? snapshot.chapters?.length ?? 0);

  if (!events) {
    return "这一轮还没有形成有效故事片段，可以继续推进几回合再回来读。";
  }
  if (chapters > 0) {
    return `这一轮已经推进 ${turns} 回合，形成了 ${events} 个剧情节点，并产出了可读的小说草稿。`;
  }
  if (summaries > 0) {
    return `这一轮已经推进 ${turns} 回合，局势开始成形。你可以先读摘要，再决定是否继续推进到章节。`;
  }
  return `这一轮已经推进 ${turns} 回合，出现了 ${events} 个剧情节点。再往后推几回合，更容易读到成形的故事。`;
}
