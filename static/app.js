const state = {
  projectId: null,
  project: null,
  projects: [],
  message: "",
  isBusy: false,
  llmSettings: null,
  deliverable: null,
  workspace: null,
  liveRefreshTimer: null,
};

const apiPaths = {
  projects: "/api/v1/projects",
  projectDetail: (projectId) => `/api/v1/projects/${projectId}`,
  projectMessages: (projectId) => `/api/v1/projects/${projectId}/messages`,
  projectDeliverables: (projectId) => `/api/v1/projects/${projectId}/deliverables/generate`,
  projectWorkspace: (projectId) => `/api/v1/projects/${projectId}/workspace/generate`,
  projectWorkspaceDownload: (projectId) => `/api/v1/projects/${projectId}/workspace/download`,
  updateTask: (projectId, taskId) => `/api/v1/projects/${projectId}/tasks/${taskId}`,
  followups: (projectId) => `/api/v1/projects/${projectId}/followups`,
  weeklyReport: (projectId) => `/api/v1/projects/${projectId}/weekly-report`,
  debugCompare: "/api/v1/debug/compare",
  llmSettings: "/api/v1/settings/llm",
  llmTest: "/api/v1/settings/llm/test",
};

const els = {
  statusText: document.getElementById("statusText"),
  messageInput: document.getElementById("messageInput"),
  createProjectBtn: document.getElementById("createProjectBtn"),
  generateDeliverableBtn: document.getElementById("generateDeliverableBtn"),
  generateWorkspaceBtn: document.getElementById("generateWorkspaceBtn"),
  downloadWorkspaceBtn: document.getElementById("downloadWorkspaceBtn"),
  runWorkspaceTests: document.getElementById("runWorkspaceTests"),
  reloadProjectsBtn: document.getElementById("reloadProjectsBtn"),
  refreshBtn: document.getElementById("refreshBtn"),
  sendMessageBtn: document.getElementById("sendMessageBtn"),
  projectMessageInput: document.getElementById("projectMessageInput"),
  alertBox: document.getElementById("alertBox"),
  projectList: document.getElementById("projectList"),
  projectMeta: document.getElementById("projectMeta"),
  projectTitle: document.getElementById("projectTitle"),
  globalStatusBanner: document.getElementById("globalStatusBanner"),
  globalStatusTitle: document.getElementById("globalStatusTitle"),
  globalStatusDescription: document.getElementById("globalStatusDescription"),
  taskStats: document.getElementById("taskStats"),
  riskPanel: document.getElementById("riskPanel"),
  blockedRisks: document.getElementById("blockedRisks"),
  conversationLogs: document.getElementById("conversationLogs"),
  taskTableBody: document.getElementById("taskTableBody"),
  followups: document.getElementById("followups"),
  weeklyReport: document.getElementById("weeklyReport"),
  qualityScore: document.getElementById("qualityScore"),
  debugCompare: document.getElementById("debugCompare"),
  deliverables: document.getElementById("deliverables"),
  workspaceResult: document.getElementById("workspaceResult"),
  currentOutputSource: document.getElementById("currentOutputSource"),
  llmEnabled: document.getElementById("llmEnabled"),
  llmProvider: document.getElementById("llmProvider"),
  llmModel: document.getElementById("llmModel"),
  llmApiKey: document.getElementById("llmApiKey"),
  llmKeyMeta: document.getElementById("llmKeyMeta"),
  saveLlmSettingsBtn: document.getElementById("saveLlmSettingsBtn"),
  testLlmSettingsBtn: document.getElementById("testLlmSettingsBtn"),
  llmSettingsStatus: document.getElementById("llmSettingsStatus"),
};

const statusOptions = [
  ["todo", "待办"],
  ["in_progress", "进行中"],
  ["blocked", "阻塞"],
  ["done", "完成"],
];

const agentPersonas = {
  project_manager: { display_name: "Sophia", avatar_color: "#f59e0b", short_title: "PM Lead" },
  "Project Manager": { display_name: "Sophia", avatar_color: "#f59e0b", short_title: "PM Lead" },
  backend: { display_name: "Alex", avatar_color: "#2563eb", short_title: "Backend Engineer" },
  "Backend Agent": { display_name: "Alex", avatar_color: "#2563eb", short_title: "Backend Engineer" },
  "Backend Developer": { display_name: "Alex", avatar_color: "#2563eb", short_title: "Backend Engineer" },
  frontend: { display_name: "Emma", avatar_color: "#db2777", short_title: "Frontend Engineer" },
  designer: { display_name: "Emma", avatar_color: "#db2777", short_title: "Frontend Engineer" },
  "Frontend Agent": { display_name: "Emma", avatar_color: "#db2777", short_title: "Frontend Engineer" },
  "Frontend Developer": { display_name: "Emma", avatar_color: "#db2777", short_title: "Frontend Engineer" },
  data_analyst: { display_name: "Daniel", avatar_color: "#7c3aed", short_title: "Data Analyst" },
  "Data Analyst": { display_name: "Daniel", avatar_color: "#7c3aed", short_title: "Data Analyst" },
  qa: { display_name: "Olivia", avatar_color: "#16a34a", short_title: "QA Engineer" },
  "QA Agent": { display_name: "Olivia", avatar_color: "#16a34a", short_title: "QA Engineer" },
};

els.createProjectBtn.addEventListener("click", createProject);
els.generateDeliverableBtn.addEventListener("click", generateDeliverable);
els.generateWorkspaceBtn.addEventListener("click", generateWorkspace);
els.reloadProjectsBtn.addEventListener("click", () => loadProjectList({ autoSelect: false }));
els.refreshBtn.addEventListener("click", () => refreshCurrentProject());
els.sendMessageBtn.addEventListener("click", sendProjectMessage);
els.projectList.addEventListener("click", handleProjectListClick);
els.saveLlmSettingsBtn.addEventListener("click", saveLlmSettings);
els.testLlmSettingsBtn.addEventListener("click", testLlmSettings);
els.llmProvider.addEventListener("change", handleLlmProviderChange);

