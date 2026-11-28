# yyd：EVAL-02 原始 ELF 复核记录

> 记录类型：yyd 的原始 ELF 复核记录（机器辅助整理，待 yyd 本人确认签字）。
> 数据来源：PR #42 修订实现 `d2b314c` 的 GitHub Actions 3.12 归档，未重新执行 QEMU，不替代 sjs 的独立复核。

- 批次：`evaluation-96add3de45344eb98bcec357f0aa5bbb`
- 实现提交：`d2b314ca486d392fe7c53174af25a9bad40b7357`
- 归档 ZIP：`eval02-sjs-ci.zip`，3,935,664 B，SHA-256 `581d864ddcbe434b1e73f8f08551b90f9a9925c6eebd694113aef82278dc92f0`
- `bundle-sha256.json`：417 个文件，`check_external_bundle.py --root` 已逐项通过
- 工具：`GNU readelf (GNU Binutils for Ubuntu) 2.42`；`GNU objdump (GNU Binutils for Ubuntu) 2.42`
- 命令：`riscv64-linux-gnu-readelf -sW ELF`、`riscv64-linux-gnu-readelf -SW ELF`、`riscv64-linux-gnu-objdump -d --section=.text ELF`、`sha256sum ELF`

## 逐程序/逐配置 ELF 核对

| 程序 | 配置 | ELF SHA-256 | .text B | kernel B | kernel 起止 | 32/16 指令 | 压缩指令 | 结果绑定 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `crc32` | O0 | `bea5ac08428d64b54a6b7e565b40ea946abbcf19b300c6e912bf0b5f8a57d676` | 329764 | 148 | `0x1059c..0x10630` | 48/22 | 22 | 一致 |
| `crc32` | O2 | `6411db05c88f430e4b800bc4df0c20bf678fc484e2aa82fc648aef2f88351339` | 329622 | 56 | `0x10654..0x1068c` | 21/14 | 14 | 一致 |
| `crc32` | Os | `38e901b7886195e6f7206b86b12b713d0590f28f9adbe5c3faca602b36a21cd2` | 329606 | 54 | `0x10648..0x1067e` | 20/13 | 13 | 一致 |
| `base58` | O0 | `d096362a93d049d59654b84a87b36fe304c5006b59d73e1ae3daa41446770ce8` | 330686 | 702 | `0x1059c..0x1085a` | 214/77 | 77 | 一致 |
| `base58` | O2 | `117336587e123734507b947e3681abf9253d4112e7789b3f8736b7fd337fe393` | 330070 | 426 | `0x10690..0x1083a` | 147/81 | 81 | 一致 |
| `base58` | Os | `7e5708f1e3c16bb709f67105e0dcce5cd18b79141352c4ad038007fb1906f4db` | 329974 | 356 | `0x10674..0x107d8` | 126/74 | 74 | 一致 |
| `siphash` | O0 | `879fe7f64f87428fb0d27d1878b86d429092a5c561e2aa66b95446a74f637581` | 353276 | 2374 | `0x10586..0x10ecc` | 722/257 | 257 | 一致 |
| `siphash` | O2 | `32769ac07860dff2a945dd92d639dd66d345c613b06e1f3faeb308e78dbf5d45` | 351626 | 1124 | `0x1066c..0x10ad0` | 342/122 | 122 | 一致 |
| `siphash` | Os | `334769c96449d9c2386c9d98da15adf456283a46156f92c67c1f1c9f63c84638` | 351666 | 1170 | `0x10664..0x10af6` | 366/147 | 147 | 一致 |

全部 9 份 ELF 的 SHA-256、`.text` 字节和 kernel 字节与 `result.json` 一致；kernel 起止地址与符号表一致，`objdump` 输出哈希已记录在数据整理脚本中。

## R001/R002 与独立 GNU 字节核对

| 程序 | 比较 | 状态 | byte error | R001 | R002 |
| --- | --- | --- | --- | --- | --- |
| `base58` | O2→O0 | complete | 0 | verified | verified |
| `base58` | O2→Os | complete | 0 | verified | verified |
| `crc32` | O2→O0 | complete | 0 | verified | verified |
| `crc32` | O2→Os | complete | 0 | verified | verified |
| `siphash` | O2→O0 | complete | 0 | verified | verified |
| `siphash` | O2→Os | complete | 0 | verified | verified |

6 个比较全部 complete，独立 GNU 字节差额为 0，R001/R002 12/12 通过；与 `external-summary.json`、`external-verification.json` 一致。

## 记录边界

- 本记录只复核原始 ELF、符号表、节表和结果绑定，不重新运行编译/QEMU，不新增外部样本。
- 机器辅助整理不能替代 yyd 本人签字，也不替代 sjs 的独立人工复核。
- `human_identity_verified=false`、`official_upload_verified=false`、`acceptance_ready=false` 保留。

复核人（yyd）：____________________　日期：____________________
