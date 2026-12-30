const isCase = /^\/(?:cases|runs)\/[^/]+\//.test(location.pathname);
let player, lastSignature;
const nav = $("navigation"),
  links = [...nav.querySelectorAll("a")];
function sectionHighlight() {
  const bottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2;
  const top = document.querySelector(".topbar").getBoundingClientRect().bottom + 40;
  const active =
    (bottom ? links.at(-1) : links.findLast((a) => $(a.hash.slice(1)).getBoundingClientRect().top <= top)) ||
    links[0];
  if (active.hasAttribute("aria-current")) return;
  for (const link of links) link.removeAttribute("aria-current");
  active.setAttribute("aria-current", "location");
  fitTabs(nav, active);
}
window.addEventListener("scroll", sectionHighlight, { passive: true });
window.addEventListener("resize", sectionHighlight);
function paging(r) {
  let keys = r.siblings,
    url = "/?suite=" + encodeURIComponent(r.suite);
  try {
    const stored = JSON.parse(sessionStorage.getItem("roz-list-" + r.suite));
    if (
      stored?.list?.includes(r.key) &&
      stored.url.startsWith("/?") &&
      stored.list.every((k) => keys.includes(k))
    ) {
      keys = stored.list;
      url = stored.url;
    }
  } catch {}
  const index = keys.indexOf(r.key);
  $("batch-link").hidden = false;
  $("batch-link").href = url + "#case-" + r.key;
  document.querySelector(".brand").href = url;
  $("paging").hidden = index < 0;
  $("case-number").textContent = index + 1 + " / " + keys.length;
  for (const [name, key] of [
    ["previous-case", keys[index - 1]],
    ["next-case", keys[index + 1]],
  ]) {
    if (key) $(name).href = "/cases/" + encodeURIComponent(key) + "/";
    else $(name).setAttribute("aria-disabled", "true");
  }
}

function header(state, terminal, replay, activity, usage, model) {
  const result = state.outcome;
  const title =
    replay.label ||
    replay.instruction ||
    state.instruction ||
    result?.instruction ||
    result?.task ||
    "本地任务";
  const instruction = replay.instruction || state.instruction || result?.instruction;
  const backend = labels[replay.suite] || result?.backend || state.backend;
  const modelName = replay.model || activity.model || state.model_versions?.["codex-cli"];
  const identity = $("identity");
  const name = [
    backend,
    replay.number ? "#" + replay.number : null,
    replay.case || result?.task || state.run_id,
  ].filter(Boolean);
  document.title = title + " · Roz";
  identity.replaceChildren(node("b", name.join(" · ")));
  if (replay.started != null || replay.ended != null) {
    const range = node("span", fmt.range(replay));
    range.title = "评测时间（上海时间）";
    range.prepend(icon("calendar"));
    identity.append(range);
  } else if (state.created != null) identity.append(node("span", fmt.date(state.created) + " 开始"));
  if (modelName) identity.append(node("span", modelName));
  $("task-title").textContent = title;
  $("terminal").replaceChildren(verdict(terminal.available ? terminal.status : null));
  $("review").hidden = typeof replay.review !== "boolean";
  $("review").textContent = replay.review ? "人工复核成功" : "人工复核失败";
  $("instruction").hidden = !instruction || instruction === title;
  $("instruction").textContent = instruction || "";
  if (instruction?.length > 155) {
    const panel = node("details");
    panel.append(node("summary", "查看完整任务指令"), node("p", instruction));
    $("instruction").replaceChildren(panel);
  }
  const budget = policyCounts(model, state, replay, activity);
  const programsOnly = model.session && !state.has_policy_log && !result;
  const metric = (id, label, value, limit, hint) => {
    const el = $(id);
    el.parentElement.title = hint;
    el.textContent = Number.isFinite(value) ? value.toLocaleString("en-US") : "—";
    const known = Number.isFinite(limit);
    $(id + "-label").lastChild.textContent = label + (known ? "预算" : "");
    if (known) el.append(node("small", " / " + limit.toLocaleString("en-US")));
  };
  const steps = result?.steps ?? state.budget?.actions_used;
  metric(
    "actions",
    "动作步",
    steps,
    budget.steps,
    "控制器执行的动作步数。一次操作可能消耗多个动作步。" +
      (Number.isFinite(state.budget?.actions_confirmed)
        ? " 已确认 " +
          state.budget.actions_confirmed +
          " 步，待确认 " +
          state.budget.actions_unconfirmed +
          " 步。"
        : ""),
  );
  $("requests").parentElement.hidden = programsOnly;
  if (programsOnly) {
    metric(
      "operations",
      "程序提交",
      state.budget.programs_used,
      state.limits.programs,
      "本地会话按提交的程序段计数。",
    );
  } else {
    metric(
      "requests",
      "请求次数",
      budget.requests,
      budget.calls,
      "每次向 Roz 提交请求计一次，含宿主首帧、计划和结束。一个程序只计一次请求。",
    );
    metric(
      "operations",
      "操作次数",
      budget.operations,
      budget.calls,
      "实际交给控制器的操作数。批量查询和程序按内部调用次数计，提交计划不消耗操作次数。",
    );
  }
  if (result) {
    const config = {
      benchmark: backend,
      task: result.task,
      seed: result.seed,
      layout: result.layout,
      model: modelName,
      reasoning_effort: activity.effort,
      max_steps: budget.steps,
      max_requests: budget.calls,
      max_operations: budget.calls,
    };
    $("config").href = URL.createObjectURL(
      new Blob([JSON.stringify(config, null, 2)], { type: "application/json" }),
    );
    $("config").title = "查看运行记录中可用的配置字段";
  }
  const spent =
    replay.wall_s ??
    result?.wall_s ??
    state.host_supervision?.wall_s ??
    state.limits?.seconds - state.budget?.seconds_remaining;
  const total =
    replay.tokens ??
    activity.tokens ??
    (Number.isFinite(usage.input_tokens) && Number.isFinite(usage.output_tokens)
      ? usage.input_tokens + usage.output_tokens
      : null);
  const price = replay.usd ?? activity.usd ?? usage.total_model_cost_usd;
  $("time").textContent =
    Number.isFinite(spent) && spent >= 60
      ? Math.floor(Math.round(spent) / 60) + " 分 " + (Math.round(spent) % 60) + " 秒"
      : fmt.seconds(spent);
  $("time").parentElement.title = "评测耗时 " + fmt.precise(spent);
  $("tokens").textContent = fmt.tokens(total);
  const parts = activity.usage || [];
  const sum = (field) => parts.reduce((n, u) => n + u[field], 0);
  $("tokens").parentElement.title =
    parts.length && sum("tokens") === total
      ? tokenHint({ input: sum("input"), output: sum("output"), cached: sum("cached"), tokens: total })
      : Number.isFinite(total)
        ? total.toLocaleString("en-US") + " Tokens"
        : "未提供完整用量";
  $("cost").textContent = fmt.usd(price);
  $("cost").parentElement.title = Number.isFinite(price)
    ? "等效 API 费用（美元），不代表实际扣款"
    : "未提供完整费用";
  return instruction || title;
}

