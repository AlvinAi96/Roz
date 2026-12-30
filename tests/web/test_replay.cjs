// 浏览器按 HTML 里的顺序加载脚本。这里只使用纯函数，无需相机、模型或浏览器。
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { runInNewContext } = require("node:vm");
const source = ["playback", "timeline", "requests", "journal"]
  .map((name) => readFileSync(join(__dirname, "../../src/roz/web/templates", name + ".js"), "utf8"))
  .join("\n");
const { policyTimeline, mediaSegments, activeItem, sessionActivity, recordRows, formatted } = runInNewContext(
  source + "\n({policyTimeline,mediaSegments,activeItem,sessionActivity,recordRows,formatted})",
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

test("实际反馈与提交内容成对展示，用量单列，禁止按工具均分", () => {
  const requests = [request(1, "observe", [op(1, {})]), request(2, "tool", [op(2, {})], { op: "move" })];
  const events = [
    {
      kind: "model_call",
      call: {
        response: {
          tool_transcript: requests.map((q, i) => ({
            origin: i ? "model" : "host",
            arguments: { command: q.command, payload: q.payload },
            timing: { received_offset_s: i + 1 },
            reply: { step: i },
            delivery: { images: 0 },
          })),
        },
      },
    },
  ];
  const usage = [{ at: 1.5, input: 4, output: 2, tokens: 6, cached: 1 }];
  const a = sessionActivity(events, requests, { usage });
  const model = policyTimeline(requests, [], {}, {});
  const rows = recordRows(model, events, a, "move", { available: true, status: "PASS" });
  assert.equal(rows[0].kind, "input");
  assert.equal(rows[3].tokens, 6);
  assert.equal(rows[3].item, undefined);
  assert.equal(rows[4].input.step, 0);
  assert.equal(rows[4].output.payload.op, "move");
  assert.equal(rows[5].seconds, 0.1);
  assert.equal(rows[5].tokens, undefined);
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
