# EVAL-02 外部来源补充验证

## 范围与结论边界

本报告只覆盖登记在 `evaluation/external/corpus.json` 的 3 个外部程序。它不替换现有 12 程序冻结清单，不重新标注历史批次，也不构成外部金标准验收。双人人工复核尚未完成，当前结论只能标记为“外部来源机器补充验证通过”。QEMU 宿主耗时仅作诊断；不宣称目标处理器性能、普遍优化收益或自研编译算法收益。

- 批次：`evaluation-983aea1413b94bad87e6c4ea1d38837e`
- 实现提交：`bfe376b82bab55cbfd974a14fe83cddb23ee06a4`
- 分支基线：PR #41 head `f7b8d84`；main 已合并 PR #41（`3d63c07`），本分支已合并 main，PR diff 只含 EVAL-02。
- 来源候选、排除理由、许可证原文和适配策略：[evaluation/external/README.md](../evaluation/external/README.md)
- 生成时间：2026-11-28T09:09:11.215300Z
- `acceptance_ready`：`false`；`human_identity_verified`：`false`；`official_upload_verified`：`false`

## 外部来源与适配

| 程序 | 家族 | 上游项目 | 固定提交 | 上游文件 | 许可 | 适配差异 |
| --- | --- | --- | --- | --- | --- | --- |
| `base58` | encoding | [bitcoin/libbase58](https://github.com/bitcoin/libbase58) | `b1dd03fa8d1b` | `base58.c` | MIT | [diff](../evaluation/external/adaptation/base58.diff) |
| `crc32` | checksum | [lammertb/libcrc](https://github.com/lammertb/libcrc) | `7719e2112a9a` | `src/crc32.c` | MIT | [diff](../evaluation/external/adaptation/crc32.diff) |
| `siphash` | keyed_hash | [veorq/SipHash](https://github.com/veorq/SipHash) | `32d067603b93` | `siphash.c` | CC0-1.0 | [diff](../evaluation/external/adaptation/siphash.diff) |

适配只包含：把上游计算函数重命名为 `kernel`（`noinline`），补一个注册的 stdin/stdout `main`；上游原件、许可证和 unified diff 均单独保存并被清单哈希。三个程序都是单文件编译，被分析的 `kernel` 就是上游计算函数本身，不是只调用上游函数的包装器。

家族重叠说明：`base58` 是编码家族，原 12 程序中没有同族；`crc32` 与 `xor_checksum` 同属校验/异或类，`siphash` 与 `rolling_hash` 同属哈希类。外部来源不自动等于家族隔离，本报告不把 3 个外部程序当作 3 个全新家族样本。

## 用例与独立 oracle

| 程序 | 用例数 | 方法 |
| --- | --- | --- |
| `base58` | 3 | independent_python_base58_encoder |
| `crc32` | 3 | independent_python_bitwise_crc32 |
| `siphash` | 3 | independent_python_siphash24 |

每个程序登记 3 组输入（normal / boundary / special），共 9 组、27 次用例执行（3 配置 × 9 用例）。预期输出由独立 Python 参考实现重新计算；`seal_external_corpus.py --check` 会在每次冻结检查中比对 oracle 与 `.out`，不把 C 程序输出或 O0 输出当作唯一正确答案。

## 实验结果

| 程序 | 固定 O2 (.text B) | 固定 Os (.text B) | 三档穷举最小 | 选择 | regret (B) |
| --- | --- | --- | --- | --- | --- |
| `base58` | 330070 | 329974 | Os (329974) | Os | 0 |
| `crc32` | 329622 | 329606 | Os (329606) | Os | 0 |
| `siphash` | 351450 | 351510 | O2 (351450) | O2 | 0 |

### kernel 诊断

| 程序 | O2 kernel B / 指令 | Os kernel B / 指令 | 选择档 kernel B / 指令 |
| --- | --- | --- | --- |
| `base58` | 426 / 147 | 356 / 126 | 356 / 126 |
| `crc32` | 56 / 21 | 54 / 20 | 54 / 20 |
| `siphash` | 942 / 294 | 1018 / 315 | 942 / 294 |

- 程序数：3；配置数：9；用例执行：27；比较数：6。
- 通过配置：9/9；失败用例：0；超时：0。
- 比较状态：{"complete": 6}；字节精确率：1.0；规则正确数：12/12。

## R001/R002 与独立 GNU 核对

| 程序 | 比较 | 状态 | byte error | R001 | R002 | 独立正确规则 |
| --- | --- | --- | --- | --- | --- | --- |
| `base58` | O2→O0 | complete | 0 | verified | verified | R001, R002 |
| `base58` | O2→Os | complete | 0 | verified | verified | R001, R002 |
| `crc32` | O2→O0 | complete | 0 | verified | verified | R001, R002 |
| `crc32` | O2→Os | complete | 0 | verified | verified | R001, R002 |
| `siphash` | O2→O0 | complete | 0 | verified | verified | R001, R002 |
| `siphash` | O2→Os | complete | 0 | verified | verified | R001, R002 |

所有 6 个比较都是 complete，R001/R002 均通过独立 GNU ELF 字节核对；至少一个外部程序（实际为全部）有完整 R001/R002。`verified` 只在独立字节差额为零时计数，缺失分母不补 0。

## 证据与复现

- 原始批次：`evaluation-983aea1413b94bad87e6c4ea1d38837e`
- 归档清单：`bundle-sha256.json`（417 个文件）；`check_external_bundle.py --root` 已逐项校验
- 本地备份：`artifacts/eval-02-external-983aea1413b94bad87e6c4ea1d38837e.tar.xz`（736 KiB，SHA-256 `6e6bc9c0722cb7123ab8003bee310b8c9598b60c5afb4e4b6aa5fd2591d617c7`）；解压到新目录后运行 `check_external_bundle.py`，已实测 417 个文件通过。
- UI：`ui/` 下 3 份离线页面
- 校验记录：`external-verification.json`

```sh
python -B scripts/seal_external_corpus.py --check
python -B scripts/build_external_cases.py --check
python -B scripts/run_evaluation_corpus.py --mode external \
  --corpus evaluation/external/corpus.json --output artifacts/external-evaluation
python -B scripts/verify_external_evaluation.py --output artifacts/external-evaluation
python -B scripts/check_external_bundle.py --root artifacts/external-evaluation
```

## 回归与环境

- Ubuntu 24.04、Python 3.12.3、RISC-V GCC 13.3.0、binutils 2.42、QEMU 8.2.2；完整版本字符串在各 `result.json`。
- Linux Python 3.12 全量 159 项测试通过、无跳过；Windows Python 3.10 为 99 项通过、60 项环境跳过。CI 以 Python 3.10/3.12 矩阵运行外部批次。
- 外部登记、哈希篡改、路径越界、额外用例、未登记清单、诊断/子集拒绝和 bundle 自校验均有边界测试；原 12 程序测试和冻结清单未改动。

## CI 与可下载证据

- [EVAL-02 external evaluation run 46129668800](https://github.com/Yyd666/riscv-team-project/actions/runs/46129668800) 在 `3e5172d` 上完成，Python 3.10/3.12 两个矩阵作业均 success；`bfe376b` 是实现提交，后续提交只改 workflow/证据脚本/文档。
- 归档：`eval-02-external-py3.10-3e5172d…`（3,925,961 B）与 `eval-02-external-py3.12-3e5172d…`（3,925,826 B），保留 30 天；下载入口为 run 页面的 Artifacts 区域。
- 批次证据包含上游原件、适配 diff、oracle、许可证和编译源码；`bundle-sha256.json` 417 个文件，`check_external_bundle.py` 已通过。
- 本地备份：`artifacts/eval-02-external-983aea1413b94bad87e6c4ea1d38837e.tar.xz`，SHA-256 `f75b20c528f9ce9164a837730a61191adb5e710da14a13f34a8ec2fc9fd59c16`。

## 人工复核状态

- yyd 的原始 ELF 复核记录：待提交。
- sjs 在不读取 yyd 标注内容前提下独立复核，再对照并记录分歧与裁决：待完成。
- 在双人复核完成前，只能标记为“外部来源机器补充验证通过”，不能写成外部金标准验收完成；`acceptance_ready=false`、`human_identity_verified=false`、`official_upload_verified=false` 保留。
