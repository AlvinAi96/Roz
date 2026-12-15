"""读取自然使用窗口，为已授权的在线批次核对剩余额度。"""

import math

from roz.agent.provider import ProductClient

WEEKLY_ONLY_PLANS = {"prolite", "pro", "promax"}


def validate_policy(value):
    if value is None:
        return None
    allowed = {"provider", "minimum_primary_remaining", "minimum_secondary_remaining", "codex"}
    if not isinstance(value, dict) or set(value) - allowed or value.get("provider") != "codex-cli":
        raise ValueError("quota policy requires provider=codex-cli and declared headroom")
    for key in ("minimum_primary_remaining", "minimum_secondary_remaining"):
        number = value.get(key)
        if type(number) is not int or not 1 <= number <= 100:
            raise ValueError("quota headroom must be 1..100 percent")
    if "codex" in value and (not isinstance(value["codex"], str) or not value["codex"]):
        raise ValueError("invalid codex launcher")
    return dict(value)


def summarize(raw, policy, plan_type=None):
    snapshot = raw.get("rateLimits") or {}
    windows = {}
    allowed = raw.get("ordinaryUsageAllowed", True) is True
    primary = snapshot.get("primary") or {}
    secondary = snapshot.get("secondary")
    only_weekly = (
        secondary is None
        and primary.get("windowDurationMins") == 10080
        and (plan_type or snapshot.get("planType")) in WEEKLY_ONLY_PLANS
    )
    # 产品可能将唯一的周窗口放在 primary。仍使用周额度门槛。
    thresholds = (
        {"primary": "secondary"}
        if only_weekly
        else {"primary": "primary", "secondary": "secondary"}
    )
    if primary.get("windowDurationMins") == 10080 and isinstance(secondary, dict):
        if secondary.get("windowDurationMins") == 300:
            thresholds = {"primary": "secondary", "secondary": "primary"}
    for name, threshold in thresholds.items():
        window = snapshot.get(name) or {}
        used = window.get("usedPercent")
        if (
            isinstance(used, bool)
            or not isinstance(used, (int, float))
            or not math.isfinite(used)
            or not 0 <= used <= 100
        ):
            return {"admit": False, "reason": "quota window unavailable", "windows": windows}
        remaining = 100 - used
        windows[name] = {"remaining_percent": remaining, "resets_at": window.get("resetsAt")}
        allowed &= remaining >= policy["minimum_" + threshold + "_remaining"]
    return {
        "admit": bool(allowed),
        "reason": "declared quota headroom available"
        if allowed
        else "waiting for natural usage-window recovery",
        "windows": windows,
        "window_policy": "weekly only" if only_weekly else "five-hour and weekly",
        "reset_policy": "never redeem credits",
    }


def admission(policy):
    policy = validate_policy(policy)
    client = ProductClient(codex=policy.get("codex", "codex"))
    try:
        client.open()
        raw = client.request("account/rateLimits/read", {})
        snapshot = raw.get("rateLimits") or {}
        plan_type = snapshot.get("planType")
        if (
            not plan_type
            and snapshot.get("secondary") is None
            and (snapshot.get("primary") or {}).get("windowDurationMins") == 10080
        ):
            account = client.request("account/read", {"refreshToken": False}).get("account") or {}
            if account.get("type") == "chatgpt":
                plan_type = account.get("planType")
        return summarize(raw, policy, plan_type)
    except Exception as error:
        return {
            "admit": False,
            "reason": "quota preflight unavailable",
            "error": type(error).__name__,
            "reset_policy": "never redeem credits",
        }
    finally:
        client.close()
