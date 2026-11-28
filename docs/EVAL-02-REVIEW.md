# EVAL-02 人工复核工作表

本文件只定义复核步骤和记录格式，不代替任何一方的实际签字。机器验证结果见 `docs/EVAL-02.md` 和 `artifacts/external-evaluation/`。

## yyd：原始 ELF 复核记录

在 Linux/WSL2 中，对最终 external 批次的每个程序、每个配置执行并保存：

```sh
riscv64-linux-gnu-readelf -S  <ELF> > readelf-sections.txt
riscv64-linux-gnu-readelf -sW <ELF> > readelf-symbols.txt
riscv64-linux-gnu-objdump -d --section=.text <ELF> > objdump-text.txt
sha256sum <ELF> > elf.sha256
```

记录字段：program、profile、ELF SHA-256、`.text` 字节、`kernel` 起止地址、16/32 位指令计数、未分类字节、readelf/objdump 文件哈希。要求与 `result.json`、`attribution.json` 和独立 GNU 参考一致；任何不一致都必须写入“待裁决”，不能只保留一致项。

状态：**yyd 已签字（2026-11-28 18:48 CST）**；sjs 独立复核待完成。数据与逐项核对见
[`evaluation/external/reviews/yyd-elf-review.md`](../evaluation/external/reviews/yyd-elf-review.md)：
批次 `evaluation-96add3de45344eb98bcec357f0aa5bbb`、实现 `d2b314c`；9 份 ELF 的 SHA-256、
`.text` 字节、kernel 起止/字节、16/32 位指令计数与结果绑定均已列出，6 个 R001/R002 比较全部一致。
该文件是机器辅助整理稿，签字前不改变 `human_identity_verified=false`。

## sjs：独立复核

1. 只读取 external 批次、`evaluation/external/corpus.json`、上游原件、许可证和 ELF；不读取 yyd 的复核表。
2. 独立核对 3 个程序的来源/许可/适配、9 组输入/oracle、9 个配置、27 次用例、6 个比较及 R001/R002 证据。
3. 独立运行 `scripts/verify_external_evaluation.py` 或等价 GNU 命令，记录实际命令、版本和结果。
4. 完成后才打开 yyd 的记录，逐项对照；分歧写入下表并由双方裁决。

| 项目 | yyd 记录 | sjs 记录 | 分歧/裁决 |
| --- | --- | --- | --- |
| 来源与许可 | 待填 | 待填 | 待填 |
| 适配差异 | 待填 | 待填 | 待填 |
| 用例/oracle | 待填 | 待填 | 待填 |
| ELF/文本指标 | 待填 | 待填 | 待填 |
| R001/R002 | 待填 | 待填 | 待填 |

在双方记录完成并裁决前，`external_human_review=not_assessed`，不得写成外部金标准验收完成。
