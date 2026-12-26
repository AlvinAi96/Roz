"""对比安装版本，容许与实验无关的额外包。"""

import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


def validate(name):
    expected = (Path(__file__).parent / "protocol" / (name + ".txt")).read_text().splitlines()
    errors = []
    if sys.version_info[:2] != (3, 12):
        errors.append(f"Python 3.12 required, installed {sys.version.split()[0]}")
    for line in expected:
        package, pin = line.split("==")
        try:
            current = version(package)
        except PackageNotFoundError:
            current = "missing"
        if current != pin:
            errors.append(f"{line}, installed {current}")
    if errors:
        raise SystemExit("\n".join(errors))
    print(name, sys.version.split()[0], len(expected), "package versions verified", flush=True)


if __name__ == "__main__":
    validate(sys.argv[1])
