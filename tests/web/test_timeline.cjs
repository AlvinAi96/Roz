const test = require("node:test");
const assert = require("node:assert/strict");
const {buildTimeline, playbackStep, programAt, toolStatistics} =
  require("../../src/roz/web/templates/timeline.js");

test("保留被修订的计划，多个程序归入其提交时的阶段", () => {
  const main = (event) => ({branch:"main", ...event});
  const versions = [
    main({kind:"plan_updated", plan:[{id:"align", goal:"首次对齐"}]}),
    main({kind:"segment_started", segment:"align", segment_no:1, env_step:0}),
    main({kind:"segment_finished", segment:"align", segment_no:1, env_step:3}),
    main({kind:"plan_updated", plan:[{id:"align", goal:"换角度后对齐"}]}),
    main({kind:"segment_started", segment:"align", segment_no:2, env_step:3}),
    main({kind:"segment_finished", segment:"align", segment_no:2, env_step:7}),
    main({kind:"segment_started", segment:"align", segment_no:3, env_step:7}),
    main({kind:"segment_finished", segment:"align", segment_no:3, env_step:7}),
  ];
  const result = buildTimeline(versions, {branch:"main",
    plan:[{id:"align", goal:"换角度后对齐", status:"PASS"}, {id:"verify", goal:"复核", status:"NOT_CHECKED"}]});
  assert.deepEqual(result.stages.map(s => [s.goal,s.programs.length,s.current]), [
    ["首次对齐",1,false], ["换角度后对齐",2,true], ["复核",0,true],
  ]);
  const media = {fps:20,steps:7};
  assert.equal(programAt(result.programs,playbackStep(3/20, media)).start.segment_no,1);
  assert.equal(programAt(result.programs,playbackStep(4/20, media)).start.segment_no,2);
  assert.equal(playbackStep(8/20, media),7);
});

test("失败回执计入计时，缺失计时保留为空", () => {
  const event = (kind, tool, duration_s) => ({kind,tool,duration_s});
  assert.deepEqual(toolStatistics([
    event("tool_started","observe"), event("tool_finished","observe",.25),
    event("tool_started","observe"), event("tool_failed","observe",.75),
    event("tool_started","step"), event("tool_finished","step",null),
  ]), [
    {name:"observe",count:2,samples:2,total:1,mean:.5,min:.25,max:.75},
    {name:"step",count:1,samples:0,total:null,mean:null,min:null,max:null},
  ]);
});
