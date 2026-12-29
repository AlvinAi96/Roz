const $ = (id) => document.getElementById(id);
let events = [],
  frames = [],
  frameIndex = 0,
  playing = null,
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
const isBatchCase = location.pathname.startsWith("/cases/");
$("batch-link").hidden = !isBatchCase;
const replayInfo = isBatchCase
  ? fetch("api/replay").then((r) => r.ok ? r.json() : null).catch(() => null)
  : Promise.resolve(null);
$("advanced").ontoggle = () => {
  if ($("advanced").open) renderAdvanced();
};
function showFrame() {
  const f = frames[frameIndex];
  $("frame").hidden = !f;
  $("no-frame").hidden = !!f;
  if (f) {
    $("frame").src = "artifacts/" + f.frame;
    $("caption").textContent =
      `最终执行路径 · 原始观测 ${frameIndex + 1} / ${frames.length} · #${f.id} · ${f.branch}`;
    $("scrubber").value = frameIndex;
  } else {
    $("frame").removeAttribute("src");
    $("caption").textContent = "还没有保存该路径的相机观测。";
  }
}
function renderPlayback() {
  const previousId = frames[frameIndex]?.id;
  frames = replayFrames(events, currentBranch, false);
  frameIndex = Math.max(0, frames.findIndex((frame) => frame.id === previousId));
  $("scrubber").max = Math.max(0, frames.length - 1);
  $("scrubber").disabled = !frames.length;
  $("play").disabled = !frames.length;
  if (!frames.length && playing) {
    clearInterval(playing);
    playing = null;
    $("play").textContent = "播放观测";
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
    $("play").textContent = "播放观测";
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
    const state = await fetch("api/state");
    if (!state.ok) throw Error("运行记录读取失败");
    const s = await state.json();
    if (s.outcome) {
      await requestView(s.outcome);
      return true;
    }
    const responses = await Promise.all([
      fetch("api/events"),
      fetch("api/costs"),
      fetch("api/terminal"),
    ]);
    if (responses.some((r) => !r.ok)) throw Error("运行记录读取失败");
    const [ev, costs, terminal, replay, execution] = await Promise.all([
      ...responses.map((r) => r.json()), replayInfo,
      fetch("api/execution").then((r) => r.ok ? r.json() : null),
    ]);
    finished = terminal.available || Boolean(s.host_supervision?.termination_confirmed);
    $("error").textContent = "";
    if (s.has_policy_log && terminal.available) {
      const link = $("requests-link");
      link.hidden = false;
      if (new URLSearchParams(location.search).has("requests")) {
        link.href = location.pathname;
        link.textContent = "返回阶段回放";
        await requestView({
          backend: s.backend, task: replay?.case, instruction: s.instruction,
          status: terminal.status, seed: replay?.seed ?? s.seed, steps: s.budget.actions_confirmed,
          wall_s: replay?.wall_s ?? s.host_supervision?.wall_s,
          session_s: s.limits.seconds - s.budget.seconds_remaining,
        });
        return true;
      }
    }
    const source = replay?.source_group?.split("/");
    const suite = source?.[0] || s.backend;
    const benchmark = source?.[1];
    $("identity").textContent = [suite, benchmark, replay?.case || s.run_id,
      Number.isInteger(replay?.seed) ? `官方初态 ${replay.seed}（seed）` : null,
      s.model_versions?.["codex-cli"] || (s.agent === "external_coding_agent" ? "Coding Agent" : null),
    ].filter(Boolean).join(" · ");
    $("task-title").textContent = replay?.label || s.instruction || "任务回放";
    $("instruction").textContent = replay?.label ? s.instruction : "";
    $("task-source").hidden = !source;
    $("task-key").textContent = source ? source.slice(2).join("/").split(":seed=")[0] : "";
    const judge = terminal.available ? terminal.status : null;
    $("terminal-label").textContent = suite.toLowerCase().startsWith("libero")
      ? "LIBERO 原生终局" : "宿主终局判定";
    $("terminal").textContent = judge === "PASS" ? "任务通过" : judge === "FAIL" ? "任务未通过"
      : judge || "等待宿主评分";
    $("terminal").className = judge || "";
    $("terminal-note").textContent = judge ? `${judge} · 由宿主封存后读取` : "评分在运行结束后显示";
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
      `模型回执 ${m.reported_calls} 条 · 输入 token ${m.input_tokens ?? "未报告"} · 其中缓存 ${m.cached_input_tokens ?? "未报告"} · 输出 token ${m.output_tokens ?? "未报告"}${m.coverage === "unavailable" ? " · 回执可能不完整" : ""}`;
    const learned = costs.learned_policy || {
      inferences: 0,
      inference_s: 0,
      models: [],
    };
    $("learned-cost").textContent = learned.models?.length
      ? `动作策略 ${learned.inferences} 次推理 · ${learned.inference_s.toFixed(2)} 秒` : "";
    $("learned-models").replaceChildren();
    for (const model of learned.models || []) {
      const a = node("a", `${model.id} · ${model.kind} · 查看登记配置`);
      a.href = "artifacts/" + model.artifact;
      a.target = "_blank";
      a.rel = "noopener";
      $("learned-models").append(a, node("p", model.instruction_role, "muted"));
    }
    currentRevision = s.scene_revision;
    currentBranch = s.branch;
    const b = s.budget;
    $("actions").textContent = `${b.actions_used} / ${s.limits.actions}`;
    if (Number.isInteger(b.actions_confirmed)) {
      $("actions-caption").textContent = `确认执行 ${b.actions_confirmed} 步 · 已扣除 / 上限`;
    }
    $("programs").textContent = `${b.programs_used} / ${s.limits.programs}`;
    const elapsed = replay?.wall_s ?? s.host_supervision?.wall_s
      ?? (s.limits.seconds - b.seconds_remaining);
    $("time").textContent = Number.isFinite(elapsed) ? `${elapsed.toFixed(1)} 秒` : "—";
    $("time-caption").textContent = replay ? "整例评测用时，含推理与等待" : "已消耗的运行时间";
    $("branch").textContent = s.branch;
    $("memory").textContent = JSON.stringify(s.memory, null, 2);
    const signature =
      s.run_id + ":" + s.created + ":" + ev.length + ":" + s.branch;
    if (signature === lastSignature) return finished;
    lastSignature = signature;
    events = ev;
    if (!replay?.video) renderPlayback();
    timelineView.update(events, s, replay, execution);
    toolTable(events);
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
    if ($("advanced").open) renderAdvanced();
  } catch (error) {
    $("error").textContent = error.message;
    finished = false;
  }
  return finished;
}

function renderAdvanced() {
  evidencePanel.render(events);
  renderEvents();
  renderSensing();
  renderExperience();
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
  const cameraName = cap.camera === "agentview" ? "主相机" : cap.camera === "robot0_eye_in_hand" ? "腕部相机" : cap.camera;
  $("sensing-status").textContent =
    `${cameraName} · 场景版本 ${cap.scene_revision} · ${m?.status || "NOT_CHECKED"} · ${cap.scene_revision !== currentRevision || cap.branch !== currentBranch ? "历史观测，当前已失效" : m?.reason || "尚未测量"}`;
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
  $("sensing-summary").textContent = m
    ? "这是根据该帧可见区域估算的局部信息。遮挡、空洞或过少的有效深度会影响结果。"
    : "当前只有当时的图像，未找到针对这帧的测量结果。";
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
      `${e.capture.camera === "agentview" ? "主相机" : e.capture.camera === "robot0_eye_in_hand" ? "腕部相机" : e.capture.camera} · 动作步 ${e.env_step} · #${e.id} · ${e.branch}`,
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
