// 旧分支只播放到存档时刻。恢复前实际所在的分支不一定是存档分支。
function replayFrames(events, branch, includeAll) {
  const frames = events.filter(
    (e) => (e.kind === "observation" || e.kind === "rgbd_capture") && e.frame,
  );
  if (includeAll || !branch) return frames;

  const checkpoints = new Map();
  const forks = new Map();
  for (const event of events) {
    if (event.kind === "checkpoint") checkpoints.set(event.checkpoint, event);
    if (event.kind === "branch_started") forks.set(event.branch, event);
  }

  const lastEventByBranch = new Map();
  let cutoff = Infinity;
  while (branch && !lastEventByBranch.has(branch)) {
    lastEventByBranch.set(branch, cutoff);
    const fork = forks.get(branch);
    const checkpoint = checkpoints.get(fork?.checkpoint);
    if (!checkpoint || checkpoint.id >= fork.id || fork.id > cutoff) break;
    branch = checkpoint.branch;
    cutoff = checkpoint.id;
  }
  return frames.filter((event) => event.id <= lastEventByBranch.get(event.branch));
}
