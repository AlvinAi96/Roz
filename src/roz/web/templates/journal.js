// 模型回执用会话秒数排序。一次 Agent 请求可以触发多个操作，也可以没有任何操作。
function callClocks(transcript, requests) {
  if (!Array.isArray(transcript) || transcript.length !== requests.length) return [];
  const times = [];
  for (const [i, t] of transcript.entries()) {
    const request = requests[i],
      args = t.arguments;
    if (
      !args ||
      !["host", "model"].includes(t.origin) ||
      args.command !== request.command ||
      JSON.stringify(args.payload) !== JSON.stringify(request.payload)
    )
      return [];
    const { received_offset_s: at, host_handling_s: handling, reply_send_s: delay } = t.timing || {};
    times.push({
      request: request.request,
      at,
      handling,
      sent: [at, handling, delay].every(Number.isFinite) ? at + handling + delay : null,
      wait: t.timing?.since_previous_reply_s,
      host: t.origin === "host",
      reply: t.reply,
      images: t.delivery?.images,
    });
  }
  return times;
}

function sessionActivity(events, requests, activity) {
  const call = events.find((e) => e.kind === "model_call" && e.call?.response?.tool_transcript)?.call;
  if (!call) return activity;
  const reply = call.response;
  return {
    ...activity,
    requestTimes: callClocks(reply.tool_transcript, requests),
    messages: reply.visible_messages,
    session_s: call.elapsed_s,
  };
}

// 批量查询和程序只交付最近一次带图操作的整组图片，连续重复帧可能被省略。
function deliveredFrames(request, clock) {
  if (!clock?.images) return [];
  const images = request?.operations.findLast((op) => op.images?.length)?.images || [];
  return clock.images === images.length ? images.map((file) => "policy-frames/" + file) : [];
}

function recordRows(model, events, activity, instruction, terminal, usage = usageByRequest(activity)) {
  const rows = [{ kind: "input", title: "任务指令", preview: instruction, output: instruction, at: 0 }];
  if (model.session) {
    const zero = Date.parse(events[0]?.time);
    for (const event of events) {
      const label = EVIDENCE_LABELS[event.kind];
      if (
        !label &&
        ![
          "plan_updated",
          "segment_started",
          "segment_finished",
          "model_call",
          "tool_started",
          "tool_finished",
          "checkpoint",
          "branch_started",
        ].includes(event.kind)
      )
        continue;
      const item = model.items.find(
        (i) =>
          i.frame?.id === event.id ||
          (i.program && i.program.start.id <= event.id && event.id <= (i.program.finish?.id ?? Infinity)),
      );
      const agent = ["model_call", "plan_updated", "segment_started"].includes(event.kind);
      const kind = agent ? "agent" : event.tool ? "tool" : label?.[0] === "输入" ? "input" : "system";
      const call = event.call;
      rows.push({
        kind,
        item,
        at: (Date.parse(event.time) - zero) / 1000,
        title: label?.[1] || event.kind,
        preview: event.tool || event.segment || call?.model,
        input: call?.request ?? event.arguments,
        output: call?.response ?? event.result ?? event,
        seconds: call?.elapsed_s ?? event.duration_s,
        usage:
          Number.isFinite(call?.usage?.input_tokens) && Number.isFinite(call?.usage?.output_tokens)
            ? {
                input: call.usage.input_tokens,
                output: call.usage.output_tokens,
                cached: call.usage.cached_input_tokens,
                tokens: call.usage.input_tokens + call.usage.output_tokens,
              }
            : null,
        images: event.frame ? ["artifacts/" + event.frame] : [],
      });
    }
  } else {
    const clock = new Map((activity.requestTimes || []).map((t) => [t.request, t]));
    const byCall = new Map();
    for (const event of events) {
      if (!event.call_id || !["tool_started", "tool_finished", "tool_failed"].includes(event.kind)) continue;
      if (!byCall.has(event.call_id)) byCall.set(event.call_id, []);
      byCall.get(event.call_id).push(event);
    }
    let previous = null;
    for (const { request, first, label } of model.rows) {
      const item = model.items[first],
        time = clock.get(request.request);
      const host = time ? time.host : request.command === "observe" && !previous;
      const title = (host ? "初始观测" : commandNames[request.command]) + " #" + request.request;
      const before = clock.get(previous?.request);
      const last = previous?.operations.map((o) => o.receipt).filter(Boolean) ?? [];
      const pictures = deliveredFrames(previous, before);
      rows.push({
        kind: host ? "system" : "agent",
        title,
        item,
        preview:
          request.command === "plan" && Array.isArray(request.payload.stages)
            ? request.payload.stages.map((s) => s?.goal).join(" → ") || label
            : label,
        at: time?.at,
        wait: time?.wait,
        handling: time?.handling,
        usage: host ? null : usage.assigned.get(request.request),
        task: !host && before?.host ? instruction : null,
        input: previous ? (before?.reply ?? (last.length ? last : undefined)) : instruction,
        inputLabel: previous ? (before?.reply ? "上次工具反馈" : "上一条请求的操作回执") : "任务输入",
        images: pictures,
        output: { command: request.command, payload: request.payload },
        outputLabel: host ? "宿主请求" : "提交的请求",
        feedback: host
          ? null
          : {
              reply: time?.reply,
              images: deliveredFrames(request, time),
              items: model.items.slice(first, first + request.operations.length),
            },
      });
      for (const [index, op] of request.operations.entries()) {
        const current = model.items[first + index];
        rows.push({
          kind: "tool",
          title: current.tool,
          item: current,
          preview:
            current.issue || (op.receipt?.feedback?.status ?? op.receipt?.status ?? "操作 #" + op.operation),
          input: op.submitted,
          output: op.receipt,
          images: current.images,
          seconds: op.seconds,
          at: time?.at,
          operation: op.operation,
          issue: current.issue,
          nested: byCall.get(current.callId),
        });
      }
      previous = request;
    }
    if (activity.messageTimes?.length && activity.messageTimes.length === activity.messages?.length) {
      activity.messages.forEach((text, i) =>
        rows.push({
          kind: "agent",
          title: "文字回复",
          at: activity.messageTimes[i],
          preview: text,
          outputLabel: "模型输出",
          output: text,
        }),
      );
      rows.sort((a, b) => a.at - b.at);
    } else if (activity.messages?.length)
      rows.push({
        kind: "agent",
        title: "会话结束",
        at: activity.session_s,
        preview: activity.messages.join(" "),
        outputLabel: "会话内的可见回复 · 未单独计时",
        output: activity.messages.join("\n\n"),
      });
  }
  if (terminal.available)
    rows.push({ kind: "system", title: "宿主判定", preview: terminal.status, output: terminal });
  return rows;
}

