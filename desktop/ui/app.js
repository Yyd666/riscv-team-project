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
  reportRequest: 0,
};

const els = {
  groups: $("groups"),
  filters: $("filters"),
  search: $("search"),
  empty: $("empty"),
  emptyOverview: $("empty-overview"),
  overviewPanel: $("overview-panel"),
  overviewBtn: $("overview-btn"),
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
  envDot: $("env-dot"),
  envLabel: $("env-label"),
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
  els.runOpen.title = ready
    ? "调用真实 RISC-V GCC + QEMU 运行实验"
    : (state.environmentChecking ? "正在检测运行环境…" : "请检查或重试运行环境");
  els.environmentRetry.disabled = !api() || state.environmentChecking || state.runBusy;
}

async function checkEnvironment() {
  if (!api() || state.environmentChecking || state.runBusy) return;
  state.environmentChecking = true;
  els.envDot.classList.add("offline");
  els.envLabel.textContent = "正在检测环境…";
  els.environmentStatus.textContent = "WSL2 首次启动最多等待 30 秒，不影响浏览已有报告";
  updateRunAvailability();
  try {
    const env = await api().environment();
    if (!env || typeof env !== "object" || typeof env.run_ready !== "boolean") {
      throw new Error("环境检查未返回有效状态");
    }
    state.environment = env;
    els.envDot.classList.toggle("offline", !env.run_ready);
    els.envLabel.textContent = env.run_ready
      ? `${env.backend === "wsl" ? "WSL2" : "Linux"} 已就绪`
      : "仅浏览模式";
    els.environmentStatus.textContent = env.run_ready
      ? `运行环境就绪 · ${env.backend === "wsl" ? `WSL2 ${env.distro}` : "Linux"} · 可运行登记样例`
      : `${env.message || "执行环境不可用"} 可点击“重试环境”。`;
  } catch (error) {
    state.environment = { run_ready: false };
    els.envDot.classList.add("offline");
    els.envLabel.textContent = "仅浏览模式";
    els.environmentStatus.textContent = `环境检查失败：${error.message || String(error)}；请点击“重试环境”。`;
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
      option.textContent = item.name ? `${item.id} · ${item.name}` : `${item.id}（${item.family || item.split}）`;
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
    if (result.added && result.added > 1) {
      toast(`已导入 ${result.added} 份实验，当前打开最新：${result.item.display}`);
    } else {
      toast(`已分析：${result.item.display}`);
    }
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
  els.overviewPanel.hidden = true;
  els.overviewBtn.classList.remove("active");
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

const STATUS_LABELS = {
  passed: "通过",
  compile_error: "编译失败",
  runtime_error: "运行失败",
  wrong_answer: "输出不符",
  timeout: "超时",
  output_limit: "输出超限",
  analysis_error: "分析失败",
};

function renderChips(item) {
  els.chips.replaceChildren();
  const chips = [];
  if (item.selection) chips.push([`推荐 ${item.selection}`, "accent"]);
  if (item.cases_total) chips.push([`用例执行 ${item.cases_passed}/${item.cases_total}`, item.cases_passed === item.cases_total && item.configurations_passed === item.configurations_total ? "accent" : ""]);
  if (item.configurations_total) chips.push([`配置 ${item.configurations_passed}/${item.configurations_total}`, ""]);
  if (Number.isFinite(item.text_section_bytes)) chips.push([`.text ${formatBytes(item.text_section_bytes)} B`, ""]);
  if (item.attribution_count) chips.push([`${item.attribution_count} 份归因解释`, ""]);
  if (item.is_mock) chips.push(["合成数据", "warn"]);
  if (item.snapshot) chips.push(["历史快照 · 当前证据未重验", "warn"]);
  for (const [label, kind] of chips) {
    const chip = document.createElement("span");
    chip.className = "chip" + (kind ? ` ${kind}` : "");
    chip.textContent = label;
    els.chips.append(chip);
  }
}

function updateHeader(item) {
  els.kicker.textContent = item.group_label;
  els.title.textContent = pretty(item.display || item.id);
  const status = Object.entries(item.statuses || {})
    .map(([profile, value]) => `${profile} ${STATUS_LABELS[value] || value}`)
    .join(" · ");
  const execNote = item.cases_total ? `共执行 ${item.cases_executed} 次` : "";
  const scope = item.snapshot
    ? "历史快照（当前原始 ELF 未重验）"
    : "本次读取已核验 · 完整原始 ELF 证据可点右上角「浏览器」";
  els.subtitle.textContent = [status || "无配置状态", execNote, scope].filter(Boolean).join(" · ");
  renderChips(item);
}

const GROUP_SCOPE_NOTES = {
  m2: "开发与留出 12 程序家族（MIT）· 独立批次统计",
  "eval-02": "外部开源程序补充验证 · 不计入原 12 程序分母",
  desktop: "多次桌面运行 · 仅逐项展示，不合并统计",
  local: "本地导入记录 · 批次与来源未确认，仅逐项展示",
};

function canSummarizeGroup(group, items) {
  if (!["m2", "eval-02"].includes(group.key) || !items.length) return false;
  if (items.some(item => item.is_mock !== false || ![true, false].includes(item.snapshot))) return false;
  for (const field of ["corpus_version", "baseline_version", "baseline_config_sha256", "snapshot"]) {
    const values = new Set(items.map(item => item[field]));
    if (values.size !== 1 || items.some(item => item[field] == null || item[field] === "")) return false;
  }
  return items.every(item => item.profiles?.length === 3 && ["O0", "O2", "Os"].every(p => item.profiles.includes(p)));
}

function summarizeGroup(items) {
  const recos = { O0: 0, O2: 0, Os: 0, none: 0 };
  let configsPassed = 0;
  let configsTotal = 0;
  let casesPassed = 0;
  let casesTotal = 0;
  let allPassedPrograms = 0;
  const deltas = [];
  for (const item of items) {
    if (item.selection && recos[item.selection] !== undefined) recos[item.selection] += 1;
    else recos.none += 1;
    configsPassed += item.configurations_passed || 0;
    configsTotal += item.configurations_total || 0;
    casesPassed += item.cases_passed || 0;
    casesTotal += item.cases_total || 0;
    if (item.configurations_total && item.configurations_passed === item.configurations_total) {
      allPassedPrograms += 1;
    }
    if (Number.isFinite(item.compare_delta)) deltas.push(item.compare_delta);
  }
  const avgDelta = deltas.length
    ? Math.round(deltas.reduce((sum, v) => sum + v, 0) / deltas.length)
    : null;
  return { recos, configsPassed, configsTotal, casesPassed, casesTotal, allPassedPrograms, deltasCount: deltas.length, avgDelta };
}

function makeEl(tag, textValue = "", className = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (textValue !== "") node.textContent = textValue;
  return node;
}

function formatSignedBytes(value) {
  if (!Number.isFinite(value)) return "—";
  const prefix = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${prefix}${formatBytes(Math.abs(value))} B`;
}

function showOverview() {
  if (!state.catalog) return;
  state.reportRequest += 1;
  els.frame.onload = null;
  state.selected = null;
  setActive("");
  setBusy(false);
  clearError();
  els.loading.hidden = true;
  els.empty.hidden = true;
  els.frame.hidden = true;
  els.overviewPanel.hidden = false;
  els.overviewBtn.classList.add("active");
  els.kicker.textContent = "批次总览 · 来源隔离";
  els.title.textContent = "按来源隔离的实验总览";
  els.subtitle.textContent = "各语料来源单独统计分母；点击任意程序行即可打开 R001 / R002 详细归因报告。";
  els.chips.replaceChildren();
  const root = els.overviewPanel;
  root.replaceChildren();

  const banner = makeEl(
    "div",
    "推荐依据静态链接完整 .text 字节数。仅对登记批次内同一版本、同为实测声明且记录类型一致的三档结果单独汇总；本地导入和桌面运行逐项展示，不合并通过率或平均体积差额。历史快照不代表当前证据已重验。",
    "overview-banner",
  );
  root.append(banner);

  let renderedGroups = 0;
  for (const group of state.catalog.groups) {
    const items = state.catalog.experiments.filter((entry) => entry.group === group.key);
    if (!items.length) continue;
    renderedGroups += 1;
    const summary = canSummarizeGroup(group, items) ? summarizeGroup(items) : null;
    const card = makeEl("section", "", `overview-group overview-group-${group.key}`);
    const head = makeEl("div", "", "overview-group-head");
    head.append(
      makeEl("h3", `${group.label}（${items.length}）`),
      makeEl("span", GROUP_SCOPE_NOTES[group.key] || "已校验实验记录", "overview-scope"),
    );
    card.append(head);

    if (summary) {
      const kpis = makeEl("div", "", "overview-kpis");
      const recoSummary = [`Os ${summary.recos.Os}`, `O2 ${summary.recos.O2}`, `O0 ${summary.recos.O0}`];
      if (summary.recos.none) recoSummary.push(`无推荐 ${summary.recos.none}`);
      const kpiRows = [
        ["记录内配置全通过", `${summary.allPassedPrograms} / ${items.length}`],
        ["配置 / 用例通过", `${summary.configsPassed}/${summary.configsTotal} · ${summary.casesPassed}/${summary.casesTotal}`],
        ["推荐档位分布", recoSummary.join(" · ")],
        [
          `相对 O2 平均 .text 差额（${summary.deltasCount} 项）`,
          summary.avgDelta === null ? "—" : formatSignedBytes(summary.avgDelta),
        ],
      ];
      for (const [label, value] of kpiRows) {
        const box = makeEl("div", "", "overview-kpi");
        box.append(makeEl("span", label), makeEl("strong", value));
        kpis.append(box);
      }
      card.append(kpis);
    } else {
      card.append(makeEl("p", "本组不计算汇总：来源或批次未确认、存在演示数据，或版本/记录类型/配置集合不一致。以下数据仅表示各记录自身的校验结果。", "overview-scope"));
    }

    const wrap = makeEl("div", "", "overview-table-wrap");
    const table = makeEl("table", "", "overview-table");
    const thead = document.createElement("thead");
    const hrow = document.createElement("tr");
    for (const [col, cls] of [["程序", ""], ["来源 / 语料版本", ""], ["配置状态", ""], ["推荐", ""], [".text", "num"], ["相对 O2", "num"], ["归因", "num"], ["", "num"]]) {
      hrow.append(makeEl("th", col, cls));
    }
    thead.append(hrow);
    table.append(thead);
    const tbody = document.createElement("tbody");
    for (const item of items) {
      const tr = makeEl("tr", "", "overview-row");
      tr.append(makeEl("td", pretty(item.display || item.id)));
      const sourceLabel = item.is_mock ? "合成演示" : item.snapshot ? "历史快照" : "记录校验";
      const sourceTd = document.createElement("td");
      sourceTd.append(makeEl("span", sourceLabel, `tag ${item.is_mock || item.snapshot ? "warn" : "good"}`));
      sourceTd.append(makeEl("div", `语料 ${item.corpus_version || "未知"}`, "overview-scope"));
      tr.append(sourceTd);

      const statusTd = makeEl("td", "", "status-cell");
      const profiles = item.profiles || [];
      if (!profiles.length) {
        statusTd.textContent = "—";
      } else {
        for (const p of profiles) {
          const ok = item.statuses && item.statuses[p] === "passed";
          statusTd.append(makeEl("span", `${p} ${ok ? "✓" : "✗"}`, `mini-pill ${ok ? "ok" : "fail"}`));
        }
      }
      tr.append(statusTd);
      const recoTd = document.createElement("td");
      recoTd.append(makeEl("span", item.selection || "无推荐", `tag ${item.selection ? "good" : "bad"}`));
      tr.append(recoTd);
      tr.append(makeEl("td", Number.isFinite(item.text_section_bytes) ? `${formatBytes(item.text_section_bytes)} B` : "—", "num"));
      const deltaTd = makeEl(
        "td",
        formatSignedBytes(item.compare_delta),
        `num ${item.compare_delta < 0 ? "delta-good" : item.compare_delta > 0 ? "delta-warn" : ""}`.trim(),
      );
      tr.append(deltaTd);
      tr.append(makeEl("td", `${item.attribution_count || 0} 份`, "num"));
      tr.append(makeEl("td", "查看 →", "num row-open"));
      tr.addEventListener("click", () => selectExperiment(item.id));
      tbody.append(tr);
    }
    table.append(tbody);
    wrap.append(table);
    card.append(wrap);
    root.append(card);
  }
  if (!renderedGroups) {
    root.append(makeEl("p", "当前暂无可汇总的实验记录。请先点击“打开本地文件夹分析”或“运行”。", "sidebar-empty"));
  }
  setStatus(`批次总览 · ${state.catalog.count} 个实验`);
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
        const passed = item.statuses && item.statuses[profile] === "passed";
        chip.className = `badge profile${item.selection === profile ? " win" : ""}${!passed ? " fail" : ""}`;
        chip.textContent = profile;
        meta.append(chip);
      }
      if (item.selection) {
        const reco = document.createElement("span");
        reco.className = "exp-reco";
        reco.textContent = `→ ${item.selection}`;
        meta.append(reco);
      } else {
        const reco = document.createElement("span");
        reco.className = "exp-reco none";
        reco.textContent = "无推荐";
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
  els.count.textContent = (query || state.filterGroup !== "all")
    ? `显示 ${visible} / ${state.catalog.count} 个实验`
    : `${state.catalog.count} 个实验`;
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
  const request = ++state.reportRequest;
  els.frame.onload = null;
  state.selected = id;
  setActive(id);
  const activeCard = [...els.groups.querySelectorAll(".exp-card")].find((card) => card.dataset.id === id);
  if (activeCard) activeCard.scrollIntoView({ block: "nearest" });
  els.title.textContent = pretty(item.display || item.id);
  els.subtitle.textContent = "正在校验报告…";
  els.chips.replaceChildren();
  clearError();
  els.empty.hidden = true;
  els.overviewPanel.hidden = true;
  els.overviewBtn.classList.remove("active");
  els.frame.hidden = true;
  els.loading.hidden = false;
  setBusy(true);
  setStatus(force ? `正在重新生成 ${pretty(id)}…` : `正在读取 ${pretty(id)}…`);

  try {
    const result = await api().report(id, Boolean(force));
    if (request !== state.reportRequest || state.selected !== id) return;
    if (!result || !result.ok) {
      showError(result && result.error ? result.error : "报告生成失败");
      return;
    }
    updateHeader(result.item || item);
    els.frame.onload = () => {
      if (request !== state.reportRequest || state.selected !== id) return;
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
    if (request !== state.reportRequest || state.selected !== id) return;
    showError(error && error.message ? error.message : String(error));
  }
}

async function refreshCatalog() {
  if (!api() || state.busy) return;
  try {
    const environmentCheck = checkEnvironment();
    state.catalog = await api().refresh();
    renderCatalog();
    els.overviewBtn.disabled = !state.catalog.experiments.length;
    els.emptyOverview.hidden = !state.catalog.experiments.length;
    const selected = state.selected && state.catalog.experiments.find((item) => item.id === state.selected);
    if (selected) {
      await selectExperiment(selected.id);
    } else if (!els.overviewPanel.hidden) {
      showOverview();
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
    await environmentCheck;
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
    els.overviewBtn.disabled = !state.catalog.experiments.length;
    els.emptyOverview.hidden = !state.catalog.experiments.length;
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
  els.overviewBtn.addEventListener("click", showOverview);
  els.emptyOverview.addEventListener("click", showOverview);
  els.environmentRetry.addEventListener("click", checkEnvironment);
  els.openFolder.addEventListener("click", openLocalFolder);
  els.emptyOpenFolder.addEventListener("click", openLocalFolder);
  els.help.addEventListener("click", openHelp);
  els.helpClose.addEventListener("click", closeHelp);
  els.helpOk.addEventListener("click", closeHelp);
  els.helpModal.addEventListener("click", (event) => { if (event.target === els.helpModal) closeHelp(); });
  els.runOpen.addEventListener("click", openRunModal);
  els.runClose.addEventListener("click", closeRunModal);
  els.runModal.addEventListener("click", (event) => { if (event.target === els.runModal) closeRunModal(); });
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
