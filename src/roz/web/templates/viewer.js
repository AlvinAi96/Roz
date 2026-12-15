const $ = (id) => document.getElementById(id);
let events = [],
  frames = [],
  frameIndex = 0,
  playing = null,
  debug = false,
  lastSignature = "",
  currentRevision = null,
  currentBranch = "",
  eventLimit = 200;
const openEventIds = new Set();
const node = (tag, text, cls) => {
  let el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
function setDebug(value) {
  debug = value;
  $("debug-panel").classList.toggle("visible", value);
  $("perception-panel").classList.toggle("visible", value);
  $("debug").setAttribute("aria-pressed", value);
  $("demo").setAttribute("aria-pressed", !value);
  renderPlayback();
}
$("demo").onclick = () => setDebug(false);
$("debug").onclick = () => setDebug(true);
if (location.pathname.endsWith("/debug")) setDebug(true);
$("batch-link").hidden = !location.pathname.startsWith("/cases/");
function showFrame() {
  const f = frames[frameIndex];
  $("frame").hidden = !f;
  $("no-frame").hidden = !!f;
  if (f) {
    $("frame").src = "artifacts/" + f.frame;
    $("caption").textContent =
      `${debug ? "所有分支" : "当前分支路径"} · 观测 ${frameIndex + 1} / ${frames.length} · #${f.id} · ${f.branch}`;
    $("scrubber").value = frameIndex;
  } else {
    $("frame").removeAttribute("src");
    $("caption").textContent = "该回放范围暂无图像，可在调试视图查看事件。";
  }
}
function renderPlayback() {
  const previousId = frames[frameIndex]?.id;
  frames = replayFrames(events, currentBranch, debug);
  frameIndex = Math.max(0, frames.findIndex((frame) => frame.id === previousId));
  $("scrubber").max = Math.max(0, frames.length - 1);
  $("scrubber").disabled = !frames.length;
  $("play").disabled = !frames.length;
  if (!frames.length && playing) {
    clearInterval(playing);
    playing = null;
    $("play").textContent = "播放";
  }
  showFrame();
}
$("scrubber").oninput = () => {
  frameIndex = Number($("scrubber").value);
  showFrame();
};
$("play").onclick = () => {
  if (playing) {
    clearInterval(playing);
    playing = null;
    $("play").textContent = "播放";
    return;
  }
  if (!frames.length) return;
  $("play").textContent = "暂停";
  playing = setInterval(() => {
    frameIndex = (frameIndex + 1) % frames.length;
    showFrame();
  }, 700);
};
function renderEvents() {
  const query = $("filter").value.toLowerCase(),
    all = query
      ? events.filter((e) => JSON.stringify(e).toLowerCase().includes(query))
      : events;
  const ordered = all.slice().reverse(),
    visible = ordered.slice(0, eventLimit),
    shown = new Set(visible.map((e) => e.id));
  for (const e of ordered)
    if (openEventIds.has(e.id) && !shown.has(e.id)) visible.push(e);
  const container = $("events");
  container.replaceChildren();
  $("event-count").textContent =
    `显示 ${visible.length} / ${all.length} 条匹配事件；共 ${events.length} 条。搜索检索全部历史。`;
  $("more-events").hidden = eventLimit >= all.length;
  for (const e of visible) {
    const d = node("details");
    d.append(
      node(
        "summary",
        `#${e.id}  ${e.kind} · ${e.segment || "task"} · ${e.branch}`,
      ),
    );
    const detail = () => {
      if (d.open && !d.querySelector("pre"))
        d.append(node("pre", JSON.stringify(e, null, 2)));
    };
    d.open = openEventIds.has(e.id);
    detail();
    d.ontoggle = () => {
      if (d.open) openEventIds.add(e.id);
      else openEventIds.delete(e.id);
      detail();
    };
    container.append(d);
  }
}
$("filter").oninput = () => {
  eventLimit = 200;
  renderEvents();
};
$("more-events").onclick = () => {
  eventLimit += 200;
  renderEvents();
};

async function update() {
  let finished = false;
  try {
    const responses = await Promise.all([
      fetch("api/state"),
      fetch("api/events"),
      fetch("api/costs"),
      fetch("api/terminal"),
    ]);
    if (responses.some((r) => !r.ok)) throw Error("运行记录读取失败");
    const [s, ev, costs, terminal] = await Promise.all(
      responses.map((r) => r.json()),
    );
    finished = terminal.available || Boolean(s.host_supervision?.termination_confirmed);
    $("error").textContent = "";
    $("identity").textContent =
      `${s.run_id} · ${s.backend} · ${s.branch} · P=${s.information_access?.privileged ?? "legacy"} / T=${s.information_access?.task_prior ?? "legacy"} · ${s.information_access?.sensors ?? "legacy"}${s.host_supervision ? " · 宿主 " + s.host_supervision.status : ""}`;
    $("instruction").textContent = s.instruction;
    $("terminal").textContent = terminal.available
      ? "封存后的原生判定 " + terminal.status
      : "终局评分在宿主结束后显示。";
    $("terminal").className = terminal.available ? terminal.status : "muted";
    $("phase").textContent = s.phase === "evaluation" ? "评测模式" : "开发探索";
    $("result").hidden = terminal.available;
    $("result").textContent = "任务检查 " + s.task.status;
    $("result").className = "pill " + s.task.status;
    const vla = costs.vla;
    $("vla-cost").textContent = vla?.requests
      ? "本地 VLA 请求 " +
        vla.requests +
        " 次 · 累计 " +
        vla.request_s.toFixed(2) +
        " 秒"
      : "";
    const m = costs.model;
    $("model-cost").textContent =
      `动作：预算扣除 ${costs.budget.actions_used}，确认返回 ${costs.budget.actions_confirmed ?? "未知"}；已记录外部模型使用回执 ${m.reported_calls} 条（可汇总多轮推理/工具循环），已报告费用 ${m.reported_cost_usd === null ? "未知" : "$" + m.reported_cost_usd}，输入/输出 token ${m.input_tokens ?? "未知"} / ${m.output_tokens ?? "未知"}。${m.coverage === "not_used" ? "策略声明未调用外部模型；本地学习策略另列。" : m.coverage === "unavailable" ? (m.reported_calls ? "以上为已记录调用回执；总体调用覆盖未声明完整，金额未知。" : "客户端未提供完整模型记录；0 条记录不代表未调用模型，用量和费用保持未知。") : "记录由调用方报告，未获得服务商核验。"}`;
    const learned = costs.learned_policy || {
      inferences: 0,
      inference_s: 0,
      models: [],
    };
    $("learned-cost").textContent =
      `本地学习策略：${learned.inferences} 次推理，${learned.inference_s.toFixed(6)} s；硬件计费未知。`;
    $("learned-models").replaceChildren();
    for (const model of learned.models) {
      const a = node("a", `${model.id} · ${model.kind} · 查看权重与训练来源`);
      a.href = "artifacts/" + model.artifact;
      a.target = "_blank";
      a.rel = "noopener";
      $("learned-models").append(a, node("p", model.instruction_role, "muted"));
    }
    currentRevision = s.scene_revision;
    currentBranch = s.branch;
    const b = s.budget;
    $("actions").textContent = `${b.actions_used} / ${s.limits.actions}`;
    $("programs").textContent = `${b.programs_used} / ${s.limits.programs}`;
    $("time").textContent = Math.round(s.limits.seconds - b.seconds_remaining);
    $("branch").textContent = s.branch;
    $("wrap").textContent = b.wrap_up
      ? "剩余时间不足四分之一，请准备收尾。"
      : "";
    $("plan").replaceChildren();
    for (const p of s.plan) {
      const li = node("li", p.goal);
      li.append(node("span", p.status, "stage-status " + p.status));
      $("plan").append(li);
    }
    $("memory").textContent = JSON.stringify(s.memory, null, 2);
    const signature =
      s.run_id + ":" + s.created + ":" + ev.length + ":" + s.branch;
    if (signature === lastSignature) return finished;
    lastSignature = signature;
    events = ev;
    evidencePanel.render(events);
    renderPlayback();
    const ob = ev.filter((e) => e.kind === "observation").at(-1);
    $("measurement").textContent = ob?.observation?.measurement || "";
    const stats = {};
    for (const e of ev) {
      if (e.kind === "tool_started") {
        stats[e.tool] ??= { count: 0, duration: 0 };
        stats[e.tool].count++;
      }
      if (e.kind === "tool_finished" || e.kind === "tool_failed") {
        stats[e.tool] ??= { count: 0, duration: 0 };
        stats[e.tool].duration += e.duration_s || 0;
      }
    }
    $("tools").replaceChildren();
    for (const [name, st] of Object.entries(stats)) {
      const tr = node("tr");
      tr.append(
        node("td", name),
        node("td", st.count),
        node("td", st.duration.toFixed(3) + " s"),
      );
      $("tools").append(tr);
    }
    $("checkpoints").replaceChildren();
    for (const e of ev.filter((e) =>
      ["checkpoint", "restored", "restore_failed"].includes(e.kind),
    )) {
      const d = node("details");
      d.append(
        node("summary", `${e.kind} · ${e.checkpoint}`),
        node("pre", JSON.stringify(e, null, 2)),
      );
      $("checkpoints").append(d);
    }
    $("model-calls").replaceChildren();
    for (const e of ev.filter((e) => e.kind === "model_call")) {
      const d = node("details");
      d.append(
        node(
          "summary",
          `${e.call.provider} · ${e.call.model} · ${e.call.status} · ${e.call.call_id}`,
        ),
      );
      const a = node("a", "查看已记录输入、输出和用量");
      a.href = "artifacts/" + e.artifact;
      a.target = "_blank";
      a.rel = "noopener";
      d.append(a);
      $("model-calls").append(d);
    }
    $("program-artifacts").replaceChildren();
    for (const e of ev.filter((e) => e.kind === "segment_finished")) {
      const d = node("details");
      d.append(
        node(
          "summary",
          `${e.segment} · 程序 ${e.program.status} · 子任务 ${e.subtask.status} · ${e.branch}`,
        ),
      );
      for (const [label, name] of [
        ["源码", "program.py"],
        ["提交条件", "request.json"],
        ["结果", "result.json"],
        ["输出", "stdout.txt"],
        ["错误", "stderr.txt"],
      ]) {
        const a = node("a", label);
        a.href = "artifacts/" + e.artifacts + "/" + name;
        a.target = "_blank";
        a.rel = "noopener";
        d.append(a, document.createTextNode(" · "));
      }
      $("program-artifacts").append(d);
    }
    renderEvents();
    renderSensing();
    renderExperience();
  } catch (error) {
    $("error").textContent = error.message;
    finished = false;
  }
  return finished;
}

let sensingEntries = [],
  cloudPoints = [],
  cloudYaw = 0.65,
  cloudPitch = -0.5,
  cloudDrag = null,
  sensingSelection = "";
function drawCloud() {
  const c = $("cloud"),
    ctx = c.getContext("2d");
  ctx.clearRect(0, 0, c.width, c.height);
  ctx.fillStyle = "#a3b3c7";
  ctx.font = "15px system-ui";
  if (!cloudPoints.length) {
    ctx.fillText("当前观测没有可显示的表面点云", 24, 40);
    return;
  }
  const lo = [0, 1, 2].map((i) => Math.min(...cloudPoints.map((p) => p[i]))),
    hi = [0, 1, 2].map((i) => Math.max(...cloudPoints.map((p) => p[i]))),
    center = lo.map((x, i) => (x + hi[i]) / 2),
    span = Math.max(...hi.map((x, i) => x - lo[i]), 0.01),
    scale = ((220 / span) * Number($("cloud-zoom").value)) / 100;
  function project(p) {
    const [x, y, z] = p.map((v, i) => v - center[i]);
    const xx = x * Math.cos(cloudYaw) - y * Math.sin(cloudYaw),
      yy = x * Math.sin(cloudYaw) + y * Math.cos(cloudYaw);
    return [
      c.width / 2 + xx * scale,
      c.height / 2 +
        (yy * Math.sin(cloudPitch) - z * Math.cos(cloudPitch)) * scale,
    ];
  }
  ctx.fillStyle = "#7edec9";
  for (const p of cloudPoints) {
    const [x, y] = project(p);
    ctx.fillRect(x - 1.5, y - 1.5, 3, 3);
  }
  for (const [i, color] of ["#ff8f8f", "#7edec9", "#80b9ff"].entries()) {
    const start = project(center),
      tip = center.slice();
    tip[i] += span * 0.5;
    const end = project(tip);
    ctx.strokeStyle = color;
    ctx.beginPath();
    ctx.moveTo(...start);
    ctx.lineTo(...end);
    ctx.stroke();
    ctx.fillStyle = color;
    ctx.fillText(["X", "Y", "Z"][i], end[0] + 4, end[1]);
  }
}
$("cloud-zoom").oninput = drawCloud;
$("cloud").onpointerdown = (e) => {
  cloudDrag = [e.clientX, e.clientY];
  $("cloud").setPointerCapture(e.pointerId);
};
$("cloud").onpointermove = (e) => {
  if (!cloudDrag) return;
  cloudYaw += (e.clientX - cloudDrag[0]) * 0.008;
  cloudPitch += (e.clientY - cloudDrag[1]) * 0.008;
  cloudDrag = [e.clientX, e.clientY];
  drawCloud();
};
$("cloud").onpointerup = () => (cloudDrag = null);
$("cloud").onpointercancel = () => (cloudDrag = null);
async function showSensing() {
  const entry = sensingEntries.find(
    (e) => e.capture.capture_id === $("capture-select").value,
  );
  if (!entry) return;
  const cap = entry.capture,
    m = events
      .filter(
        (e) =>
          e.kind === "rgbd_measurement" &&
          (e.measurement.capture_id === cap.capture_id ||
            e.measurement.capture_ids?.includes(cap.capture_id)),
      )
      .at(-1)?.measurement;
  sensingSelection = cap.capture_id;
  $("sensing-status").textContent =
    `${cap.camera} · 场景版本 ${cap.scene_revision} · ${m?.status || "NOT_CHECKED"} · ${cap.scene_revision !== currentRevision || cap.branch !== currentBranch ? "历史观测，当前已失效" : m?.reason || "尚未测量"}`;
  for (const [id, path] of [
    ["rgb-evidence", cap.artifacts.rgb],
    ["depth-evidence", cap.artifacts.depth_preview],
    ["mask-evidence", m?.artifacts?.mask],
  ]) {
    const img = $(id);
    img.hidden = !path;
    img.parentElement.hidden = !path;
    if (path) img.src = "artifacts/" + path;
    else img.removeAttribute("src");
  }
  $("sensing-quality").textContent = JSON.stringify(
    {
      status: m?.status || "NOT_CHECKED",
      quality: m?.quality,
      surface: m?.surface,
      point_world: m?.point_world,
      source: m?.source,
      sensor_profile: cap.sensor_profile,
      calibration_sha256: cap.calibration_sha256,
    },
    null,
    2,
  );
  $("sensing-downloads").replaceChildren();
  for (const [name, path] of [
    ["原始深度", cap.artifacts.depth],
    ["完整点云", m?.artifacts?.points_world],
    ["测量记录", m?.artifacts?.measurement],
  ]) {
    if (!path) continue;
    const a = node("a", name);
    a.href = "artifacts/" + path;
    a.target = "_blank";
    a.rel = "noopener";
    $("sensing-downloads").append(a, document.createTextNode(" · "));
  }
  const feature = m?.status === "PASS" && Array.isArray(m.point_world);
  $("cloud-panel").hidden = !feature && !m?.artifacts?.points_preview;
  $("cloud").setAttribute(
    "aria-label",
    feature
      ? "RGB匹配特征三角化点，拖动旋转"
      : "世界坐标可见表面点云，拖动旋转",
  );
  $("cloud-caption").textContent = feature
    ? "RGB匹配特征点，不代表物体中心或完整体积。坐标轴：X 红、Y 绿、Z 蓝。"
    : "拖动旋转可见表面点云。坐标轴：X 红、Y 绿、Z 蓝。";
  cloudPoints = feature ? [m.point_world] : [];
  drawCloud();
  if (m?.artifacts?.points_preview) {
    try {
      const res = await fetch("artifacts/" + m.artifacts.points_preview);
      if (!res.ok) throw Error("点云预览读取失败");
      const value = await res.json();
      if (sensingSelection !== cap.capture_id) return;
      cloudPoints = value.points;
      drawCloud();
    } catch (error) {
      $("sensing-status").textContent += " · " + error.message;
    }
  }
}

function renderSensing() {
  sensingEntries = events
    .filter((e) => e.kind === "rgbd_capture")
    .slice()
    .reverse();
  const selected = $("capture-select").value;
  $("capture-select").replaceChildren();
  for (const e of sensingEntries) {
    const opt = node(
      "option",
      `${e.capture.camera} · ${e.capture.capture_id} · ${e.branch}`,
    );
    opt.value = e.capture.capture_id;
    $("capture-select").append(opt);
  }
  if (sensingEntries.some((e) => e.capture.capture_id === selected))
    $("capture-select").value = selected;
  if (sensingEntries.length) showSensing();
  else {
    sensingSelection = "";
    cloudPoints = [];
    $("sensing-status").textContent = "此运行尚无相机捕获记录。";
    $("sensing-quality").textContent = "";
    $("sensing-downloads").replaceChildren();
    for (const id of ["rgb-evidence", "depth-evidence", "mask-evidence"]) {
      $(id).hidden = true;
      $(id).parentElement.hidden = true;
      $(id).removeAttribute("src");
    }
    $("cloud-panel").hidden = true;
    drawCloud();
  }
}
$("capture-select").onchange = showSensing;

function renderExperience() {
  const retrieved = events.filter((e) => e.kind === "experience_retrieved"),
    latest = retrieved.at(-1);
  $("experience-mode").textContent = latest
    ? `${latest.result.mode === "frozen" ? "固定经验快照" : "开发期经验库"} · ${retrieved.length} 次检索`
    : "本次运行尚未检索经验。";
  const cards = new Map();
  for (const e of retrieved) {
    for (const c of e.result.matches)
      cards.set(c.id, { ...c, branch: e.branch });
  }
  $("experience-cases").replaceChildren();
  for (const c of cards.values()) {
    const d = node("details");
    d.append(
      node("summary", `${c.summary} · 来源任务检查 ${c.selected_task_status}`),
    );
    d.append(
      node(
        "p",
        `${c.id} · ${c.source.backend} · 来源 ${c.source.run_id} · 检索分支 ${c.branch}`,
        "meta muted",
      ),
    );
    d.append(
      node(
        "pre",
        JSON.stringify(
          {
            适用条件: c.conditions,
            尝试方法: c.approach,
            原因假设: c.possible_cause,
            复用限制: c.caveats,
            所选宿主结果: c.outcomes,
            结果范围: c.outcome_scope,
            证据副本完整性: c.evidence_integrity,
            命中词: c.matched_terms,
          },
          null,
          2,
        ),
      ),
    );
    const a = node("a", "查看来源事件与文件校验信息");
    a.href = "artifacts/" + c.artifact;
    a.target = "_blank";
    a.rel = "noopener";
    d.append(a);
    $("experience-cases").append(d);
  }
  $("experience-rejected").textContent = latest?.result.rejected?.length
    ? "已拒绝完整性检查失败的经验：" + JSON.stringify(latest.result.rejected)
    : "";
}
async function refreshViewer() {
  const finished = await update();
  if (!finished) setTimeout(refreshViewer, 2000);
}
