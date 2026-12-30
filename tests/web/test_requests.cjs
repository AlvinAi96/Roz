const test = require("node:test");
const assert = require("node:assert/strict");
const {requestTimeline} = require("../../src/roz/web/templates/requests.js");
const {toolStatistics} = require("../../src/roz/web/templates/timeline.js");

test("操作、无动作请求和同一程序中的多次调用按原顺序回放", () => {
  const {items, rows, issues, calls} = requestTimeline([
    {request: 1, command: "observe", payload: {}, operations: [
      {operation: 1, submitted: {}, receipt: {step: 0}, images: ["a", "b"], ok: true, seconds: 0.2},
    ]},
    {request: 2, command: "plan", payload: {}, operations: []},
    {request: 4, command: "execute", payload: {goal: "move"}, operations: [
      {operation: 2, submitted: {op: "measure"}, receipt: {xyz: []}, ok: true, images: []},
      {operation: 3, submitted: {left: 0}, receipt: {accepted: false}, ok: true, seconds: 0.3},
      {operation: 4, submitted: {left: 1}},
    ]},
  ]);
  assert.deepEqual(rows.map(r => r.first), [0, 1, 2]);
  assert.deepEqual(items.map(i => i.op?.operation), [1, undefined, 2, 3, 4]);
  assert.deepEqual(items[2].op.images, []);
  assert.deepEqual(issues.map(i => i.at), [3, 4]);
  assert.deepEqual(toolStatistics(calls).map(t => [t.name, t.count, t.samples]),
                   [["observe", 1, 1], ["measure", 1, 0], ["left", 2, 1]]);
});

test("工具返回成功标记时也保留部分执行提示", () => {
  const log = requestTimeline([{request: 9, command: "tool", payload: {}, operations: [
    {operation: 10, submitted: {left: [], right: []}, ok: true, receipt: {feedback: {status: "partial"}}},
  ]}]);
  assert.equal(log.issues[0].issue, "部分执行");
  assert.equal(log.items[0].tool, "left + right");
});

test("单工具中的目标物编号不作程序目标", () => {
  const { rows } = requestTimeline([
    {request: 1, command: "tool", payload: {op: "compare", item: 1, goal: 2},
     operations: [{operation: 1, submitted: {op: "compare", item: 1, goal: 2}}]},
    {request: 2, command: "execute", payload: {goal: "放下物体"}, operations: []},
  ]);
  assert.deepEqual(rows.map((r) => r.label), ["比较物体与支撑面", "放下物体"]);
});
