// 同一个媒体时钟驱动阶段、程序和证据定位。图片保留原始取证时的步数。
const timelineView = (() => {
  const video = $("run-video");
  let model, media, selected, rendered, state, lastStep, submissions;
  let follow = true;
  const verdicts = { PASS: "通过", FAIL: "未通过", UNKNOWN: "证据不足", NOT_CHECKED: "未检查" };
  const reasons = {
    "FK end-effector tolerance": "夹爪末端到位检查",
    "start configuration is in collision": "运动规划器判断起始姿态存在碰撞",
    "preconditions not PASS": "启动程序前的条件未通过",
    "target outside tolerance": "目标超出容许误差",
    "program deadline exceeded": "程序达到时限",
    "worker error": "程序进程异常",
    "Python worker exited": "Python 程序已退出",
    "success by native backend": "LIBERO 按环境成功条件评分",
  };
  const label = (value) => verdicts[value] || value || "待记录";
  const time = (seconds) => Number.isFinite(seconds) ? seconds.toFixed(2) + " 秒" : "—";
  const stepTime = (step) => (step / media.fps).toFixed(2);
  const title = (stage) => stage.title || stage.goal?.trim().replace(/\s+/g, " ").slice(0, 80) || stage.id;
  const programNumber = (p) => p.start.segment_no ?? model.programs.indexOf(p) + 1;
  const badge = (status, text = label(status)) => node("span", text, "pill " + (status || ""));
  const camera = (name) => ({ agentview: "主相机", robot0_eye_in_hand: "腕部相机" })[name] || name;
  const reason = (text) => reasons[text] || text || "";
  const link = (text, path) => {
    const a = node("a", text);
    a.href = "artifacts/" + path.split("/").map(encodeURIComponent).join("/");
    a.target = "_blank";
    a.rel = "noopener";
    return a;
  };
  const disclosure = (text) => {
    const details = node("details");
    details.append(node("summary", text));
    return details;
  };
  const button = (text, callback, cls) => {
    const b = node("button", text, cls);
    b.type = "button";
    b.onclick = callback;
    return b;
  };
  function seek(step, branch = state.branch) {
    if (!media || branch !== "main" || !Number.isInteger(step) || step < 0 || step > media.steps) return;
    video.pause();
    // 定位到帧内部，避免解码器在帧边界舍入到前一帧。
    video.currentTime = (step + 0.25) / media.fps;
  }

  function stageStatus(stage) {
    return stage.current ? stage.status : stage.programs.at(-1)?.finish?.subtask.status;
  }

  function showPlan() {
    $("stage-list").replaceChildren(...model.stages.map((stage) => {
      const first = stage.programs[0];
      const b = button("", () => {
        if (first) pick(first);
        else {
          video.pause();
          follow = false;
          showSelection(stage);
        }
      }, "stage-button");
      b.dataset.stage = stage.number;
      const text = node("span", title(stage), "stage-name");
      b.append(node("span", String(stage.number).padStart(2, "0"), "stage-number"),
        text, badge(stageStatus(stage), stage.current ? undefined : label(stageStatus(stage)) + " · 旧计划"));
      return b;
    }));
    const planVersions = $("plan-versions");
    planVersions.hidden = !model.versions.length;
    $("plan-history").replaceChildren(...model.versions.map(({ event, plan }, index) => {
      const d = disclosure(`第 ${index + 1} 版 · 动作步 ${event.env_step} · 记录 #${event.id}`);
      const list = node("ol");
      for (const stage of plan) list.append(node("li", stage.goal || title(stage)));
      d.append(list);
      return d;
    }));
    const track = $("program-track");
    track.hidden = !media || !model.programs.some(({ finish }) => finish);
    track.replaceChildren(...model.programs.filter(({ start, finish }) =>
      media && start.branch === "main" && finish?.env_step > start.env_step
    ).map((p) => {
      const status = p.finish.program.status === "FAIL" ? "FAIL" : p.finish.subtask.status;
      const b = button("", () => pick(p), `track-part ${status}`);
      b.dataset.program = programNumber(p);
      b.style.flexGrow = p.finish.env_step - p.start.env_step;
      b.title = `程序 ${programNumber(p)} · ${title(p.stage)} · ${stepTime(p.start.env_step)}–${stepTime(p.finish.env_step)} 秒`;
      b.setAttribute("aria-label", b.title);
      return b;
    }));
  }

  function showSelection(stage, program) {
    selected = program;
    for (const b of $("stage-list").children)
      b.setAttribute("aria-current", String(Number(b.dataset.stage) === stage?.number));
    for (const b of $("program-track").children)
      b.setAttribute("aria-current", String(Boolean(program && Number(b.dataset.program) === programNumber(program))));
    if (rendered?.stage === stage && rendered?.program === program) return;
    rendered = { stage, program };
    $("stage-goal").textContent = stage?.goal || (stage ? title(stage) : "等待 Agent 提交计划。");
    const measured = stage?.programs.filter((p) => Number.isFinite(p.finish?.duration_s)) || [];
    $("stage-duration").textContent = measured.length
      ? `已记录 ${measured.length} 次程序用时，合计 ${time(measured.reduce((total, p) => total + p.finish.duration_s, 0))}` : "";
    $("stage-programs").replaceChildren(...(stage?.programs || []).map((p) => {
      const b = button(`程序 ${String(programNumber(p)).padStart(2, "0")}`, () => pick(p), "program-button");
      b.setAttribute("aria-pressed", String(p === program));
      return b;
    }));
    $("player-stage").textContent = stage ? title(stage) : "初始画面";
    $("program-detail").replaceChildren(program ? programCard(program) :
      node("p", stage ? "这一阶段暂无程序执行记录。" : "", "muted"));
  }

  function pick(program) {
    follow = false;
    showSelection(program.stage, program);
    const { start, finish } = program;
    seek(start.env_step + Number(finish?.env_step > start.env_step), start.branch);
  }

  function sync(frameTime = video.currentTime) {
    if (!media) return;
    const step = playbackStep(frameTime, media);
    $("video-position").textContent = `动作步 ${step} / ${media.steps} · ${stepTime(step)} 秒`;
    if (!follow || step === lastStep) return;
    lastStep = step;
    const program = programAt(model.programs, step);
    if (program) showSelection(program.stage, program);
  }
  function resumeFollow() {
    follow = true;
    lastStep = undefined;
    sync();
  }
  video.addEventListener("play", resumeFollow);
  video.addEventListener("timeupdate", () => sync());
  video.addEventListener("seeking", () => {
    // 手动拖动原生进度条时恢复自动跟随，程序跳转保留用户选择。
    if (selected && !follow) {
      const { start, finish } = selected;
      const target = start.env_step + Number(finish?.env_step > start.env_step);
      if (playbackStep(video.currentTime, media) === target) return;
    }
    resumeFollow();
  });
  if (video.requestVideoFrameCallback) {
    const onFrame = (_, metadata) => {
      if (!video.seeking) sync(metadata.mediaTime);
      video.requestVideoFrameCallback(onFrame);
    };
    video.requestVideoFrameCallback(onFrame);
  }

  function eventValue(event) {
    return event.check || event.measurement || event.result || event;
  }

  function picture(event) {
    const value = eventValue(event);
    const original = model.indexed.get(value.capture_evidence_event ?? event.capture_evidence_event) || event;
    const capture = original.capture || original;
    const paths = capture.artifacts || {};
    const rgb = (event.kind === "candidate_image" ? value.artifacts?.rgb : null) || paths.rgb || original.frame;
    if (!rgb) return null;
    const figure = node("figure", undefined, "evidence-image");
    const a = link("", rgb);
    const img = node("img");
    const cameraName = camera(capture.camera || value.camera) || "相机";
    img.alt = `${cameraName} · 动作步 ${original.env_step}`;
    img.loading = "lazy";
    img.src = a.href;
    a.append(img);
    figure.append(a, node("figcaption", img.alt));
    const files = node("div", undefined, "inline-links");
    for (const [text, path] of [["深度预览", paths.depth_preview],
      ["分割区域", value.artifacts?.mask], ["测量记录", value.artifacts?.measurement]]) {
      if (path) files.append(link(text, path));
    }
    if (files.children.length) figure.append(files);
    return figure;
  }

  function eventRow(event) {
    const [kind, name] = EVIDENCE_LABELS[event.kind];
    const value = eventValue(event);
    const d = disclosure("");
    const summary = d.querySelector("summary");
    summary.append(node("span", kind + " · " + name), badge(value.status),
      node("small", `动作步 ${event.env_step} · #${event.id}`, "muted"));
    const info = node("p", [value.target && `目标 ${value.target}`, reason(value.reason)]
      .filter(Boolean).join(" · "), "muted");
    if (info.textContent) d.append(info);
    const rejected = submissions.get(event.id);
    if (event.kind === "segment_rejected" && rejected) d.append(conditionRows(rejected.preconditions));
    if (media && event.branch === "main")
      d.append(button("定位视频", () => {
        follow = true;
        seek(event.env_step);
      }, "quiet"));
    const related = model.programs.find(({ start, finish }) =>
      event.branch === start.branch && event.id >= start.id && event.id <= (finish?.id ?? Infinity)
    );
    const next = related || model.programs.find(({ start }) =>
      event.branch === start.branch && event.id < start.id && event.env_step === start.env_step
    );
    if (next && !["rgbd_capture", "observation"].includes(event.kind)) {
      const jump = button(`查看${related ? "" : "随后"}程序 ${programNumber(next)}`, () => {
        pick(next);
        $("replay").scrollIntoView({ block: "start" });
      }, "quiet");
      d.append(jump);
    }
    // 只有展开行才创建图片，避免拉取整批历史图像。
    d.addEventListener("toggle", () => {
      if (d.open && !d.querySelector("figure")) {
        const frame = picture(event);
        if (frame) d.append(frame);
      }
    });
    const raw = disclosure("原始记录（JSON）");
    raw.addEventListener("toggle", () => {
      if (raw.open && !raw.querySelector("pre")) raw.append(node("pre", JSON.stringify(event, null, 2)));
    });
    d.append(raw);
    return d;
  }

  function evidenceList(evidence, text) {
    const box = node("div", undefined, "record-list");
    if (evidence.length) box.append(...evidence.map(eventRow));
    else box.append(node("p", text, "muted"));
    return box;
  }

  function conditionRows(gate) {
    const box = node("div", undefined, "record-list");
    box.append(node("strong", "程序前置条件"));
    if (gate?.state === "undeclared") box.append(node("p", "未声明", "muted"));
    else if (gate?.state !== "recorded") box.append(node("p", "无完整的检查记录", "muted"));
    for (const item of gate?.checks || []) {
      const { predicate, result } = item;
      const row = node("p");
      const error = result.evidence?.error_m;
      const tolerance = result.evidence?.tolerance_m ?? predicate.tolerance;
      row.append(badge(result.status), " ", reason(result.reason) || predicate.kind,
        Number.isFinite(error) ? ` · 实测误差 ${(error * 1000).toFixed(1)} mm` : "",
        Number.isFinite(tolerance) && predicate.kind === "eef_at" ? ` · 上限 ${(tolerance * 1000).toFixed(1)} mm` : "");
      const event = model.indexed.get(item.observation_event) || model.indexed.get(item.check_event);
      const more = disclosure(`要求与实测 · 检查 #${item.check_event}`);
      more.append(node("pre", JSON.stringify({ 要求: predicate, 实测: result.evidence }, null, 2)));
      if (event) {
        const frame = picture(event);
        if (frame) more.append(frame);
        if (media && event.branch === "main") more.append(button("定位取证动作步", () => seek(event.env_step), "quiet"));
      }
      box.append(row, more);
    }
    return box;
  }

  function programCard(program) {
    const { start, finish } = program;
    const card = node("div", undefined, "program-card");
    card.append(conditionRows(submissions.get(start.id)?.preconditions));
    const stepRange = finish ? `动作步 ${start.env_step} → ${finish.env_step}` : `起始动作步 ${start.env_step}`;
    const clip = media && finish && start.branch === "main" && finish.env_step > start.env_step
      ? ` · 视频 ${stepTime(start.env_step + 1)}–${stepTime(finish.env_step)} 秒` : "";
    card.append(node("p", stepRange + clip + ` · 运行耗时 ${time(finish?.duration_s)}`, "muted"));
    if (finish?.env_step === start.env_step) card.append(node("p", "本次程序未推进场景，没有独立视频段。", "muted"));
    const results = node("div", undefined, "inline-links");
    results.append(badge(finish?.program.status, "程序 " + label(finish?.program.status)),
      badge(finish?.subtask.status, "阶段检查 " + label(finish?.subtask.status)));
    card.append(results);
    if (finish?.program.status === "FAIL") {
      const exit = finish.program.evidence?.exit_code;
      const stderr = finish.program_output?.stderr?.trim().split("\n").at(-1);
      card.append(node("p", [reason(finish.program.reason), Number.isInteger(exit) ? "退出码 " + exit : "", stderr]
        .filter(Boolean).join(" · "), "warning-text"));
    }
    for (const check of finish?.subtask.evidence?.checks || []) {
      const row = node("p", undefined, check.status === "FAIL" ? "warning-text" : "");
      const error = check.evidence?.error_m ?? check.evidence?.position_error_m;
      row.append(badge(check.status), " ", reason(check.reason),
        Number.isFinite(error) ? ` · 位置误差 ${(error * 1000).toFixed(1)} mm` : "");
      const event = model.indexed.get(check.evidence_event);
      if (event && media && event.branch === "main")
        row.append(" ", button("看验证画面", () => seek(event.env_step), "quiet"));
      card.append(row);
    }
    const files = finish?.artifacts;
    if (files) {
      const code = disclosure("查看 Agent 提交的 Python 程序");
      code.addEventListener("toggle", async () => {
        if (!code.open || code.querySelector("pre")) return;
        const pre = node("pre", "正在读取程序…");
        code.append(pre);
        try {
          const r = await fetch(link("", files + "/program.py").href);
          if (!r.ok) throw Error();
          pre.textContent = await r.text();
        } catch { pre.textContent = "此记录的程序文件不可读取。"; }
      });
      const refs = node("p", undefined, "inline-links");
      for (const [name, file] of [["提交条件", "request.json"], ["完整结果", "result.json"],
        ["程序输出", "stdout.txt"], ["错误输出", "stderr.txt"]]) refs.append(link(name, files + "/" + file));
      card.append(code, refs);
    }
    const previous = model.programs[model.programs.indexOf(program) - 1]?.finish?.id ?? 0;
    const inProgram = model.evidence.filter((e) => e.branch === start.branch && e.id >= start.id &&
      e.id <= (finish?.id ?? Infinity));
    const beforeProgram = model.evidence.filter((e) => e.branch === start.branch &&
      e.id > previous && e.id < start.id);
    for (const [heading, list] of [["程序执行中的辅助记录", inProgram], ["前序观测与检查", beforeProgram]]) {
      if (!list.length) continue;
      const d = disclosure(`${heading}（${list.length}）`);
      d.addEventListener("toggle", () => {
        if (d.open && d.childElementCount === 1) d.append(evidenceList(list));
      });
      card.append(d);
    }
    return card;
  }

  function showIssues() {
    const highlighted = model.evidence.filter((e) =>
      ["FAIL", "UNKNOWN"].includes(eventValue(e).status) || e.kind.endsWith("_failed") ||
      ["action_error", "segment_rejected"].includes(e.kind));
    const filters = $("issue-filters");
    const draw = (selectedFilter) => {
      const matching = selectedFilter ? highlighted.filter((e) => EVIDENCE_LABELS[e.kind][0] === selectedFilter)
        : highlighted;
      const visible = 12;
      for (const b of filters.children)
        b.setAttribute("aria-pressed", String(b.dataset.category === selectedFilter));
      $("issues").replaceChildren(evidenceList(matching.slice(0, visible), "本次记录没有这一类异常或不确定结果。"));
      if (matching.length > visible) {
        const more = disclosure(`展开剩余 ${matching.length - visible} 条`);
        more.addEventListener("toggle", () => {
          if (more.open && more.childElementCount === 1) more.append(evidenceList(matching.slice(visible)));
        });
        $("issues").append(more);
      }
    };
    filters.replaceChildren(...["", "输入", "规划", "执行", "判定"].map((group) => {
      const count = group ? highlighted.filter((e) => EVIDENCE_LABELS[e.kind][0] === group).length : highlighted.length;
      const b = button(`${group || "全部"} ${count}`, () => draw(group), "program-button");
      b.dataset.category = group;
      return b;
    }));
    draw("");
  }

  function update(events, current, replay, execution) {
    state = current;
    model = buildTimeline(events, state);
    submissions = new Map((execution?.submissions || []).map((item) => [item.start_event ?? item.rejection_event, item]));
    media = replay?.timing;
    $("video-area").hidden = !replay?.video;
    $("observation-area").hidden = Boolean(replay?.video);
    if (replay?.video && video.getAttribute("src") !== replay.video) video.src = replay.video;
    $("video-position").textContent = media ? `动作步 0 / ${media.steps}` : "";
    $("video-note").textContent = media
      ? "每个确认动作之后渲染一帧；回放略过 Agent 思考与工具等待，真实用时见上方。"
      : "此视频没有与封存结果匹配的逐步索引。";
    rendered = null;
    showPlan();
    showIssues();
    if (media) resumeFollow();
    else showSelection(model.programs[0]?.stage || model.stages[0], model.programs[0]);
  }
  return { update };
})();
