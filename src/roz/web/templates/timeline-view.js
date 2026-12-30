// 计划和执行只读当前请求之前的记录。没有明确计划时，任务目标和程序目标分别标注。
function showPlan(item, model, goal) {
  const text = $("plan-text");
  const plan = item?.plan ?? (!item && model.plan?.length ? { stages: model.plan } : null);
  // 同一版计划跨多个动作，不要在播放中打断用户滚动阅读。
  const previous = $("plan-type").textContent;
  const heading = $("plan-title").lastChild;
  if (plan?.stages?.length) {
    heading.textContent = "分步计划";
    $("plan-type").textContent = [
      plan.version ? "第 " + plan.version + " 版" : null,
      plan.number ? "请求 #" + plan.number : null,
    ]
      .filter(Boolean)
      .join(" · ");
    if (item?.plan?.number && previous === $("plan-type").textContent && text.firstChild?.tagName === "OL")
      return;
    const stages = node("ol");
    for (const stage of plan.stages) {
      const step = node("li", stage.goal || stage.title || stage.id);
      if (item?.program?.stage.id === stage.id) step.classList.add("current");
      stages.append(step);
    }
    text.replaceChildren(stages);
  } else {
    const declared = programGoal(item?.request);
    heading.textContent = declared ? "程序目标" : "任务目标";
    $("plan-type").textContent = declared
      ? "请求 #" + item.request.request
      : model.versions
        ? "尚未提交计划"
        : "未单独提交计划";
    text.replaceChildren(node("p", declared || goal || "尚无任务指令"));
  }
  text.scrollTop = 0;
}

function showExecution(item, model, go) {
  const detail = $("program-detail"),
    list = $("stage-programs");
  list.replaceChildren();
  detail.replaceChildren();
  $("choose-request").hidden = !item;
  if (!item) {
    $("stage-goal").textContent = "等待首条执行记录";
    return;
  }
  const { request, op, tool, program } = item;
  $("stage-list").value = item.first;
  $("previous").disabled = item.first === 0;
  $("next").disabled = $("stage-list").selectedIndex === model.rows.length - 1;
  const title = $("stage-goal");
  const name = commandNames[request.command] || request.command;
  const info = [name + " #" + request.request];
  if (item.end > item.begin) info.push("控制步 " + item.begin + " → " + item.end);
  if (Number.isFinite(op?.seconds)) info.push(fmt.precise(op.seconds));
  title.replaceChildren(node("span", info.join(" · "), "meta"));
  const composite = request.command === "execute" || request.command === "batch";
  const action = op && composite ? operationLabel(tool, op.submitted) : item.label;
  title.append(node("strong", action));
  if (op && item.plan && programGoal(request))
    title.append(node("span", programGoal(request), "program-goal"));
  if (item.issue) title.append(node("small", item.issue, "problem"));
  if (request.operations.length > 1) {
    request.operations.forEach((operation, i) => {
      const target = model.items[item.first + i];
      const b = button(i + 1 + " · " + target.tool, () => go(target.index));
      b.title = target === item ? "当前操作" : "查看本次请求中的第 " + (i + 1) + " 项操作";
      b.setAttribute("aria-pressed", String(target === item));
      list.append(b);
    });
    fitTabs(list, list.children[item.index - item.first]);
  }
  if (request.command === "execute" && request.payload.code)
    detail.append(codeBox("Python 程序", request.payload.code, "python"));
  if (op) {
    detail.append(codeBox("调用参数 · " + tool, op.submitted), codeBox("工具回执", op.receipt));
  } else if (program) {
    const dir = program.finish?.artifacts;
    if (dir) {
      const code = codeBox("Python 程序", "读取中…", "python");
      const pre = code.querySelector("pre");
      detail.append(code);
      fetch("artifacts/" + dir + "/program.py")
        .then((response) => {
          if (!response.ok) throw Error();
          return response.text();
        })
        .then((source) => code.replaceWith(codeBox("Python 程序", source, "python")))
        .catch(() => {
          pre.textContent = "未找到可读的程序文件";
        });
    }
    detail.append(codeBox("阶段记录", program.finish || program.start));
  } else if (item.frame) {
    detail.append(codeBox("观测记录", item.frame));
  } else {
    detail.append(codeBox("提交的请求", { command: request.command, payload: request.payload }));
  }
  detail.scrollTop = 0;
}