init();

async function init() {
  await Promise.all([
    loadLlmSettings(),
    loadProjectList({ autoSelect: true }),
  ]);
  startLiveRefresh();
}

function startLiveRefresh() {
  if (state.liveRefreshTimer) return;
  state.liveRefreshTimer = window.setInterval(refreshLiveExecution, 3000);
}

async function loadLlmSettings() {
  try {
    const settings = await apiGet(apiPaths.llmSettings);
    state.llmSettings = settings;
    renderLlmSettings(settings);
  } catch (error) {
    els.llmSettingsStatus.className = "config-status error";
    els.llmSettingsStatus.textContent = `模型配置加载失败：${error.message}`;
  }
}

async function saveLlmSettings() {
  if (state.isBusy) return;

  setBusy(true);
  clearError();
  els.llmSettingsStatus.className = "config-status";
  els.llmSettingsStatus.textContent = "正在保存模型配置...";

  try {
    const payload = readLlmSettingsForm();
    const settings = await apiPost(apiPaths.llmSettings, payload);
    state.llmSettings = settings;
    renderLlmSettings(settings);
    els.llmSettingsStatus.textContent = "模型配置已保存";
    await refreshDebugCompare();
  } catch (error) {
    els.llmSettingsStatus.className = "config-status error";
    els.llmSettingsStatus.textContent = `模型配置保存失败：${error.message}`;
  } finally {
    setBusy(false);
  }
}

async function testLlmSettings() {
  if (state.isBusy) return;

  setBusy(true);
  clearError();
  els.llmSettingsStatus.className = "config-status";
  els.llmSettingsStatus.textContent = "正在测试连接...";

  try {
    const result = await apiPost(apiPaths.llmTest, readLlmSettingsForm());
    els.llmSettingsStatus.className = `config-status ${result.ok ? "success" : "warning"}`;
    els.llmSettingsStatus.textContent = result.message;
  } catch (error) {
    els.llmSettingsStatus.className = "config-status error";
    els.llmSettingsStatus.textContent = `连接测试失败：${error.message}`;
  } finally {
    setBusy(false);
  }
}

function readLlmSettingsForm() {
  const provider = els.llmProvider.value;
  const payload = {
    use_llm: provider === "rule" ? false : els.llmEnabled.checked,
    provider,
    model: els.llmModel.value,
  };
  const apiKey = els.llmApiKey.value.trim();
  if (apiKey) {
    payload.api_key = apiKey;
  }
  return payload;
}

function renderLlmSettings(settings) {
  els.llmEnabled.checked = Boolean(settings.use_llm);
  els.llmProvider.value = settings.provider || "rule";
  els.llmModel.value = settings.model || defaultModelForProvider(settings.provider);
  els.llmApiKey.value = "";
  els.llmKeyMeta.textContent = `Key：${settings.api_key || "--"}${settings.api_key_source === "env" ? "（env）" : ""}`;
  els.llmSettingsStatus.className = "config-status";
  els.llmSettingsStatus.textContent = `${settings.provider} / ${settings.model}`;
  syncLlmProviderControls();
}

function handleLlmProviderChange() {
  const provider = els.llmProvider.value;
  if (provider === "rule") {
    els.llmEnabled.checked = false;
  } else if (!els.llmEnabled.checked) {
    els.llmEnabled.checked = true;
  }
  els.llmModel.value = defaultModelForProvider(provider);
  syncLlmProviderControls();
}

function syncLlmProviderControls() {
  const provider = els.llmProvider.value;
  els.llmEnabled.disabled = provider === "rule" || state.isBusy;
  els.llmApiKey.disabled = provider === "rule" || provider === "mock" || state.isBusy;
}

function defaultModelForProvider(provider) {
  if (provider === "mock") return "mock";
  if (provider === "dashscope") return "qwen-turbo";
  return "gpt-4.1-mini";
}

async function createProject() {
  if (state.isBusy) return;

  const message = els.messageInput.value.trim();
  if (!message) {
    showError("请输入用户需求后再创建项目。");
    return;
  }

  setBusy(true);
  clearError();
  setStatus("正在创建项目...");

  try {
    const project = await apiPost(apiPaths.projects, { message });
    state.message = message;
    await loadProjectList({ selectProjectId: project.project_id, silent: true });
    setStatus("项目已创建");
  } catch (error) {
    setStatus("项目创建失败");
    showError(`项目创建失败：${error.message}`);
  } finally {
    setBusy(false);
  }
}

async function loadProjectList({
  selectProjectId = null,
  autoSelect = false,
  silent = false,
} = {}) {
  if (state.isBusy && !silent) return;

  if (!silent) {
    setBusy(true);
    clearError();
    setStatus("正在加载项目列表...");
  }

  try {
    const data = await apiGet(apiPaths.projects);
    state.projects = data.projects || [];
    renderProjectList();

    const currentExists = state.projects.some((item) => item.project_id === state.projectId);
    const nextProjectId =
      selectProjectId ||
      (currentExists ? state.projectId : null) ||
      (autoSelect && state.projects[0]?.project_id) ||
      null;

    if (nextProjectId) {
      await loadProject(nextProjectId, { silent: true });
      if (!silent) {
        setStatus("项目详情已加载");
      }
    } else if (!state.projects.length) {
      clearProjectDetail();
      setStatus("暂无项目");
    } else if (!state.projectId) {
      setStatus("请选择项目");
    }
  } catch (error) {
    setStatus("项目列表加载失败");
    showError(`API 请求失败：${error.message}`);
  } finally {
    if (!silent) {
      setBusy(false);
    }
  }
}

