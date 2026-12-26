const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const { runInNewContext } = require("node:vm");

const source = readFileSync(
  join(__dirname, "../../src/roz/web/templates/playback.js"),
  "utf8",
);
const replayFrames = runInNewContext(source + "\nreplayFrames");
const image = (id, branch) => ({ id, branch, kind: "observation", frame: `${id}.png` });
const save = (id, branch, checkpoint) => ({ id, branch, kind: "checkpoint", checkpoint });
const fork = (id, branch, parent, checkpoint) => ({
  id, branch, kind: "branch_started", checkpoint, parent,
});
const ids = (frames) => Array.from(frames, ({ id }) => id);

test("从祖先存档恢复时跳过中间的失败分支", () => {
  const events = [
    image(1, "main"),
    save(2, "main", "start"),
    image(3, "main"),
    fork(4, "first", "main", "start"),
    image(5, "first"),
    fork(6, "second", "first", "start"),
    image(7, "second"),
    save(8, "second", "picked"),
    image(9, "second"),
    fork(10, "final", "second", "picked"),
    image(11, "final"),
  ];
  assert.deepEqual(ids(replayFrames(events, "final", false)), [1, 7, 11]);
  assert.deepEqual(ids(replayFrames(events, "final", true)), [1, 3, 5, 7, 9, 11]);
});

test("存档事件缺失时只播放可确认的本分支画面", () => {
  const events = [image(1, "main"), fork(2, "new", "main", "missing"), image(3, "new")];
  assert.deepEqual(ids(replayFrames(events, "new", false)), [3]);
  assert.deepEqual(ids(replayFrames([image(1, "main")], "main", false)), [1]);
});
