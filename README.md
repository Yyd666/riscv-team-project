# RISC-V OptiPilot

面向 RV64GC 的程序校验、代码体积分析与有限编译配置推荐工具。项目的核心开发目标是函数级代码体积变化归因，区分指令数量、16/32 位编码组成以及函数外代码对整体体积变化的影响。

**开发状态：编译执行、静态 ELF 分析、有限候选选择、CLI-01、REPORT-01、ATTR-01 和 EVAL-01 已实现；评估清单已机器冻结为开发/留出各 6 个不同算法家族，并完成 12 个程序的真实正式批次；语料 MIT 许可已登记，双人原始 ELF 标注和技术最终报告已完成，演示材料及官方提交材料仍待完成。** 详细记录见 [项目状态](docs/STATUS.md)。

## 技术目标

- 使用 O0/O2/Os 编译固定语料，通过 QEMU 校验全部登记输入。
- 从通过用例的配置中按完整 `.text` 最小推荐，平局规则沿用基线。
- 对 O2 与其他通过配置的 `kernel` 函数字节变化进行可核对的编码分解。
- 分离 `.text` 中函数内外的体积变化，明确推荐目标与解释范围。
- 为每条解释关联原始产物与证据位置；证据不足时输出部分结果或拒判。

固定三档推荐属于基础能力，自研贡献拟集中在 RV64GC 编码归因与证据关联。有效性须使用独立评估集验证；当前不宣称自研编译优化算法或已取得性能收益。

## 交付分层

| 层次 | 交付内容 | 条件 |
| --- | --- | --- |
| 基础流程 | 真实交叉编译、QEMU 校验、静态指标、CLI、JSON/Markdown 报告 | 必需 |
| 核心分析 | R001 编码分解、R002 函数内外分离、证据引用与拒判 | 核心模块验收必需 |
| 独立评估 | 程序家族隔离、人工复核、原始计数、失败和无收益结果 | 技术效果结论必需 |
| 交互增强 | FastAPI、前端与对照视图 | 可选 |

初始 3 个登记程序用于流程检查；正式评估清单包含开发/留出各 6 个不同算法家族，源码、输入和预期输出均保存哈希。12 个程序及登记测试数据采用 MIT，适用范围见 [语料来源与许可](docs/CORPUS_LICENSE.md)。人工标注仍是最终验收门槛。宿主耗时仅作诊断，动态指令数、目标周期和能耗需另设测量方案。

## 本地结果界面

新增只读HTML结果UI，可展示真实实验、三档比较、R001/R002图表、原始工具输出和拒判原因。生成后双击HTML查看，不需要API服务或前端构建。该可选增强复用现有校验，不在浏览器重新编译或执行QEMU；不改变CLI核心验收条件。

```sh
python -m optipilot view --experiment artifacts/EXPERIMENT_ID/result.json --output views/EXPERIMENT_ID.html
```

默认读取该实验目录中的归因文件；输出须为实验目录之外的新HTML文件。使用说明和校验边界见[本地实验结果界面](docs/RESULTS_UI.md)。UI已随PR #40合并；完整登记语料与历史标注的复核步骤见[Linux复现记录](docs/LINUX_REPRODUCTION.md)，不代表官方验收完成。

## 文档索引

| 文档 | 用途 |
| --- | --- |
| [开发规范](CONTRIBUTING.md) | 分支、PR、验证与文档规范 |
| [AI 协作规范](AGENTS.md) | 开发助手执行约束 |
| [项目范围](docs/PROJECT_SCOPE.md) | 需求、阶段与结论边界 |
| [归因设计](docs/ATTRIBUTION_DESIGN.md) | 数学定义、证据和拒判规则 |
| [评估协议](docs/EVALUATION.md) | 对照、数据隔离、指标与复现 |
| [技术基线](docs/BASELINE.md) | RV64GC/LP64D 编译与运行规则 |
| [架构](docs/ARCHITECTURE.md) | 模块及数据流 |
| [执行模块](docs/EXECUTION.md) | 已实现接口、运行检查及集成边界 |
| [执行任务计划](docs/YYD_EXECUTION_PLAN.md) | yyd 实施阶段及完成证据 |
| [接口与 CLI 契约](docs/API_CONTRACT.md) | 命令、结果与可选 API |
| [开发流程](docs/HANDOFF.md) | 环境、分支及任务登记 |
| [任务板](docs/TASKS.md) | 依赖、责任模块与交付物 |
| [验收清单](docs/ACCEPTANCE.md) | 分层验收条件 |
| [决策记录](docs/DECISIONS.md) | 稳定编号的 ADR |
| [双人复核包](docs/REVIEW_PACKET.md) | M2 原始 ELF 标注、分歧与裁决工作表 |
| [语料来源与许可](docs/CORPUS_LICENSE.md) | 12 程序、登记数据的 MIT 许可范围及历史批次关联 |
| [评估报告草稿](docs/REPORT-02-DRAFT.md) | M2 机器结果、限制和最终验收缺口 |
| [EVAL-02 外部补充验证](docs/EVAL-02.md) | 3 个上游程序的独立登记、适配、机器结果及人工复核边界 |
| [REPORT-02 技术最终报告](docs/REPORT-02.md) | 正式批次分母、对照结果和结论边界 |
| [演示清单](docs/DEMO_CHECKLIST.md) | 成功、失败/拒判和材料准备 |
| [演示录制脚本](docs/DEMO_RECORDING.md) | 真实成功与拒判路径的录制步骤 |
| [官方材料核对](docs/OFFICIAL_MATERIALS.md) | 高校赛道资格、日期和提交材料核对 |
| [M2 证据索引](docs/M2_EVIDENCE_INDEX.md) | 正式批次、复核、报告和最终材料证据入口 |
| [样例说明](benchmarks/README.md) | 已登记语料及输入定义 |

## 基础检查

使用 Python 3.10+ 在仓库根目录创建环境：

```sh
python -m venv .venv-foundation
```

Linux / WSL：

```sh
.venv-foundation/bin/python -m pip install -r requirements-foundation.txt
.venv-foundation/bin/python scripts/check_foundation.py
.venv-foundation/bin/python scripts/check_design_contracts.py
```

Windows PowerShell：

```powershell
.\.venv-foundation\Scripts\python.exe -m pip install -r requirements-foundation.txt
.\.venv-foundation\Scripts\python.exe scripts/check_foundation.py
.\.venv-foundation\Scripts\python.exe scripts/check_design_contracts.py
```

检查覆盖配置、Schema、合成示例的算术与引用一致性，以及文档链接。真实执行模块的运行命令和范围见执行模块说明；ELF 分析、归因与全流程验收另行记录。已有宿主 GCC 时，可使用 `python scripts/check_benchmarks_native.py` 检查 C 样例；其 Windows 换行适配不影响 Linux 后端的严格字节比较。

默认分支为 `main`，成员分支为 `yyd`、`sjs`。开发前同步主线，变更通过 PR 合并。赛事入口：[高校赛道](https://rv.cie.org.cn/direction?id=5)，材料与提交要求以官方通知为准。

## 可选本地桌面入口

本地桌面源码入口与依赖修复见 [桌面使用说明](README-Teacher.md)。桌面外壳复用原CLI和报告门控；实时记录重新核验，便携HTML明确标记历史快照。独立EXE、原生窗口和Windows/WSL实际验收状态单列，不替代既有证据与官方验收。
