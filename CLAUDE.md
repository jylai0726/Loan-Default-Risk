@AGENTS.md

## 只给 Claude Code 的补充

- 改 `packages/core/` 之前先进 plan mode，计划经人确认再动手。
- 交付前跑 `verify` 技能（`.agents/skills/verify/SKILL.md`）。
- 不要在 `.claude/skills/` 下手改（镜像由同步脚本生成）。