async function handleProjectListClick(event) {
  const deleteButton = event.target.closest("[data-delete-project-id]");
  if (deleteButton) {
    const projectId = deleteButton.dataset.deleteProjectId;
    await deleteProject(projectId);
    return;
  }

  const projectButton = event.target.closest("[data-project-id]");
  if (!projectButton || state.isBusy) return;

  await loadProject(projectButton.dataset.projectId);
}

async function loadProject(projectId, { silent = false } = {}) {
  if (state.isBusy && !silent) return;

  if (!silent) {
    setBusy(true);
    clearError();
    setStatus("正在切换项目...");
  }

  try {
    const [detail, followups, weeklyReport] = await Promise.all([
      apiGet(apiPaths.projectDetail(projectId)),
      apiGet(apiPaths.followups(projectId)),
      apiGet(apiPaths.weeklyReport(projectId)),
    ]);

    state.projectId = projectId;
    state.project = detail;
    state.message = detail.message || state.message;
    state.deliverable = null;
    state.workspace = null;
    renderProjectList();
    renderProjectDetail(detail);
    renderFollowups(followups.messages || []);
    renderWeeklyReport(weeklyReport);
    clearDeliverable();
    clearWorkspaceResult();
    renderLiveExecutionTimeline(detail);
    await refreshDebugCompare();

    if (!silent) {
      setStatus("项目详情已加载");
    }
  } catch (error) {
    setStatus("项目加载失败");
    showError(`API 请求失败：${error.message}`);
  } finally {
    if (!silent) {
      setBusy(false);
    }
  }
}

async function refreshCurrentProject({ silent = false } = {}) {
  if (!state.projectId) return;
  await loadProject(state.projectId, { silent });
  if (!silent && !state.isBusy) {
    setStatus("项目详情已刷新");
  }
}

async function sendProjectMessage() {
  if (state.isBusy || !state.projectId) return;

  const message = els.projectMessageInput.value.trim();
  if (!message) {
    showError("请输入要补充给团队的消息。");
    return;
  }

  setBusy(true);
  clearError();
  setStatus("正在生成新一轮团队回应...");

  try {
    const response = await apiPost(apiPaths.projectMessages(state.projectId), { message });
    state.project = {
      ...state.project,
      conversation_history: response.conversation_history,
      final_plan: response.final_plan,
    };
    els.projectMessageInput.value = "";
    renderProjectDetail(state.project);
    await refreshCurrentProject({ silent: true });
    await loadProjectList({ selectProjectId: state.projectId, silent: true });
    setStatus("团队已回应补充需求");
  } catch (error) {
    setStatus("发送补充需求失败");
    showError(`API 请求失败：${error.message}`);
  } finally {
    setBusy(false);
  }
}

async function generateDeliverable() {
  if (state.isBusy || !state.projectId) return;

  setBusy(true);
  clearError();
  setStatus("正在生成 Agent Builder 交付物...");

  try {
    const deliverable = await apiPost(apiPaths.projectDeliverables(state.projectId), {});
    state.deliverable = deliverable;
    renderDeliverable(deliverable);
    setStatus("Agent Builder 交付物已生成");
  } catch (error) {
    setStatus("交付物生成失败");
    showError(`交付物生成失败：${error.message}`);
  } finally {
    setBusy(false);
  }
}

async function generateWorkspace() {
  if (state.isBusy || !state.projectId) return;

  setBusy(true);
  clearError();
  setStatus("正在生成代码工作区...");

  try {
    const workspace = await apiPost(apiPaths.projectWorkspace(state.projectId), {
      run_tests: els.runWorkspaceTests.checked,
    });
    state.workspace = workspace;
    renderWorkspaceResult(workspace);
    if (workspace.test_result) {
      await refreshProjectPanelsAfterWorkspace();
    }
    if (workspace.test_result) {
      setStatus(`代码工作区已生成，测试结果：${workspace.test_result.ok ? "通过" : "失败"}`);
    } else {
      setStatus("代码工作区已生成");
    }
  } catch (error) {
    setStatus("代码工作区生成失败");
    showError(`代码工作区生成失败：${error.message}`);
  } finally {
    setBusy(false);
  }
}

async function refreshProjectPanelsAfterWorkspace() {
  if (!state.projectId) return;

  const [detail, followups, weeklyReport, projectList] = await Promise.all([
    apiGet(apiPaths.projectDetail(state.projectId)),
    apiGet(apiPaths.followups(state.projectId)),
    apiGet(apiPaths.weeklyReport(state.projectId)),
    apiGet(apiPaths.projects),
  ]);

  state.project = detail;
  state.projects = projectList.projects || [];
  renderProjectDetail(detail);
  renderFollowups(followups.messages || []);
  renderWeeklyReport(weeklyReport);
  renderProjectList();
}

async function refreshLiveExecution() {
  if (!state.projectId || state.isBusy) return;
  const currentState = state.project?.execution_state;
  if (!["pending", "running", "retrying"].includes(currentState)) return;

  try {
    const [detail, followups, weeklyReport, projectList] = await Promise.all([
      apiGet(apiPaths.projectDetail(state.projectId)),
      apiGet(apiPaths.followups(state.projectId)),
      apiGet(apiPaths.weeklyReport(state.projectId)),
      apiGet(apiPaths.projects),
    ]);
    state.project = detail;
    state.projects = projectList.projects || [];
    renderProjectDetail(detail);
    renderFollowups(followups.messages || []);
    renderWeeklyReport(weeklyReport);
    renderProjectList();
    renderLiveExecutionTimeline(detail);
  } catch (error) {
    // Keep polling quiet; explicit user actions still surface API errors.
  }
}

