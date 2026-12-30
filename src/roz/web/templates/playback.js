// 旧分支只播放到存档时刻。恢复前实际所在的分支不一定是存档分支。
function branchEvents(events, branch) {
  if (!branch) return events;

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
  return events.filter((event) => event.id <= lastEventByBranch.get(event.branch));
}

function replayFrames(events, branch, includeAll) {
  const path = includeAll ? events : branchEvents(events, branch);
  const frames = path.filter((e) => (e.kind === "observation" || e.kind === "rgbd_capture") && e.frame);
  if (frames.length) return frames;
  return path.filter((e) => e.kind === "observation" && e.observation);
}

// 录像秒数、控制步、请求时间属于不同的时钟。只给有推进的操作画区间。
// 查询仍可定位到该时刻，播放时不会抢占前后的动作。
function mediaSegments(model, replay, duration) {
  const { timing, sync } = replay,
    { extent, items } = model;
  if (!(duration > 0 && extent > 0) || (!timing && !sync)) return [];
  if (
    timing &&
    (extent !== timing.steps ||
      !(timing.fps > 0) ||
      Math.abs((timing.steps + 1) / timing.fps - duration) > 1 / timing.fps)
  )
    return [];
  if (sync === "behavior-sampled" && Math.abs((Math.floor(extent / 6) + 2) / 5 - duration) > 0.2) return [];
  if (sync === "dojo-merged" && Math.abs(Math.round((model.samples + 1) * 6.25) + 25 - duration * 25) > 0.5)
    return [];
  const locate = (item, active) => {
    const n = item.begin;
    if (timing) return (n + Number(active && n > 0)) / timing.fps;
    if (sync === "behavior-sampled") return (Math.floor(n / 6) + Number(active && n > 0)) / 5;
    if (sync === "twin-replay") return n === 0 ? 0 : 0.48 + ((duration - 1) * n) / extent;
    if (sync === "dojo-merged") return n === 0 ? 0 : Math.round(item.sample * 6.25) / 25;
    return ((duration - 0.001) * n) / extent;
  };
  const ranges = [];
  for (const item of items) {
    const moving = item.end > item.begin;
    item.time = Math.max(0, Math.min(duration - 0.001, locate(item, moving)));
    if (!moving) continue;
    const previous = ranges.at(-1);
    // 一段 Python 程序中的多个动作共用一种颜色，选中时仍逐个标出当前操作。
    if (previous && previous.first === item.first) previous.items.push(item);
    else ranges.push({ first: item.first, start: item.time, items: [item], label: item.label });
  }
  ranges.forEach((range, i) => {
    range.stop = ranges[i + 1]?.start ?? duration;
    range.items.forEach((item) => {
      item.segment = i;
    });
  });
  return ranges;
}

function activeItem(segments, seconds) {
  const range = segments.findLast((r) => r.start <= seconds + 1e-6);
  return range?.items.findLast((item) => item.time <= seconds + 1e-6);
}

if (typeof module !== "undefined") module.exports = { branchEvents, replayFrames, mediaSegments, activeItem };
