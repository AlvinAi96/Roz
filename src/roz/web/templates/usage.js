// 按宿主计数。首帧也经 Policy.handle，计划等请求可以不产生操作。
function policyCounts(model, state, replay, activity) {
  const libero = replay.suite === "libero" || state.backend?.startsWith("libero");
  const calls = activity.limits?.calls ?? replay.max_calls ?? (libero ? state.limits?.programs : null);
  const steps = state.limits?.actions ?? replay.max_steps;
  const last = model.items.findLast((item) => item.op);
  return {
    steps,
    calls,
    requests: activity.counts?.requests ?? model.rows.at(-1)?.request.request,
    operations: activity.counts?.operations ?? last?.op.operation ?? 0,
  };
}

// 每次更新结算自上次更新以来的用量。按接收顺序关联，不能用数组下标、行数或耗时均分。
// 只在前后两次更新间有唯一一条已回复的模型请求时标在该行。相邻请求共用的整笔留在总数中。
function usageByRequest(activity) {
  const updates = activity.usage || [],
    clocks = activity.requestTimes || [],
    assigned = new Map();
  const total = updates.reduce((sum, u) => sum + u.tokens, 0);
  const summary = { assigned, total, unassigned: total, hasTotal: Number.isFinite(activity.tokens) };
  if (
    !clocks.length ||
    !updates.length ||
    (Number.isFinite(activity.tokens) && activity.tokens !== total) ||
    clocks.some(
      (c, i) =>
        !Number.isFinite(c.at) ||
        !Number.isFinite(c.sent) ||
        c.sent < c.at ||
        (i && (clocks[i - 1].request >= c.request || clocks[i - 1].sent > c.at)),
    ) ||
    updates.some((u, i) => !Number.isFinite(u.at) || (i && u.at <= updates[i - 1].at))
  )
    return summary;
  let pos = 0;
  for (const [index, u] of updates.entries()) {
    const first = pos;
    while (pos < clocks.length && clocks[pos].at <= u.at) pos++;
    const group = clocks.slice(first, pos).filter((t) => !t.host);
    if (!group.length || group.at(-1).sent > u.at) continue;
    // 同一段时间内同时有可见文字与工具请求时，不把整笔用量记在工具名下。
    if (activity.messageTimes?.some((t) => t > (updates[index - 1]?.at ?? 0) && t <= u.at)) continue;
    if (group.length > 1) {
      const shared = "#" + group[0].request + "–" + group.at(-1).request;
      for (const t of group) assigned.set(t.request, { shared, combined: u });
    } else {
      assigned.set(group[0].request, u);
      summary.unassigned -= u.tokens;
    }
  }
  return summary;
}

function tokenHint(u) {
  if (!u) return "未记录可单独核对的用量";
  if (u.shared) return "请求 " + u.shared + " 共用，未拆分 · " + tokenHint(u.combined);
  const n = (value) => value.toLocaleString("en-US");
  return [
    "输入 " + n(u.input),
    Number.isFinite(u.cached) ? "其中缓存 " + n(u.cached) : null,
    "输出 " + n(u.output),
    "合计 " + n(u.tokens) + " Tokens",
    Number.isFinite(u.at) ? "按用量更新时间关联" : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

function usageNote(summary) {
  if (!summary.total) return summary.hasTotal ? "仅有回合 Token 总量，无法按请求拆分。" : "";
  const parts = ["↓ 输入 · ↑ 输出（Token）", "按用量更新时间关联"];
  if (summary.unassigned)
    parts.push("另有 " + summary.unassigned.toLocaleString("en-US") + " Token 仅计入回合总量");
  return parts.join("　");
}
