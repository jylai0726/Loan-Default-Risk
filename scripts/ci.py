"""唯一质量门：ruff format --check → ruff check → mypy → lint-imports → pytest。

任何一道红都返回非零。本地和（若有）CI 跑同一条命令。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def lint_imports_cmd() -> list[str]:
    """import-linter 只提供控制台脚本，不提供 -m 入口。"""
    name = "lint-imports.exe" if os.name == "nt" else "lint-imports"
    candidate = Path(sys.executable).parent / name
    return [str(candidate)] if candidate.exists() else ["lint-imports"]


STEPS: tuple[tuple[str, list[str]], ...] = (
    ("ruff format --check", [sys.executable, "-m", "ruff", "format", "--check", "."]),
    ("ruff check", [sys.executable, "-m", "ruff", "check", "."]),
    ("mypy", [sys.executable, "-m", "mypy"]),
    ("import-linter", [*lint_imports_cmd(), ".importlinter"]),
    ("pytest", [sys.executable, "-m", "pytest"]),
)


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    failures: list[str] = []
    env = {**os.environ, "PYTHONPATH": "."}
    for name, cmd in STEPS:
        print(f"==> {name}", flush=True)
        result = subprocess.run(cmd, cwd=root, check=False, env=env)
        if result.returncode != 0:
            failures.append(name)
            print(f"<== {name}: FAILED", flush=True)
        else:
            print(f"<== {name}: ok", flush=True)
    if failures:
        print("质量门未通过: " + ", ".join(failures))
        return 1
    print("质量门全绿")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
