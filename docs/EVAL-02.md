# EVAL-02 外部来源补充验证

## PR #42 审阅修订状态

以下 `d60f732` / `external-0.1.0` 数字为首轮历史结果。审阅发现原 GitHub ZIP 省略了清单中的
5 个隐藏运行标记，下载后不能通过完整清单校验；首轮本地检查不能作为传输完整性通过的证据。
SipHash 首轮适配也删去了上游 16 字节输出尾段，旧静态体积不能用于修订后的函数。

修订恢复完整上游函数体及 `int` 返回类型，TRACE 与原非 DEBUG 基线一样禁用；新增完整函数体核对，
并以受限执行器在真实 RV64GC/QEMU 下比较上游与适配函数的 8/16 字节输出及输出边界。
该接口回归覆盖 18 组长度/输出宽度组合，单列为回归测试，不增加登记用例或外部程序分母。
外部语料升为 `external-0.1.1`，重新冻结源码及适配 diff；原 12 程序清单、上游原件和历史归档保持不变。
CI 上传包含隐藏文件，并把实际上传产物下载到新目录重新运行完整清单校验。
新批次、体积及归档哈希待修订 CI 完成后替换正文当前结果；双人人工复核仍未完成。

## 首轮历史结果

## 范围与结论边界

本报告只覆盖登记在 `evaluation/external/corpus.json` 的 3 个外部程序。它不替换现有 12 程序冻结清单，不重新标注历史批次，也不构成外部金标准验收。双人人工复核尚未完成，当前结论只能标记为“外部来源机器补充验证通过”。QEMU 宿主耗时仅作诊断；不宣称目标处理器性能、普遍优化收益或自研编译算法收益。

- 批次：`evaluation-f35c7712bfcc4dd7b3d6c867b18516d2`
- 实现提交：`d60f732bd787daf7f06e33d25a508c72d30941e6`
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

- 原始批次：`evaluation-f35c7712bfcc4dd7b3d6c867b18516d2`
- 归档清单：`bundle-sha256.json`（417 个文件）；`check_external_bundle.py --root` 已逐项校验
- 本地备份：`artifacts/eval-02-external-f35c7712bfcc4dd7b3d6c867b18516d2.tar.xz`（736 KiB，SHA-256 `006597681d40cbe7e9e08011b21b3b68154654e8d270939e0094bfebb57d453a`）；解压到新目录后运行 `check_external_bundle.py`，已实测 417 个文件通过。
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

- [EVAL-02 external evaluation run 46130859928](https://github.com/Yyd666/riscv-team-project/actions/runs/46130859928) 在 `d60f732` 上完成，Python 3.10/3.12 两个矩阵作业均 success；`d60f732` 是实现提交，后续提交只改 workflow/证据脚本/文档。
- 归档：`eval-02-external-py3.10-d60f732…`（3,925,877 B）与 `eval-02-external-py3.12-d60f732…`（3,925,844 B），保留 30 天；下载入口为 run 页面的 Artifacts 区域。
- 批次证据包含上游原件、适配 diff、oracle、许可证和编译源码；`bundle-sha256.json` 417 个文件，`check_external_bundle.py` 已通过。

## 人工复核状态

- yyd 的原始 ELF 复核记录：待提交。
- sjs 在不读取 yyd 标注内容前提下独立复核，再对照并记录分歧与裁决：待完成。
- 在双人复核完成前，只能标记为“外部来源机器补充验证通过”，不能写成外部金标准验收完成；`acceptance_ready=false`、`human_identity_verified=false`、`official_upload_verified=false` 保留。
