// 两个页面共用的纯文本节点、单位和图标。运行记录不作为 HTML 解析。
const $ = (id) => document.getElementById(id);
function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
const symbol = {
  back: "M20 12H4m7-7-7 7 7 7",
  prev: "m15 6-6 6 6 6",
  next: "m9 6 6 6-6 6",
  down: "m6 9 6 6 6-6",
  expand: "M9 4H4v5m11-5h5v5M4 15v5h5m6 0h5v-5",
  close: "M6 6l12 12M18 6 6 18",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6",
  calendar: "M7 3v4m10-4v4M3 10h18M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2Z",
  clock: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 7v5l3 2",
  steps: "M3 19h6v-6h6V7h6M4 9l6-6m-6 0h6v6",
  token: "m12 3 10 5-10 5L2 8l10-5Zm-10 9 10 5 10-5M2 16l10 5 10-5",
  money:
    "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM15.4 8.5C14 6.4 9 6.9 9 9.6c0 3.2 6.3 1.5 6.3 4.7 0 2.8-4.9 3.3-6.7 1.3M12 6v12",
  code: "m7 7-5 5 5 5m10-10 5 5-5 5m-3-13-4 16",
  action: "M6 16a3 3 0 1 1 0-6 3 3 0 1 1 0 6ZM8 11l6-6 3 3-6 6M4 21h10l-4-6M14 5l2-3m1 6 4-1",
  play: "M7 4.5v15L20 12z",
  pause: "M8 5v14M16 5v14",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
  open: "M14 4h6v6M20 4l-9 9M10 5H5a1 1 0 0 0-1 1v13a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1v-5",
  agent: "M5 7h14q2 0 2 2v9q0 2-2 2H5q-2 0-2-2V9q0-2 2-2ZM12 7V3H9m-1 9v3m8-3v3",
  input: "M12 13a5 5 0 1 0 0-10 5 5 0 1 0 0 10ZM4 21c0-10 16-10 16 0",
  tool: "M21 6.5 17 10l-3-3 3.5-4A6 6 0 0 0 10 10.5l-7 7A2.5 2.5 0 0 0 6.5 21l7-7A6 6 0 0 0 21 6.5Z",
  system: "M3 5h18v14H3zM7 9l3 3-3 3m6 0h4",
  chart: "M4 4v16h16M8 15h8M8 10h12M8 5h6",
  plan: "M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1",
  video: "M3 4h18v16H3zM10 9l5 3-5 3z",
  grid: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
};
function icon(name) {
  const ns = "http://www.w3.org/2000/svg",
    svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(ns, "path");
  p.setAttribute("d", symbol[name]);
  if (name === "play") p.setAttribute("fill", "currentColor");
  svg.append(p);
  return svg;
}
document.querySelectorAll("[data-icon]").forEach((el) => el.prepend(icon(el.dataset.icon)));
const labels = { libero: "LIBERO-PRO", robotwin: "RoboTwin", robodojo: "RoboDojo", behavior: "BEHAVIOR" };
const fmt = {
  date(value) {
    if (!Number.isFinite(value)) return "—";
    return new Date((value + 8 * 3600) * 1000).toISOString().slice(0, 19).replace("T", " ");
  },
  range(r) {
    return Number.isFinite(r.started) || Number.isFinite(r.ended)
      ? fmt.date(r.started) + " – " + fmt.date(r.ended)
      : "未记录起止时间";
  },
  seconds: (s) => (Number.isFinite(s) ? Math.round(s).toLocaleString("en-US") + " 秒" : "—"),
  duration: (s) =>
    Number.isFinite(s) ? Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0") : "—",
  precise: (s) => (Number.isFinite(s) ? s.toFixed(3) + " s" : "—"),
  tokens: (n) =>
    Number.isFinite(n) ? (n / 1000).toLocaleString("en-US", { maximumFractionDigits: 1 }) + "k" : "—",
  usd: (n) => (Number.isFinite(n) ? "$" + n.toFixed(n > 0 && n < 0.01 ? 4 : 3) : "—"),
};
function verdict(status) {
  const label = ["PASS", "FAIL", "UNKNOWN"].includes(status) ? status : "待判定";
  return node("span", label, "verdict " + (label === "待判定" ? "pending" : label));
}
function button(label, fn, cls = "quiet") {
  const el = node("button", label, cls);
  el.type = "button";
  el.onclick = fn;
  return el;
}
function fitTabs(nav, active) {
  const pos = active.getBoundingClientRect(),
    box = nav.getBoundingClientRect();
  if (pos.left < box.left || pos.right > box.right) nav.scrollLeft += pos.left - box.left - 12;
}
