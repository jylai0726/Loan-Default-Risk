export type FieldSpec = {
  name: string;
  dtype: "numeric" | "ordinal" | "category" | "bool";
  label_zh: string;
  required: boolean;
  min: number | null;
  max: number | null;
  enum: (string | number)[] | null;
};

export type ModelInfo = {
  version: string;
  metrics: Record<string, unknown>;
  trained_at: string;
  data_fingerprint: string;
  fields: FieldSpec[];
  usage_notice: string;
};

export type Factor = { name: string; label_zh: string; contribution: number; direction: string };

export type Prediction = {
  request_id: string;
  score: number;
  level: string;
  in_quota: boolean;
  top_factors: Factor[];
  model_version: string;
  usage_notice: string;
};

export type FieldError = { field: string; reason: string; message: string };

const BASE = import.meta.env.VITE_API_BASE ?? "";

export async function fetchModel(): Promise<ModelInfo> {
  const resp = await fetch(`${BASE}/v1/model`);
  if (!resp.ok) throw new Error(`模型信息加载失败: ${resp.status}`);
  return (await resp.json()) as ModelInfo;
}

export async function predict(features: Record<string, unknown>): Promise<Prediction> {
  const resp = await fetch(`${BASE}/v1/predict`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ features }),
  });
  if (resp.status === 422) {
    const body = (await resp.json()) as { detail: FieldError[] };
    throw { fieldErrors: body.detail };
  }
  if (!resp.ok) throw new Error(`预测失败: ${resp.status}`);
  return (await resp.json()) as Prediction;
}