// 紧凑显示坐标和关节数组。高亮只创建文本节点，复制时保留原始内容。
function formatted(value) {
  if (typeof value === "string") return value;
  return JSON.stringify(value, null, 2)?.replace(/\[\n[\d \n.,eE+-]+\]/g, (raw) => {
    const flat = raw.replace(/\s/g, "").replaceAll(",", ", ");
    return flat.length <= 200 ? flat : raw;
  });
}

function codeBox(title, value, syntax = "json") {
  const box = node("div", null, "codebox");
  const caption = node("div", title, "code-head");
  const content = formatted(value);
  if (navigator.clipboard && content) {
    caption.append(
      button(
        "复制",
        async (e) => {
          const b = e.currentTarget;
          try {
            await navigator.clipboard.writeText(content);
            b.textContent = "已复制";
          } catch {
            b.textContent = "请手动复制";
          }
          setTimeout(() => {
            b.textContent = "复制";
          }, 1500);
        },
        "copy",
      ),
    );
  }
  const pre = node("pre", null, syntax);
  if (!content || content.length > 40000) pre.textContent = content ?? "未记录";
  else {
    const tokens =
      syntax === "json"
        ? /("(?:[^"\\]|\\.)*")(?=\s*:)|"(?:[^"\\]|\\.)*"|\b(?:true|false|null)\b/g
        : /(\b(?:call|if|elif|else|for|in|return|break|True|False|None|and|or|not)\b)|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|#[^\n]*/g;
    let offset = 0;
    for (const part of content.matchAll(tokens)) {
      pre.append(content.slice(offset, part.index), node("span", part[0], part[1] ? "keyword" : "literal"));
      offset = part.index + part[0].length;
    }
    pre.append(content.slice(offset));
  }
  box.append(caption, pre);
  return box;
}

function filmstrip(images, label) {
  const strip = node("div", null, "filmstrip");
  images.forEach((src, i) => {
    const a = node("a"),
      img = node("img");
    a.href = img.src = src;
    a.target = "_blank";
    a.rel = "noopener";
    img.alt = label + " " + (i + 1);
    img.loading = "lazy";
    a.append(img);
    strip.append(a);
  });
  return strip;
}

function agentDetails(row, box) {
  const incoming = node("div", null, "exchange");
  const outgoing = node("div", null, "exchange");
  const result = node("div", null, "exchange feedback");
  const feedback = row.feedback;
  const { command, payload } = row.output;
  incoming.append(node("h3", "模型输入 · 本次新增"));
  if (row.task) incoming.append(node("p", row.task));
  const budget = row.input?.policy_budget;
  if (Number.isInteger(budget?.requests_left) && Number.isInteger(budget?.operations_left))
    incoming.append(
      node(
        "p",
        "剩余请求 " + budget.requests_left + " 次 · 剩余操作 " + budget.operations_left + " 次",
        "meta",
      ),
    );
  if (row.images.length) incoming.append(filmstrip(row.images, "输入画面"));
  if (row.input != null) {
    incoming.append(codeBox(row.inputLabel, row.input));
  } else if (!row.task) incoming.append(node("p", "未记录上次反馈", "muted"));
  outgoing.append(node("h3", "模型输出"));
  if (command === "execute" && typeof payload.code === "string") {
    if (payload.goal) outgoing.append(node("p", payload.goal));
    outgoing.append(codeBox("Python 程序", payload.code, "python"));
    const raw = node("details", null, "subcalls");
    raw.append(node("summary", "查看完整请求"), codeBox("提交的请求", row.output));
    outgoing.append(raw);
  } else outgoing.append(codeBox("提交的请求", row.output));
  result.append(node("h3", "执行反馈"));
  const list = node("div", null, "op-results");
  feedback.items.forEach(({ tool, issue, op }, i) => {
    const badge = node(
      "span",
      (issue ? "" : "✓ ") + tool + (issue ? " · " + issue : ""),
      issue ? "problem" : "",
    );
    badge.title = "第 " + (i + 1) + " 项操作 · " + (issue || "工具已返回") + " · " + fmt.precise(op.seconds);
    list.append(badge);
  });
  if (list.childElementCount) result.append(list);
  if (feedback.images.length) result.append(filmstrip(feedback.images, "本次返回的画面"));
  const raw = feedback.reply ?? feedback.items.map((item) => item.op.receipt).filter(Boolean);
  if (feedback.reply || raw.length) {
    const detail = node("details", null, "subcalls");
    detail.append(node("summary", feedback.reply ? "查看返回给模型的反馈" : "查看操作回执"));
    detail.ontoggle = () => {
      if (detail.open && detail.children.length === 1) detail.append(codeBox("反馈内容", raw));
    };
    result.append(detail);
  } else result.append(node("p", "未记录反馈", "muted"));
  box.append(incoming, outgoing, result);
}

function journalView(rows, select) {
  const names = { all: "全部", input: "输入", agent: "Agent", tool: "工具", system: "其他" };
  const searchIndex = new Map(),
    open = new Set();
  let current = null,
    kind = "all",
    only = false,
    limit = 80,
    buttons = [];
  function details(row, box) {
    const meta = [
      row.usage ? tokenHint(row.usage) : null,
      Number.isFinite(row.wait) ? "等待 " + fmt.precise(row.wait) : null,
      Number.isFinite(row.handling) ? "宿主处理 " + fmt.precise(row.handling) : null,
    ].filter(Boolean);
    if (meta.length) box.append(node("p", meta.join(" · "), "meta timing"));
    if (row.feedback) return agentDetails(row, box);
    if (row.input != null) box.append(codeBox(row.inputLabel || "输入", row.input));
    if (row.output != null) box.append(codeBox(row.outputLabel || "输出", row.output));
    if (row.nested?.length) {
      const nested = node("details", null, "subcalls");
      nested.append(node("summary", "展开工具内部调用"));
      nested.ontoggle = () => {
        if (nested.open && nested.children.length === 1) nested.append(codeBox("按事件顺序", row.nested));
      };
      box.append(nested);
    }
    if (row.images?.length) box.append(filmstrip(row.images, "操作返回的画面"));
  }
  function renderRow(row) {
    const outer = node("article", null, "event " + row.kind + (row.issue ? " problem" : ""));
    const line = node("div", null, "event-line"),
      content = node("div", null, "io");
    const toggle = button(
      "",
      () => {
        if (open.has(row)) open.delete(row);
        else open.add(row);
        expand();
      },
      "event-toggle",
    );
    const type = node("span", null, "role");
    type.append(icon(row.kind), names[row.kind]);
    const title = node("b", row.title);
    const info = node("span", row.preview, "snippet");
    const at = node("span", Number.isFinite(row.at) ? "+" + row.at.toFixed(2) + " s" : "—", "at");
    at.title = row.operation ? "所属请求到达时间" : "距会话开始的时间";
    const cost = node("span", null, "event-cost");
    const meter = node("span", null, "row-tokens");
    if (row.usage || row.feedback) {
      meter.title = tokenHint(row.usage);
      meter.setAttribute("aria-label", meter.title);
      if (row.usage?.shared) meter.textContent = "共用 " + row.usage.shared;
      else if (row.usage) {
        meter.append(
          node("span", "↓ " + row.usage.input.toLocaleString("en-US")),
          node("span", "↑ " + row.usage.output.toLocaleString("en-US")),
        );
      } else meter.textContent = "—";
    }
    if (Number.isFinite(row.seconds)) {
      cost.textContent = fmt.precise(row.seconds);
    } else if (Number.isFinite(row.wait)) {
      cost.textContent = row.wait.toFixed(2) + " s";
      cost.title = "上次反馈发出后到本次请求到达的间隔，含通信和模型等待";
    }
    toggle.append(icon("down"), type, title, info, at, meter, cost);
    line.append(toggle);
    if (row.item) {
      const jump = button(
        "",
        () => {
          select(row.item.index);
          $("replay").scrollIntoView();
        },
        "jump",
      );
      jump.append(icon("video"));
      line.append(jump);
      buttons.push([outer, row, jump]);
    }
    function expand() {
      const visible = open.has(row);
      toggle.setAttribute("aria-expanded", String(visible));
      content.hidden = !visible;
      if (visible && !content.childElementCount) details(row, content);
    }
    expand();
    outer.append(line, content);
    return outer;
  }
  const matchesCurrent = (row) => !!current && row.item?.first === current.first;
  function highlight() {
    for (const [el, row, jump] of buttons) {
      el.classList.toggle("related", matchesCurrent(row));
      const at = row.item.time;
      jump.title = Number.isFinite(at) ? "定位到录像 " + at.toFixed(2) + " 秒" : "定位到这条请求";
      jump.setAttribute("aria-label", jump.title);
      if (Number.isFinite(at) && jump.childElementCount === 1) jump.append(node("span", fmt.duration(at)));
    }
  }
  function draw() {
    const q = $("filter").value.trim().toLowerCase();
    const subset = rows.filter((row) => {
      if (only && !matchesCurrent(row)) return false;
      if (!q) return true;
      if (!searchIndex.has(row))
        searchIndex.set(
          row,
          JSON.stringify([
            row.title,
            row.preview,
            row.task,
            row.input,
            row.output,
            row.feedback?.reply,
            row.nested,
          ]).toLowerCase(),
        );
      return searchIndex.get(row).includes(q);
    });
    $("kinds").replaceChildren(
      ...Object.entries(names).map(([key, label]) => {
        const b = button(
          label,
          () => {
            kind = key;
            limit = 80;
            draw();
          },
          "",
        );
        b.setAttribute("aria-pressed", String(kind === key));
        b.append(node("span", key === "all" ? subset.length : subset.filter((r) => r.kind === key).length));
        return b;
      }),
    );
    const chosen = kind === "all" ? subset : subset.filter((r) => r.kind === kind);
    $("event-count").textContent = "共 " + chosen.length + " 条 · 按发生顺序";
    buttons = [];
    $("events").replaceChildren(...chosen.slice(0, limit).map(renderRow));
    if (!chosen.length) $("events").append(node("div", "没有符合条件的记录", "empty"));
    $("more-events").hidden = chosen.length <= limit;
    $("more-events").textContent = "加载更多 · 剩余 " + Math.max(0, chosen.length - limit) + " 条";
    highlight();
  }
  $("filter").oninput = () => {
    limit = 80;
    draw();
  };
  $("current-log").setAttribute("aria-pressed", "false");
  $("current-log").onclick = () => {
    only = !only;
    $("current-log").setAttribute("aria-pressed", String(only));
    limit = 80;
    draw();
  };
  $("more-events").onclick = () => {
    limit += 80;
    draw();
  };
  draw();
  return (item) => {
    $("current-log").disabled = !item;
    if (current?.first === item?.first) {
      highlight();
      return;
    }
    current = item;
    if (only) draw();
    else highlight();
  };
}

if (typeof module !== "undefined") module.exports = { callClocks, sessionActivity, recordRows, formatted };