function playbackView(model, replay, state, goal, onChange, previous) {
  const video = $("run-video"),
    frame = $("frame"),
    mode = $("mode"),
    slider = $("scrubber");
  const hasVideo = !!replay.video,
    items = model.items;
  const options = new URLSearchParams(location.search);
  let movie = hasVideo && !options.has("requests"),
    camera = 0,
    current = null,
    segments = [],
    timer = null,
    locked = null;
  let frameIndex = 0;
  previous?.stop();
  const frames = model.frames || [];
  const useFrames = model.session && frames.length > 0;
  const count = useFrames ? frames.length : items.length;
  const available = hasVideo && count > 0;
  $("stage-list").replaceChildren(
    ...model.rows.map(({ request, first, label }) => new Option("#" + request.request + "  " + label, first)),
  );
  $("stage-list").onchange = () => go(Number($("stage-list").value));
  $("previous").onclick = () => go(model.rows[$("stage-list").selectedIndex - 1].first);
  $("next").onclick = () => go(model.rows[$("stage-list").selectedIndex + 1].first);
  slider.max = Math.max(0, count - 1);
  slider.oninput = () => {
    stop();
    showIndex(Number(slider.value));
  };
  const position = $("video-position"),
    note = $("video-note"),
    track = $("program-track");
  const caption = $("segment-caption");
  function drawTrack() {
    segments = mediaSegments(model, replay, video.duration);
    track.hidden = !movie || !segments.length;
    track.replaceChildren();
    const sequence = node("div", null, "segments");
    const labels = node("div", null, "segment-labels");
    segments.forEach((seg, i) => {
      const label = i + 1 + " · " + seg.label;
      const title = label + "  " + seg.start.toFixed(2) + "–" + seg.stop.toFixed(2) + " s";
      for (const parent of [sequence, labels]) {
        const b = button(parent === labels ? label : "", () => go(seg.items[0].index), "seg");
        b.title = title;
        b.setAttribute("aria-label", title);
        b.style.setProperty(
          "--color",
          ["#2e69d9", "#8259ca", "#1684ac", "#ca7426", "#4b57b9", "#bd547e"][i % 6],
        );
        if (parent === sequence) b.style.flexGrow = Math.max(0, seg.stop - seg.start);
        parent.append(b);
      }
    });
    track.append(sequence, labels);
    if (!movie) return;
    note.textContent = !segments.length
      ? "缺少与录像匹配的时间信息，可按请求查看操作。"
      : replay.timing
        ? "点击色带定位动作。查询和计划不推进控制步，可在「执行」中逐条查看。"
        : replay.sync === "behavior-sampled"
          ? "录像每 6 个控制步采样一次，按最近的采样画面定位。"
          : replay.sync === "dojo-merged"
            ? "按实际推进控制步的操作对齐三路相机。" +
              (model.extent < state.outcome.steps ? "末尾未返回画面的动作没有独立片段。" : "")
            : "按控制步估算录像位置，精确画面请切换到按请求回放。";
  }
  function updatePosition(time = video.currentTime) {
    if (!movie) return;
    const step = replay.timing && segments.length ? playbackStep(time, replay.timing) : null;
    position.textContent = [
      fmt.duration(time) + " / " + fmt.duration(video.duration),
      step != null ? "第 " + step + " 步" : null,
    ]
      .filter(Boolean)
      .join(" · ");
    track.style.setProperty("--playhead", Math.min(100, (time / video.duration) * 100 || 0) + "%");
  }
  function sync(time = video.currentTime) {
    if (!movie) return;
    updatePosition(time);
    if (locked != null && video.paused && Math.abs(time - locked) < 0.001) return;
    locked = null;
    const active = activeItem(segments, time);
    if (active && active !== current) select(active);
  }
  function showImage() {
    const choices = $("image-options"),
      missing = $("no-frame");
    const entry = useFrames ? frames[frameIndex] : null;
    const images = entry ? (entry.frame ? ["artifacts/" + entry.frame] : []) : current?.images || [];
    choices.replaceChildren();
    choices.hidden = images.length <= 1;
    if (camera >= images.length) camera = 0;
    if (images.length > 1)
      images.forEach((_, i) => {
        const b = button(state.outcome?.cameras?.[i] || "画面 " + (i + 1), () => {
          camera = i;
          showImage();
        });
        b.setAttribute("aria-pressed", String(camera === i));
        choices.append(b);
      });
    frame.hidden = !images.length;
    missing.hidden = !!images.length;
    if (images.length) frame.src = images[camera];
    else {
      frame.removeAttribute("src");
      if (entry?.observation) {
        missing.replaceChildren(codeBox("数值观测 · 第 " + entry.env_step + " 步", entry.observation));
      } else {
        missing.textContent = current ? "该请求没有返回相机画面" : "暂时没有相机画面";
        const jumps = node("div", null, "inline-links");
        const before = items.findLast((i) => i.index < current?.index && i.images.length);
        const after = items.find((i) => i.index > current?.index && i.images.length);
        if (before) jumps.append(button("上一张画面", () => go(before.index)));
        if (after) jumps.append(button("下一张画面", () => go(after.index)));
        if (jumps.childElementCount) missing.append(jumps);
      }
    }
    const index = entry ? frameIndex : (current?.index ?? 0);
    const number = (count ? index + 1 : 0) + " / " + count;
    position.textContent = entry ? "观测 " + number + " · 第 " + entry.env_step + " 步" : "记录 " + number;
    slider.value = index;
    note.textContent = entry
      ? entry.frame
        ? "沿当前执行路径查看相机观测。"
        : "本次会话只记录数值观测，可拖动进度条对照前后变化。"
      : "仅显示这次操作返回的画面。";
  }
  function select(item, fromFrame = false) {
    current = item;
    if (!fromFrame && useFrames) {
      const id = item?.program?.finish?.id ?? item?.frame?.id ?? Infinity;
      frameIndex = Math.max(
        0,
        frames.findLastIndex((f) => f.id <= id),
      );
    }
    showPlan(item, model, goal);
    showExecution(item, model, go);
    if (!movie) showImage();
    caption.replaceChildren();
    if (item) {
      const marker = node(
        "span",
        item.segment != null && movie
          ? "片段 " + (item.segment + 1) + " / " + segments.length
          : "请求 #" + item.request.request,
      );
      caption.append(marker, node("b", item.label));
      if (item.time != null && item.begin === item.end && movie)
        caption.append(node("small", "无单独动作段", "muted"));
    }
    if (movie && segments.length) {
      const which = item?.segment;
      for (const bar of track.children) {
        [...bar.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === which)));
      }
      const labels = track.lastElementChild;
      if (which != null) fitTabs(labels, labels.children[which]);
    }
    onChange(item);
  }
  function go(index) {
    const item = items[index];
    if (!item) return;
    stop();
    if (movie && item.time != null) {
      locked = item.time;
      video.currentTime = item.time;
      updatePosition();
    }
    select(item);
  }
  function showIndex(index) {
    if (useFrames) {
      frameIndex = index;
      const frame = frames[index];
      const item =
        items.find(
          (i) =>
            i.frame === frame ||
            (i.program && i.program.start.id <= frame.id && frame.id <= (i.program.finish?.id ?? Infinity)),
        ) ?? items.findLast((i) => i.program?.finish?.id <= frame.id && i.end === frame.env_step);
      select(item, true);
    } else select(items[index]);
  }
  function stop() {
    video.pause();
    clearInterval(timer);
    timer = null;
    $("play").textContent = "播放";
  }
  $("play").onclick = () => {
    if (timer) return stop();
    if (+slider.value === count - 1) showIndex(0);
    $("play").textContent = "暂停";
    timer = setInterval(() => {
      showIndex(+slider.value + 1);
      if (+slider.value >= count - 1) stop();
    }, 1200);
  };
  function showMode() {
    video.hidden = !movie;
    frame.hidden = $("no-frame").hidden = $("image-options").hidden = true;
    $("video-controls").hidden = !movie;
    $("scrub").hidden = movie || count < 2;
    track.hidden = !movie || !segments.length;
    mode.hidden = !available;
    mode.textContent = movie ? (useFrames ? "查看观测" : "按请求回放") : "返回录像";
    $("start-video").hidden = !movie || !video.paused || video.currentTime > 0;
    if (movie && video.readyState >= 1) {
      drawTrack();
      updatePosition();
    }
  }
  mode.onclick = () => {
    stop();
    movie = !movie;
    showMode();
    go(current?.index ?? 0);
    const url = new URL(location.href);
    if (movie) url.searchParams.delete("requests");
    else url.searchParams.set("requests", "1");
    history.replaceState(null, "", url);
  };
  frame.onerror = () => {
    if (movie || !frame.hasAttribute("src")) return;
    frame.hidden = true;
    $("no-frame").hidden = false;
    $("no-frame").textContent = "无法读取或核验本次返回的相机画面";
  };
  showMode();
  if (hasVideo) {
    $("download").hidden = false;
    $("download").href = replay.video;
    const next = $("next-case");
    $("autoplay").hidden = !next.hasAttribute("href");
    try {
      $("chain").checked = sessionStorage.getItem("roz-chain") === "true";
      $("speed").value = sessionStorage.getItem("roz-speed") || "1";
    } catch {}
    $("chain").onchange = () => {
      try {
        sessionStorage.setItem("roz-chain", String($("chain").checked));
      } catch {}
    };
    $("speed").onchange = () => {
      video.playbackRate = Number($("speed").value) || 1;
      try {
        sessionStorage.setItem("roz-speed", $("speed").value);
      } catch {}
    };
    video.onended = () => {
      if ($("chain").checked && next.hasAttribute("href")) location.assign(next.href + "?play=1#replay");
    };
    video.onloadedmetadata = () => {
      drawTrack();
      updatePosition();
      if (movie) {
        select(activeItem(segments, video.currentTime) || current);
        if (options.has("play")) video.play().catch(() => {});
      }
      $("speed").onchange();
    };
    // 低频 timeupdate 容易跳过很短的动作。支持逐帧通知时跟随实际呈现的帧。
    let frameCallback;
    function followFrame(_now, meta) {
      if (video.paused || !movie) return;
      sync(meta.mediaTime);
      frameCallback = video.requestVideoFrameCallback(followFrame);
    }
    video.onplay = () => {
      $("start-video").hidden = true;
      locked = null;
      sync();
      if (video.requestVideoFrameCallback) frameCallback = video.requestVideoFrameCallback(followFrame);
    };
    video.onpause = () => {
      if (frameCallback != null) video.cancelVideoFrameCallback(frameCallback);
      frameCallback = null;
    };
    $("start-video").onclick = () => video.play().catch(() => {});
    video.ontimeupdate = () => {
      if (frameCallback == null) sync();
    };
    video.onseeking = video.onseeked = () => sync();
    video.onerror = () => {
      movie = false;
      showMode();
      mode.hidden = true;
      select(current);
      note.textContent = "无法播放录像，已切换到相机画面。";
    };
    if (replay.poster) video.poster = replay.poster;
    video.src = replay.video;
  }
  select(items[0]);
  if (!movie && useFrames) showIndex(Math.max(0, frames.length - 1));
  return { go, stop };
}
