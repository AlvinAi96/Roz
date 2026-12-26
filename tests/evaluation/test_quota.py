import json
import unittest
from unittest.mock import patch

from roz.eval.quota import admission, summarize, validate_policy


class QuotaAdmissionTests(unittest.TestCase):
    policy = {
        "provider": "codex-cli",
        "minimum_primary_remaining": 30,
        "minimum_secondary_remaining": 10,
    }

    def test_headroom_defers_before_a_case_and_never_returns_account_or_credit_ids(self):
        raw = {
            "ordinaryUsageAllowed": True,
            "accountId": "ACCOUNT_CANARY",
            "rateLimitResetCredits": {"id": "CREDIT_CANARY"},
            "rateLimits": {
                "primary": {"usedPercent": 75, "resetsAt": 200},
                "secondary": {"usedPercent": 40, "resetsAt": 500},
            },
        }
        result = summarize(raw, self.policy)
        self.assertFalse(result["admit"])
        self.assertNotIn("CANARY", json.dumps(result))
        raw["rateLimits"]["primary"]["usedPercent"] = 65
        self.assertTrue(summarize(raw, self.policy)["admit"])
        raw["ordinaryUsageAllowed"] = False
        self.assertFalse(summarize(raw, self.policy)["admit"])

    def test_unavailable_or_malformed_windows_cannot_admit(self):
        for raw in (
            {},
            {"rateLimits": {"primary": {"usedPercent": False}}},
            {"rateLimits": {"primary": {"usedPercent": -1}}},
        ):
            self.assertFalse(summarize(raw, self.policy)["admit"])
        for policy in (
            {},
            dict(self.policy, minimum_primary_remaining=0),
            dict(self.policy, minimum_secondary_remaining=True),
        ):
            with self.assertRaises(ValueError):
                validate_policy(policy)

    def test_only_read_rpc_is_used_and_auth_errors_defer(self):
        raw = {"rateLimits": {"primary": {"usedPercent": 0}, "secondary": {"usedPercent": 0}}}
        with patch("roz.eval.quota.ProductClient") as client:
            client.return_value.request.return_value = raw
            self.assertTrue(admission(self.policy)["admit"])
            client.return_value.request.assert_called_once_with("account/rateLimits/read", {})
            client.return_value.close.assert_called_once()
        with patch("roz.eval.quota.ProductClient") as client:
            client.return_value.open.side_effect = TimeoutError()
            self.assertFalse(admission(self.policy)["admit"])
            client.return_value.close.assert_called_once()

    def test_weekly_only_requires_a_known_plan_and_applies_weekly_threshold(self):
        raw = {"rateLimits": {"primary": {"usedPercent": 85, "windowDurationMins": 10080}}}
        self.assertFalse(summarize(raw, self.policy)["admit"])
        self.assertFalse(summarize(raw, self.policy, "plus")["admit"])
        self.assertTrue(summarize(raw, self.policy, "prolite")["admit"])
        raw["rateLimits"]["primary"]["usedPercent"] = 91
        self.assertFalse(summarize(raw, self.policy, "prolite")["admit"])
        raw["rateLimits"]["primary"]["usedPercent"] = 85
        raw["rateLimits"]["secondary"] = {"usedPercent": 71, "windowDurationMins": 300}
        self.assertFalse(summarize(raw, self.policy, "prolite")["admit"])
        raw["rateLimits"]["secondary"]["usedPercent"] = 69
        self.assertTrue(summarize(raw, self.policy, "prolite")["admit"])

    def test_weekly_only_confirms_plan_with_read_only_account_request(self):
        with patch("roz.eval.quota.ProductClient") as client:
            client.return_value.request.side_effect = [
                {"rateLimits": {"primary": {"usedPercent": 2, "windowDurationMins": 10080}}},
                {"account": {"type": "chatgpt", "planType": "prolite", "email": "EMAIL_CANARY"}},
            ]
            result = admission(self.policy)
            self.assertTrue(result["admit"])
            self.assertNotIn("CANARY", json.dumps(result))
            self.assertEqual(
                client.return_value.request.call_args.args,
                ("account/read", {"refreshToken": False}),
            )