async function updateTaskStatus(taskId, status) {
  if (state.isBusy || !state.projectId) return;

  const previousStatus = getTaskStatus(taskId);
  setBusy(true);
  clearError();
  setStatus(`正在更新 ${taskId}...`);

  try {
    await apiPatch(apiPaths.updateTask(state.projectId, taskId), { status });
    await refreshCurrentProject({ silent: true });
    await loadProjectList({ selectProjectId: state.projectId, silent: true });
    setStatus("任务状态已更新");
  } catch (error) {
    setStatus("更新任务状态失败");
    showError(`更新任务状态失败：${error.message}`);
    renderTasks(
      (state.project?.final_plan?.task_breakdown || []).map((task) =>
        task.id === taskId ? { ...task, status: previousStatus || task.status } : task,
      ),
    );
  } finally {
    setBusy(false);
  }
}

async function deleteProject(projectId) {
  if (state.isBusy || !projectId) return;

  const project = state.projects.find((item) => item.project_id === projectId);
  const label = project?.project_name || projectId;
  if (!window.confirm(`确定删除项目「${label}」吗？`)) return;

  setBusy(true);
  clearError();
  setStatus("正在删除项目...");

  try {
    await apiDelete(apiPaths.projectDetail(projectId));
    if (state.projectId === projectId) {
      clearProjectDetail();
    }
    await loadProjectList({ autoSelect: true, silent: true });
    setStatus("项目已删除");
  } catch (error) {
    setStatus("删除项目失败");
    showError(`删除项目失败：${error.message}`);
  } finally {
    setBusy(false);
  }
}

function renderProjectList() {
  if (!state.projects.length) {
    els.projectList.className = "project-list empty";
    els.projectList.textContent = "暂无项目";
    return;
  }

  els.projectList.className = "project-list";
  els.projectList.innerHTML = state.projects
    .map((project) => {
      const isActive = project.project_id === state.projectId;
      const progress =
        project.task_count > 0
          ? Math.round((project.done_count / project.task_count) * 100)
          : 0;

      return `
        <article class="project-list-item ${isActive ? "active" : ""}">
          <button class="project-select" type="button" data-project-id="${escapeHtml(project.project_id)}">
            <span class="project-name">${escapeHtml(project.project_name || project.project_id)}</span>
            <span class="project-meta">${escapeHtml(project.done_count)}/${escapeHtml(project.task_count)} 完成 · ${escapeHtml(project.blocked_count)} 阻塞</span>
            <span class="project-meta">更新 ${escapeHtml(formatDateTime(project.updated_at))}</span>
            <span class="progress-track"><span style="width: ${progress}%"></span></span>
          </button>
          <button class="delete-project-button" type="button" data-delete-project-id="${escapeHtml(project.project_id)}" title="删除项目">删除</button>
        </article>
      `;
    })
    .join("");
}

function renderProjectDetail(project) {
  const tasks = project.final_plan?.task_breakdown || [];
  const projectName = project.project_name || project.final_plan?.requirement_summary || project.project_id;

  els.projectTitle.textContent = projectName || "项目详情";
  els.projectMeta.textContent = `${project.project_id} · ${project.execution_state || "pending"} · ${escapeHtml(project.execution_progress ?? 0)}% · 创建 ${formatDateTime(project.created_at)} · 更新 ${formatDateTime(project.updated_at)}`;

  const liveExecutionProgress =
    ["running", "retrying"].includes(project.execution_state) ? project.execution_progress : null;
  renderGlobalStatusBanner(project);
  renderTaskStats(tasks, liveExecutionProgress);
  renderBlockedRisks(tasks);
  renderConversation(project.conversation_history || project.team_conversation || []);
  renderTasks(tasks);
}

function clearProjectDetail() {
  state.projectId = null;
  state.project = null;
  state.message = "";
  state.deliverable = null;
  state.workspace = null;
  els.projectTitle.textContent = "项目详情";
  els.projectMeta.textContent = "请选择或创建项目";
  renderGlobalStatusBanner(null);
  els.taskStats.className = "stats-grid empty";
  els.taskStats.textContent = "暂无任务统计";
  els.blockedRisks.className = "list empty";
  els.blockedRisks.textContent = "暂无 blocked 风险";
  els.conversationLogs.className = "timeline empty";
  els.conversationLogs.textContent = "暂无团队对话";
  els.taskTableBody.innerHTML = `<tr><td colspan="5" class="empty-cell">暂无任务</td></tr>`;
  els.followups.className = "list empty";
  els.followups.textContent = "暂无催办话术";
  els.weeklyReport.className = "report empty";
  els.weeklyReport.textContent = "暂无周报";
  els.qualityScore.textContent = "--";
  els.debugCompare.className = "list empty";
  els.debugCompare.textContent = "暂无评分";
  clearDeliverable();
  clearWorkspaceResult();
  renderCurrentOutputSource(null);
  els.projectMessageInput.value = "";
  setBusy(state.isBusy);
}

function renderGlobalStatusBanner(project) {
  const status = deriveGlobalStatus(project);
  const config = globalStatusConfig(status);

  els.globalStatusBanner.className = `global-status-banner ${status}`;
  els.globalStatusBanner.querySelector(".global-status-icon").textContent = config.icon;
  els.globalStatusTitle.textContent = config.title;
  els.globalStatusDescription.textContent = config.description;
}

