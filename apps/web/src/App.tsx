import { useEffect, useState } from "react";
import { fetchModel, predict } from "./api";
import type { FieldError, FieldSpec, ModelInfo, Prediction } from "./api";

type Values = Record<string, string>;

function defaults(field: FieldSpec): string {
  if (field.enum && field.enum.length > 0) return String(field.enum[0]);
  if (field.min !== null && field.max !== null) return String((field.min + field.max) / 2);
  if (field.min !== null) return String(field.min);
  return "0";
}

export default function App() {
  const [model, setModel] = useState<ModelInfo | null>(null);
  const [status, setStatus] = useState<string>("正在加载模型信息…");
  const [values, setValues] = useState<Values>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [result, setResult] = useState<Prediction | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetchModel()
      .then((info) => {
        setModel(info);
        const init: Values = {};
        info.fields.forEach((f) => {
          if (f.required) init[f.name] = defaults(f);
        });
        setValues(init);
        setStatus("");
      })
      .catch((err: Error) => setStatus(`服务未就绪：${err.message}（请先启动后端）`));
  }, []);

  function setValue(name: string, value: string) {
    setValues((prev) => ({ ...prev, [name]: value }));
  }

  async function submit() {
    if (!model) return;
    setBusy(true);
    setErrors({});
    setResult(null);
    const features: Record<string, unknown> = {};
    for (const field of model.fields) {
      if (!field.required) continue;
      const raw = values[field.name];
      if (raw === undefined || raw === "") continue;
      features[field.name] =
        field.dtype === "category" || field.dtype === "bool"
          ? field.enum && typeof field.enum[0] === "number"
            ? Number(raw)
            : raw
          : Number(raw);
    }
    try {
      setResult(await predict(features));
    } catch (err) {
      const detail = (err as { fieldErrors?: FieldError[] }).fieldErrors;
      if (detail) {
        const map: Record<string, string> = {};
        detail.forEach((d) => {
          map[d.field] = d.message;
        });
        setErrors(map);
      } else {
        setStatus(String(err));
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="page">
      <header>
        <h1>贷款违约预警 · 单条评估</h1>
        <p className="sub">放款前复审 · 按 15% 名额排序 · 仅用于贷前风险排序，不构成授信决策</p>
        {status && <p className="banner">{status}</p>}
        {model && (
          <p className="meta">
            模型版本 {model.version} · 训练指纹 {model.data_fingerprint.slice(0, 12)}…
          </p>
        )}
      </header>

      {!model && <p className="empty">后端未启动或模型未就绪，页面不会白屏，请检查服务状态。</p>}

      {model && (
        <div className="grid">
          <section className="card">
            <h2>申请信息</h2>
            <div className="fields">
              {model.fields
                .filter((f) => f.required)
                .map((f) => (
                  <label key={f.name} className={errors[f.name] ? "field error" : "field"}>
                    <span>
                      {f.label_zh}
                      {f.min !== null && f.max !== null ? `（${f.min}–${f.max}）` : ""}
                    </span>
                    {f.enum ? (
                      <select value={values[f.name] ?? ""} onChange={(e) => setValue(f.name, e.target.value)}>
                        {f.enum.map((option) => (
                          <option key={String(option)} value={String(option)}>
                            {String(option)}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <input
                        type="number"
                        value={values[f.name] ?? ""}
                        onChange={(e) => setValue(f.name, e.target.value)}
                      />
                    )}
                    {errors[f.name] && <em>{errors[f.name]}</em>}
                  </label>
                ))}
            </div>
            <button disabled={busy} onClick={submit}>
              {busy ? "评估中…" : "评估"}
            </button>
          </section>

          <section className="card result">
            <h2>结果</h2>
            {!result && <p className="empty">填写左侧字段后点击评估。</p>}
            {result && (
              <>
                <p className="score">{result.score.toFixed(3)}</p>
                <p className="level">
                  等级 <b>{result.level}</b>
                  {result.in_quota ? " · 进入 15% 复审名额" : " · 未进入复审名额"}
                </p>
                <ul className="factors">
                  {result.top_factors.map((f) => (
                    <li key={f.name}>
                      {f.label_zh} · {f.direction}（{f.contribution.toFixed(3)}）
                    </li>
                  ))}
                </ul>
                <p className="notice">{result.usage_notice}</p>
                <p className="meta">request_id: {result.request_id}</p>
              </>
            )}
          </section>
        </div>
      )}
    </main>
  );
}
