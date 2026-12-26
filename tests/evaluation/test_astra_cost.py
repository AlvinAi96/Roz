"""验证计价边界、去重、分类与不完整回执。"""

import unittest
from decimal import Decimal
from roz.records.pricing import costs, FIELDS


def sample(inp, cached=0, written=0):
    snapshot = dict(zip(FIELDS, (inp, cached, written, 10, 3, inp + 10)))
    return dict(
        model="gpt-6.3-astra",
        status="completed",
        provider_usage=snapshot,
        usage_events=[dict(last=snapshot, total=snapshot)],
    )


class AstraCosts(unittest.TestCase):
    def test_threshold(self):
        for size, price in [(272000, 8), (272001, 16)]:
            amount = Decimal(costs(sample(size))[0]["estimated_usd"])
            self.assertEqual(amount * 1000000, size * price + (400 if price == 8 else 600))

    def test_cached_and_write(self):
        self.assertEqual(
            Decimal(costs(sample(1000, 800, 100))[0]["estimated_usd"]), Decimal("0.002520")
        )

    def test_duplicate_and_cumulative(self):
        a = sample(160000)
        e = a["usage_events"][0]
        a["provider_usage"] = {k: 2 * v for k, v in e["total"].items()}
        a["usage_events"] += [e, dict(last=e["last"], total=a["provider_usage"])]
        rows = costs(a)
        self.assertEqual(len(rows), 2)
        self.assertFalse(any(r["long_context"] for r in rows))

    def test_reject_unreconciled(self):
        a = sample(160000)
        a["usage_events"][0]["last"] = sample(100)["provider_usage"]
        with self.assertRaises(ValueError):
            costs(a)
        for candidate in (
            dict(sample(100), status="failed"),
            sample(100, 101),
            dict(sample(100), usage_events=[]),
        ):
            with self.assertRaises(ValueError):
                costs(candidate)
