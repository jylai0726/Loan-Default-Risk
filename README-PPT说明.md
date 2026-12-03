# 项目介绍页 · 交付说明

> 本目录是可直接双击打开的静态页面：`index.html` + `assets/`（7 张来自 PPT 的图片，实际使用 6 张）。

---

## 1. three.js 版本

| 项 | 值 |
|---|---|
| 版本 | **three.js r160（0.160.0）** |
| 引入方式 | CDN，UMD 构建，全局变量 `THREE` |
| URL | `https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.min.js` |
| 校验方式 | 已通过 jsDelivr flat 文件列表确认 `/build/three.min.js` 存在于该版本 |

**无构建工具、无 npm、无后端**；除 three.js 外不加载任何框架。

---

## 2. 风格提取要点（来自 枫丹.pptx）

### 2.1 配色

| 用途 | 色值 | 来源 |
|---|---|---|
| 页面主底 | `#1B2246` | PPT 星空底 `image2.png` 的主色域 |
| 次级底 / 卡片 | `#2E3A6B` / `#3A4780` | slide XML 高频色 `#687DB0` 的加深变体 |
| 辅色·湖蓝 | `#5B8EDB` | slide XML 出现 11 次 |
| 辅色·亮蓝 | `#83CBF0` | slide XML 出现 40 次（第二高频） |
| 辅色·青 | `#426C77` | slide XML 出现 24 次 |
| 点缀·酒红 | `#610A2B` | slide XML 出现 20 次（丝绒 `image47.png`） |
| 点缀·金 | `#D0BC8C` | slide XML 出现 4 次（卡片金色描边 `image37.png`） |
| 纸底·米白 | `#F7F1E8` | PPT 纸纹 `image28.png` |

主要色值为从 15 页 slide XML 中 `srgbClr` 统计的前 12 高频色（`#687DB0` ×48、`#83CBF0` ×40、`#426C77` ×24、`#7AA6E3` ×23、`#610A2B` ×20…），并按 PPT 的实际明暗关系做了可读性调整（深底浅字）。

### 2.2 字体

PPT 使用的字体（每页 `typeface` 统计）：

| 字体 | 出现次数 |
|---|---|
| 仓耳舒圆体 W03 | 226 |
| 卓健橄榄简体 | 70 |
| 江西拙楷 | 51 |
| Goudy Stout | 48 |

**网页无法内嵌这些商用字体**，因此按气质回退：

```css
--serif: "Noto Serif SC","Source Han Serif SC","Songti SC","STSong",serif;
--sans:  "Noto Sans SC","Source Han Sans SC","PingFang SC","Microsoft YaHei",sans-serif;
```

标题用衬线（对应 PPT 的圆体/楷体气质），正文用无衬线保证小字号可读。

### 2.3 字号层级（对应 PPT 的 14/16/24/32/40/60/72pt 阶梯）

| 层级 | 网页实现 |
|---|---|
| 主标题 | `clamp(38px, 7.2vw, 92px)` |
| 副标题 | `clamp(20px, 3.1vw, 42px)` |
| 区块标题 | `clamp(26px, 3.4vw, 40px)` |
| 卡片标题 | 17px |
| 正文 | 16px（移动端 15px），行高 1.75 |
| 小字标签 | 11–13px，字距 0.18–0.34em |

### 2.4 版式与留白

- 页宽上限 `1200px`，左右内边距 `clamp(20px, 4vw, 56px)`
- 区块垂直间距 `clamp(72px, 9vw, 140px)`
- 装饰语言：**细金线分隔**（PPT 卡片描边的意象）、**菱形角标**（PPT 卡片四角的星形装饰）、**1px 描边 + 强留白**（PPT 的框线风格）
- 无圆角、无重阴影，靠描边与留白建立层次——与 PPT 一致

### 2.5 装饰元素

| PPT 元素 | 网页实现 |
|---|---|
| 星空底 | three.js 粒子系统（2600 颗，低性能 900 颗）+ `bg-stars.jpg` 静态层 |
| 螺旋水波 | `swirl.png` 作为背景区块水印（opacity .16） |
| 侧边波浪 | `wave-side.png` 首屏右侧装饰（opacity .2） |
| 底部波浪 | `wave-bottom.png` 结尾区底部波浪 |
| 金色卡片框 | `frame-card.png` 结尾区中心装饰（opacity .14） |
| 纸面颗粒 | `paper.jpg` 全屏 `mix-blend-mode: overlay` 颗粒层（opacity .05） |

---

## 3. 图片资源清单与用途

全部从 `枫丹.pptx` 的 `ppt/media/` 提取，已压缩（合计 **216 KB**）。

| 文件名 | 原始 PPT 文件名 | 原始尺寸 → 输出尺寸 | 体积 | 用途 |
|---|---|---|---|---|
| `assets/bg-stars.jpg` | `ppt/media/image2.png` | 750×1624 → 900×1948 | 72 KB | 首屏星空底层（three.js 之下的静态兜底层，CDN 失败时仍有星空质感） |
| `assets/wave-side.png` | `ppt/media/image23.png` | 1077×1701 → 620×979 | 27 KB | 首屏右侧侧边波浪装饰，呼应 PPT 的水波语言 |
| `assets/swirl.png` | `ppt/media/image21.png` | 1683×1130 → 760×510 | 31 KB | 「项目背景」区块右侧水印（螺旋漩涡） |
| `assets/wave-bottom.png` | `ppt/media/image19.png` | 2044×499 → 1100×268 | 26 KB | 结尾区底部波浪，收束页面 |
| `assets/frame-card.png` | `ppt/media/image37.png` | 1287×533 → 900×372 | 27 KB | 结尾区中心金色边框（对应 PPT 的卡片描边） |
| `assets/paper.jpg` | `ppt/media/image28.png` | 1596×907 → 800×454 | 23 KB | 全屏纸面颗粒纹理（overlay 混合，opacity .05） |

