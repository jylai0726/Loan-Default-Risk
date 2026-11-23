"""守卫：数据、模型、密钥不进 Git；仓库约定文件存在。"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_gitignore_covers_data_and_models() -> None:
    text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in ("data/raw/", "data/frozen/*.csv", "models/serving/", ".env"):
        assert pattern in text


def test_repo_convention_files_exist() -> None:
    for name in ("AGENTS.md", "CLAUDE.md", "README.md", "REVIEW.md", "configs/base.yaml"):
        assert (ROOT / name).is_file(), f"缺少 {name}"


def test_no_hardcoded_secrets() -> None:
    suspects = []
    for path in (ROOT / "packages").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "password" in text.lower() and "=" in text:
            suspects.append(str(path))
    assert suspects == []
