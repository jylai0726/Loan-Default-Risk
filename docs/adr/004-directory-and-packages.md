# ADR-004：目录规范合并与三包分层

## 背景
范式用 docs/cards + tests/exam，任务书用 docs/modules + tests/{unit,contract,architecture,service}，两套目录互不兼容。

## 可选项
1. 严格按范式
2. 严格按任务书
3. 合并：docs/modules 承担模块卡，tests/contract 承担契约考卷，保留 tests/exam 放人维护的考卷

## 选择
方案 3：目录树按任务书，考卷机制按范式保留；分包 core/training/api，依赖方向由 import-linter 三条契约守住。

## 代价
目录比两套原文都多一层（exam + contract），新人需要一次解释。

## 怎么验证
`lint-imports` 三条契约 KEPT；`tests/architecture/test_dependency_direction.py` 文本级守卫双保险。
