// 用事件顺序还原计划版本和程序区间。场景步来自封存记录。
function buildTimeline(events, state) {
  const stages = new Map(), plans = new Map(), versions = [], programs = [], starts = new Map();
  const getStage = (branch, id, goal, title) => {
    const key = JSON.stringify([branch, id, goal]);
    if (!stages.has(key)) stages.set(key, { key, branch, id, goal, programs: [] });
    const stage = stages.get(key);
    if (title) stage.title = title;
    return stage;
  };
  const keyFor = (e) => JSON.stringify([e.branch, e.segment_no ?? e.segment]);
  for (const event of events) {
    if (event.kind === "plan_updated") {
      const plan = event.plan.map(({ id, goal, title }) => getStage(event.branch, id, goal, title));
      plans.set(event.branch, plan);
      versions.push({ event, plan: event.plan });
    }
    if (event.kind === "segment_started") {
      const id = event.segment;
      const stage = plans.get(event.branch)?.find((s) => s.id === id)
        || getStage(event.branch, id, "");
      const program = { start: event, finish: null, stage };
      starts.set(keyFor(event), program);
      programs.push(program);
      stage.programs.push(program);
    }
    if (event.kind === "segment_finished") {
      const program = starts.get(keyFor(event));
      if (program) {
        program.finish = event;
        starts.delete(keyFor(event));
      }
    }
  }

  const current = (state.plan || []).map(({ id, goal, title, status }) => {
    const stage = getStage(state.branch, id, goal, title);
    stage.status = status;
    return stage;
  });
  // 有实际执行的阶段按首次执行排列，保留被新计划替换的尝试。
  const ordered = [...new Set([...programs.map((program) => program.stage), ...current])];
  ordered.forEach((stage, i) => {
    stage.number = i + 1;
    stage.current = current.includes(stage);
  });
  const indexed = new Map(events.map((event) => [event.id, event]));
  const evidence = events.filter((event) => EVIDENCE_LABELS[event.kind]);
  return { stages: ordered, programs, versions, indexed, evidence };
}

const EVIDENCE_LABELS = {
  observation: ["输入", "Agent 获得的观测"],
  rgbd_capture: ["输入", "相机采集"],
  semantic_measurement: ["输入", "目标识别"],
  rgbd_measurement: ["输入", "深度测量"],
  candidate_image: ["输入", "候选目标局部图"],
  motion_plan: ["规划", "运动路径检查"],
  pose_ik: ["规划", "目标位姿求解"],
  ik_result: ["规划", "目标位姿求解"],
  cylinder_grasps: ["规划", "罐体抓取候选"],
  surface_grasps: ["规划", "通用表面抓取候选"],
  basket_opening: ["输入", "篮口测量"],
  trajectory_execution: ["执行", "轨迹执行"],
  action_error: ["执行", "动作异常"],
  tool_failed: ["执行", "工具调用失败"],
  vla_finished: ["执行", "本地动作策略交还"],
  vla_inference_failed: ["执行", "本地动作策略失败"],
  gripper_motion: ["执行", "夹爪动作"],
  check: ["判定", "条件验证"],
  target_selected: ["输入", "任务目标选择"],
  target_identity: ["判定", "目标实体核对"],
  placement_candidates: ["规划", "放置位置候选"],
  grasp_check: ["判定", "抓持检查"],
  place_check: ["判定", "放置检查"],
  segment_rejected: ["判定", "程序提交未通过前置检查"],
  restore_failed: ["执行", "恢复失败"],
  episode_sealed: ["判定", "宿主封存"],
};

function playbackStep(time, media) {
  return Math.min(media.steps, Math.max(0, Math.floor(time * media.fps + 1e-6)));
}

function programAt(programs, step) {
  return programs.find(({ start, finish }) =>
    start.env_step < step && step <= (finish?.env_step ?? Infinity)
  ) || (step === 0 ? programs[0] : undefined);
}

function toolStatistics(events) {
  const rows = new Map();
  function tool(name) {
    if (!rows.has(name)) rows.set(name, { name, count: 0, samples: 0, total: 0, min: null, max: null });
    return rows.get(name);
  }
  for (const event of events) {
    if (event.kind === "tool_started") tool(event.tool).count++;
    if (["tool_finished", "tool_failed"].includes(event.kind) &&
        Number.isFinite(event.duration_s) && event.duration_s >= 0) {
      const row = tool(event.tool), duration = event.duration_s;
      row.samples++;
      row.total += duration;
      row.min = Math.min(row.min ?? duration, duration);
      row.max = Math.max(row.max ?? duration, duration);
    }
  }
  return [...rows.values()].map((row) => ({
    ...row, total: row.samples ? row.total : null,
    mean: row.samples ? row.total / row.samples : null,
  }));
}

if (typeof module !== "undefined") module.exports = {buildTimeline, playbackStep, programAt, toolStatistics};