function deriveGlobalStatus(project) {
  if (!project) return "analyzing";

  const tasks = project.final_plan?.task_breakdown || [];
  const logs = project.execution_timeline || [];
  const lastLog = logs.at(-1) || null;
  const hasBlocked = tasks.some((task) => task.status === "blocked");
  const hasBackendInProgress = tasks.some(
    (task) => ["backend", "frontend", "designer"].includes(task.role) && task.status === "in_progress",
  );
  const hasPlanningInProgress = tasks.some(
    (task) => ["project_manager", "data_analyst"].includes(task.role) && task.status === "in_progress",
  );

  if (project.execution_state === "blocked") return "blocked";
  if (project.execution_state === "retrying" || ["failed", "retrying"].includes(lastLog?.status)) {
    return "retrying";
  }
  if (project.execution_state === "completed" || Number(project.execution_progress) >= 100) {
    return "completed";
  }
  if (hasBlocked) return "blocked";
  if (lastLog?.role === "QA Agent" || lastLog?.status === "running") return "testing";
  if (hasBackendInProgress || ["Backend Agent", "Frontend Agent", "Tech Writer"].includes(lastLog?.role)) {
    return "developing";
  }
  if (hasPlanningInProgress || ["Project Manager", "Data Analyst"].includes(lastLog?.role)) {
    return "planning";
  }
  return logs.length ? "planning" : "analyzing";
}

function globalStatusConfig(status) {
  const configs = {
    analyzing: {
      icon: "🟡",
      title: "AI Team is analyzing the request...",
      description: "The team is reading the project context and preparing the first execution plan.",
    },
    planning: {
      icon: "🟣",
      title: "AI Team is planning the delivery...",
      description: "Project Manager and Data Analyst are aligning scope, data inputs, and acceptance criteria.",
    },
    developing: {
      icon: "🔵",
      title: "AI Team is developing the project...",
      description: "Backend and Frontend agents are building the prototype and updating the workspace.",
    },
    testing: {
      icon: "🔵",
      title: "QA Agent is testing the delivery...",
      description: "The generated prototype is being validated before delivery is marked complete.",
    },
    retrying: {
      icon: "🔴",
      title: "QA detected issues, retrying...",
      description: "The team is self-healing: fixing the issue, rerunning tests, and keeping the timeline moving.",
    },
    completed: {
      icon: "🟢",
      title: "Project delivered successfully.",
      description: "All tracked work is done, QA passed, and the project is ready for review.",
    },
    blocked: {
      icon: "🔴",
      title: "Project is blocked.",
      description: "One or more tasks need attention before the AI team can complete the delivery.",
    },
  };
  return configs[status] || configs.analyzing;
}

function renderTaskStats(tasks, executionProgress = null) {
  if (!tasks.length) {
    els.taskStats.className = "stats-grid empty";
    els.taskStats.textContent = "暂无任务统计";
    return;
  }

  const counts = {
    total: tasks.length,
    done: tasks.filter((task) => task.status === "done").length,
    inProgress: tasks.filter((task) => task.status === "in_progress").length,
    blocked: tasks.filter((task) => task.status === "blocked").length,
    todo: tasks.filter((task) => task.status === "todo").length,
  };
  const percent =
    typeof executionProgress === "number"
      ? executionProgress
      : Math.round((counts.done / counts.total) * 100);

  els.taskStats.className = "stats-grid";
  els.taskStats.innerHTML = `
    ${renderStat("总任务", counts.total)}
    ${renderStat("已完成", counts.done)}
    ${renderStat("进行中", counts.inProgress)}
    ${renderStat("阻塞", counts.blocked, counts.blocked > 0 ? "risk" : "")}
    ${renderStat("待办", counts.todo)}
    ${renderStat("完成率", `${percent}%`, percent >= 100 ? "complete" : "")}
  `;
}

function renderStat(label, value, modifier = "") {
  return `
    <div class="stat ${modifier}">
      <span>${escapeHtml(label)}</span>
      <strong>${escapeHtml(value)}</strong>
    </div>
  `;
}

function renderBlockedRisks(tasks) {
  const blockedTasks = tasks.filter((task) => task.status === "blocked");
  if (!blockedTasks.length) {
    els.riskPanel.classList.remove("has-risk");
    els.blockedRisks.className = "list empty";
    els.blockedRisks.textContent = "暂无 blocked 风险";
    return;
  }

  els.riskPanel.classList.add("has-risk");
  els.blockedRisks.className = "list";
  els.blockedRisks.innerHTML = blockedTasks
    .map(
      (task) => `
        <article class="list-item risk-item">
          <div><strong>${escapeHtml(task.id)}</strong> · ${escapeHtml(task.role)} · ${escapeHtml(task.title)}</div>
          <p>${escapeHtml(task.description || "该任务处于阻塞状态，需要项目经理协调依赖、数据口径或验收标准。")}</p>
        </article>
      `,
    )
    .join("");
}

function personaForRole(role, fallbackName = "") {
  const persona = agentPersonas[role] || agentPersonas[String(role || "").toLowerCase()];
  if (persona) return persona;
  return {
    display_name: fallbackName || String(role || "AI Agent"),
    avatar_color: "#64748b",
    short_title: "AI Agent",
  };
}

function personaLabel(persona) {
  return `${persona.display_name} · ${persona.short_title}`;
}

function personaDot(persona, className = "persona-dot") {
  return `<span class="${className}" style="--persona-color: ${escapeHtml(persona.avatar_color)}"></span>`;
}

function renderConversation(logs) {
  if (!logs.length) {
    els.conversationLogs.className = "timeline empty";
    els.conversationLogs.textContent = "暂无团队对话";
    return;
  }

  els.conversationLogs.className = "timeline";
  els.conversationLogs.innerHTML = logs
    .map((log, index) => {
      const speaker = log.speaker || log.role || "team";
      const turn = log.turn || log.step || index + 1;
      const roleName = log.role_name || speaker;
      const persona = speaker === "user"
        ? { display_name: roleName, avatar_color: "#64748b", short_title: speaker }
        : personaForRole(speaker, roleName);
      return `
        <article class="timeline-item ${speaker === "user" ? "user-message" : ""}">
          <div class="timeline-meta">
            <span>${escapeHtml(turn)}</span>
            ${personaDot(persona)}
            <strong>${escapeHtml(personaLabel(persona))}</strong>
            <em>${escapeHtml(speaker)}</em>
          </div>
          <p>${escapeHtml(log.content)}</p>
        </article>
      `;
    })
    .join("");
}

