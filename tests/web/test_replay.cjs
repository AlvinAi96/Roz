// 浏览器按 HTML 里的顺序加载脚本。这里只使用纯函数，无需相机、模型或浏览器。
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { runInNewContext } = require("node:vm");
const source = ["playback", "timeline", "requests", "usage", "journal"]
  .map((name) => readFileSync(join(__dirname, "../../src/roz/web/templates", name + ".js"), "utf8"))
  .join("\n");
const {
  policyTimeline,
  mediaSegments,
  activeItem,
  sessionActivity,
  recordRows,
  formatted,
  usageByRequest,
  policyCounts,
  tokenHint,
} = runInNewContext(
  source +
    "\n({policyTimeline,mediaSegments,activeItem,sessionActivity,recordRows,formatted,usageByRequest,policyCounts,tokenHint})",
);

const op = (operation, receipt, tool = "move") => ({
  operation,
  submitted: { op: tool },
  receipt,
  ok: true,
  seconds: 0.1,
  images: [],
});
const request = (n, command, operations, payload = {}) => ({ request: n, command, payload, operations });
const plan = (id, goal) => request(id, "plan", [], { stages: [{ id: "a", goal }] });

function operation(number, begin, end) {
  const meta = { call_id: "op" + number, tool: "operation", branch: "main" };
  return [
    { ...meta, id: number * 2, kind: "call_started", env_step: begin },
    { ...meta, id: number * 2 + 1, kind: "call_finished", env_step: end },
  ];
}

test("按真实控制步定位，查询不占视频段，程序内的操作与计划版本分别跟随", () => {
  const calls = [
    request(1, "observe", [op(1, {}, "observe")]),
    plan(2, "先拿起"),
    request(3, "execute", [op(2, {}), op(3, {})], { goal: "抓取", code: "call({})" }),
    plan(4, "再放下"),
    request(5, "tool", [op(4, {}, "measure")]),
    request(6, "tool", [op(5, {})]),
  ];
  const events = [
    [1, 0, 0],
    [2, 0, 4],
    [3, 4, 8],
    [4, 8, 8],
    [5, 8, 10],
  ].flatMap((args) => operation(...args));
  const replay = { timing: { steps: 10, fps: 10 } };
  const model = policyTimeline(calls, events, replay, {});
  const segments = mediaSegments(model, replay, 1.1);
  assert.equal(model.items[0].plan, null);
  assert.equal(segments.length, 2);
  assert.equal(segments[0].items.length, 2);
  assert.equal(activeItem(segments, 0).op.operation, 2);
  assert.equal(activeItem(segments, 0.4).op.operation, 2);
  assert.equal(activeItem(segments, 0.5).op.operation, 3);
  assert.equal(activeItem(segments, 0.8).plan.stages[0].goal, "先拿起");
  assert.equal(activeItem(segments, 0.9).plan.stages[0].goal, "再放下");
  assert.equal(model.items[5].time, 0.8);
  assert.equal(model.items[5].segment, undefined);
  assert.equal(mediaSegments(policyTimeline(calls, events.slice(1), replay, {}), replay, 1.1).length, 0);
  assert.equal(mediaSegments(model, replay, 12).length, 0);
});

test("RoboDojo 按剩余控制步变化定位，忽略只重拍画面的请求和末帧停留", () => {
  const calls = [100, 85, 85, 63, 45].map((remaining, i) =>
    request(i + 1, i ? "tool" : "observe", [op(i + 1, { remaining, frame: i + 1 })]),
  );
  const replay = { sync: "dojo-merged" };
  const model = policyTimeline(calls, [], replay, { outcome: { steps: 55 } });
  const segments = mediaSegments(model, replay, 2);
  assert.equal(segments.length, 3);
  assert.equal(model.items[2].time, 6 / 25);
  assert.equal(model.items[2].segment, undefined);
  assert.equal(activeItem(segments, 13 / 25).op.operation, 4);
  assert.equal(activeItem(segments, 1.99).op.operation, 5);
  assert.equal(mediaSegments(model, replay, 2.25).length, 0);
});