async function readApi(name) {
  const response = await fetch("api/" + name, { cache: "no-store" });
  if (!response.ok) throw Error("无法读取 " + name + "，请核对本次运行记录。");
  return response.json();
}

async function update() {
  const [state, terminal, replay] = await Promise.all([
    readApi("state"),
    readApi("terminal"),
    isCase ? readApi("replay") : {},
  ]);
  const native = !!state.outcome;
  const done = terminal.available || state.host_supervision?.termination_confirmed;
  let warning = "";
  const readRequests = async () => {
    if (native) return readApi("requests");
    if (!state.has_policy_log || !terminal.available) return [];
    try {
      return await readApi("requests");
    } catch {
      warning = "未能读取请求记录，以下仅展示已保存的会话事件。";
      return [];
    }
  };
  const [events, costs, requests] = await Promise.all([
    native ? [] : readApi("events"),
    native ? {} : readApi("costs"),
    readRequests(),
  ]);
  const activity = sessionActivity(events, requests, { ...state.activity, ...replay.activity });
  const model = requests.length
    ? policyTimeline(requests, events, replay, state)
    : sessionTimeline(
        state,
        buildTimeline(branchEvents(events, state.branch), state),
        replayFrames(events, state.branch, false),
      );
  if (
    requests.length &&
    !activity.usage?.length &&
    Number.isFinite(costs.model?.input_tokens) &&
    Number.isFinite(costs.model?.output_tokens)
  ) {
    activity.tokens = costs.model.input_tokens + costs.model.output_tokens;
  }
  const instruction = header(state, terminal, replay, activity, costs.model || {}, model);
  const signature = [events.at(-1)?.id, state.branch, requests.length, terminal.status].join("/");
  if (signature !== lastSignature) {
    if (replay.siblings) paging(replay);
    const internals = events.some((e) => e.kind === "tool_started");
    toolChart(toolStatistics(internals ? events : model.calls || []), internals);
    const ledger = usageByRequest(activity);
    $("usage-note").textContent = usageNote(ledger);
    $("usage-note").hidden = model.session || !$("usage-note").textContent;
    const journal = journalView(recordRows(model, events, activity, instruction, terminal, ledger), (i) =>
      player.go(i),
    );
    player = playbackView(model, replay, state, replay.label || instruction, journal, player);
    if (lastSignature == null && links.some((a) => a.hash === location.hash))
      $(location.hash.slice(1)).scrollIntoView();
    lastSignature = signature;
    sectionHighlight();
  }
  $("error").textContent = warning;
  if (!done) setTimeout(refresh, 2500);
}

async function refresh() {
  try {
    await update();
  } catch (error) {
    $("error").textContent = error.message;
    if (!isCase) setTimeout(refresh, 5000);
  }
}
refresh();