function renderTasks(tasks) {
  if (!tasks.length) {
    els.taskTableBody.innerHTML = `<tr><td colspan="5" class="empty-cell">暂无任务</td></tr>`;
    return;
  }

  els.taskTableBody.innerHTML = tasks
    .map(
      (task) => `
        <tr class="${task.status === "blocked" ? "blocked-row" : ""}">
          <td>
            <strong>${escapeHtml(task.title)}</strong>
            <p>${escapeHtml(task.description || "")}</p>
          </td>
          <td>${escapeHtml(task.role)}</td>
          <td>${escapeHtml(task.priority)}</td>
          <td>${escapeHtml(task.estimated_days)} 天</td>
          <td>
            <select data-task-id="${escapeHtml(task.id)}">
              ${statusOptions
                .map(
                  ([value, label]) =>
                    `<option value="${value}" ${task.status === value ? "selected" : ""}>${label}</option>`,
                )
                .join("")}
            </select>
          </td>
        </tr>
      `,
    )
    .join("");

  els.taskTableBody.querySelectorAll("select").forEach((select) => {
    select.disabled = state.isBusy;
    select.addEventListener("change", (event) => {
      updateTaskStatus(event.target.dataset.taskId, event.target.value);
    });
  });
}

function renderFollowups(messages) {
  if (!messages.length) {
    els.followups.className = "list empty";
    els.followups.textContent = "暂无催办话术";
    return;
  }

  els.followups.className = "list";
  els.followups.innerHTML = messages
    .map(
      (message) => `
        <article class="list-item">
          <div class="persona-row">
            ${personaDot(personaForRole(message.role))}
            <strong>${escapeHtml(message.task_id)}</strong>
            <span>${escapeHtml(personaLabel(personaForRole(message.role)))}</span>
            <em>${escapeHtml(message.tone)}</em>
          </div>
          <p>${escapeHtml(message.content)}</p>
        </article>
      `,
    )
    .join("");
}

function renderWeeklyReport(report) {
  els.weeklyReport.className = "report";
  els.weeklyReport.innerHTML = `
    <div class="report-week">${escapeHtml(report.week || "")}</div>
    ${renderReportGroup("已完成", report.completed)}
    ${renderReportGroup("进行中", report.in_progress)}
    ${renderReportGroup("风险", report.risks)}
    ${renderReportGroup("下周计划", report.next_week_plan)}
  `;
}

function renderReportGroup(title, items = []) {
  return `
    <section>
      <h3>${escapeHtml(title)}</h3>
      <ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("") || "<li>暂无</li>"}</ul>
    </section>
  `;
}

async function refreshDebugCompare() {
  const message = state.project?.message || state.message;
  if (!message) return;

  try {
    const compare = await apiPost(apiPaths.debugCompare, { message });
    renderDebugCompare(compare);
  } catch (error) {
    els.debugCompare.className = "list error";
    els.debugCompare.textContent = `Debug compare 请求失败：${error.message}`;
    renderCurrentOutputSource(null);
  }
}

function renderDebugCompare(compare) {
  renderCurrentOutputSource(compare.enhanced_team_conversation?.source || compare.enhanced_parse?.source);
  els.qualityScore.textContent = `${compare.quality_score}/100`;
  els.debugCompare.className = "list";
  els.debugCompare.innerHTML = `
    <article class="list-item">
      <div><strong>输出来源</strong></div>
      <p>规则解析：${escapeHtml(compare.rule_parse.source)}；增强解析：${escapeHtml(compare.enhanced_parse.source)}；增强对话：${escapeHtml(compare.enhanced_team_conversation.source)}</p>
    </article>
    ${compare.reasons
      .map(
        (reason) => `
          <article class="list-item">
            <p>${escapeHtml(reason)}</p>
          </article>
        `,
      )
      .join("")}
  `;
}

function renderDeliverable(deliverable) {
  els.deliverables.className = "deliverable";
  els.deliverables.innerHTML = `
    <article class="deliverable-section">
      <h3>${escapeHtml(deliverable.agent_name)}</h3>
      <p><strong>银行业务场景：</strong>${escapeHtml(deliverable.bank_business_scene || deliverable.scenario || "--")}</p>
      <p><strong>原型文件：</strong>${escapeHtml(deliverable.prototype_filename || "--")}</p>
      <p>${escapeHtml(deliverable.agent_goal)}</p>
    </article>
    <article class="deliverable-section">
      <h3>Agent 设计说明</h3>
      ${renderBulletList(deliverable.agent_capabilities)}
    </article>
    <article class="deliverable-section">
      <h3>工作流</h3>
      ${renderNumberedList(deliverable.workflow_steps)}
    </article>
    <div class="schema-grid">
      <article class="deliverable-section">
        <h3>输入 Schema</h3>
        <pre>${escapeHtml(formatJson(deliverable.input_schema))}</pre>
      </article>
      <article class="deliverable-section">
        <h3>输出 Schema</h3>
        <pre>${escapeHtml(formatJson(deliverable.output_schema))}</pre>
      </article>
    </div>
    <article class="deliverable-section">
      <h3>示例 Prompt</h3>
      <p>${escapeHtml(deliverable.sample_prompt)}</p>
    </article>
    <article class="deliverable-section">
      <h3>示例 Response</h3>
      <pre>${escapeHtml(formatJson(deliverable.sample_response))}</pre>
    </article>
    <article class="deliverable-section">
      <h3>实施计划</h3>
      ${renderNumberedList(deliverable.implementation_plan)}
    </article>
    <article class="deliverable-section">
      <h3>prototype_code / ${escapeHtml(deliverable.prototype_filename || "agent.py")}</h3>
      <pre class="code-block">${escapeHtml(deliverable.prototype_code)}</pre>
    </article>
  `;
}

