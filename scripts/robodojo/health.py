import re

from roz.agent.provider import ProductClient


class Client(ProductClient):
    def read(self, deadline):
        ev = super().read(deadline)
        if ev.get("method") == "error":
            msg = str(ev["params"].get("error", {}).get("message", ""))
            print(
                re.findall(
                    "(?:[45]\\d\\d|timeout|connection|refused|quota|limit|expired|dns|unavailable|blocked|unauthorized|reconnect|stream|unsupported|invalid|failed|network|reset|model|closed|disconnected|token|service|forbidden)",
                    msg,
                    re.I,
                )
            )
        return ev


c = Client(model_config=dict(model="gpt-6.3-astra", model_reasoning_effort="medium"))
try:
    c.open()
    r = c.run("Reply only OK.", "Return OK.", [], None, timeout=60)
    print(
        {
            k: r.get(k)
            for k in [
                "model",
                "reasoning_effort",
                "status",
                "error",
                "provider_usage",
                "provider_error",
            ]
        }
    )
finally:
    c.close()
