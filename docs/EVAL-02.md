# EVAL-02 外部来源补充验证

## 修订版本与历史边界

本页当前结果来自 `external-0.1.1` 和实现提交 `d2b314ca486d392fe7c53174af25a9bad40b7357`。
PR #42 审阅修复了两项问题：GitHub 归档省略 5 个隐藏运行标记；SipHash 适配删去 16 字节输出尾段。
现已恢复上游完整函数体及 `int` 返回类型，TRACE 按原非 DEBUG 基线禁用；函数体与上游逐 token 核对通过。
新增真实 RV64GC/QEMU 接口回归，18 组长度/输出宽度组合核对 8/16 字节结果和输出边界；
此回归不增加登记程序、输入或比较分母。原 12 程序清单和上游原件保持不变。

旧 `external-0.1.0`、`d60f732` 及其批次保留作历史，见[首轮报告](https://github.com/Yyd666/riscv-team-project/blob/efbd6547c3f382796686a58b3750c683c2fb7b35/docs/EVAL-02.md)。
旧 GitHub ZIP 在下载后不满足完整清单，不能作为传输完整性通过的证据；旧 SipHash 体积也不代表恢复后的函数。
本页不将旧批次的人工标注、ELF 或哈希移入新批次。

## 范围与结论边界

本报告只覆盖登记在 `evaluation/external/corpus.json` 的 3 个外部程序。它不替换现有 12 程序冻结清单，不重新标注历史批次，也不构成外部金标准验收。SJS 独立技术复核与封存后对照已完成并明确确认记录；yyd 已签字并补充确认 D001/D002，双方记录完成；个人身份、官方提交和最终验收仍未验证，当前结论为“外部来源机器补充验证和独立技术对照通过”，不等于外部金标准验收。QEMU 宿主耗时仅作诊断；不宣称目标处理器性能、普遍优化收益或自研编译算法收益。

- 批次：`evaluation-96add3de45344eb98bcec357f0aa5bbb`
- 实现提交：`d2b314ca486d392fe7c53174af25a9bad40b7357`
- 集成：PR #42 已合并 main（`b4d7e8f`）
- 生成时间：2026-11-28T09:50:54.604089Z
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
| `siphash` | 351626 | 351666 | O2 (351626) | O2 | 0 |

### kernel 诊断

| 程序 | O2 kernel B / 指令 | Os kernel B / 指令 | 选择档 kernel B / 指令 |
| --- | --- | --- | --- |
| `base58` | 426 / 147 | 356 / 126 | 356 / 126 |
| `crc32` | 56 / 21 | 54 / 20 | 54 / 20 |
| `siphash` | 1124 / 342 | 1170 / 366 | 1124 / 342 |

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

- 原始批次：`evaluation-96add3de45344eb98bcec357f0aa5bbb`
- 归档清单：`bundle-sha256.json`（417 个文件）
- UI：`ui/` 下 3 份离线页面
- 校验记录：`external-verification.json`

```sh
python -B scripts/seal_external_corpus.py --check
python -B scripts/build_external_cases.py --check
python -B scripts/run_evaluation_corpus.py --mode external \
  --corpus evaluation/external/corpus.json --output artifacts/external-evaluation
python -B scripts/verify_external_evaluation.py --output artifacts/external-evaluation
```

## 修订回归与交付验证

[修订 CI run 46132332285](https://github.com/Yyd666/riscv-team-project/actions/runs/46132332285)
在 Python 3.10/3.12 中通过外部登记检查、完整函数体核对、真实 8/16 字节回归、9 配置/27 用例、6 个比较及独立 GNU 校验。
上传显式包含隐藏文件，随后用 `actions/download-artifact` 下载到新目录，完整 417 文件清单再次通过。
两份 GitHub ZIP 也已在 Windows 重新下载并逐项校验，缺失文件和哈希差异均为零。

PR #42 合并前的 [完整回归 run 46140786617](https://github.com/Yyd666/riscv-team-project/actions/runs/46140786617)（提交 `d368a71`）：
Ubuntu Python 3.10/3.12 各 165 项全部通过、无跳过；Windows Python 3.10 为 104 项通过、61 项环境跳过。
其中新增 SipHash 真实接口测试仅在安装 RISC-V 工具链的 Linux 下执行，未以 Windows 或 mock 替代。

| Python | 新批次 | ZIP 字节数 | ZIP SHA-256 |
| --- | --- | --- | --- |
| 3.10 | `evaluation-6a1b1b06188b46918a782b4f320c9a2a` | 3,935,766 | `37dedd33674cc0c1e89c448e4c394d60139956965ab0328ef9e8a130a8a6435a` |
| 3.12 | `evaluation-96add3de45344eb98bcec357f0aa5bbb` | 3,935,664 | `581d864ddcbe434b1e73f8f08551b90f9a9925c6eebd694113aef82278dc92f0` |

每份清单均为 417 个文件，实际下载共 418 个文件（含清单自身）。归档绑定上述实现提交，后续文档提交不覆写这些原件。
两次执行复用同一组 3 个外部程序和 9 组登记输入，不增加独立样本分母。

## 人工复核状态

当前状态以 [复核状态汇总](../evaluation/external/reviews/README.md) 为准；原签字、确认及封存文件中的待完成表述作为历史记录保留。

- yyd 的原始 ELF 复核记录：已整理为
  [`evaluation/external/reviews/yyd-elf-review.md`](../evaluation/external/reviews/yyd-elf-review.md)，
  覆盖 9 份 ELF、符号表、节表和 6 个比较；**yyd 已于 2026-11-28 18:48 CST 签字**。
- [SJS 独立技术复核](../evaluation/external/reviews/sjs-review.md)已完成：原批次 9 份 ELF、27 次新 QEMU 用例及 6 组比较；先封存后读取原表。补齐未分类字节、原始与新 GNU 文件路径/哈希。
- 对照发现原表“32/16 指令”前值实为总数（D001）；yyd 已用 [补充确认](../evaluation/external/reviews/yyd-elf-review-addendum.md) 明确总/16/32 位和恒等式，原签字文件不改。首次 SJS 封存采用不同的分量基准（D002），原件保留，按项目既定公式从封存计数另算补充后与六份 sidecar 一致，yyd 已接受；完整差异见对照 JSON。
- SJS 已于 2026-11-28 在对话中明确确认记录无误，见 [确认记录](../evaluation/external/reviews/sjs-confirmation.md)；双方记录完成。个人身份、官方提交和最终验收仍未验证，`external_human_review=not_assessed`、`acceptance_ready=false` 保留。
- 双方记录及 D001/D002 补充确认已完成；结论仍限定为登记外部来源的机器补充验证和独立技术对照，不能写成外部金标准验收完成；`acceptance_ready=false`、`human_identity_verified=false`、`official_upload_verified=false` 保留。