function clearDeliverable() {
  els.deliverables.className = "deliverable empty";
  els.deliverables.textContent = state.projectId ? "点击“生成交付物”生成 Agent 原型" : "选择项目后点击“生成交付物”";
}

function renderWorkspaceResult(workspace) {
  els.workspaceResult.className = "workspace-result";
  els.workspaceResult.innerHTML = `
    <article class="deliverable-section">
      <h3>代码工作区</h3>
      <p>${escapeHtml(workspace.output_dir)}</p>
      ${renderBulletList(workspace.files || [])}
    </article>
    ${renderExecutionTimeline(workspace.execution_logs || [])}
    ${workspace.test_result ? renderTestResult(workspace.test_result) : ""}
  `;
  els.downloadWorkspaceBtn.hidden = false;
  els.downloadWorkspaceBtn.classList.remove("disabled");
  els.downloadWorkspaceBtn.href = workspace.download_url || apiPaths.projectWorkspaceDownload(state.projectId);
  scrollExecutionConsoleToBottom();
}

function renderLiveExecutionTimeline(project) {
  if (state.workspace) return;
  const logs = project?.execution_timeline || [];
  if (!logs.length) {
    els.workspaceResult.className = "workspace-result empty";
    els.workspaceResult.textContent = "等待 Live Execution Simulation 启动";
    return;
  }
  els.workspaceResult.className = "workspace-result";
  els.workspaceResult.innerHTML = `
    <article class="deliverable-section">
      <h3>执行状态：${escapeHtml(project.execution_state || "pending")}</h3>
      <p>完成率：${escapeHtml(project.execution_progress ?? 0)}%</p>
    </article>
    ${renderExecutionTimeline(logs)}
  `;
  scrollExecutionConsoleToBottom();
}

function renderExecutionTimeline(logs = []) {
  if (!logs.length) {
    return "";
  }
  return `
    <article class="execution-console-section">
      <div class="console-header">
        <h3>AI Team Console</h3>
        <span>Execution Timeline</span>
      </div>
      <div class="execution-timeline" role="log" aria-live="polite">
        ${logs
          .map((log, index) => {
            const persona = personaForRole(log.role);
            return `
              <div class="execution-line ${executionStepClass(log)} ${index === logs.length - 1 ? "latest" : ""}">
                <span class="console-time">[${escapeHtml(formatTime(log.timestamp))}]</span>
                <strong class="console-agent">
                  ${personaDot(persona, "persona-dot console-persona-dot")}
                  ${escapeHtml(personaLabel(persona))}
                </strong>
                <span class="console-message">${escapeHtml(consoleLineText(log))}</span>
                <em class="console-status">${escapeHtml(log.status || "done")}</em>
              </div>
            `;
          })
          .join("")}
      </div>
    </article>
  `;
}

function executionStepClass(log) {
  if (log.status === "running") return "running";
  if (log.status === "success") return "success";
  if (log.status === "failed") return "failed";
  if (log.status === "retrying") return "retrying";
  if (log.status === "skipped") return "skipped";
  if (log.role === "QA Agent" && log.action === "运行测试" && log.status === "done") return "passed";
  return "done";
}

function consoleLineText(log) {
  const role = String(log.role || "");
  const action = String(log.action || "");
  const message = String(log.message || "");
  const filename = extractPythonFilename(message) || extractPythonFilename(action);
  const text = `${action} ${message}`;
  return consoleLineTextFromStatus(log, role, action, message, filename, text);
  /*

  if (role === "Project Manager" && includesAny(text, ["确认交付目标", "confirm"])) {
    return "confirming delivery goal";
  }
  if (role === "Project Manager" && includesAny(text, ["更新周报", "weekly"])) {
    return "updating weekly report";
  }
  if (role === "Project Manager" && includesAny(text, ["总结交付结果", "summary"])) {
    return "summarizing delivery result";
  }
  if (role === "Data Analyst") {
    return "checking data scope and sample inputs";
  }
  if (role === "Backend Agent" && includesAny(text, ["生成 Agent 原型", "生成原型代码文件"])) {
    return `generating ${filename || "agent prototype"}`;
  }
  if (role === "Backend Agent" && includesAny(text, ["requirements.txt"])) {
    return "generating requirements.txt";
  }
  if (role === "Backend Agent" && includesAny(text, ["完成系统开发", "已生成"])) {
    return `completed ${filename || "prototype"} and API contract`;
  }
  if (role === "Backend Agent" && includesAny(text, ["正在修复问题", "修复日志"])) {
    return "fixing issue - patching prototype output contract";
  }
  if (role === "Frontend Agent") {
    return "refreshing workspace UI";
  }
  if (role === "Tech Writer") {
    return "writing README.md";
  }
  if (role === "QA Agent" && includesAny(text, ["生成测试文件"])) {
    return `generating ${filename || "test file"}`;
  }
  if (role === "QA Agent" && includesAny(text, ["发现测试失败"])) {
    return "detected test failure";
  }
  if (role === "QA Agent" && includesAny(text, ["重新运行测试"])) {
    return "rerunning tests";
  }
  if (role === "QA Agent" && includesAny(text, ["运行测试"])) {
    return "running tests";
  }
  if (role === "QA Agent" && includesAny(text, ["Self-healing completed"])) {
    return "self-healing completed";
  }
  if (role === "QA Agent" && includesAny(text, ["测试通过"])) {
    return "tests passed";
  }

  */
  return action || message || "processing";
}