test("采样视频校验时长，独立机位按控制步估算且排除首尾停留", () => {
  const calls = [0, 6, 12].map((step, i) => request(i + 1, "tool", [op(i + 1, { step })]));
  const ranges = (sync, duration) => {
    const replay = { sync };
    return mediaSegments(policyTimeline(calls, [], replay, { outcome: { steps: 12 } }), replay, duration);
  };
  assert.equal(ranges("behavior-sampled", 0.8)[1].start, 0.4);
  assert.equal(ranges("behavior-sampled", 5).length, 0);
  assert.equal(ranges("twin-replay", 5)[1].start, 2.48);
  assert.equal(ranges(null, 5).length, 0);
  calls[1].operations[0].receipt.step = 14;
  assert.equal(ranges("twin-replay", 5).length, 0);
});

test("Agent 行展示上次输入、本次输出和执行反馈，用量合并到对应调用", () => {
  const requests = [request(1, "observe", [op(1, {})]), request(2, "tool", [op(2, {})], { op: "move" })];
  const events = [
    {
      kind: "model_call",
      call: {
        response: {
          tool_transcript: requests.map((q, i) => ({
            origin: i ? "model" : "host",
            arguments: { command: q.command, payload: q.payload },
            timing: { received_offset_s: i + 1, host_handling_s: 0.2, reply_send_s: 0.1 },
            reply: { step: i },
            delivery: { images: 0 },
          })),
        },
      },
    },
  ];
  const usage = [{ at: 2.5, input: 4, output: 2, tokens: 6, cached: 1 }];
  const a = sessionActivity(events, requests, { usage });
  const model = policyTimeline(requests, [], {}, {});
  const rows = recordRows(model, events, a, "move", { available: true, status: "PASS" });
  assert.equal(rows[0].kind, "input");
  const agents = rows.filter((r) => r.kind === "agent");
  assert.equal(agents.length, 1);
  const row = agents[0];
  assert.equal(row.usage, usage[0]);
  assert.match(tokenHint(row.usage), /输入 4 .*缓存 1 .*输出 2/);
  assert.equal(row.item.request.request, 2);
  assert.equal(row.input.step, 0);
  assert.equal(row.task, "move");
  assert.equal(row.output.payload.op, "move");
  assert.equal(row.feedback.reply.step, 1);
  assert.equal(row.feedback.items[0].op.operation, 2);
  assert.equal(rows[4].seconds, 0.1);
  assert.equal(rows[4].usage, undefined);
  assert.equal(
    rows.some((r) => /用量回执|累计用量/.test(r.title)),
    false,
  );
  assert.equal(rows.at(-1).preview, "PASS");
  events[0].call.response.tool_transcript[1].arguments.payload = { op: "other" };
  assert.equal(sessionActivity(events, requests, {}).requestTimes.length, 0);
  assert.equal(
    recordRows(model, [], {}, "move", { available: false }).some((e) => e.title === "宿主判定"),
    false,
  );
});

test("紧凑显示数组，复制数值和字符串无损", () => {
  const args = {
    left: [1, 0, -0.000000000002],
    right: [
      [0, 1],
      [1, 0],
    ],
    code: "if a:\n  call([])",
  };
  const shown = formatted(args);
  assert.match(shown, /"left": \[1, 0, -2e-12\]/);
  assert.deepEqual(JSON.parse(shown), args);
});

test("模型用量按时序配对，首帧、并行请求、额外用量和结尾回复不摊派", () => {
  const requestTimes = [1, 2, 3, 4, 5].map((request) => ({
    request,
    at: request,
    sent: request + 0.1,
    host: request === 1,
  }));
  const usage = [1.3, 2.2, 2.7, 4.8, 5.1, 5.5].map((at) => ({
    at,
    tokens: 7,
    input: 4,
    output: 3,
    cached: 2,
  }));
  const { assigned, unassigned } = usageByRequest({ requestTimes, usage, tokens: 42 });
  assert.equal(assigned.has(1), false);
  assert.equal(assigned.get(2), usage[1]);
  assert.equal(assigned.get(3).shared, "#3–4");
  assert.equal(assigned.get(4).tokens, undefined);
  assert.equal(assigned.get(5), usage[4]);
  assert.equal(unassigned, 28);
  assert.equal(usageByRequest({ requestTimes, usage, tokens: 43 }).assigned.size, 0);
  assert.equal(usageByRequest({ requestTimes, usage: usage.slice().reverse() }).assigned.size, 0);
  assert.equal(usageByRequest({ requestTimes, usage: [] }).assigned.size, 0);
  requestTimes[1].sent = null;
  assert.equal(usageByRequest({ requestTimes, usage }).assigned.size, 0);
});

