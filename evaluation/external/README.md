# EVAL-02 外部来源补充验证

本目录是独立于 `evaluation/corpus.json` 的外部登记入口，版本 `external-0.1.0`。它只用于补充验证现有工具在 3 个真实上游 C 计算函数上的正确性、字节归因和拒判行为，不替换 12 程序冻结清单，也不构成外部金标准验收。

## 来源与许可

| 程序 | 家族 | 上游项目 | 固定提交 | 上游文件 | 许可 | 适配 |
| --- | --- | --- | --- | --- | --- | --- |
| `base58` | encoding | [bitcoin/libbase58](https://github.com/bitcoin/libbase58) | `b1dd03fa8d1be4be076bb6152325c6b5cf64f678` | `base58.c` | MIT | `programs/base58/main.c` / `adaptation/base58.diff` |
| `crc32` | checksum | [lammertb/libcrc](https://github.com/lammertb/libcrc) | `7719e2112a9a960b1bba130d02bebdf58e8701f1` | `src/crc32.c` | MIT | `programs/crc32/main.c` / `adaptation/crc32.diff` |
| `siphash` | keyed_hash | [veorq/SipHash](https://github.com/veorq/SipHash) | `32d067603b93b47828700880649198e0bfbbcffa` | `siphash.c` | CC0-1.0 | `programs/siphash/main.c` / `adaptation/siphash.diff` |

上游原件保存在 `upstream/`，许可证原文保存在 `licenses/`；`corpus.json` 记录每个源码、上游原件、许可证、适配 diff、oracle 和用例的 SHA-256。适配文件保留上游版权头，仅做以下改动：

- 把上游计算函数重命名为 `kernel`，并加 `__attribute__((noinline))`，确保符号范围覆盖算法本体而不是只覆盖包装器；
- 增加一个只负责注册 stdin/stdout 的 `main`；
- 把上游实现提取为单文件编译单元，避免运行器复制源码时遗漏辅助文件。

三个程序都没有重写核心算法。`crc32` 的查找表由 libcrc 的 `CRC_POLY_32`（`0xEDB88320`）生成并嵌入单文件；上游生成器 `precalc/crc32_table.c` 也保留在 `upstream/libcrc/`。

## 候选与排除

| 候选 | 用途 | 结论 | 理由 |
| --- | --- | --- | --- |
| `bitcoin/libbase58` | base58 编码 | 采用 | `b58enc` 是单函数循环，MIT，符号范围可直接覆盖 |
| `lammertb/libcrc` | CRC-32 | 采用 | `crc_32` 是单函数循环，MIT，查找表可独立绑定 |
| `veorq/SipHash` | SipHash-2-4 | 采用 | 单函数、CC0、轮函数全部在函数体内 |
| `Cyan4973/xxHash` | XXH32 | 排除 | `XXH32` 调用静态 `XXH32_endian_align`/`finalize`，O0 下符号范围不能覆盖完整算法；需要额外内联或改写 |
| `madler/zlib` | CRC-32 | 排除 | `crc32_z` 分派到 braid/ARM 路径和大量生成表，单函数内核不干净 |
| `lz4/lz4` | LZ4 解压 | 排除 | 解压入口调用静态 generic/helper，内核符号范围不足 |
| `kokke/tiny-AES-c` | AES-CBC | 排除 | CBC 入口调用静态 AES 轮函数，只会分析到包装层 |
| `codeplea/tinyexpr` | 表达式解析 | 排除 | `te_interp` 返回 double 且依赖递归 helper，签名适配后内核覆盖不完整 |

排除项保留为后续候选，不因本轮没有采用而删除。没有看到体积收益后再筛选的步骤：3 个采用程序在运行前已经登记，结果见 `docs/EVAL-02.md`，包括零收益和选择档。

## 用例与独立 oracle

每个程序 3 组输入：`normal`、`boundary`、`special`，共 9 组；3 个配置执行 27 次用例。`special` 包括空输入或全零前导字节等边界：

- `base58`：4 字节全零 → `1111`（前导零规则）；
- `crc32`：空输入 → `0`；
- `siphash`：空输入 → 固定 key 的 SipHash-2-4 摘要。

`oracles/` 是独立 Python 参考实现，`seal_external_corpus.py` 在冻结时重新计算 `.out` 并要求与登记字节一致；运行器只读取 `.in/.out` 哈希，不执行 oracle。输入范围为 `count ∈ [0,64]`、每个值为 `uint32`；`main` 拒绝 `count > 64` 或解析失败。`base58` 输出缓冲 512 字节，256 字节输入的最大 base58 长度远小于该上限；CRC/SipHash 只读取 `count*4` 字节，无越界、符号溢出或未定义行为。边界用例覆盖空输入、前导零、`0xffffffff`、`0x80000000` 和 64 元素上限。

## 运行与证据

```sh
python -B scripts/seal_external_corpus.py --check
python -B scripts/build_external_cases.py --check
python -B scripts/run_evaluation_corpus.py --mode external \
  --corpus evaluation/external/corpus.json --output artifacts/external-evaluation
python -B scripts/verify_external_evaluation.py --output artifacts/external-evaluation
```

`run_evaluation_corpus.py --mode external` 只接受固定路径 `evaluation/external/corpus.json`，拒绝 `--diagnostic`、`--program` 和任意源码；原始 12 程序模式保持不变。`verify_external_evaluation.py` 生成 3 份离线 UI、`external-summary.json`、`external-report.md`、`external-verification.json` 和 `bundle-sha256.json`。

## 人工复核边界

PR #42 修订将语料升为 `external-0.1.1`：SipHash 保留上游完整函数体、8/16 字节输出分支和 `int` 返回类型，
仅将 TRACE 按既有非 DEBUG 基线禁用，注册 main 仍使用 8 字节摘要。新增 18 组真实 RV64GC API 对照属于回归测试，
不计入 3 程序/9 组登记输入。旧 `external-0.1.0` ELF、体积和归档不改写，新实验使用新批次 ID。
GitHub CI 归档包含清单中的隐藏运行标记，并在上传后下载到新目录重新校验。

`human_identity_verified=false`、`official_upload_verified=false`、`acceptance_ready=false` 保留。机器核对和独立 GNU 字节读取不能替代 yyd 的原始 ELF 复核记录，也不能替代 sjs 在不读取 yyd 标注内容前提下的独立复核。双人复核完成前，只能标记“外部来源机器补充验证通过”。
