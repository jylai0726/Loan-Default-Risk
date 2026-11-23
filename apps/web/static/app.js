// 零构建版前端：同一套 HTTP 契约（/v1/model、/v1/predict），字段全部来自后端。
const state = { model: null, fields: [] };

function el(id) { return document.getElementById(id); }

function setStatus(text) {
  const node = el("status");
  node.hidden = !text;
  node.textContent = text || "";
}

function defaults(field) {
  if (field.enum && field.enum.length) return String(field.enum[0]);
  if (field.min !== null && field.max !== null) return String((field.min + field.max) / 2);
  if (field.min !== null) return String(field.min);
  return "0";
}

async function loadModel() {
  try {
    const resp = await fetch("/v1/model");
    if (!resp.ok) throw new Error("模型信息加载失败: " + resp.status);
    const info = await resp.json();
    state.model = info;
    state.fields = info.fields;
    el("meta").textContent =
      "模型版本 " + info.version + " · 训练指纹 " + String(info.data_fingerprint).slice(0, 12) + "…";
    renderForm();
  } catch (err) {
    setStatus("服务未就绪：" + err.message + "（请先启动后端）");
  }
}

function renderForm() {
  const form = el("form");
  form.innerHTML = "";
  state.fields
    .filter((f) => f.required)
    .forEach((field) => {
      const label = document.createElement("label");
      label.className = "field";
      label.dataset.name = field.name;
      const caption = document.createElement("span");
      caption.textContent =
        field.label_zh + (field.min !== null && field.max !== null ? "（" + field.min + "–" + field.max + "）" : "");
      label.appendChild(caption);
      let input;
      if (field.enum) {
        input = document.createElement("select");
        field.enum.forEach((option) => {
          const opt = document.createElement("option");
          opt.value = String(option);
          opt.textContent = String(option);
          input.appendChild(opt);
        });
      } else {
        input = document.createElement("input");
        input.type = "number";
        input.value = defaults(field);
      }
      input.dataset.name = field.name;
      label.appendChild(input);
      const error = document.createElement("em");
      error.hidden = true;
      label.appendChild(error);
      form.appendChild(label);
    });
}

function collect() {
  const features = {};
  state.fields
    .filter((f) => f.required)
    .forEach((field) => {
      const input = document.querySelector('[data-name="' + field.name + '"]');
      if (!input || input.value === "") return;
      const isEnumNumber = field.enum && typeof field.enum[0] === "number";
      features[field.name] =
        field.dtype === "category" || field.dtype === "bool"
          ? isEnumNumber
            ? Number(input.value)
            : input.value
          : Number(input.value);
    });
  return features;
}

function clearErrors() {
  document.querySelectorAll(".field").forEach((node) => {
    node.classList.remove("error");
    const em = node.querySelector("em");
    if (em) { em.hidden = true; em.textContent = ""; }
  });
}

async function submit() {
  const button = el("submit");
  button.disabled = true;
  clearErrors();
  el("result").hidden = true;
  el("empty").hidden = false;
  try {
    const resp = await fetch("/v1/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ features: collect() }),
    });
    if (resp.status === 422) {
      const body = await resp.json();
      (body.detail || []).forEach((item) => {
        const node = document.querySelector('.field[data-name="' + item.field + '"]');
        if (!node) return;
        node.classList.add("error");
        const em = node.querySelector("em");
        em.hidden = false;
        em.textContent = item.message;
      });
      return;
    }
    if (!resp.ok) throw new Error("预测失败: " + resp.status);
    const result = await resp.json();
    el("score").textContent = result.score.toFixed(3);
    el("level").textContent =
      "等级 " + result.level + (result.in_quota ? " · 进入 15% 复审名额" : " · 未进入复审名额");
    const list = el("factors");
    list.innerHTML = "";
    result.top_factors.forEach((f) => {
      const li = document.createElement("li");
      li.textContent = f.label_zh + " · " + f.direction + "（" + f.contribution.toFixed(3) + "）";
      list.appendChild(li);
    });
    el("empty").hidden = true;
    el("result").hidden = false;
  } catch (err) {
    setStatus(String(err));
  } finally {
    button.disabled = false;
  }
}

el("submit").addEventListener("click", submit);
loadModel();
