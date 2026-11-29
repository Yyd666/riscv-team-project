// 桌面外壳交互层：列表筛选、报告内嵌、WSL2 运行任务轮询。
const $ = (id) => document.getElementById(id);
const state = {
  catalog: null,
  selected: null,
  filter: "",
  filterGroup: "all",
  booted: false,
  busy: false,
  runBusy: false,
  runJob: null,
  runResult: null,
  environment: null,
  environmentChecking: false,
};

const els = {
  groups: $("groups"),
  filters: $("filters"),
  search: $("search"),
  empty: $("empty"),
  frame: $("report-frame"),
  loading: $("loading"),
  error: $("error"),
  errorText: $("error-text"),
  status: $("status"),
  count: $("count"),
  title: $("report-title"),
  subtitle: $("report-subtitle"),
  kicker: $("report-kicker"),
  chips: $("report-chips"),
  regenerate: $("regenerate"),
  openBrowser: $("open-browser"),
  reveal: $("reveal"),
  openProject: $("open-project"),
  refresh: $("refresh"),
  toast: $("toast"),
  openFolder: $("open-folder"),
  emptyOpenFolder: $("empty-open-folder"),
  runOpen: $("run-open"),
  environmentStatus: $("environment-status"),
  environmentRetry: $("environment-retry"),
  runModal: $("run-modal"),
  runClose: $("run-close"),
  runBenchmark: $("run-benchmark"),
  runStart: $("run-start"),
  runCancel: $("run-cancel"),
  help: $("help"),
  helpModal: $("help-modal"),
  helpClose: $("help-close"),
  helpOk: $("help-ok"),
  runLog: $("run-log"),
  runStatus: $("run-status"),
};

function api() {
  return window.pywebview && window.pywebview.api;
}

function toast(message, isError = false) {
  els.toast.textContent = message;
  els.toast.classList.toggle("error", isError);
  els.toast.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => els.toast.classList.remove("show"), 3200);
}

function pretty(id) {
  return id.replaceAll("_", " ");
}

function setStatus(text) {
  els.status.textContent = text;
}

function setBusy(value) {
  state.busy = value;
  const item = state.catalog && state.catalog.experiments.find((entry) => entry.id === state.selected);
  els.regenerate.disabled = value || !state.selected || Boolean(item && item.portable);
  els.openBrowser.disabled = value || !state.selected;
  els.reveal.disabled = value || !state.selected;
}

function setRunBusy(value) {
  state.runBusy = value;
  els.runStart.disabled = value;
  els.runClose.disabled = value;
  els.runCancel.hidden = !value;
  if (value) els.runCancel.disabled = !state.runJob;
  els.runStatus.classList.toggle("running", value);
  updateRunAvailability();
}

function updateRunAvailability() {
  const ready = state.environment && state.environment.run_ready === true;
  els.runOpen.disabled = !ready || state.environmentChecking || state.runBusy;
  els.runOpen.title = ready ? "运行真实实验" : "请检查或重试运行环境";
  els.environmentRetry.disabled = !api() || state.environmentChecking || state.runBusy;
}

async function checkEnvironment() {
  if (!api() || state.environmentChecking || state.runBusy) return;
  state.environmentChecking = true;
  els.environmentStatus.textContent = "正在检查运行环境；WSL 首次启动最多等待30秒…";
  updateRunAvailability();
  try {
    const env = await api().environment();
    if (!env || typeof env !== "object" || typeof env.run_ready !== "boolean") {
      throw new Error("环境检查未返回有效状态");
    }
    state.environment = env;
    els.environmentStatus.textContent = env.run_ready
      ? `运行环境就绪 · ${env.backend === "wsl" ? `WSL2 ${env.distro}` : "Linux"}`
      : `${env.message || "执行环境不可用"} 可点击“重试环境”。`;
  } catch (error) {
    state.environment = { run_ready: false };
    els.environmentStatus.textContent = `环境检查失败：${error.message || String(error)}；请重试环境。`;
  } finally {
    state.environmentChecking = false;
    updateRunAvailability();
  }
}

async function loadBenchmarks() {
  if (!api()) return;
  try {
    const benchmarks = await api().benchmarks();
    els.runBenchmark.replaceChildren();
    for (const item of benchmarks) {
      const option = document.createElement("option");
      option.value = item.id;
      option.textContent = `${item.id} · ${item.family || item.split}`;
      els.runBenchmark.append(option);
    }
  } catch (error) {
    toast(`读取程序清单失败：${error.message || error}`, true);
  }
}

