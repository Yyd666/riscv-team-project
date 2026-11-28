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
资产大小和 SHA-256 固定在 `evaluation/historical-review-input.json`，下载或解压后任何绑定不符均失败。
原始批次 SHA-256 为 `0659a3ec8bef9c0a0d2a5d3efc1e8036bdc6eaedd7e3ce9b9c3b7360d7f0b60d`。

## 执行步骤

使用已安装 RISC-V Linux GCC、GNU binutils、qemu-user 和 Python 依赖的 Linux/WSL2。
Ubuntu CI 安装过程见 `.github/workflows/linux-reproduction.yml`。
以下目录必须是新的输出目录，且不在原始历史输入中：

```sh
python -m pip install -r requirements-foundation.txt
mkdir -p artifacts
curl --fail --location --retry 2 --max-time 90 --output artifacts/original-review-input.tar.xz https://github.com/Yyd666/riscv-team-project/releases/download/linux-review-input-20261128/original-review-input.tar.xz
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

## 结果与归档边界

CI 产物名为 `linux-reproduction-<提交号>`，保留 30 天，应在到期前下载备份。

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

## 本轮验证记录

2026-11-28：Windows 上 8 项边界回归、Foundation、Design Contracts 通过；历史输入的
1,414 份产物和 324 条标注引用已检查，迁移了 12 个结果位置和 180 条绝对证据路径。
此记录仅指本地静态检查，真实 Linux 运行结果待本轮 CI 完成后补录。
