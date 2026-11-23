---
name: review-diff
description: 按 REVIEW.md 在新的上下文里审一遍自己的改动，列 Important / Nit。用户说"审一下 diff""自审"时使用。
---
# review-diff：自审改动

1. 读 `REVIEW.md`，只按里面的"什么样算坏了"逐条对照。
2. 看 `git diff` 与 `git status --short`，不看范围外的文件。
3. 每条发现写文件与行号；分 Important（必须修）与 Nit（≤3 条）。
4. 总结第一句写数量；没有要修的就说"没有要修的"。