function consoleLineTextFromStatus(log, role, action, message, filename, text) {
  if (role === "Project Manager" && includesAny(text, ["confirm", "delivery"])) {
    return "confirming delivery goal";
  }
  if (role === "Project Manager" && includesAny(text, ["weekly"])) {
    return "updating weekly report";
  }
  if (role === "Project Manager") {
    return "summarizing delivery result";
  }
  if (role === "Data Analyst") {
    return "checking data scope and sample inputs";
  }
  if (role === "Backend Agent" && log.status === "retrying") {
    return "fixing issue - patching prototype output contract";
  }
  if (role === "Backend Agent" && includesAny(text, ["requirements.txt"])) {
    return "generating requirements.txt";
  }
  if (role === "Backend Agent" && filename) {
    return `generating ${filename}`;
  }
  if (role === "Backend Agent") {
    return "working on backend prototype";
  }
  if (role === "Frontend Agent") {
    return "refreshing workspace UI";
  }
  if (role === "Tech Writer") {
    return "writing README.md";
  }
  if (role === "QA Agent" && includesAny(text, ["Self-healing completed"])) {
    return "self-healing completed";
  }
  if (role === "QA Agent" && log.status === "failed") {
    return "detected test failure";
  }
  if (role === "QA Agent" && log.status === "retrying") {
    return "rerunning tests";
  }
  if (role === "QA Agent" && log.status === "running") {
    return "running tests";
  }
  if (role === "QA Agent" && log.status === "success") {
    return "tests passed";
  }
  if (role === "QA Agent" && filename) {
    return `generating ${filename}`;
  }
  if (role === "QA Agent") {
    return "running tests";
  }
  return action || message || "processing";
}

function extractPythonFilename(value) {
  const match = String(value || "").match(/[A-Za-z0-9_]+\.py/);
  return match ? match[0] : "";
}

function includesAny(value, patterns) {
  return patterns.some((pattern) => value.includes(pattern));
}

function scrollExecutionConsoleToBottom() {
  window.requestAnimationFrame(() => {
    document.querySelectorAll(".execution-timeline").forEach((consoleEl) => {
      consoleEl.scrollTop = consoleEl.scrollHeight;
    });
  });
}

function renderTestResult(testResult) {
  const status = testResult.ok ? "通过" : "失败";
  return `
    <article class="deliverable-section ${testResult.ok ? "test-ok" : "test-failed"}">
      <h3>测试结果：${status}</h3>
      <p>命令：${escapeHtml((testResult.command || []).join(" "))}；退出码：${escapeHtml(testResult.exit_code)}</p>
      ${testResult.stdout ? `<pre>${escapeHtml(testResult.stdout)}</pre>` : ""}
      ${testResult.stderr ? `<pre>${escapeHtml(testResult.stderr)}</pre>` : ""}
    </article>
  `;
}

function clearWorkspaceResult() {
  els.workspaceResult.className = "workspace-result empty";
  els.workspaceResult.textContent = state.projectId ? "尚未生成代码工作区" : "选择项目后可生成代码工作区";
  els.downloadWorkspaceBtn.hidden = true;
  els.downloadWorkspaceBtn.classList.add("disabled");
  els.downloadWorkspaceBtn.href = "#";
}

function renderBulletList(items = []) {
  return `<ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("") || "<li>暂无</li>"}</ul>`;
}

function renderNumberedList(items = []) {
  return `<ol>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("") || "<li>暂无</li>"}</ol>`;
}

function renderCurrentOutputSource(source) {
  els.currentOutputSource.textContent = `来源：${source || "--"}`;
  els.currentOutputSource.dataset.source = source || "";
}

async function apiGet(path) {
  return request(path, { method: "GET" });
}

async function apiPost(path, body) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

async function apiPatch(path, body) {
  return request(path, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

async function apiDelete(path) {
  return request(path, { method: "DELETE" });
}

async function request(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch (error) {
    throw new Error(`无法连接到后端服务。${error.message}`);
  }

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
  return response.json();
}

function setBusy(isBusy) {
  state.isBusy = isBusy;
  els.createProjectBtn.disabled = isBusy;
  els.generateDeliverableBtn.disabled = isBusy || !state.projectId;
  els.generateWorkspaceBtn.disabled = isBusy || !state.projectId;
  els.runWorkspaceTests.disabled = isBusy || !state.projectId;
  els.reloadProjectsBtn.disabled = isBusy;
  els.refreshBtn.disabled = isBusy || !state.projectId;
  els.sendMessageBtn.disabled = isBusy || !state.projectId;
  els.saveLlmSettingsBtn.disabled = isBusy;
  els.testLlmSettingsBtn.disabled = isBusy;
  els.messageInput.disabled = isBusy;
  els.projectMessageInput.disabled = isBusy || !state.projectId;
  els.llmProvider.disabled = isBusy;
  els.llmModel.disabled = isBusy;
  document.querySelectorAll("#taskTableBody select").forEach((select) => {
    select.disabled = isBusy;
  });
  document.querySelectorAll("[data-delete-project-id], [data-project-id]").forEach((button) => {
    button.disabled = isBusy;
  });
  document.body.classList.toggle("is-busy", isBusy);
  els.statusText.setAttribute("aria-busy", String(isBusy));
  syncLlmProviderControls();
}

function setStatus(text) {
  els.statusText.textContent = text;
}

function showError(text) {
  els.alertBox.textContent = text;
  els.alertBox.hidden = false;
}

function clearError() {
  els.alertBox.textContent = "";
  els.alertBox.hidden = true;
}

function getTaskStatus(taskId) {
  return state.project?.final_plan?.task_breakdown?.find((task) => task.id === taskId)?.status;
}

async function parseErrorMessage(response) {
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    const payload = await response.json();
    if (typeof payload.detail === "string") {
      return payload.detail;
    }
    return JSON.stringify(payload);
  }
  const text = await response.text();
  return text || `${response.status} ${response.statusText}`;
}

function formatDateTime(value) {
  if (!value) return "--";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatTime(value) {
  if (!value) return "--:--:--";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "--:--:--";
  return date.toLocaleTimeString("zh-CN", {
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function formatJson(value) {
  return JSON.stringify(value ?? {}, null, 2);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}
