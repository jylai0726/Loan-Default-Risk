"""运行环境的线程约束：必须在 sklearn 之前被导入。

本机沙箱不允许 OpenMP / joblib 后端创建进程间管道（Windows Error 5）。
把线程锁到 1 既能让 HistGradientBoosting 在受限环境跑通，也保证结果可复现。
放在独立模块里，是为了让调用方「先 import 本模块，再 import sklearn」这件事
写成一行 import，而不是在模块顶层插一段赋值语句（那样会触发 E402）。
"""

from __future__ import annotations

import os

DEFAULT_THREAD_ENV = {
    "OMP_NUM_THREADS": "1",
    "OPENBLAS_NUM_THREADS": "1",
    "MKL_NUM_THREADS": "1",
    "JOBLIB_MULTIPROCESSING": "0",
}


def apply_defaults() -> None:
    for key, value in DEFAULT_THREAD_ENV.items():
        os.environ.setdefault(key, value)


apply_defaults()
