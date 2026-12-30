// 同一条请求可以没有操作，也可以产生多次调用。仅展示每次操作自己返回的画面。
function requestTimeline(requests) {
  const items = [],
    calls = [],
    issues = [],
    rows = [];
  for (const request of requests) {
    const first = items.length;
    const operations = request.operations;
    for (const op of operations) {
      const args = op.submitted;
      const tool =
        typeof args?.op === "string"
          ? args.op
          : Array.isArray(args)
            ? request.command
            : Object.keys(args || {}).join(" + ") || request.command;
      const reply = op.receipt;
      const status = reply?.feedback?.status || reply?.status;
      const issue = !reply
        ? "缺少回执"
        : !op.ok || status === "FAIL" || reply.accepted === false
          ? "执行未通过"
          : status === "partial"
            ? "部分执行"
            : status === "UNKNOWN"
              ? "结果未知"
              : "";
      if (issue) issues.push({ at: items.length, issue, tool });
      items.push({ request, op, first, tool, issue });
      calls.push({ kind: "tool_started", tool });
      if (reply)
        calls.push({
          kind: op.ok ? "tool_finished" : "tool_failed",
          tool,
          duration_s: op.seconds,
        });
    }
    if (!operations.length) items.push({ request, first });
    rows.push({ request, first, label: request.payload.goal || items[first].tool || request.command });
  }
  return { items, calls, issues, rows };
}

const commandNames = {
  observe: "观测",
  plan: "计划",
  tool: "工具",
  batch: "批量查询",
  execute: "程序",
  finish: "结束",
};

function requestLabel(item) {
  const { request, tool } = item;
  if (request.payload.goal) return request.payload.goal;
  if (request.command === "batch") return "批量查询 · " + request.operations.length + " 项";
  if (request.command !== "tool") return commandNames[request.command];
  const names = {
    observe: "观察场景",
    grasp_visible: "抓取目标",
    place_visible: "放置目标",
    step: "执行控制动作",
    move: "移动机械臂",
    base: "移动底盘",
    left: "左臂",
    right: "右臂",
    left_grip: "左夹爪",
    right_grip: "右夹爪",
    hold: "保持姿态",
    pixels: "像素定位",
    torso: "调整躯干",
    measure: "测量",
    plan_motion: "规划路径",
    execute_joint_path: "执行轨迹",
  };
  if (tool === "gripper")
    return { open: "张开夹爪", close: "闭合夹爪" }[request.payload.command] || "调整夹爪";
  return (
    tool
      ?.split(" + ")
      .map((k) => (Object.hasOwn(names, k) ? names[k] : k))
      .join(" + ") || "工具"
  );
}

// 用 call_id 配对同一次操作的起止事件。编号、顺序或步数不符时不猜测位置。
function operationSpans(events, operations) {
  const ends = new Map(),
    starts = [];
  for (const e of events) {
    if (e.tool !== "operation") continue;
    if (e.kind === "call_started") starts.push(e);
    if (e.kind === "call_finished" || e.kind === "call_failed") ends.set(e.call_id, e);
  }
  if (!starts.length || starts.length !== operations.length || ends.size !== starts.length) return null;
  let last = 0;
  const spans = [];
  for (const [i, start] of starts.entries()) {
    const end = ends.get(start.call_id);
    if (
      operations[i].op.operation !== i + 1 ||
      !end ||
      !start.call_id ||
      end.id <= start.id ||
      !Number.isInteger(start.env_step) ||
      !Number.isInteger(end.env_step) ||
      start.env_step !== last ||
      end.env_step < last ||
      end.branch !== start.branch
    )
      return null;
    spans.push({ callId: start.call_id, begin: start.env_step, end: end.env_step });
    last = end.env_step;
  }
  return spans;
}

function policyTimeline(requests, events, replay, state) {
  const model = requestTimeline(requests);
  const operations = model.items.filter((item) => item.op);
  const spans = operationSpans(events, operations);
  const merged = replay.sync === "dojo-merged";
  let cursor = 0,
    operation = 0,
    plan = null,
    version = 0,
    valid = true,
    initial = null,
    sample = 0;
  for (const [index, item] of model.items.entries()) {
    const { request, op } = item;
    if (
      request.command === "plan" &&
      Array.isArray(request.payload.stages) &&
      index === item.first &&
      request.payload.stages.every((stage) => typeof stage?.goal === "string")
    ) {
      plan = { stages: request.payload.stages, number: request.request, version: ++version };
    }
    const span = op && spans?.[operation++];
    let end = cursor;
    if (span) end = span.end;
    else if (merged) {
      // 同步三路相机时，只有扣除控制步的操作才在合成录像中新增一帧。
      const remaining = op?.receipt?.remaining;
      if (Number.isInteger(remaining)) {
        initial ??= remaining;
        end = initial - remaining;
      }
      if (end > cursor) sample++;
      item.sample = sample;
    } else if (state.outcome && Number.isInteger(op?.receipt?.step)) {
      end = op.receipt.step;
    }
    if (end < cursor) valid = false;
    Object.assign(item, {
      index,
      plan,
      begin: cursor,
      end,
      callId: span?.callId,
      label: requestLabel(item),
      images: (op?.images || []).map((file) => "policy-frames/" + file),
    });
    cursor = end;
  }
  const target = replay.timing?.steps ?? state.outcome?.steps;
  model.versions = version;
  model.samples = sample;
  model.extent = valid && (merged ? cursor <= target : target === cursor) ? cursor : 0;
  return model;
}

// 旧的本地会话没有 policy-events。按当时生效的计划和存档路径还原观测与程序。
function sessionTimeline(state, history, frames) {
  const items = [],
    rows = [];
  const pictures = (e) => (e?.frame ? ["artifacts/" + e.frame] : []);
  for (const program of history.programs) {
    const { start, finish, stage } = program;
    const version = history.versions.findLast(
      (v) => v.event.branch === start.branch && v.event.id <= start.id,
    );
    const frame = frames.findLast((f) => f.id <= (finish?.id ?? Infinity));
    const first = items.length;
    const request = {
      request: start.segment_no ?? first + 1,
      command: "execute",
      operations: [],
      payload: { goal: stage.goal || stage.title || stage.id },
    };
    const item = {
      request,
      first,
      index: first,
      program,
      label: requestLabel({ request }),
      begin: start.env_step,
      end: finish?.env_step ?? start.env_step,
      images: pictures(frame),
      plan: version && { stages: version.plan, version: history.versions.indexOf(version) + 1 },
    };
    items.push(item);
    rows.push({ request, first, label: item.label });
  }
  if (!items.length) {
    for (const f of frames) {
      const index = items.length;
      const request = { request: f.id, command: "observe", operations: [], payload: {} };
      const item = {
        request,
        first: index,
        index,
        label: f.camera || "观测",
        images: pictures(f),
        frame: f,
        plan: state.plan?.length ? { stages: state.plan } : null,
        begin: f.env_step,
        end: f.env_step,
      };
      items.push(item);
      rows.push({ request, first: index, label: item.label });
    }
  }
  return {
    items,
    rows,
    session: true,
    frames,
    versions: history.versions.length,
    plan: state.plan,
    extent: state.branch === "main" ? items.at(-1)?.end : 0,
  };
}

if (typeof module !== "undefined")
  module.exports = { requestTimeline, requestLabel, operationSpans, policyTimeline, sessionTimeline };
