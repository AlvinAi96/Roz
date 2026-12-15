"""按声明的随机模型给深度添加误差。公开目录保存处理后的帧。"""

import copy
import math
import secrets
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class DepthNoise:
    sigma_m: float = 0.0
    quantization_m: float = 0.0
    dropout: float = 0.0
    seed: int | None = None

    def __post_init__(self):
        for key, maximum in (("sigma_m", 0.1), ("quantization_m", 0.1), ("dropout", 1.0)):
            value = getattr(self, key)
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not 0 <= value <= maximum
            ):
                raise ValueError("invalid declared depth-noise " + key)
        if self.seed is not None and (type(self.seed) is not int or not 0 <= self.seed < 2**64):
            raise ValueError("sensor RNG seed must be an unsigned 64-bit integer")

    def public(self):
        return {key: value for key, value in asdict(self).items() if key != "seed"} | {
            "scope": "synthetic independent depth error only; RGB and encoders remain ideal",
            "ideal_depth": not (self.sigma_m or self.quantization_m or self.dropout),
        }


class SensorRandomness:
    def __init__(self, profile=None):
        self.profile = profile or DepthNoise()
        self.seed = secrets.randbits(64) if self.profile.seed is None else self.profile.seed
        self.rng = None

    def private_profile(self):
        return {**asdict(self.profile), "seed": self.seed}

    def apply(self, depth):
        import numpy as np

        value = np.asarray(depth, dtype=float).copy()
        if self.profile.public()["ideal_depth"]:
            return value
        if self.rng is None:
            self.rng = np.random.default_rng(self.seed)
        valid = np.isfinite(value) & (value > 0)
        if self.profile.sigma_m:
            value[valid] += self.rng.normal(0, self.profile.sigma_m, size=int(valid.sum()))
        if self.profile.quantization_m:
            value[valid] = (
                np.round(value[valid] / self.profile.quantization_m) * self.profile.quantization_m
            )
        if self.profile.dropout:
            value[self.rng.random(value.shape) < self.profile.dropout] = np.nan
        value[~valid | (value <= 0)] = np.nan
        return value

    def snapshot(self):
        return {
            "profile": self.private_profile(),
            "state": copy.deepcopy(self.rng.bit_generator.state) if self.rng is not None else None,
        }

    def restore(self, value):
        if value["profile"] != self.private_profile():
            raise ValueError("sensor checkpoint profile mismatch")
        if value["state"] is None:
            self.rng = None
        else:
            import numpy as np

            self.rng = np.random.default_rng(self.seed)
            self.rng.bit_generator.state = copy.deepcopy(value["state"])