**处理方式**：等比缩放 + 有损 JPEG（质量 72–78）或 PNG-8 量化（48–64 色），肉眼几乎无损但体积下降约 90%。

---

## 4. three.js 动效与交互

| 要求 | 实现 |
|---|---|
| 鼠标视差 | `mousemove` 归一化到 [-1,1]，平滑插值后驱动相机 x 偏移（±26）与 y 偏移（±16），以及光带倾角 |
| 滚动驱动 | `scroll` 计算全局进度，驱动相机 z 从 220 → 370、y 从 0 → -46、星空自转 0.42 rad、光带倾角 0.5 rad |
| 入场淡入 | `IntersectionObserver` + `.reveal` 类，阈值 0.14；按 `data-d` 逐个延迟 80ms 显现 |
| 粒子/着色器 | 自定义 `ShaderMaterial` 点精灵（圆形软边 + 闪烁动画），配色取 PPT 的米白/金/亮蓝 |
| 不遮挡文字 | canvas `z-index:0` + `pointer-events:none`；内容层 `z-index:2`；叠加暗角提升可读性 |
| 60fps | 低端设备自动降级；`devicePixelRatio` 上限 2（低端 1）；页面不可见时停止渲染 |
| resize 适配 | `resize` 重设相机 aspect、投影矩阵与渲染尺寸 |
| 低性能/移动端降级 | 屏幕 <760px、内存 ≤4GB、核心 ≤4 时：粒子 900、关闭环形光带、DPR=1 |
| 无 WebGL 兜底 | 检测失败时加 `no-webgl` 类，隐藏 canvas，改用 CSS 渐变 + DOM 星空（40–90 个 span），**不白屏** |
| CDN 失败兜底 | `window.THREE` 不存在时走同一条 DOM 星空路径 |

---

## 5. 页面结构

| 区块 | 锚点 | 内容 |
|---|---|---|
| 1 首屏封面 | `#top` | 项目名、一句话定位、4 个关键数字、向下滚动提示 |
| 2 项目背景 | `#background` | 3 段简述 + 3 个数据条 |
| 3 核心功能 | `#features` | 6 张卡片（图标 + 标题 + 一句说明） |
| 4 技术架构 | `#architecture` | 4 层结构 + 依赖方向说明 |
| 5 应用场景 | `#scenes` | 4 个场景卡 |
| 6 关键数据 | `#metrics` | 8 个数字指标 + 切片诊断说明 |
| 7 结尾 | `#contact` | 行动引导 + 团队/版权 |

---

## 6. 文案待替换位置清单

源码中所有待替换处已用 `<!-- 待替换 -->` 注释标记（共 **10 处**），可用编辑器全局搜索「待替换」定位。

| # | 位置 | 当前占位内容 | 建议替换为 |
|---|---|---|---|
| 1 | `header.hero` 的 `.hero-tag` | 「MLOPS · 二分类 · 可解释推理」 | 你的项目标签 |
| 2 | `header.hero` 的 `h1.hero-title` | 「贷款违约预警 / 贷前复审排序系统」 | 你的项目名称 |
| 3 | `header.hero` 的 `.hero-pos` | 一句话定位语 | 你的一句话定义 |
| 4 | `#background` 的 3 段 `<p>` | 产线复审的痛点叙述 | 你的项目背景 |
| 5 | `#features` 的 6 张 `.card` | 六个功能标题与说明 | 你的核心功能 |
| 6 | `#scenes` 的 4 张 `.scene` | 四个应用场景 | 你的使用场景 |
| 7 | `#contact` 的 `<p>` | 团队与联系方式 | 你的团队信息 |
| 8 | `#contact` 的 `.foot` 右侧 | 「2026 · 软件工程实训项目」 | 你的团队名/年份 |
| 9 | `#metrics` 的数字 | 8 个指标（0.3982 / 0.7022…） | 你的实测数据 |
| 10 | `header.hero` 的 `.hero-meta` | 4 个首屏数字 | 你的项目规模数据 |

**当前文案内容说明**：除首屏标题与定位语外，正文全部取自本项目真实数据（`reports/eval_report.md`、`docs/spec.md`、`docs/model_card.md`），如需替换成其他项目请按上表逐项修改。

---

## 7. 响应式覆盖

| 宽度 | 适配策略 |
|---|---|
| 1440px | 三栏卡片、四栏指标、完整导航 |
| 1024px | 两栏卡片、两栏指标（`@media max-width:1180px`） |
| 390px | 单栏、隐藏导航链接、隐藏侧边装饰、缩小标题字号、`clamp()` 全尺寸自适应 |

已通过 jsdom 验证：16 项结构断言全部通过，无脚本错误、图片均带 `alt`、7 个区块均有标题。

---

## 8. 运行方式

**直接双击 `index.html`** 即可（Chrome / Edge 最新版）。

⚠️ 因 three.js 通过 CDN 引入，**首次打开需要联网**。断网时页面仍可正常显示（走 DOM 星空兜底），只是没有 3D 粒子动效。
