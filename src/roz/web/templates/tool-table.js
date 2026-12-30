// 每一列独立缩放，条形长度只和同一指标的最大值比较。
function toolChart(rows, internal) {
  let sort = "count",
    ascending = false;
  const keys = ["count", "total", "mean", "max", "min"];
  const maxima = Object.fromEntries(keys.map((k) => [k, Math.max(0, ...rows.map((r) => r[k] || 0))]));
  const head = document.querySelectorAll("[data-sort]");
  const section = $("tool-stats");
  const format = (n) =>
    n > 0 && n < 0.001 ? "<1 ms" : n < 1 ? Math.round(n * 1000) + " ms" : n.toFixed(2) + " s";
  function draw() {
    const ordered = [...rows].sort((a, b) => {
      if (a[sort] === b[sort]) return a.name.localeCompare(b.name);
      if (a[sort] == null) return 1;
      if (b[sort] == null) return -1;
      const delta = sort === "name" ? a.name.localeCompare(b.name) : a[sort] - b[sort];
      return ascending ? delta : -delta;
    });
    for (const button of head)
      button.parentElement.setAttribute(
        "aria-sort",
        button.dataset.sort === sort ? (ascending ? "ascending" : "descending") : "none",
      );
    $("tools").replaceChildren(
      ...ordered.map((row) => {
        const tr = node("tr");
        const th = node("th", row.name);
        th.scope = "row";
        tr.append(th);
        for (const key of keys) {
          const cell = node("td"),
            bar = node("div", null, "bar-cell " + key);
          const value = row[key];
          const text = value == null ? "—" : key === "count" ? String(value) : format(value);
          bar.append(node("span", text));
          if (value != null) {
            const percent = maxima[key] ? (value * 100) / maxima[key] : 0;
            bar.style.setProperty("--pct", percent + "%");
            const precise = key === "count" ? text + " 次" : value.toFixed(6) + " 秒";
            const detail = precise + " · 列峰值的 " + percent.toFixed(1) + "%";
            bar.dataset.detail = detail;
            bar.setAttribute("aria-label", detail);
          }
          cell.append(bar);
          tr.append(cell);
        }
        return tr;
      }),
    );
  }
  for (const button of head)
    button.onclick = () => {
      const key = button.dataset.sort;
      ascending = key === sort ? !ascending : key === "name";
      sort = key;
      draw();
    };
  const calls = rows.reduce((total, r) => total + r.count, 0);
  const missing = rows.reduce((total, r) => total + r.count - r.samples, 0);
  $("tool-caption").textContent =
    rows.length +
    " 种工具 · " +
    calls +
    " 次调用" +
    (internal ? "（含内部调用）" : "") +
    "。每列按该列最大值绘制，点击列名排序。" +
    (missing > 0 ? "其中 " + missing + " 次缺少耗时，未纳入耗时统计。" : "");
  $("tools-empty").hidden = !!rows.length;
  $("charts").querySelector(".table-scroll").hidden = !rows.length;
  function fold(collapsed) {
    $("charts").hidden = collapsed;
    $("fold").setAttribute("aria-expanded", String(!collapsed));
    $("fold").replaceChildren(icon("down"), collapsed ? "展开" : "收起");
  }
  function zoom(active) {
    section.classList.toggle("maximized", active);
    document.body.classList.toggle("zoom-chart", active);
    for (const el of [document.querySelector(".topbar"), ...document.querySelectorAll("main>section")])
      if (el !== section) el.inert = active;
    $("zoom").setAttribute("aria-pressed", String(active));
    $("zoom").setAttribute("aria-label", active ? "还原统计图" : "放大统计图");
    $("zoom").replaceChildren(icon(active ? "close" : "expand"), active ? "还原" : "放大");
    if (active) fold(false);
    $("zoom").focus({ preventScroll: true });
  }
  $("zoom").onclick = () => zoom(!section.classList.contains("maximized"));
  $("fold").onclick = () => {
    if (section.classList.contains("maximized")) zoom(false);
    fold(!$("charts").hidden);
  };
  document.onkeydown = (e) => {
    if (e.key === "Escape" && section.classList.contains("maximized")) zoom(false);
  };
  draw();
}
