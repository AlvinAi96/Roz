// 解析同一轮的事件。只用已保存的会话证据定位画面和代码。
const evidencePanel = (() => {
  const branch = $("evidence-branch");
  const selector = $("evidence-select");
  const detail = $("evidence-detail");
  let index = new Map(),
    captures = new Map(),
    candidates = new Map();
  let segments = new Map(),
    branches = new Map(),
    rows = [];

  function setOptions(select, entries, previous) {
    select.replaceChildren(
      ...entries.map(([id, label]) => {
        const option = node("option", label);
        option.value = id;
        return option;
      }),
    );
    if (entries.some(([id]) => String(id) === previous))
      select.value = previous;
  }

  function label(event) {
    const labels = {
      grasp_check: "抓取检查",
      place_check: "放置检查",
      restored: "已恢复",
      restore_failed: "恢复失败",
      segment_finished: "程序结束",
      segment_rejected: "前置条件未通过",
      trajectory_execution: "轨迹停止",
      action_error: "推进异常",
      vla_inference_failed: "VLA 推理失败",
      vla_finished: "VLA 交还",
    };
    const status =
      event.result?.status || event.subtask?.status || event.consistency || "";
    return [
      "#" + event.id,
      "第 " + event.env_step + " 步",
      labels[event.kind],
      status,
    ]
      .filter(Boolean)
      .join(" · ");
  }

  function link(text, path) {
    const element = node("a", text);
    element.href =
      "artifacts/" + path.split("/").map(encodeURIComponent).join("/");
    element.target = "_blank";
    element.rel = "noopener";
    return element;
  }

  function userFrame(item) {
    const event = captures.get(item.obs_id);
    if (!event) return node("p", "原始帧缺失");
    const cap = event.capture;
    const card = node("figure");
    const image = node("img");
    image.src = link("", cap.artifacts.rgb).href;
    image.alt = cap.camera + " 第 " + cap.env_step + " 步";
    image.loading = "lazy";
    const caption = node(
      "figcaption",
      [cap.camera, "第 " + cap.env_step + " 步", "#" + event.id, item.target]
        .filter(Boolean)
        .join(" · "),
    );
    const list = node("p", undefined, "evidence-links");
    list.append(link("RGB", cap.artifacts.rgb));
    if (cap.artifacts.depth_preview)
      list.append(link("深度", cap.artifacts.depth_preview));
    const artifacts = candidates.get(item.candidate_id)?.artifacts;
    if (artifacts?.mask) list.append(link("分割掩码", artifacts.mask));
    if (artifacts?.points_base)
      list.append(link("点云", artifacts.points_base));
    card.append(image, caption, list);
    if (Number.isFinite(item.opening)) {
      card.append(
        node("small", "夹爪开度 " + (1000 * item.opening).toFixed(1) + " mm"),
      );
    }
    return card;
  }

  function latestFrame(event) {
    return [...captures.values()]
      .reverse()
      .find(
        (candidate) =>
          candidate.id <= event.id && candidate.branch === event.branch,
      );
  }

  function show() {
    const event = index.get(Number(selector.value));
    detail.replaceChildren();
    if (!event) {
      detail.append(node("p", "该分支暂无检查、失败或恢复记录", "muted"));
      return;
    }
    detail.append(
      node(
        "p",
        event.result?.reason ||
          event.reason ||
          event.reflection ||
          label(event),
      ),
    );
    const segment = segments.get(event.segment_no);
    if (segment) {
      const path =
        segment.artifacts ?? segment.request?.replace(/\/request\.json$/, "");
      if (path) {
        const links = node("p", undefined, "evidence-links");
        links.append(
          link("本段程序", path + "/program.py"),
          link("阶段目标与约束", path + "/request.json"),
        );
        detail.append(links);
      }
    }
    if (event.budget)
      detail.append(
        node(
          "p",
          "累计已确认 " +
            (event.budget.actions_confirmed ?? event.budget.actions_used) +
            " 步",
        ),
      );
    const observationRefs =
      event.result?.observations?.filter((o) => o.obs_id) || [];
    const fallback = latestFrame(event);
    const refs = observationRefs.length
      ? observationRefs
      : fallback
        ? [{ obs_id: fallback.capture.obs_id }]
        : [];
    if (refs.length) {
      const gallery = node("div", undefined, "evidence-frames");
      for (const ref of refs) gallery.append(userFrame(ref));
      detail.append(gallery);
    }
    const details = node("details");
    details.append(
      node("summary", "事件原文"),
      node("pre", JSON.stringify(event, null, 2)),
    );
    detail.append(details);
  }

  function filterBranch() {
    const items = rows.filter(
      (event) => !branch.value || event.branch === branch.value,
    );
    setOptions(
      selector,
      items.map((event) => [event.id, label(event)]),
      selector.value,
    );
    const selected = branches.get(branch.value);
    const source = selected?.source_branch ?? selected?.parent;
    $("evidence-lineage").textContent = source
      ? "存档分支 " + source + " · 检查点 " + selected.checkpoint +
        (selected.parent !== source ? " · 恢复前分支 " + selected.parent : "")
      : "";
    show();
  }

  branch.addEventListener("change", filterBranch);
  selector.addEventListener("change", show);
  return {
    render(events) {
      index = new Map(events.map((e) => [e.id, e]));
      captures = new Map(
        events
          .filter((e) => e.capture?.obs_id)
          .map((e) => [e.capture.obs_id, e]),
      );
      candidates = new Map(
        events.flatMap((e) =>
          (e.measurement?.candidates || []).map((c) => [c.candidate_id, c]),
        ),
      );
      segments = new Map(
        events
          .filter(
            (e) =>
              e.kind === "segment_started" || e.kind === "segment_finished",
          )
          .map((e) => [e.segment_no, e]),
      );
      branches = new Map(
        events
          .filter((e) => e.kind === "branch_started")
          .map((e) => [e.branch, e]),
      );
      rows = events.filter(
        (e) =>
          [
            "grasp_check",
            "place_check",
            "restored",
            "restore_failed",
            "segment_finished",
            "segment_rejected",
            "action_error",
            "vla_inference_failed",
            "vla_finished",
          ].includes(e.kind) ||
          (e.kind === "trajectory_execution" && e.result?.status !== "PASS"),
      );
      setOptions(
        branch,
        [
          ["", "所有分支"],
          ...[...new Set(events.map((e) => e.branch))].map((b) => [b, b]),
        ],
        branch.value,
      );
      filterBranch();
    },
  };
})();

refreshViewer();