test("程序只消耗一次请求，计实际操作数。LIBERO 不用程序次数替代操作次数", () => {
  const calls = [
    request(1, "observe", [op(1, {})]),
    plan(2, "计划"),
    request(4, "execute", [op(2, {}), op(3, {})], { code: "result=1", goal: "测量" }),
    request(5, "finish", []),
  ];
  const model = policyTimeline(calls, [], {}, {});
  for (const suite of ["libero", "robotwin", "robodojo", "behavior"]) {
    const state =
      suite === "libero" ? { limits: { programs: 128, actions: 10000 }, budget: { programs_used: 1 } } : {};
    const replay = suite === "libero" ? { suite } : { suite, max_calls: 128, max_steps: 10000 };
    const counter = policyCounts(model, state, replay, {});
    assert.equal(counter.requests, 5);
    assert.equal(counter.operations, 3);
    assert.equal(counter.calls, 128);
    assert.equal(counter.steps, 10000);
  }
  assert.equal(
    policyCounts(model, {}, {}, { limits: { calls: 80 }, counts: { requests: 6, operations: 3 } }).requests,
    6,
  );
  assert.equal(policyCounts(model, {}, {}, {}).calls, null);
});

test("程序只附最后一组送达图片，未送达、顺序不明或数量不符时不补图", () => {
  const reqs = [
    request(1, "observe", [{ ...op(1, {}), images: ["initial"] }]),
    request(
      2,
      "execute",
      [{ ...op(2, {}), images: ["earlier"] }, { ...op(3, {}), images: ["last-a", "last-b"] }, op(4, {})],
      { code: "result=1" },
    ),
    request(3, "tool", [op(5, {})]),
  ];
  const model = policyTimeline(reqs, [], {}, {});
  for (const n of [0, 1, 2, 3]) {
    const requestTimes = [
      { request: 1, host: true, images: 1 },
      { request: 2, images: n },
      { request: 3, images: 0 },
    ];
    const rows = recordRows(model, [], { requestTimes, tokens: 100 }, "演示", { available: false }).filter(
      (r) => r.kind === "agent",
    );
    assert.equal(rows.length, 2);
    assert.equal(rows[0].images[0], "policy-frames/initial");
    assert.equal(rows[0].feedback.items.length, 3);
    assert.deepEqual(
      Array.from(rows[1].images),
      n === 2 ? ["policy-frames/last-a", "policy-frames/last-b"] : [],
    );
    assert.deepEqual(rows[1].images, rows[0].feedback.images);
  }
});

test("非法计划不覆盖当前版本，也不提前显示后续计划", () => {
  const invalid = request(3, "plan", [], {
    stages: [
      { id: "a", goal: "1" },
      { id: "a", goal: "2" },
    ],
  });
  const model = policyTimeline(
    [request(1, "observe", []), plan(2, "先移动"), invalid, plan(4, "再放下")],
    [],
    {},
    {},
  );
  assert.equal(model.items[0].plan, null);
  assert.equal(model.items[2].plan.stages[0].goal, "先移动");
  assert.equal(model.items[3].plan.version, 2);
});

test("有时间的文字回复按原顺序显示，混合区间不独占用量", () => {
  const model = policyTimeline([request(1, "observe", []), request(2, "tool", [op(2, {})])], [], {}, {});
  const activity = {
    messages: ["我会检查位置", "检查完成"],
    messageTimes: [1.5, 3.5],
    usage: [{ at: 3, input: 10, output: 3, cached: 5, tokens: 13 }],
    requestTimes: [
      { request: 1, host: true, at: 1, sent: 1.1 },
      { request: 2, host: false, at: 2, sent: 2.1 },
    ],
  };
  const rows = recordRows(model, [], activity, "task", { available: false }).filter(
    (r) => r.kind === "agent",
  );
  assert.deepEqual(
    Array.from(rows, (r) => r.at),
    [1.5, 2, 3.5],
  );
  assert.equal(rows[1].usage, undefined);
  assert.equal(rows[2].output, "检查完成");
});