function openRunModal() {
  if (!els.runModal.hidden) return;
  els.runModal.hidden = false;
  if (state.runJob) {
    setRunBusy(true);
    pollRun();
  } else {
    els.runStatus.textContent = "尚未开始";
    els.runLog.hidden = true;
    els.runLog.textContent = "";
  }
}

function openHelp() {
  els.helpModal.hidden = false;
}

function closeHelp() {
  els.helpModal.hidden = true;
}

function closeRunModal() {
  if (state.runBusy) return;
  els.runModal.hidden = true;
}

// 启动运行任务：只提交登记程序和白名单档位，后端负责 WSL2 执行。
async function openLocalFolder() {
  if (!api()) return;
  try {
    const folder = await api().choose_folder();
    if (!folder) return;
    const result = await api().analyze_folder(folder);
    if (!result || !result.ok) {
      toast(result && result.error ? result.error : "该文件夹没有可分析的实验记录", true);
      return;
    }
    state.catalog = await api().refresh();
    state.filterGroup = "all";
    renderCatalog();
    await selectExperiment(result.item.id);
    toast(`已分析：${result.item.display}`);
  } catch (error) {
    toast(`打开文件夹失败：${error.message || error}`, true);
  }
}

async function startRun() {
  if (!api() || state.runBusy) return;
  const benchmark = els.runBenchmark.value;
  const profiles = [...els.runModal.querySelectorAll("input[type=checkbox]:checked")].map((item) => item.value);
  if (!profiles.length) {
    toast("至少选择一个优化档位", true);
    return;
  }
  setRunBusy(true);
  els.runLog.hidden = false;
  els.runLog.textContent = "";
  els.runStatus.textContent = "正在启动 WSL2 实验…";
  try {
    const result = await api().start_run(benchmark, profiles);
    if (!result || !result.ok) {
      els.runStatus.textContent = "启动失败";
      els.runLog.textContent = result && result.error ? result.error : "未知错误";
      setRunBusy(false);
      return;
    }
    state.runJob = result.job_id;
    els.runCancel.disabled = false;
    state.runResult = null;
    els.runStatus.textContent = `运行中 · ${benchmark} · ${profiles.join("/")}`;
    pollRun();
  } catch (error) {
    els.runStatus.textContent = "启动失败";
    els.runLog.textContent = error.message || String(error);
    setRunBusy(false);
  }
}

async function pollRun() {
  if (!state.runJob) return;
  try {
    const status = await api().run_status(state.runJob);
    if (!status || !status.ok) {
      els.runStatus.textContent = status && status.error ? status.error : "运行状态未知";
      setRunBusy(false);
      return;
    }
    if (status.log) {
      els.runLog.textContent = status.log;
      els.runLog.scrollTop = els.runLog.scrollHeight;
    }
    if (["running", "cancelling"].includes(status.status)) {
      els.runStatus.textContent = status.status === "cancelling" ? "正在取消并清理进程…" : "运行中…";
      setTimeout(pollRun, 1000);
      return;
    }
    setRunBusy(false);
    state.runJob = null;
    if (status.status === "completed" || (status.status === "failed" && status.exit_code === 3 && status.result_path)) {
      const succeeded = status.status === "completed";
      els.runStatus.textContent = succeeded ? "运行完成，正在刷新结果…" : "运行失败（exit 3），正在加载诊断记录…";
      state.runResult = status.result_path;
      await refreshCatalog();
      const item = state.catalog.experiments.find(
        (entry) => entry.result_path === status.result_path,
      );
      if (item) {
        await selectExperiment(item.id);
        els.runStatus.textContent = `${succeeded ? "运行完成" : "运行失败（exit 3）"} · ${item.display || item.id}`;
        toast(succeeded ? "实验运行完成，已打开新结果" : "实验运行失败，已打开诊断记录", !succeeded);
      } else {
        els.runStatus.textContent = `${succeeded ? "运行完成" : "运行失败（exit 3）"}；记录已写入 artifacts/desktop-runs`;
      }
    } else if (status.status === "cancelled") {
      els.runStatus.textContent = "运行已取消";
    } else {
      els.runStatus.textContent = `运行失败（exit ${status.exit_code ?? "?"}）`;
    }
  } catch (error) {
    els.runStatus.textContent = "读取运行状态失败";
    els.runLog.textContent = error.message || String(error);
    setRunBusy(false);
  }
}

