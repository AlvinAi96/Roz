// 统计以已开始调用为次数，只用有有效计时的结束回执计算耗时。
const toolTable = (() => {
  let sort = "count", direction = -1, rows = [];
  const buttons = [...document.querySelectorAll("[data-sort-tool]")];
  function show() {
    for (const button of buttons) {
      const active = button.dataset.sortTool === sort;
      button.closest("th").setAttribute("aria-sort", active
        ? direction < 0 ? "descending" : "ascending" : "none");
      button.querySelector("span").textContent = active ? direction < 0 ? "↓" : "↑" : "↕";
    }
    const sorted = rows.slice().sort((a, b) => {
      if (a[sort] === b[sort]) return a.name.localeCompare(b.name);
      if (a[sort] === null) return 1;
      if (b[sort] === null) return -1;
      return direction * (a[sort] - b[sort]);
    });
    const seconds = (value) => value === null ? "—" : value.toFixed(3);
    $("tools").replaceChildren(...sorted.map((row) => {
      const tr = node("tr");
      for (const value of [row.name, row.count, row.samples, seconds(row.total),
        seconds(row.mean), seconds(row.max), seconds(row.min)]) tr.append(node("td", value));
      return tr;
    }));
    $("tools-empty").hidden = !!rows.length;
  }
  for (const button of buttons) button.onclick = () => {
    const field = button.dataset.sortTool;
    direction = field === sort ? -direction : -1;
    sort = field;
    show();
  };
  return (events) => { rows = toolStatistics(events); show(); };
})();
