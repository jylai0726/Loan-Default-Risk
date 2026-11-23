---
name: verify
description: 提交前验证本次改动：跑考卷、质量门，必要时把 prepare/train 真跑一遍做冒烟测试。用户说"验证一下""提交前检查"或准备提交时使用。
---
# verify：提交前的验证

按顺序做，每一步贴出命令和输出的最后几行，不要只说"通过了"。

1. 找到这一步的考卷：看 `docs/modules/` 里对应模块卡的"验收"行，运行
   `uv run pytest tests/exam/<考卷> -q`
2. 格式化并跑质量门：
   `uv run ruff format . && uv run ruff check --fix . && uv run python scripts/ci.py`
3. 如果改了数据或训练：用测试配置真跑一次，确认退出码 0、关键数字与卡上一致。
4. 检查越界：
   `git diff --stat`（只动了范围里的文件）
   `git diff --exit-code -- tests/exam docs/`（考卷和文档契约没被改）
5. 任何一步失败：修复后从第 1 步重来。同一项失败三轮还没修好，停下来，贴出失败输出和已经试过的办法。
