"""多回合回放只读取已完成的记录和已核验的媒体，不启动模型或仿真器。"""

import gzip
import json
import re
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from roz.memory.library import file_hash
from roz.web.activity import activity, recorded_usage
from roz.web.catalog import Catalog
from roz.web.overview import SUITES, description, inline
from roz.web.pages import FILES, page
from roz.web.server import viewer


def receipt():
    usage = dict(
        inputTokens=10,
        cachedInputTokens=6,
        outputTokens=2,
        totalTokens=12,
        reasoningOutputTokens=1,
        cacheWriteInputTokens=0,
    )
    event = dict(total=usage, last=usage, elapsed_s=2.0)
    return dict(
        status="completed",
        model="gpt-6.3-astra",
        visible_messages=["完成"],
        provider_usage=usage,
        usage_events=[event, event],
        tool_transcript=[
            dict(
                origin="host",
                arguments={"command": "observe", "payload": {}},
                reply={"step": 1, "internal": "private trial"},
                timing={"received_offset_s": 1.0, "host_handling_s": 0.25},
            )
        ],
        audit_request="private trial",
    )


class CatalogTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.path = self.base / "index.json"
        self.run = self.base / "episode"
        self.run.mkdir()
        records = [
            dict(command="observe", payload={}, operation=0),
            dict(submitted={"op": "look"}, operation=1),
            dict(receipt={"step": 1}, operation=1, ok=True),
        ]
        (self.run / "policy-events.jsonl").write_text(
            "".join(json.dumps(dict(benchmark="robotwin", request=1, **e)) + "\n" for e in records)
        )
        (self.run / "result.json").write_text(
            json.dumps(
                dict(
                    status="completed",
                    native="PASS",
                    steps=1,
                    task="sample",
                    elapsed_s=4,
                    instruction="</script><strong>example</strong>",
                )
            )
        )
        (self.run / "agent.json").write_text(json.dumps(receipt()))
        self.video = self.base / "demo.mp4"
        self.video.write_bytes(b"\0\0\0\x10ftypdemo0123")
        self.entry = dict(
            id="sample",
            run="episode",
            video="demo.mp4",
            video_sha256=file_hash(self.video),
            started=10,
            ended=16,
            sync="twin-replay",
            review=False,
        )

    def save(self, *entries):
        self.path.write_text(json.dumps(dict(schema="roz.replay.v1", cases=entries)))
        return self.path

    def test_completed_episode_and_model_time_are_distinct(self):
        catalog = Catalog(self.save(self.entry))
        card = catalog.cards[0]
        self.assertEqual((card["status"], card["wall_s"], card["tokens"]), ("PASS", 6, 12))
        self.assertNotIn("review", card)
        self.assertGreater(card["usd"], 0)
        times = catalog.activity["sample"]
        self.assertEqual(times["requestTimes"][0]["reply"], {"step": 1})
        self.assertEqual(len(times["usage"]), 1)
        self.assertNotIn("private trial", json.dumps(times))
        self.assertNotIn(b"</script><strong>example", catalog.page())
        self.assertNotIn(str(self.run).encode(), catalog.page())
        self.assertIn(b"/videos/sample.mp4", catalog.page())
        self.assertIn(b"\\u003c/script>", catalog.page())

    def test_missing_and_unmatched_data_stay_unknown(self):
        events = [dict(request=1, command="observe", payload={}, operations=[])]
        data = receipt()
        data["tool_transcript"][0]["arguments"]["payload"] = {"changed": True}
        data["usage_events"][0]["last"] = {**data["provider_usage"], "inputTokens": 20}
        summary = activity(data, events)
        self.assertEqual(summary["requestTimes"], [])
        self.assertEqual(summary["usage"], [])
        self.assertIsNone(summary["usd"])
        self.assertNotIn("private trial", json.dumps(summary))
        with self.assertRaises(ValueError):
            recorded_usage([dict(at=1, tokens=3, input=1, output=1, cached=0)])
        with self.assertRaises(ValueError):
            recorded_usage([dict(at=1, tokens=2, input=1, output=1, cached=2)])

    def test_interactions_only_supply_verified_counts_and_timing(self):
        private = self.run / "private"
        private.mkdir()
        path = private / "interactions.json"
        trace = dict(
            schema="roz.interactions.v1",
            benchmark="robotwin",
            status="completed",
            initial=dict(prompt="private prompt"),
            counts=dict(requests=1, operations=1),
            limits=dict(calls=32, private="private note"),
            events=[
                dict(kind="request", request=1, arguments=dict(command="observe", payload={})),
                dict(kind="feedback", text="private feedback"),
                dict(kind="message", text="完成", at=3.25),
            ],
        )
        path.write_text(json.dumps(trace))
        summary = Catalog(self.save(self.entry)).activity["sample"]
        self.assertEqual(summary["limits"], {"calls": 32})
        self.assertEqual(summary["counts"], {"requests": 1, "operations": 1})
        self.assertEqual(summary["messageTimes"], [3.25])
        self.assertNotIn("private", json.dumps(summary))
        trace["events"][0]["arguments"]["payload"] = {"different": True}
        path.write_text(json.dumps(trace))
        summary = Catalog(self.save(self.entry)).activity["sample"]
        self.assertNotIn("counts", summary)
        self.assertNotIn("messageTimes", summary)
        self.assertEqual(summary["tokens"], 12)
        path.unlink()
        path.symlink_to(self.run / "agent.json")
        self.assertNotIn("limits", Catalog(self.save(self.entry)).activity["sample"])

    def test_bad_paths_duplicate_keys_unverified_or_unfinished_content_rejected(self):
        (self.base / "alias").symlink_to(self.run)
        for change in [
            dict(id="../outside"),
            dict(video_sha256="wrong"),
            dict(run=str(self.run)),
            dict(run="episode/../episode"),
            dict(run="alias"),
            dict(ended=8),
            dict(sync="behavior-sampled"),
            dict(plan="also.json"),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                Catalog(self.save({**self.entry, **change}))
        with self.assertRaises(ValueError):
            Catalog(self.save(self.entry, self.entry))
        (self.run / "result.json").write_text('{"status":"running"}')
        with self.assertRaises(ValueError):
            Catalog(self.save(self.entry))

    def test_media_range_and_native_record_allowlist(self):
        handler, _ = viewer(None, catalog=self.save(self.entry))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            base = f"http://127.0.0.1:{server.server_port}"

            def get(path, method="GET", **headers):
                return urlopen(Request(base + path, headers=headers, method=method), timeout=4)

            try:
                with get("/cases/sample/api/replay") as result:
                    self.assertEqual(result.headers["Cache-Control"], "no-store")
                    summary = json.load(result)
                    self.assertEqual(summary["siblings"], ["sample"])
                    self.assertNotIn("private trial", json.dumps(summary))
                with get("/assets/roz/detail.css", **{"Accept-Encoding": "gzip"}) as css:
                    self.assertEqual(gzip.decompress(css.read()), page("/assets/roz/detail.css")[0])
                styles = page("/assets/roz/viewer.css")[0].decode()
                fonts = re.findall(r'url\("([^"]+\.woff2)"\)', styles)
                self.assertTrue(fonts)
                self.assertCountEqual(fonts, [path for path in FILES if path.endswith(".woff2")])
                for path in fonts:
                    self.assertIn(path, FILES)
                    with get(path) as font:
                        self.assertEqual(font.headers["Content-Type"], "font/woff2")
                        self.assertEqual(font.headers["Cache-Control"], "private, max-age=3600")
                        self.assertEqual(font.read(4), b"wOF2")
                with get("/videos/sample.mp4", "HEAD") as result:
                    self.assertEqual(
                        int(result.headers["Content-Length"]), self.video.stat().st_size
                    )
                    self.assertEqual(result.read(), b"")
                for segment, expected in [("4-7", b"ftyp"), ("12-", b"0123"), ("-2", b"23")]:
                    with get("/videos/sample.mp4", Range="bytes=" + segment) as partial:
                        self.assertEqual(partial.status, 206)
                        self.assertEqual(partial.read(), expected)
                for header in ("bytes=-0", "bytes=3-2", "bytes=900-", "bytes=0-1,3-4"):
                    with self.assertRaises(HTTPError) as failure:
                        get("/videos/sample.mp4", Range=header)
                    self.assertEqual(failure.exception.code, 416)
                for path in [
                    "/cases/sample/agent.json",
                    "/cases/sample/artifacts/agent.json",
                    "/cases/sample/api/events",
                    "/cases/missing/",
                    "/posters/unknown.jpg",
                    "/assets/roz/fonts/unknown.woff2",
                    "/assets/roz/fonts/OFL.txt",
                ]:
                    with self.assertRaises(HTTPError) as failure:
                        get(path)
                    self.assertEqual(failure.exception.code, 404)
            finally:
                server.shutdown()
                worker.join(5)

    def test_report_sections_and_local_assets(self):
        for suite in SUITES:
            body = description(suite)
            self.assertIn("基准介绍", body)
            self.assertIn("评测方法", body)
            self.assertNotIn("逐题结果", body)
            self.assertNotIn("feishu.cn", body)
        self.assertIn(
            'href="https://github.com/AlvinAi96/Roz/blob/main/docs/architecture.md#2-跟一次抓取"',
            inline("[跟一次抓取](../../docs/architecture.md#2-跟一次抓取)"),
        )
        self.assertNotIn("<a ", inline("[危险链接](javascript:bad)"))
        for route in FILES:
            self.assertTrue(page(route)[0], route)