async function cancelRun() {
  if (!state.runJob) return;
  try {
    const result = await api().cancel_run(state.runJob);
    if (!result || !result.ok) throw new Error(result?.error || "取消失败");
    els.runStatus.textContent = "正在取消并清理进程…";
  } catch (error) {
    toast(`取消失败：${error.message || error}`, true);
  }
}

function showError(error) {
  els.chips.replaceChildren();
  els.subtitle.textContent = "报告校验失败；不显示未经核验的推荐或通过率";
  els.loading.hidden = true;
  els.empty.hidden = true;
  els.frame.hidden = true;
  els.error.hidden = false;
  els.errorText.textContent = String(error || "未知错误");
  setStatus("报告加载失败");
  setBusy(false);
}

function clearError() {
  els.error.hidden = true;
  els.errorText.textContent = "";
}

function formatBytes(value) {
  return Number.isFinite(value) ? value.toLocaleString("zh-CN") : "";
}

function renderChips(item) {

  els.chips.replaceChildren();
  const chips = [];
  if (item.selection) chips.push([`推荐 ${item.selection}`, "accent"]);
  if (item.cases_total) chips.push([`用例执行 ${item.cases_passed}/${item.cases_total}`, item.cases_passed === item.cases_total && item.configurations_passed === item.configurations_total ? "accent" : ""]);
  if (item.configurations_total) chips.push([`配置 ${item.configurations_passed}/${item.configurations_total}`, ""]);
  if (Number.isFinite(item.text_section_bytes)) chips.push([`.text ${formatBytes(item.text_section_bytes)} B`, ""]);
  if (item.attribution_count) chips.push([`${item.attribution_count} 个归因 sidecar`, ""]);
  if (item.is_mock) chips.push(["合成数据", ""]);
  if (item.snapshot) chips.push(["历史快照 · 当前证据未重验", ""]);
  for (const [label, kind] of chips) {
    const chip = document.createElement("span");
    chip.className = "chip" + (kind ? ` ${kind}` : "");
    chip.textContent = label;
    els.chips.append(chip);
  }
}

function updateHeader(item) {
  els.kicker.textContent = item.group_label.toUpperCase();
  els.title.textContent = pretty(item.display || item.id);
  const status = Object.entries(item.statuses)
    .map(([profile, value]) => `${profile} ${value}`)
    .join(" · ");
  const facts = [];
  if (item.selection) facts.push(`推荐 ${item.selection}`);
  if (item.cases_total) facts.push(`用例执行 ${item.cases_passed}/${item.cases_total}（已执行${item.cases_executed}次）`);
  if (Number.isFinite(item.text_section_bytes)) facts.push(`.text ${formatBytes(item.text_section_bytes)} B`);
  const scope = item.snapshot ? "历史快照 · 当前证据未重验" : "本次读取已核验 · 证据范围见报告";
  els.subtitle.textContent = `${facts.length ? facts.join(" · ") : status || "无配置状态"} · ${scope}`;
  renderChips(item);
}

// 渲染左侧实验列表；搜索和分组筛选同时生效，选中项自动滚动到可见区域。
function renderCatalog() {
  if (!state.catalog) return;
  const query = state.filter.trim().toLowerCase();
  for (const button of els.filters.querySelectorAll(".filter")) {
    button.classList.toggle("active", button.dataset.group === state.filterGroup);
  }
  els.groups.replaceChildren();
  let visible = 0;

  for (const group of state.catalog.groups) {
    if (state.filterGroup !== "all" && group.key !== state.filterGroup) continue;
    const items = state.catalog.experiments.filter(
      (item) =>
        item.group === group.key &&
        (!query ||
          `${item.id} ${item.display || ""} ${pretty(item.id)}`
            .toLowerCase()
            .includes(query) ||
          group.label.toLowerCase().includes(query)),
    );
    if (!items.length) continue;
    visible += items.length;

    const section = document.createElement("section");
    section.className = "group";
    const head = document.createElement("div");
    head.className = "group-head";
    const label = document.createElement("span");
    label.textContent = group.label;
    const count = document.createElement("em");
    count.textContent = String(items.length);
    head.append(label, count);
    section.append(head);

    for (const item of items) {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "exp-card";
      card.dataset.id = item.id;
      if (state.selected === item.id) card.classList.add("active");
      card.title = `${item.id} · ${item.group_label}`;

      const row = document.createElement("div");
      row.className = "exp-row";
      const name = document.createElement("span");
      name.className = "exp-name";
      name.textContent = pretty(item.display || item.id);
      const badge = document.createElement("span");
      badge.className = `badge ${item.is_mock ? "mock" : "real"}`;
      badge.textContent = item.is_mock ? "演示" : item.snapshot ? "历史快照" : "记录";
      row.append(name, badge);

      const meta = document.createElement("div");
      meta.className = "exp-meta";
      for (const profile of item.profiles) {
        const chip = document.createElement("span");
        chip.className = "badge profile";
        chip.textContent = profile;
        meta.append(chip);
      }
      if (item.selection) {
        const reco = document.createElement("span");
        reco.className = "exp-reco";
        reco.textContent = `→ ${item.selection}`;
        meta.append(reco);
      }
      card.append(row, meta);
      card.addEventListener("click", () => selectExperiment(item.id));
      section.append(card);
    }
    els.groups.append(section);
  }

  if (!visible) {
    const none = document.createElement("p");
    none.className = "sidebar-empty";
    none.textContent = "没有匹配的实验";
    els.groups.append(none);
  }
  els.count.textContent = `${state.catalog.count} 个实验`;
}

