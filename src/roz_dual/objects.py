"""将单帧局部引用和几何结果映射到双臂工具，移动后引用失效。"""

import os
from roz_manipulation.perception import instances
from roz_manipulation.geometry import grasps, relations, placement


class Objects:
    def __init__(self):
        self.segmenter = None
        if os.getenv("ROZ_DUAL_SAM3"):
            from roz.tools.sam3 import Sam3

            self.segmenter = Sam3(os.environ["ROZ_DUAL_SAM3"], timeout=12)
        self.items = {}
        self.serial = 0

    def inspect(self, camera, queries):
        """同一帧批量获取候选，漏检可改用点选。"""
        if camera is None or not 1 <= len(queries) <= 4:
            raise ValueError("先观察，再提供一至四个查询")
        result = []
        for query in queries:
            try:
                items = instances(
                    camera, self.segmenter, query.get("label", ""), query.get("pixel")
                )
            except (RuntimeError, OSError):
                result.append({"error": "分割不可用，请仅用 pixel"})
                continue
            except ValueError as exc:
                result.append({"error": str(exc)})
                continue
            group = []
            for x in items:
                self.serial += 1
                self.items[self.serial] = x
                group.append(dict(x, ref=self.serial, grasp_hints=grasps(x)))
            result.append(group)
        return result

    def pair(self, args):
        a, b = args["item"], args["goal"]
        if a == b or a not in self.items or b not in self.items:
            raise ValueError("需要同一画面的不同有效引用")
        return self.items[a], self.items[b]

    def compare(self, args):
        return relations(*self.pair(args))

    def place(self, control, args):
        return placement(control, args["side"], *self.pair(args))
