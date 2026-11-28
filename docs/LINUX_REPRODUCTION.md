# Linux 复现与历史复核

## 范围与版本

本轮从 PR #40 合并后的 main `4694dd26a24c59a177b46eeebcc3c02143cc9aa8` 启动。
执行时的准确提交、工具链版本、批次 ID、源码与输入哈希以 CI 归档中的
`linux-reproduction/reproduction.json`、`implementation.json` 和各份 `result.json` 为准。
不使用 mock，不新增编译参数，也不把 QEMU 宿主耗时用于排名。

本轮分开记录两项检查：

| 检查 | 数据与预期覆盖 | 不能据此认定的事项 |
| --- | --- | --- |
| 新批次复现 | 当前冻结语料 12 程序、O0/O2/Os 共 36 配置、108 次用例、24 个比较；重新运行独立 GNU 核对并生成 12 份 HTML | 新批次尚无双人独立标注；不证明一般程序收益或目标处理器性能 |
| 历史标注复核 | 原批次 `evaluation-23d0fbc17db84a1d8379bbc0ca0d2ddf` 的 36 份 ELF、两份原始标注和 36 项裁决 | 路径迁移不是新标注或新签字；机器不能核实人员真实身份 |

历史输入公开存放于[复核资产](https://github.com/Yyd666/riscv-team-project/releases/tag/linux-review-input-20261128)，
为数据归档预发布，属于复核输入，不是产品版本发布或最终验收。
此输入为 hash-pinned（哈希固定）数据；SHA-256 能发现资产替换，不阻止维护者替换 release 资产。
资产大小和 SHA-256 固定在 `evaluation/historical-review-input.json`，下载或解压后任何绑定不符均失败。
原始批次 SHA-256 为 `0659a3ec8bef9c0a0d2a5d3efc1e8036bdc6eaedd7e3ce9b9c3b7360d7f0b60d`。

## 执行步骤

使用已安装 RISC-V Linux GCC、GNU binutils、qemu-user 和 Python 依赖的 Linux/WSL2。
Ubuntu CI 安装过程见 `.github/workflows/linux-reproduction.yml`。
以下目录必须是新的输出目录，且不在原始历史输入中：

```sh
python -m pip install -r requirements-foundation.txt
mkdir -p artifacts
review_url="$(python -c 'import json; print(json.load(open("evaluation/historical-review-input.json"))["url"])')"
curl --fail --location --retry 2 --max-time 90 --output artifacts/original-review-input.tar.xz -- "$review_url"
python -B scripts/unpack_review_input.py --archive artifacts/original-review-input.tar.xz --manifest evaluation/historical-review-input.json --output artifacts/original-input
python -B -m unittest discover -s backend/tests -v
python -B scripts/run_evaluation_corpus.py --corpus evaluation/corpus.json --output artifacts/linux-reproduction
python -B scripts/verify_linux_reproduction.py --output artifacts/linux-reproduction --historical-root artifacts/original-input
python -B scripts/check_viewer_real.py --output artifacts/linux-ui-regression
```

仅检查历史批次时，可运行：

```sh
python -B scripts/prepare_review_copy.py --package-root artifacts/original-input --output artifacts/historical-derived --validate
```

历史原件不改写。脚本先验证全部原始产物哈希，再将原批次的 `result_path` 和标注的证据位置
写入独立派生目录；标注数值、身份声明、日期与裁决不变。`relocation.json` 保存原始/派生哈希及映射。
随后调用现有 `validate_reviews`，使用新运行的 GNU 工具读取原 ELF。
Windows 的路径检查不能代替此步骤，`--validate` 在 Windows 返回 5 并记录未完成状态。
Linux 缺少 GNU 校验器的 Python 依赖时，返回 5 并在创建派生目录前报告错误；
归档缺少原批次或其绑定不符时，解压在创建输出目录前失败。写入过程失败时保留已有输出作诊断，不自动删除证据。

## 结果与归档边界

修订 CI 产物名为 `linux-reproduction-py<版本>-<提交号>`，保留 30 天，应在到期前下载备份。
首轮旧产物名 `linux-reproduction-<提交号>` 不改名、不覆盖。

| 文件 | 用途 |
| --- | --- |
| `linux-reproduction/evaluation-*/` | 新实验的完整原始记录、源码/输入/实现快照与 ELF |
| `linux-reproduction/evaluation-summary.json`、`evaluation-report.md` | 新批次独立 GNU 核对与结果报告 |
| `linux-reproduction/ui/*.html` | 基于新结果和冻结 UI 资产生成的 12 份离线页面 |
| `linux-reproduction/historical-review/` | 历史派生副本、迁移日志和完整 GNU 复核结果 |
| `linux-reproduction/historical-comparison.json` | 新旧 36 配置的 ELF 哈希与静态指标逐项比较 |
| `linux-reproduction/reproduction.json`、`bundle-sha256.json` | 实际版本、范围、各项状态及文件清单 |
| `linux-ui-regression/` | 真实成功、缺 O2、未知 16 位编码及缺符号的 UI 集成证据，不计入新增独立样本 |

新旧工具链或链接库可能改变 ELF 与 `.text`，比较记录允许真实差异，不要求不同环境逐字节相同。
来源独立性、人员身份和平台验收仍是独立条件；`human_identity_verified=false`、
`official_upload_verified=false`、`acceptance_ready=false` 保留。
新批次的 `new_batch_human_review=not_assessed` 不因历史复核通过而改变。

## 首轮验证记录

2026-11-28：[Ubuntu 复现与历史复核 CI](https://github.com/Yyd666/riscv-team-project/actions/runs/46105552366)
在实现提交 `60f2c3ebf608e76afbc49caadb762c0a2f20df04` 上全部通过。
环境为 Ubuntu 24.04.5、Python 3.12.16、RISC-V GCC 13.3.0、binutils 2.42、QEMU 8.2.2，
完整版本字符串保存在各实验 `result.json`。后端 144 项测试全部通过，无跳过。

| 项目 | 实际结果 |
| --- | --- |
| 新批次 | `evaluation-96179a0803164cd7afa04347706153a1`；12 程序、36 配置、108 次用例，全部通过 |
| 独立字节核对 | 24 个比较全部为 0 字节误差；48 项 R001/R002 均经独立 GNU 核对 |
| 新旧比较 | 36/36 份 ELF 哈希及静态指标一致；源码和登记输入哈希一致；不表示任意环境均必然一致 |
| 历史原件复核 | 1,414 份产物、324 条引用检查通过；迁移 12 个结果位置及 180 条绝对证据路径；36 份 ELF 与双人标注、36 项裁决的 GNU 机器核对通过 |
| UI | 12 份新批次 HTML 生成；真实成功、缺 O2、未知 16 位编码、缺符号的集成检查通过 |
| 浏览器显示 | 下载的 12 页全部打开；24 次比较切换、12 次配置切换、3 页拒判/部分状态检查通过；390px 无横向溢出，无 JavaScript 错误、无外部请求 |
| 推荐范围 | 12 个程序相较固定 Os 均为零额外收益；仍是有限候选推荐，无新编译算法或速度提升结论 |

CI 归档已下载备份，外层 ZIP 为 47,149,288 字节，SHA-256 为
`82fed1d22f5e6aedad249dd727d3ec63d5e7424cf421d0826684739e084106aa`，
`bundle-sha256.json` 中 2,859 份文件逐项复核通过。
新批次 `batch.json` SHA-256 为
`bab697959d13457c3c14fac2f47e127308c1f5954e84f4db9e9bde4abbb119d8`。
以上为该固定提交的证据；后续 CI 每次创建新批次，不覆写此批次或历史原件。
PR 人工审阅与比赛验收状态独立，限制字段仍为 false。

同轮文档提交 `59b3804dc4acd5c909dea20db26d6b9cb11f5809` 另有
[Ubuntu 归档](https://github.com/Yyd666/riscv-team-project/actions/runs/46105960209)：
47,149,095 字节，SHA-256 `8eeeea71ad82e317ea5cef59987b796524081ae81323bcb911c3691fe1fe4550`。
批次为 `evaluation-6fd2e289c8f147ef9524a30f5d272757`，其 `batch.json` SHA-256 为
`f78f9223f5ac89336f251dbfe9631fe2dc6ed68875c1a1ef59a6bcad9764eb6c`。
该归档也已下载并逐项核对 2,859 份文件，与前述 `60f2c3e` 的归档分别绑定。

## PR #41 审阅修订

修订保留 Python 3.10+，三个新增脚本共用分块 SHA-256，不再依赖 Python 3.11 的 `file_digest`。
CI 在 Ubuntu 分别用 Python 3.10 和 3.12 跑完整测试、真实编译执行、GNU 历史复核及 UI 集成，
另用 Windows Python 3.10 检查宿主兼容性；依赖的脚本、后端、界面资产、契约、配置、语料或依赖声明变化均触发该门禁。
checkout 保持 PR head SHA，核验实际待合入提交，不将 GitHub 临时合并提交当作实现版本。

用例总数从 `evaluation/corpus.json` 的各程序 `cases` 数量及基线配置数推导；
比较和规则数量依据 `config/baseline.json`、`config/attribution-policy.json` 的固定协议推导。
不支持的新增档位或规则仍明确拒绝，不能用自动计数代替协议升级。
`reproduction.json` 增加预期数量及其来源哈希，错误同时报告实测值、期望值和来源。
UI 资源递归纳入快照，嵌套资源同样检查实现绑定。

新增 Windows CI 还暴露了旧诊断用例发现的短路径问题：`asset()` 返回规范路径，原调用方却使用
未规范化的根目录进行 `relative_to()`。现统一根目录路径，保留既有目录边界检查，并加入别名路径回归。
本地修订测试共 151 项：Windows 91 项通过、60 项因 Linux/RISC-V 环境跳过；
其中 14 项复核边界测试通过。新覆盖标注 ELF 哈希不匹配、证据越界、缺依赖、缺裁决、
归档缺原批次/绑定错误，以及某个程序增加用例后的计数推导。
修订提交的实际双版本运行记录以 [PR #41 检查](https://github.com/Yyd666/riscv-team-project/pull/41/checks)
和对应 CI 归档为准；上述首轮 144 项记录不作为 Python 3.10 兼容证据。

修订实现 `9778a950967159adaaa81cc68ac34060d7bb0dde` 已通过
[双版本及 Windows CI](https://github.com/Yyd666/riscv-team-project/actions/runs/46124815198)：
Ubuntu Python 3.10、3.12 各有 151 项测试通过、无跳过；Windows Python 3.10 为
91 项通过、60 项环境跳过。两个 Ubuntu 批次分别完成 12 程序、36 配置、108 次用例、24 个比较及
48 项规则核对，历史 36 份 ELF/标注/裁决的 GNU 复核和真实 UI 集成均通过。
这两次执行复用同一登记语料，不计为新增程序或新增独立来源样本。

| Python | 固定实现的批次 ID | 归档大小（字节） | 外层 ZIP SHA-256 |
| --- | --- | --- | --- |
| 3.10 | `evaluation-b9eecbfd48ba4a1586a20e1e3f6dfb7c` | 47,149,342 | `31825bde8e3804935e23bd828ef035d0bd317806cd169c64e76ad0cc1066b4eb` |
| 3.12 | `evaluation-ecf6e71a83b9456f851c9bd2b02a26d0` | 47,149,036 | `7b2a7a7155854e4d6efd7a3ed7751e84c6750ba17e86b29d130806dc6e433c38` |

两份归档已分别下载，每份清单的 2,859 个文件均逐项校验通过。两个批次各有 36/36 份 ELF 与历史原件哈希一致，
静态指标也一致；源码与登记输入绑定不变。新批次仍为 `new_batch_human_review=not_assessed`，
人员身份及官方验收字段保持 false。后续文档提交不改写这些固定实现的归档。