function setActive(id) {
  for (const card of els.groups.querySelectorAll(".exp-card")) {
    card.classList.toggle("active", card.dataset.id === id);
  }
}

async function selectExperiment(id, force = false) {
  if (state.busy) return;
  const item = state.catalog.experiments.find((entry) => entry.id === id);
  if (!item) return;
  state.selected = id;
  setActive(id);
  const activeCard = [...els.groups.querySelectorAll(".exp-card")].find((card) => card.dataset.id === id);
  if (activeCard) activeCard.scrollIntoView({ block: "nearest" });
  els.title.textContent = pretty(item.display || item.id);
  els.subtitle.textContent = "正在校验报告…";
  els.chips.replaceChildren();
  clearError();
  els.empty.hidden = true;
  els.frame.hidden = true;
  els.loading.hidden = false;
  setBusy(true);
  setStatus(force ? `正在重新生成 ${pretty(id)}…` : `正在读取 ${pretty(id)}…`);

  try {
    const result = await api().report(id, Boolean(force));
    if (!result || !result.ok) {
      showError(result && result.error ? result.error : "报告生成失败");
      return;
    }
    updateHeader(result.item || item);
    els.frame.onload = () => {
      els.loading.hidden = true;
      setBusy(false);
    };
    els.frame.srcdoc = result.html;
    els.frame.hidden = false;
    const mode = result.generated ? "已生成" : "已缓存";
    const kb = Math.round((result.bytes || result.html.length) / 1024);
    setStatus(`${mode} · ${kb} KB · ${pretty(id)}`);
    setBusy(false);
  } catch (error) {
    showError(error && error.message ? error.message : String(error));
  }
}

async function refreshCatalog() {
  if (!api() || state.busy) return;
  try {
    await checkEnvironment();
    state.catalog = await api().refresh();
    renderCatalog();
    const selected = state.selected && state.catalog.experiments.find((item) => item.id === state.selected);
    if (selected) {
      await selectExperiment(selected.id);
    } else if (state.selected) {
      state.selected = null;
      els.title.textContent = "请选择有效实验";
      els.subtitle.textContent = "原记录已移除或校验失败，请重新选择";
      els.chips.replaceChildren();
      els.frame.hidden = true;
      els.empty.hidden = false;
      setBusy(false);
    }
    setStatus(`已刷新 · ${state.catalog.count} 个实验`);
    toast(`实验列表已刷新（${state.catalog.count}）`);
  } catch (error) {
    toast(`刷新失败：${error.message || error}`, true);
  }
}

async function boot() {
  if (state.booted) return;
  state.booted = true;
  try {
    state.catalog = await api().catalog();
    renderCatalog();
    setStatus(`已连接本地工作台 · ${state.catalog.count} 个实验`);
    setBusy(false);
    await loadBenchmarks();
    const environmentCheck = checkEnvironment();
    if (state.catalog.portable) {
      setStatus(`历史快照模式 · ${state.catalog.count} 个结果`);
    }
    const first = state.catalog.experiments.find((item) => item.id === state.catalog.initial_selection) || state.catalog.experiments.find((item) => item.id === "dot_i32") || state.catalog.experiments[0];
    if (first) await selectExperiment(first.id);
    await environmentCheck;
  } catch (error) {
    setStatus("本地 API 连接失败");
    showError(error && error.message ? error.message : String(error));
  }
}

