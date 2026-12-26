"""检验开发入口与交付目录，避免改名后留下失效链接或重复注册。"""

from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit

from roz import settings


ROOT = Path(__file__).resolve().parents[2]


class ProjectLayoutTests(unittest.TestCase):
    def test_one_skill_and_one_configuration_per_suite(self):
        home = ROOT / "src/roz/skills"
        self.assertEqual(
            {p.parent.name for p in home.glob("*/SKILL.md")}, {"common", *settings.SUITES}
        )
        for suite in settings.SUITES:
            with self.subTest(suite=suite):
                for name in ("run.json", "tasks.json", "tools.json"):
                    self.assertTrue((ROOT / "configs" / suite / name).is_file())
                for path in ("scripts", "src/roz/benchmarks"):
                    self.assertTrue((ROOT / path / suite / "README.md").is_file())

    def test_tool_guides_cover_each_registration(self):
        """同名工具跨基准时也要逐条说明用途、输入和输出。"""
        home = ROOT / "src/roz/tools"
        registered = {}
        for suite in settings.SUITES:
            groups = settings.read(ROOT / "configs" / suite / "tools.json")["allow"]
            for group, tools in groups.items():
                if group != "session/common":
                    registered.setdefault(group, []).extend(tools)

        for group, names in registered.items():
            with self.subTest(group=group):
                guide = (home / group / "README.md").read_text()
                rows = []
                for line in guide.splitlines():
                    if not line.startswith("|"):
                        continue
                    cells = [item.strip() for item in line.strip("|").split("|")]
                    if len(cells) >= 4 and all(cells[-3:]):
                        rows.append(cells[-4])
                for name in set(names):
                    count = sum(cell.startswith(f"[`{name}`](") for cell in rows)
                    self.assertEqual(count, names.count(name), f"{group} / {name}")

    def test_module_guides_link_to_their_scripts(self):
        base = ROOT / "src/roz"
        for guide in base.rglob("README.md"):
            with self.subTest(guide=guide.relative_to(base).as_posix()):
                self.assertEqual(guide.read_text().splitlines()[2], "## 模块职责")
        for module in sorted(base.rglob("*.py")):
            if module.name == "__init__.py" and "def " not in module.read_text():
                continue
            with self.subTest(module=module.relative_to(base).as_posix()):
                guide = module.with_name("README.md").read_text()
                self.assertIn(f"({module.name})", guide)
        web = base / "web"
        for asset in (web / "templates").glob("*.js"):
            self.assertIn(f"(templates/{asset.name})", (web / "README.md").read_text())

    def test_all_tests_have_a_guide(self):
        base = ROOT / "tests"
        index = (base / "README.md").read_text()
        for path in sorted(base.rglob("*")):
            if path.suffix not in {".py", ".cjs"} or path.name == "__init__.py":
                continue
            with self.subTest(test=path.name):
                group = path.relative_to(base).parts[0]
                self.assertIn(f"({group}/README.md)", index)
                guide = (base / group / "README.md").read_text()
                self.assertIn(f"({path.relative_to(base / group).as_posix()})", guide)

    def test_local_links_exist(self):
        pages = list(ROOT.glob("*.md"))
        for folder in ("configs", "docs", "examples", "scripts", "src/roz", "tests"):
            pages.extend((ROOT / folder).rglob("*.md"))
        broken = []
        for page in pages:
            text = re.sub(r"(?ms)^```.*?^```", "", page.read_text())
            for href in re.findall(r"\[[^]\n]*\]\(([^)\s]+)\)", text):
                url = urlsplit(href)
                if url.scheme or not url.path or url.netloc:
                    continue
                dest = (page.parent / unquote(url.path)).resolve()
                if not dest.is_relative_to(ROOT) or not dest.exists():
                    broken.append((str(page.relative_to(ROOT)), href))
        self.assertEqual(broken, [])
