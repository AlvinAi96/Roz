"""检验开发入口与交付目录，避免改名后留下失效链接或重复注册。"""

import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import unquote, urlsplit

from roz import settings


ROOT = Path(__file__).resolve().parents[2]

# 每份报告只允许这批已逐题下载、核对并验证访客播放的录像。
# 清单按「三位编号 空格 URL」逐行拼接，末尾不换行。
PUBLIC_VIDEOS = {
    ROOT / "docs/benchmarks/libero.md": (
        40,
        "0f4bab4fad72b0b265b7636932534f8272b985d559ff2acb6161d79c0faf910d",
    ),
    ROOT / "docs/benchmarks/robotwin.md": (
        50,
        "a74937d5a3dad5af3a7fb6a58896a8e6268e6e2141550b53fff82f80c5cd5c22",
    ),
    ROOT / "docs/benchmarks/robodojo.md": (
        34,
        "d2fccc4afc4aa2da0de75d4dfadcccfdfd0afa8cb317fd6c32e8adcc57c90b66",
        ("得分",),
    ),
    ROOT / "docs/benchmarks/behavior.md": (
        10,
        "a5ab9230d5e60e05ebb186df317bd3f7057f5f4f3cbee0026f0afa2e60f22a66",
    ),
}


class ProjectLayoutTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("git"), "需要 Git 验证忽略规则")
    def test_local_credentials_and_run_artifacts_are_ignored(self):
        private = {
            ".env",
            "local/.env.dev",
            ".env.local",
            "auth.json",
            "credentials.json",
            "configs/libero/credentials.json",
            "id_rsa",
            "id_ed25519",
            "cert.pem",
            "tls.key",
            "case/artifacts/model_calls/a.json",
            "case/private/codex-policy-result.json",
            "case/private/interactions.json",
            "case/interactions.json",
            "events.jsonl",
            "policy-events.jsonl",
            "case/run.sqlite-wal",
            "case/policy.json",
        }
        public = {
            ".env.example",
            "nested/.env.template",
            "configs/policy.json",
            "configs/robotwin/run.json",
            "scripts/robodojo/protocol/sensor_policy.json",
        }
        with TemporaryDirectory() as folder:
            shutil.copyfile(ROOT / ".gitignore", Path(folder) / ".gitignore")
            env = {"PATH": os.environ["PATH"], "HOME": folder, "GIT_CONFIG_NOSYSTEM": "1"}
            subprocess.run(["git", "init", "-q", "--template="], cwd=folder, env=env, check=True)
            result = subprocess.run(
                ["git", "check-ignore", "--no-index", "--stdin"],
                cwd=folder,
                env=env,
                check=True,
                text=True,
                capture_output=True,
                input="\n".join(private | public) + "\n",
            )
            self.assertEqual(set(result.stdout.splitlines()), private)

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

    def _check_public_videos(self, text, count, expected_sha256, extra_columns=()):
        """逐题核对获准的录像，只从内部链接扫描中移除已验证的单元格。"""
        section = text.partition("## 逐题结果\n")[2].partition("\n## ")[0]
        table = next((part for part in section.split("\n\n") if part.startswith("| ")), "")
        rows = table.splitlines()
        self.assertEqual(len(rows), count + 2, f"逐题结果首表应包含表头、分隔行和 {count} 题")
        header = rows[0].replace("&#8288;", "").strip("| ").split(" | ")
        expected = ["编号", "判定", "视频观看", "总耗时（秒）", "Token", *extra_columns, "人工复核"]
        self.assertTrue(header[3:] == expected, "录像列应紧跟判定列，人工复核放在最后")
        usage = {}
        for block in section.split("\n\n"):
            if block.replace("&#8288;", "").startswith("| 编号 | 片长（秒） | 总耗时（秒） | Token |"):
                for line in block.splitlines()[2:]:
                    case, _, seconds, tokens, *_ = line.strip("| ").split(" | ")
                    usage[case] = (seconds, tokens)
        self.assertEqual(len(usage), count, "用量明细应覆盖所有计分回合")
        manifest = []
        for number, row in enumerate(rows[2:], 1):
            cells = row.split(" | ")
            self.assertEqual(len(cells), len(header))
            self.assertTrue(cells[3] == f"`{number:03d}`", f"录像编号错位，第 {number} 题")
            match = re.fullmatch(
                r"\[MP4\]\((https://my\.feishu\.cn/file/[A-Za-z0-9]{27})\)", cells[5]
            )
            self.assertIsNotNone(match, f"第 {number} 题需要无参数的飞书 MP4 文件链接")
            self.assertTrue(
                usage.get(cells[3]) == (cells[6], cells[7]),
                f"第 {number} 题的总耗时或 Token 与用量明细不符",
            )
            manifest.append(f"{number:03d} {match[1]}")
            cells[5] = "MP4"
            rows[number + 1] = " | ".join(cells)

        self.assertEqual(
            hashlib.sha256("\n".join(manifest).encode()).hexdigest(),
            expected_sha256,
            "录像与已核验清单不符，请核对题号、文件内容和访问权限",
        )
        return text.replace(table, "\n".join(rows), 1)

    def test_local_links_exist(self):
        pages = list(ROOT.glob("*.md"))
        for folder in ("configs", "docs", "examples", "scripts", "src/roz", "tests"):
            pages.extend((ROOT / folder).rglob("*.md"))
        broken = []
        for page in pages:
            raw = page.read_text()
            if page in PUBLIC_VIDEOS:
                raw = self._check_public_videos(raw, *PUBLIC_VIDEOS[page])
            # 失败时只报告文件名，避免把内部地址复制到测试日志。
            if re.search(
                r"(?i)(?:feishu\.(?:cn|com)|larksuite\.com)/(?:docx?|wiki|sheets|base|drive|file)/",
                raw,
            ):
                self.fail(f"请将内部文档链接替换成仓库说明：{page.relative_to(ROOT)}")
            text = re.sub(r"(?ms)^```.*?^```", "", raw)
            for href in re.findall(r"\[[^]\n]*\]\(([^)\s]+)\)", text):
                url = urlsplit(href)
                if url.scheme or not url.path or url.netloc:
                    continue
                dest = (page.parent / unquote(url.path)).resolve()
                if not dest.is_relative_to(ROOT) or not dest.exists():
                    broken.append((str(page.relative_to(ROOT)), href))
        self.assertEqual(broken, [])
