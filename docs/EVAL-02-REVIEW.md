# EVAL-02 人工复核工作表

本文件定义复核步骤和记录格式，并索引已有的双方确认。当前状态见 [复核状态汇总](../evaluation/external/reviews/README.md)，原签字、确认及封存文件保留原字节。机器验证结果见 `docs/EVAL-02.md` 和 `artifacts/external-evaluation/`。

## yyd：原始 ELF 复核记录

在 Linux/WSL2 中，对最终 external 批次的每个程序、每个配置执行并保存：

```sh
riscv64-linux-gnu-readelf -S  <ELF> > readelf-sections.txt
riscv64-linux-gnu-readelf -sW <ELF> > readelf-symbols.txt
riscv64-linux-gnu-objdump -d --section=.text <ELF> > objdump-text.txt
sha256sum <ELF> > elf.sha256
```

记录字段：program、profile、ELF SHA-256、`.text` 字节、`kernel` 起止地址、16/32 位指令计数、未分类字节、readelf/objdump 文件哈希。要求与 `result.json`、`attribution.json` 和独立 GNU 参考一致；任何不一致都必须写入“待裁决”，不能只保留一致项。

状态：**yyd 已签字（2026-11-28 18:48 CST）**；sjs 独立技术复核及封存后对照已完成，SJS 已明确确认记录无误；D001/D002 已由 yyd 补充确认。数据与逐项核对见
[`evaluation/external/reviews/yyd-elf-review.md`](../evaluation/external/reviews/yyd-elf-review.md)：
批次 `evaluation-96add3de45344eb98bcec357f0aa5bbb`、实现 `d2b314c`；9 份 ELF 的 SHA-256、
`.text` 字节、kernel 起止/字节、16/32 位指令计数与结果绑定均已列出，6 个 R001/R002 比较全部一致。
该文件为机器辅助整理、yyd 确认签字的记录；签字前后均保持 `human_identity_verified=false`，签字不等于人员身份验证。

## sjs：独立复核

1. 只读取 external 批次、`evaluation/external/corpus.json`、上游原件、许可证和 ELF；不读取 yyd 的复核表。
2. 独立核对 3 个程序的来源/许可/适配、9 组输入/oracle、9 个配置、27 次用例、6 个比较及 R001/R002 证据。
3. 独立运行 `scripts/verify_external_evaluation.py` 或等价 GNU 命令，记录实际命令、版本和结果。
4. 完成后才打开 yyd 的记录，逐项对照；分歧写入下表并由双方裁决。

当前技术记录见 [SJS 独立复核](../evaluation/external/reviews/sjs-review.md)，用户明确确认及所确认版本见 [SJS 确认记录](../evaluation/external/reviews/sjs-confirmation.md)。
首次隔离运行在没有 yyd 数值表的环境中完成 9 份原 ELF 检查与 27 次用例重跑，并封存结果；
封存后再对照原表和产品 sidecar。原 ELF 指标一致，六组比较按项目既定公式重算一致。

| 项目 | 已有证据 | 当前状态 |
| --- | --- | --- |
| 来源、许可与适配 | 10 份固定上游文件字节核对、冻结清单与适配 diff | 技术检查通过，不声称完全来源隔离 |
| 用例/oracle | 9 组登记输入和独立 Python oracle、原 ELF 27 次重跑 | 通过，不增加样本分母 |
| ELF/文本指标 | 双方记录、SJS 首次封存 JSON、原始与新 GNU 文件哈希 | 9 份指标一致；未分类字节均为 0 |
| D001：原表表头 | “32/16 指令”实际为“总数/16 位数”，补充分列 16/32 位 | yyd 补充确认已签字（2026-11-28 19:30 CST），见 [addendum](../evaluation/external/reviews/yyd-elf-review-addendum.md)；原签字文件不改 |
| D002：SJS 初始分量口径 | 初始采用等价两字节基准；项目要求四字节基准 | 原封存保留，按既定公式重算六组一致；yyd 已接受该更正 |
| 签字及最终验收 | yyd 原记录已签字；SJS 已明确确认；双方记录完成 | 个人身份、官方提交和最终验收仍未验证，`acceptance_ready=false` 保留 |

补充索引 [evidence-supplement.json](../evaluation/external/reviews/evidence-supplement.json)
区分原批次工具文件与本轮 SJS 工具输出，并分别记录路径及 SHA-256；不冒称补到了 yyd 未提供的私有整理脚本。
复核步骤、时间顺序、两项差异及复算命令见 SJS 记录。

`external_human_review=not_assessed`、`human_identity_verified=false`、
`official_upload_verified=false`、`acceptance_ready=false` 保持不变。技术对照完成不等于双人人工金标准验收完成。
