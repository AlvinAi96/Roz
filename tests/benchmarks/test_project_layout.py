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