function previewMode() {
  const ids = [
    ["dot_i32", "m2", "M2 原 12 程序"],
    ["sum_u32", "m2", "M2 原 12 程序"],
    ["base58", "eval-02", "EVAL-02 外部来源"],
    ["crc32", "eval-02", "EVAL-02 外部来源"],
    ["siphash", "eval-02", "EVAL-02 外部来源"],
  ];
  state.catalog = {
    count: ids.length,
    groups: [
      { key: "m2", label: "M2 原 12 程序", count: 2 },
      { key: "eval-02", label: "EVAL-02 外部来源", count: 3 },
    ],
    experiments: ids.map(([id, group, group_label]) => ({
      id, group, group_label, profiles: ["O0", "O2", "Os"], statuses: { O0: "passed", O2: "passed", Os: "passed" },
      selection: "Os", attribution_count: 2, is_mock: true,
    })),
  };
  state.booted = true;
  renderCatalog();
  updateHeader(state.catalog.experiments[0]);
  state.selected = "dot_i32";
  els.empty.hidden = true;
  els.frame.hidden = false;
  els.frame.srcdoc = `<!doctype html><html><body style="font-family:Segoe UI,sans-serif;padding:30px;color:#334155"><h1 style="font-size:20px">预览模式</h1><p>桌面版会在这里内嵌真实报告。此页面仅用于检查外壳布局。</p></body></html>`;
  setStatus("预览模式 · 启动桌面版以加载真实报告");
  setBusy(false);
}

function bind() {
  els.search.addEventListener("input", () => {
    state.filter = els.search.value;
    renderCatalog();
  });
  els.search.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      els.search.value = "";
      state.filter = "";
      renderCatalog();
      els.search.blur();
    }
  });
  window.addEventListener("keydown", (event) => {
    if (event.key === "/" && document.activeElement !== els.search) {
      event.preventDefault();
      els.search.focus();
    }
    if (event.key === "Escape" && !els.helpModal.hidden) {
      closeHelp();
    }
    if (event.key === "Escape" && !els.runModal.hidden) {
      closeRunModal();
    }
  });
  for (const button of els.filters.querySelectorAll(".filter")) {
    button.addEventListener("click", () => {
      state.filterGroup = button.dataset.group;
      renderCatalog();
    });
  }
  els.refresh.addEventListener("click", refreshCatalog);
  els.environmentRetry.addEventListener("click", checkEnvironment);
  els.openFolder.addEventListener("click", openLocalFolder);
  els.emptyOpenFolder.addEventListener("click", openLocalFolder);
  els.help.addEventListener("click", openHelp);
  els.helpClose.addEventListener("click", closeHelp);
  els.helpOk.addEventListener("click", closeHelp);
  els.runOpen.addEventListener("click", openRunModal);
  els.runClose.addEventListener("click", closeRunModal);
  els.runStart.addEventListener("click", startRun);
  els.runCancel.addEventListener("click", cancelRun);
  els.regenerate.addEventListener("click", () => state.selected && selectExperiment(state.selected, true));
  els.openBrowser.addEventListener("click", async () => {
    if (!state.selected) return;
    const result = await api().open_in_browser(state.selected);
    if (result && result.ok) toast("已在浏览器打开");
    else toast(`打开失败：${result && result.error ? result.error : "未知错误"}`, true);
  });
  els.reveal.addEventListener("click", async () => {
    if (!state.selected) return;
    const result = await api().reveal(state.selected);
    if (result && result.ok) toast("已打开报告目录");
    else toast(`打开失败：${result && result.error ? result.error : "未知错误"}`, true);
  });
  els.openProject.addEventListener("click", async () => {
    const result = await api().open_project();
    if (result && result.ok) toast("已打开项目目录");
    else toast(`打开失败：${result && result.error ? result.error : "未知错误"}`, true);
  });
  $("retry").addEventListener("click", () => state.selected && selectExperiment(state.selected));
}

document.addEventListener("DOMContentLoaded", () => {
  bind();
  if (window.pywebview) boot();
  else if (new URLSearchParams(location.search).has("preview")) previewMode();
  else setTimeout(() => {
    if (!state.booted) {
      setStatus("等待本地 API…");
      showError("本地 API 还没有准备好。请从桌面启动器打开，或确认 pywebview 已启动。");
    }
  }, 2500);
});

window.addEventListener("pywebviewready", boot);
