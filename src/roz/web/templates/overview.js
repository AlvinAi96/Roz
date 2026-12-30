const { name: batchName, cases: cases } = JSON.parse($("data").textContent);
const suites = [...new Set(cases.map((c) => c.suite))];
const search = new URLSearchParams(location.search);
const suite = suites.includes(search.get("suite")) ? search.get("suite") : suites[0];
const group = cases.filter((c) => c.suite === suite);
const label = (k) => labels[k] || batchName || "本地任务";
const result = (search.get("result") || "").toUpperCase();
let filter = ["PASS", "FAIL"].includes(result) ? result : "";
const padded = (r) => r.number || String(group.indexOf(r) + 1).padStart(3, "0");
const historical = group.find((r) => r.number === search.get("n"));

$("suite-name").textContent = label(suite);
document.title = "验收回放 · " + label(suite) + " · Roz";
$("total").textContent = (suites.length > 1 ? suites.length + " 套基准 · " : "") + cases.length + " 个回合";
for (const k of suites) {
  const a = node("a", label(k));
  a.append(node("span", cases.filter((c) => c.suite === k).length));
  a.href = "/?suite=" + k;
  a.setAttribute("aria-current", k === suite ? "page" : "false");
  $("suites").append(a);
  if (k === suite) requestAnimationFrame(() => fitTabs($("suites"), a));
}
const passed = group.filter((c) => c.status === "PASS").length;
const completed = group.filter((c) => ["PASS", "FAIL"].includes(c.status)).length;
if (completed) {
  $("verdict-count").append(
    "原判通过 ",
    node("b", passed + " / " + completed),
    node("strong", ((100 * passed) / completed).toFixed(1) + "%"),
  );
}
document.querySelectorAll(".description").forEach((el) => {
  el.hidden = el.dataset.suite !== suite;
});
const groups = [...new Set(group.map((c) => c.group).filter(Boolean))];
$("category").replaceChildren(new Option("全部类别", ""), ...groups.map((name) => new Option(name, name)));
$("category").parentNode.hidden = groups.length === 0;
if (groups.includes(search.get("group"))) $("category").value = search.get("group");
$("search").value = search.get("q") || "";

function card(r) {
  const item = node(r.available ? "a" : "article", null, "case-card");
  item.id = "case-" + r.key;
  item.dataset.key = r.key;
  if (r.available) item.href = "/cases/" + r.key + "/";
  const cover = node("div", null, "cover");
  if (r.poster) {
    const img = node("img");
    img.loading = "lazy";
    img.decoding = "async";
    img.src = r.poster;
    img.alt = "";
    cover.append(img);
  } else if (r.video) {
    const v = node("video");
    v.preload = "metadata";
    v.muted = true;
    v.playsInline = true;
    v.src = r.video + "#t=0.1";
    cover.append(v);
  } else {
    cover.classList.add("no-video");
    cover.append(icon("video"), r.available ? "查看执行过程" : "尚无记录");
  }
  if (r.video) {
    const play = node("span", null, "play-ring");
    play.append(icon("play"));
    cover.append(play);
    if (Number.isFinite(r.duration)) cover.append(node("span", fmt.duration(r.duration), "length"));
  }
  const panel = node("div", null, "case-info");
  const tags = node("div", null, "tags");
  tags.append(node("b", "#" + padded(r)));
  if (r.group) tags.append(node("span", r.group));
  if (r.suite === "behavior" && Number.isInteger(r.seed)) tags.append(node("span", "初态 " + r.seed));
  if (typeof r.review === "boolean") tags.append(node("small", r.review ? "复核成功" : "复核失败"));
  tags.append(verdict(r.status));
  panel.append(tags);
  const title = r.label || r.instruction || r.case;
  const headline = node("h3", title);
  headline.title = title;
  panel.append(headline);
  if (r.label && r.instruction && r.instruction !== title) {
    const copy = node("p", r.instruction, "instruction");
    copy.title = r.instruction;
    panel.append(copy);
  }
  const time = node("p", null, "date");
  time.title = "评测时间（上海时间）";
  time.append(icon("calendar"), node("span", "评测时间：" + fmt.range(r)));
  panel.append(time);
  const use = node("div", null, "consumption");
  for (const [key, value, kind] of [
    ["用时", fmt.seconds(r.wall_s), "clock"],
    ["耗费", fmt.tokens(r.tokens) + (Number.isFinite(r.tokens) ? " Tokens" : ""), "token"],
    ["估算", fmt.usd(r.usd), "money"],
  ]) {
    const box = node("span");
    box.append(icon(kind), node("span", key), node("b", value));
    box.title = key + " " + value + (kind === "money" ? "（等效 API 费用，美元）" : "");
    use.append(box);
  }
  panel.append(use);
  item.append(cover, panel);
  return item;
}

function render() {
  const q = $("search").value.trim().toLowerCase().replace(/^#/, "");
  const type = $("category").value;
  const matches = group.filter(
    (r) =>
      (!type || r.group === type) &&
      [r.label, r.instruction, r.case, r.group, padded(r)].join(" ").toLowerCase().includes(q),
  );
  const filtered = matches.filter((r) => !filter || r.status === filter);
  $("results").replaceChildren(
    ...["", "PASS", "FAIL"].map((value) => {
      const b = button(
        value || "全部",
        () => {
          filter = value;
          render();
        },
        "",
      );
      b.append(node("span", matches.filter((r) => !value || r.status === value).length));
      b.setAttribute("aria-pressed", String(filter === value));
      return b;
    }),
  );
  const params = new URLSearchParams({ suite });
  if (filter) params.set("result", filter);
  if (q) params.set("q", $("search").value.trim());
  if (type) params.set("group", type);
  const url = "/?" + params;
  history.replaceState(null, "", url + location.hash);
  const list = filtered.filter((r) => r.available).map((r) => r.key);
  $("cards").replaceChildren(...filtered.map(card));
  $("cards").onclick = (e) => {
    const target = e.target.closest("a.case-card");
    if (target) {
      try {
        sessionStorage.setItem("roz-list-" + suite, JSON.stringify({ list, url }));
      } catch {}
    }
  };
  if (!filtered.length) {
    const empty = node("div", "没有符合条件的用例", "empty");
    empty.append(
      button("清除筛选", () => {
        $("search").value = "";
        $("category").value = "";
        filter = "";
        render();
      }),
    );
    $("cards").append(empty);
  }
}
$("category").onchange = $("search").oninput = render;
render();
if (historical?.available && search.get("view") !== "grid") {
  const anchor = $("case-" + historical.key);
  if (anchor) {
    try {
      const list = [...document.querySelectorAll("a.case-card")].map((a) => a.dataset.key);
      sessionStorage.setItem(
        "roz-list-" + suite,
        JSON.stringify({ list, url: location.pathname + location.search }),
      );
    } catch {}
    location.replace(anchor.href);
  }
}
if (location.hash.startsWith("#case-")) {
  requestAnimationFrame(() => $(location.hash.slice(1))?.scrollIntoView({ block: "center" }));
}
