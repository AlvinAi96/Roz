// 同一条请求可以没有操作，也可以产生多次调用。仅展示每次操作自己返回的画面。
function requestTimeline(requests) {
  const items = [], calls = [], issues = [], rows = [];
  for (const request of requests) {
    const first = items.length;
    const operations = request.operations;
    for (const op of operations) {
      const args = op.submitted;
      const tool = typeof args?.op === "string" ? args.op
        : Object.keys(args || {}).join(" + ") || request.command;
      const reply = op.receipt;
      const status = reply?.feedback?.status || reply?.status;
      const issue = !reply ? "缺少回执"
        : !op.ok || status === "FAIL" || reply.accepted === false ? "执行未通过"
        : status === "partial" ? "部分执行"
        : status === "UNKNOWN" ? "结果未知" : "";
      if (issue) issues.push({ at: items.length, issue, tool });
      items.push({ request, op, first, tool, issue });
      calls.push({ kind: "tool_started", tool });
      if (reply) calls.push({
        kind: op.ok ? "tool_finished" : "tool_failed", tool, duration_s: op.seconds,
      });
    }
    if (!operations.length) items.push({ request, first });
    rows.push({ request, first, label: request.payload.goal || items[first].tool || request.command });
  }
  return { items, calls, issues, rows };
}

