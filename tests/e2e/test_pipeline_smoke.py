"""端到端冒烟：用**测试里现造的小数据**跑通 清洗 → 切分 → 训练 → 预测 → 解释。

不读 data/ 下任何真实文件（任务书 M8 要求）。整条链路不到 2 秒。
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from packages.core.config import BaseConfig
from packages.core.explain import explain_all, explain_row
from packages.core.features import load_catalog
from packages.training.clean import clean
from packages.training.pipeline import build_logistic
from packages.training.split import month_sample, parse_dates, segment

COLUMNS = {
    "loanAmnt": (500.0, 40000.0),
    "term": (3.0, 5.0),
    "interestRate": (5.31, 30.99),
    "installment": (15.0, 1700.0),
    "annualIncome": (12000.0, 400000.0),
    "dti": (0.0, 60.0),
    "ficoRangeLow": (630.0, 845.0),
    "openAcc": (0.0, 40.0),
    "pubRec": (0.0, 5.0),
    "pubRecBankruptcies": (0.0, 3.0),
    "revolBal": (0.0, 200000.0),
    "revolUtil": (0.0, 100.0),
    "totalAcc": (2.0, 60.0),
    "delinquency_2years": (0.0, 10.0),
}
CATEGORY = {
    "grade": ["A", "B", "C", "D", "E", "F", "G"],
    "subGrade": ["A1", "B2", "C3", "D4", "E5", "F1", "G2"],
    "employmentLength": ["< 1 year", "2 years", "5 years", "10+ years"],
    "homeOwnership": [0, 1, 2],
    "verificationStatus": [0, 1, 2],
    "purpose": [0, 1, 4],
    "initialListStatus": [0, 1],
    "applicationType": [0, 1],
    "regionCode": [8, 14, 21],
}


def make_synthetic(n: int = 3000, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    frame: dict[str, object] = {"id": np.arange(n)}
    for name, (lo, hi) in COLUMNS.items():
        frame[name] = rng.uniform(lo, hi, n)
    for name, values in CATEGORY.items():
        frame[name] = rng.choice(values, n)
    for name in [f"n{i}" for i in range(15) if i != 3]:
        frame[name] = rng.integers(0, 20, n).astype(float)
    frame["ficoRangeHigh"] = np.asarray(frame["ficoRangeLow"], dtype=float) + 4.0
    frame["policyCode"] = 1.0
    frame["n3"] = frame["n2"]
    # 用利率与评级造一个与标签相关的结构，保证模型能学到东西
    risk = (np.asarray(frame["interestRate"], dtype=float) - 5.31) / 25.68 + rng.normal(0, 0.5, n)
    frame["isDefault"] = (risk > np.quantile(risk, 0.78)).astype(int)
    months = (
        pd.to_datetime("2016-01-01")
        + pd.to_timedelta(
            rng.integers(0, 540, n) * 0 + np.array([m for m in range(n)]) % 18, unit="D"
        )
        * 0
    )  # 占位，下面统一赋值
    start = pd.Timestamp("2016-01-01")
    offsets = pd.to_timedelta(rng.integers(0, 540, n), unit="D")
    frame["issueDate"] = (start + offsets).strftime("%Y-%m-%d")
    del months
    return pd.DataFrame(frame)


def make_config() -> BaseConfig:
    return BaseConfig.model_validate(
        {
            "project": {"name": "smoke", "random_seed": 42},
            "data": {
                "raw_path": "unused.csv",
                "frozen_dir": "unused",
                "processed_dir": "unused",
                "modeling_start": "2015-01",
                "modeling_end": "2017-12",
                "drift_replay_start": "2018-01",
                "drift_replay_end": "2018-12",
            },
            "sample": {
                "total": 2400,
                "by_month": True,
                "train_rows": 1600,
                "valid_rows": 600,
                "test_rows": 200,
                "holdout_rows": 200,
            },
            "split": {
                "train": ["2016-01", "2016-12"],
                "buffer": ["2017-01", "2017-03"],
                "valid": ["2017-04", "2017-09"],
                "test": ["2017-10", "2017-12"],
                "holdout_from": ["2017-10", "2017-12"],
            },
            "label": {"column": "isDefault", "definition": "smoke"},
            "decision": {"type": "quota", "quota_ratio": 0.15},
            "metrics": {
                "primary": "ap",
                "secondary": ["roc_auc", "p_at_quota", "r_at_quota", "brier"],
            },
            "model": {
                "type": "logistic_regression",
                "max_iter": 200,
                "class_weight": None,
                "categorical_min_frequency": 0.01,
            },
            "package": {"serving_dir": "unused", "version_scheme": "v"},
            "service": {
                "host": "127.0.0.1",
                "port": 8000,
                "prediction_log": "unused.jsonl",
                "batch_limit": 1000,
            },
            "slices": {"by": ["homeOwnership"], "min_rows": 100, "gap_warn": 0.10},
            "drift": {
                "bins": 10,
                "features": ["interestRate"],
                "psi_warn": 0.1,
                "psi_alert": 0.25,
            },
        }
    )


def test_smoke_prepare_train_predict() -> None:
    """一条链路：清洗 → 切分 → 抽样 → 训练 → 预测 → 解释加和。"""
    raw = parse_dates(make_synthetic())
    assert len(raw) == 3000

    cleaned, ledger = clean(raw)
    assert ledger, "清洗必须有台账"
    assert len(cleaned) <= len(raw)

    cfg = make_config()
    window = segment(cleaned, cfg.data.modeling_start, cfg.data.modeling_end)
    assert len(window) > 0

    train_pool = segment(window, *cfg.split.train)
    valid_pool = segment(window, *cfg.split.valid)
    assert len(train_pool) > 0 and len(valid_pool) > 0

    train = month_sample(train_pool, cfg.sample.train_rows, cfg.project.random_seed)
    valid = month_sample(valid_pool, cfg.sample.valid_rows, cfg.project.random_seed)
    assert len(train) > 0 and len(valid) > 0
    assert train["issueDate"].max() < valid["issueDate"].min(), "时间切分不得重叠"

    catalog = load_catalog("configs/features.yaml")
    model = build_logistic(catalog, cfg)
    model.fit(train, train[cfg.label.column])

    proba = model.predict_proba(valid)[:, 1]
    assert len(proba) == len(valid)
    assert float(proba.min()) >= 0.0 and float(proba.max()) <= 1.0

    row = valid.iloc[[0]]
    explanation = explain_row(model, labels={}, row=row, top_k=3)
    assert len(explanation.contributions) == 3
    # 加得回去：base + 全部贡献 == raw_output
    total = explanation.base_value + sum(explain_all(model, row).values())
    assert total == pytest.approx(explanation.raw_output, abs=1e-8)


def test_smoke_is_deterministic() -> None:
    """同进程跑两次，切分与抽样结果一致（seed 固定）。"""
    raw = parse_dates(make_synthetic(seed=11))
    cleaned, _ = clean(raw)
    a = month_sample(cleaned, 300, seed=42)
    b = month_sample(cleaned, 300, seed=42)
    assert list(a["id"]) == list(b["id"])
