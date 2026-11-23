# ADR-005：前端技术栈

## 背景
任务书推荐 Vite+React（Vue 亦可），全组不会前端时可退到 Streamlit，但必须只走 HTTP。

## 可选项
1. Vite + React
2. Vue
3. Streamlit/Gradio

## 选择
方案 1：Vite + React + TypeScript；表单字段全部来自 `/v1/model`，不写死；构建产物由 FastAPI 在 `/app` 静态挂载。

## 代价
需要 Node 环境与一次 build；加分项（批量页、模型信息页）只能做线框。

## 怎么验证
`npm run build` 产物可被 `/app` 打开；页面越界输入时字段标红（对应后端 422）。