async function requestView(outcome) {
  const response = await fetch("api/requests");
  if (!response.ok) throw Error("无法读取本回合的请求与回执，请检查 policy-events.jsonl。");
  const { items, calls, issues, rows } = requestTimeline(await response.json());
  const commandNames = {
    observe: "观测", plan: "计划", tool: "工具", batch: "批量查询", execute: "程序", finish: "结束",
  };
  const button = (label, select, style = "quiet") => {
    const b = node("button", label, style);
    b.type = "button";
    b.onclick = select;
    return b;
  };
  const detail = (label, value) => {
    const d = node("details");
    d.append(node("summary", label), node("pre", JSON.stringify(value, null, 2)));
    return d;
  };

  document.body.classList.add("request-mode");
  $("error").textContent = "";
  $("identity").textContent = [
    outcome.backend, outcome.task,
    Number.isInteger(outcome.seed) ? "初态 " + outcome.seed : "",
    Number.isInteger(outcome.layout) ? "布局 " + outcome.layout : "",
  ].filter(Boolean).join(" · ");
  $("task-title").textContent = outcome.instruction || outcome.task?.replaceAll("_", " ") || "任务回放";
  $("terminal-label").textContent = "回合判定";
  $("terminal").textContent = outcome.status === "PASS" ? "任务通过"
    : outcome.status === "FAIL" ? "任务未通过" : "未确认";
  $("terminal").className = outcome.status;
  $("terminal-note").textContent = [outcome.status, Number.isFinite(outcome.score)
    ? "得分 " + outcome.score : "取自运行记录"].join(" · ");
  const stat = (id, label, value, note) => {
    const el = $(id);
    el.previousElementSibling.textContent = label;
    el.textContent = value ?? "—";
    el.nextElementSibling.textContent = note;
  };
  stat("actions", "控制步", outcome.steps, "回合记录的实际步数");
  stat("programs", "请求", rows.length, "包含宿主发起的首帧观测");
  const elapsed = outcome.wall_s ?? outcome.session_s;
  stat("time", outcome.wall_s == null ? "会话耗时" : "运行耗时",
    Number.isFinite(elapsed) ? elapsed.toFixed(1) + " 秒" : null,
    outcome.wall_s == null ? "按会话预算计时" : "来自回合记录，含模型等待");
  stat("branch", "操作", items.filter(i => i.op).length, "一次请求可调用多个工具");
  $("advanced").hidden = true;
  document.querySelector("footer").hidden = true;
  document.querySelector("#tool-stats details").hidden = true;
  toolTable(calls);
  $("stage-title").textContent = "请求与操作";
  $("stage-title").nextElementSibling.textContent = "选择请求，再逐项查看调用参数和回执。";
  $("playback-title").textContent = "操作返回的画面";
  $("diagnostics").querySelector("p").textContent = issues.length
    ? "点击记录定位操作。单次操作的状态与整题判定分别记录。"
    : "回执中没有明确标出失败、部分执行或未知的操作。";
  $("issues").className = "inline-links";
  $("issues").replaceChildren(...issues.map(({ at, issue, tool }) =>
    button("#" + items[at].op.operation + " · " + tool + " · " + issue, () => {
      select(at);
      $("replay").scrollIntoView({ block: "start" });
    })));
  $("how-to-read").querySelector("dl").replaceChildren(
    node("dt", "请求、操作与控制步"),
    node("dd", "一段程序可调用多个工具。观察和查询可以不移动机器人，一次移动也可以执行多个控制步。"),
    node("dt", "画面和回执"),
    node("dd", "按操作顺序切换画面。多张图按回执原顺序排列，未返回图片时不补用上一帧。播放速度与仿真实际耗时无关。"),
  );

  const list = $("stage-list"), slider = $("scrubber");
  let position = 0, camera = 0, timer = null;
  const buttons = rows.map(({ request, first, label }) => {
    const b = button("", () => select(first), "stage-button");
    b.title = label;
    b.append(node("span", request.request, "stage-number"),
      node("span", label, "stage-name"), node("span", commandNames[request.command], "pill"));
    return b;
  });
  list.replaceChildren(...buttons);
  const img = $("frame");
  const noImage = (message) => {
    img.hidden = true;
    img.removeAttribute("src");
    $("no-frame").hidden = false;
    $("no-frame").textContent = message;
  };
  img.onload = () => {
    img.hidden = false;
    $("no-frame").hidden = true;
  };
  img.onerror = () => noImage("图片缺失或内容校验未通过。");
  function displayImage(op) {
    const names = op?.images || [];
    const index = camera < names.length ? camera : 0;
    $("image-options").hidden = names.length < 2;
    $("image-options").replaceChildren(...names.map((_, i) => {
      const label = names.length === outcome.cameras?.length ? outcome.cameras[i] : "图 " + (i + 1);
      const b = button(label, () => { camera = i; displayImage(op); });
      b.setAttribute("aria-pressed", String(i === index));
      return b;
    }));
    if (!names.length) {
      noImage(op ? "本次操作未返回画面。" : "这条请求没有对应的操作画面。");
      return;
    }
    img.hidden = true;
    $("no-frame").textContent = "正在读取画面…";
    $("no-frame").hidden = false;
    img.alt = "操作 #" + op.operation + " · " + (outcome.cameras?.[index] || "观测画面");
    img.src = "policy-frames/" + names[index];
  }
  function select(at, auto = false) {
    if (!auto) pause();
    position = at;
    slider.value = at;
    $("previous").disabled = at === 0;
    $("next").disabled = at === items.length - 1;
    const { request, op, first, tool, issue } = items[at];
    buttons.forEach((b, i) => b.setAttribute("aria-current", String(rows[i].first === first)));
    const active = list.querySelector('[aria-current="true"]');
    const offset = active.getBoundingClientRect().top - list.getBoundingClientRect().top;
    if (offset < 0 || offset + active.offsetHeight > list.clientHeight)
      list.scrollTop += offset - list.clientHeight / 2;
    $("player-stage").textContent = "请求 #" + request.request + (op ? " · 操作 #" + op.operation : "");
    displayImage(op);
    const receipt = op?.receipt;
    const step = receipt?.step ?? receipt?.env_step;
    $("caption").textContent = [
      tool, issue, Number.isInteger(step) ? "控制步 " + step : "",
      Number.isInteger(receipt?.frame) ? "回执帧号 " + receipt.frame : "",
      Number.isFinite(op?.seconds) ? op.seconds.toFixed(3) + " 秒" : "",
    ].filter(Boolean).join(" · ");
    $("stage-goal").textContent = request.payload.goal || commandNames[request.command];
    $("stage-programs").replaceChildren(...request.operations.map((other, i) => {
      const b = button("#" + other.operation + " " + items[first + i].tool, () => select(first + i));
      b.setAttribute("aria-pressed", String(first + i === at));
      return b;
    }));
    const box = $("program-detail");
    box.replaceChildren();
    if (request.payload.code) box.append(node("pre", request.payload.code));
    if (op) {
      box.append(detail("操作参数", op.submitted), receipt
        ? detail("工具回执", receipt) : node("p", "未找到对应的工具回执。", "muted"));
    }
    const req = detail("原始请求", { command: request.command, payload: request.payload });
    req.open = !op;
    box.append(req);
  }
  function pause() {
    clearInterval(timer);
    timer = null;
    $("play").textContent = "播放";
  }
  slider.max = items.length - 1;
  slider.setAttribute("aria-label", "按操作顺序回放");
  slider.oninput = () => select(Number(slider.value));
  $("previous").hidden = $("next").hidden = false;
  $("previous").onclick = () => select(position - 1);
  $("next").onclick = () => select(position + 1);
  $("play").disabled = items.length < 2;
  $("play").onclick = () => {
    if (timer) return pause();
    if (position === items.length - 1) select(0);
    $("play").textContent = "暂停";
    timer = setInterval(() => {
      select(position + 1, true);
      if (position === items.length - 1) pause();
    }, 1200);
  };
  select(0);
}

if (typeof module !== "undefined") module.exports = { requestTimeline };
