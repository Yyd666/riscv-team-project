# 项目状态与验证记录

## 当前状态说明

带日期或 PR 标题的审计段落保留当时的状态，不覆盖当前状态。当前 M2 状态以“待完成内容”表和最新的 M2 状态/材料段落为准，包括 2026-10-27 双人复核、2026-10-28 语料审阅及报告材料记录。

## 当前定位

RISC-V OptiPilot的范围保持不变，最新迭代及复现记录如下。

## 2026-11-29 桌面总览与环境探测边界修订

PR #45 已合并为 `0d57e88`，PR #46 已合并为 `a716df1`。本轮基于后者修订四项边界：报告请求按页面版本隔离，切换总览后的旧成功或失败响应不再覆盖当前页面；目录摘要保留语料和基线版本，本地导入及桌面多次运行仅逐项展示，登记组也在混合版本、演示数据、类型混合或非三档记录时停止汇总；WSL 依次核验全部候选 Python；首次探测和候选探测共享30秒截止时间，显式指定的解释器保持优先。

本机 Windows 桌面/报告49项中48项通过、1项Linux进程组检查跳过；WSL49项全部通过，前端15项通过，涵盖旧响应、来源混合、候选失效和共享限时。未显式指定 Linux Python 时，Windows 桌面后端自动选择 WSL 虚拟环境并完成新的 `sum_u32` 三档九次真实执行；报告重验及独立 GNU/原始执行记录核对通过。该轮后台联调不新增原生窗口、其他电脑或正式评估验收结论，原始批次、基线和分母不改写。摘要及哈希见[本轮验证记录](evidence/desktop-review46-fixes.json)。当前修复分支待交叉审核；独立 EXE、最终教师包和官方验收限制保留，`acceptance_ready=false`。

## 2026-11-29 原生窗口与 WSL 联调修复

PR #44 已合并至 main `1589e98d610dfaa6b1c0dff1302d42c1db486423`。本机联调发现初始窗口重复应用显示缩放，以及8秒环境探测超时后无法在窗口内恢复运行的问题。本轮由 sjs 修订：Windows 默认最大化并交由框架定位，WSL 环境检查限时30秒，增加持续显示的环境状态和独立重试入口，列表刷新也重验环境；检查中或运行中禁用不适用操作。编译、QEMU、实验预算与 O0/O2/Os 基线保持不变。

Windows 桌面/报告35项中34项通过、1项Linux进程组检查跳过；WSL中35项全部通过，前端8项通过。本机原生窗口冷启动与还原显示正常，新 `sum_u32` 实验三档九次真实执行通过；受控探针恢复后，同一窗口点击重试恢复运行按钮。受控探针只验证状态恢复，不计入真实算法实验或评估样本。独立 GNU 与原始记录核对、截图及环境范围见 [原生联调修复记录](DESKTOP_NATIVE_ACCEPTANCE.md)。该结果属于修复分支的单机复验，独立 EXE、其他电脑和最终教师包仍未验收，`acceptance_ready=false` 等原有限制保留。

## 2026-11-28 本地桌面工作台修订（PR #44）

本轮在已有离线查看器外增加 pywebview 原生窗口与源码启动器。修订统一直接脚本/模块入口、专用环境依赖修复、实时记录与证据重验、历史快照标识、计划/已执行/配置分母、运行菜单与 CLI 登记表、Linux/WSL 环境前置检查及取消终态。桌面运行复用原 CLI 和 ProcessRunner；不改写已有原始证据，也不新增候选参数或性能指标。

本地 Windows 完整后端 182 项中 120 项通过、62 项因 Linux/RISC-V 环境跳过；其中桌面定向回归 17 项中 16 项通过、1 项 Linux 进程组检查跳过。基础检查、设计契约及桌面 JavaScript 语法通过。新增桌面独立 CI 和真实 Linux 适配器检查；远程结果以 PR 实际运行记录为准。无窗口冒烟、浏览器布局、Linux 适配器、原生窗口和真实 Windows/WSL 组合属于不同验证范围。独立 EXE/安装包及最终教师包尚未交付，不将源码启动器写成已完成的软件安装包。操作及交付限制见 [桌面说明](../README-Teacher.md)。原有人员身份、来源独立性和官方验收限制保留，`acceptance_ready=false`。

PR #44 再审补充修订：全失败实验的 `selection=null` 按无推荐处理，目录扫描、直接入口、报告及历史快照均保留失败记录；快照磁盘写入禁用换行转换，并按磁盘字节检查全部可执行脚本和样式的 CSP 哈希。Windows 启动器执行真实版本探测后再选择解释器；受控不可用 `python.exe` 的双启动器回退检查通过。退出码3且有结果的运行会打开失败诊断，CLI登记程序归类为 `smoke`。新增4项前端行为回归均通过；远程CI和原生窗口验收仍分别记录，不改变人员身份及官方验收状态。

## 2026-11-28 Linux 复现与复核

PR #40 已合并至 main `4694dd26a24c59a177b46eeebcc3c02143cc9aa8`。
本轮新增完整登记语料复现、12 份真实结果 UI、独立 GNU 核对及原历史标注的路径迁移后复核，
执行方案与证据边界见 [Linux 复现记录](LINUX_REPRODUCTION.md)。
[Ubuntu CI](https://github.com/Yyd666/riscv-team-project/actions/runs/46105552366) 在实现提交 `60f2c3e` 上通过：
144 项测试无跳过，12 程序/36 配置/108 次用例通过，24 个比较的独立字节误差为零。
历史 36 份 ELF、双人原标注与 36 项裁决的 GNU 机器核对通过；新旧 36 份 ELF 哈希和静态指标一致。
12 份新结果 UI 及真实拒判集成通过，下载归档的 2,859 份文件已复核。
PR #41 首次审阅发现 Python 3.10 兼容问题；修订用分块 SHA-256 保留 3.10 支持，补齐依赖路径触发、
协议计数来源、证据越界/哈希不符检查及失败前置检查。新增 Windows 检查发现诊断用例发现时的短路径问题，
已统一规范化仓库根目录并加入回归；修订本地后端 151 项中 91 项通过、60 项因 Windows 环境跳过。
修订实现 `9778a95` 的 [CI](https://github.com/Yyd666/riscv-team-project/actions/runs/46124815198) 已通过：
Ubuntu Python 3.10/3.12 各 151 项无跳过，Windows Python 3.10 为 91 项通过、60 项环境跳过；
两份完整复现/历史 GNU 复核归档均已下载，每份 2,859 个文件逐项校验通过。归档绑定见 LINUX_REPRODUCTION，yyd 再审待完成。
历史原件保持原哈希，新批次不沿用旧标注。
人员身份、来源独立性和官方验收限制不变，`acceptance_ready=false`。

## 2026-11-28 EVAL-02 外部来源补充验证

当前外部语料 `external-0.1.1`，固定入口与原 12 程序清单分离；3 个外部程序及其许可、适配 diff、oracle 和 9 组输入均按哈希登记。
PR #42 审阅发现的 GitHub 隐藏文件缺失已修复，并新增实际上传后下载到新目录的完整校验；
SipHash 恢复上游完整 8/16 字节输出函数体与返回类型，旧体积仅为历史，详见 [EVAL-02](EVAL-02.md)。

实现 `d2b314c` 的 [外部 CI](https://github.com/Yyd666/riscv-team-project/actions/runs/46132332285) 在 Python 3.10/3.12 上通过：
每批次 3 程序、9 配置、27 次用例、6 个 complete 比较、独立字节误差为零、R001/R002 12/12 核对通过；
3 份 UI 生成。两份 GitHub ZIP 已下载，每份 417 个清单文件（含隐藏标记）逐项校验通过；归档和新批次绑定见报告。
新增真实 RV64GC 18 组 8/16 字节接口对照属于回归，不增加独立样本分母。
PR #42 合并前的 [完整回归](https://github.com/Yyd666/riscv-team-project/actions/runs/46140786617)（`d368a71`）：Ubuntu Python 3.10/3.12 各 165 项无跳过；Windows Python 3.10 为 104 项通过、61 项环境跳过。

来源家族重叠与共同适配过程限制保留。yyd 的原始 ELF 记录已整理为 `evaluation/external/reviews/yyd-elf-review.md`，覆盖 9 份 ELF 和 6 个比较，yyd 已于 2026-11-28 签字；sjs 独立技术复核已完成，先在无 yyd 数值表的环境封存 9 份 ELF、27 次重跑与 6 个比较，再进行对照。
首次隔离运行 [46138925467](https://github.com/Yyd666/riscv-team-project/actions/runs/46138925467) 通过，173 个复核清单文件哈希已复验。
原始与新 GNU 输出分别补齐路径/哈希，未分类字节均为 0。原表表头 D001 已由 yyd 补充确认（总/16/32 位及恒等式，原签字文件不改）；首次 SJS 分量采用不同基准（D002），保留原封存，按既定公式重算补充后六组结果一致，yyd 已接受。详见 [SJS 复核记录](../evaluation/external/reviews/sjs-review.md)。
`external_human_review=not_assessed`、`human_identity_verified=false`、`official_upload_verified=false`、`acceptance_ready=false` 保持不变。
yyd 原签字文件保持原哈希，SJS 已于 2026-11-28 明确确认复核记录，见 [确认记录](../evaluation/external/reviews/sjs-confirmation.md)；yyd 已补充确认 D001/D002，双方记录完成。个人身份和官方验收仍未验证，`acceptance_ready=false` 保留。PR #42 已合并 main（`b4d7e8f`）。
当前双方确认及差异关闭状态统一见 [复核状态汇总](../evaluation/external/reviews/README.md)。原签字、确认及封存文件保持原字节；其中旧的待完成表述不覆盖汇总状态。

## 2026-11-27 UI迭代

UI-01新增`python -m optipilot view`只读结果界面，生成可离线打开的HTML，展示三档状态与体积、配置和比较切换、R001/R002图表、原始工具输出、证据绑定及拒判原因。真实sidecar调用现有load_attribution重新核对ELF/执行/分析证据；缺sidecar、合成数据、partial及unavailable分别标示。没有新增编译参数、HTTP服务或浏览器执行，实验JSON契约和指标定义不变。

Windows本地已用原正式点积ELF/sidecar生成界面并核对−60/+2/−62字节分解；这属于已有证据重验，没有新执行GCC或QEMU。11项UI回归通过，完整后端131项中71项通过、60项因Windows环境跳过。浏览器检查覆盖桌面、390px窄屏、配置/比较切换与无外部请求。新增Linux真实UI检查和CI归档，远程结果以PR实际CI为准，yyd审阅仍待完成。机器身份核对与`acceptance_ready=false`等限制不因增加UI改变。

## 定位与历史模块记录

RISC-V OptiPilot 面向 RV64GC，基础能力为程序校验、静态分析与三档配置推荐；自研模块开发目标为函数级代码体积变化归因。阶段定义以 PROJECT_SCOPE、ATTRIBUTION_DESIGN 和 EVALUATION 为准。

## 已完成内容

- 项目范围、稳定 ADR、CLI 优先的任务依赖、开发与分层验收规范。
- 必需交付工作量分配（sjs 60%、yyd 40%）、模块文件责任、执行记录包边界及独立开发/集成验收依赖；各模块实际状态见下方记录。
- 原有 RV64GC/LP64D、O0/O2/Os 基线和实验请求/结果契约 0.1.0。
- 3 个可信 C 样例及 9 组独立预期输入输出。
- R001/R002 的统计定义、推荐/解释范围、证据与拒判契约，以及合成联调示例。
- 独立评估计划、对照及消融定义、样本隔离、标注与复现要求。
- 公共配置/契约检查脚本、CI、PR/Issue 模板。
- Linux 受限子进程执行器、固定基线编译、QEMU 全部用例校验、源码/输入快照及执行记录包。
- 单进程实验互斥、产物根目录跨进程锁、超时/输出限额/取消/中断清理、原始日志和失败归档。
- 真实三程序三档两轮共 54 次运行与重复 ELF 哈希检查；执行证据及结果投影检查已建立。

## 待完成内容

| 阶段 | 待完成工作 |
| --- | --- |
| M0 | PR #17/18 已合并且 main CI 通过；3 个登记程序的 CLI、报告、原始执行记录、独立 GNU 与跨环境 ELF 核对通过 |
| M1 | PR #17/18 已合并；直接 ELF 校验、执行/分析时哈希绑定、6 个正例比较及 6 类真实负例逐类状态通过 |
| M2 | 语料冻结、MIT 登记、12 程序/36 配置/108 用例正式批次、双人标注与裁决已完成；登记用例数值/oracle 复核见 CORPUS_AUDIT，技术最终报告见 REPORT-02；来源独立性证据、录屏和官方材料仍待完成 |
| 可选 | UI-01只读结果界面已随 PR #40 合并 main；PR #41 已合并 main（3d63c07）；EVAL-02 修订机器验证与下载归档校验已通过，PR #42 的独立技术复核与证据补充已完成，SJS 已确认记录，yyd 已补充确认 D001/D002；PR #42 已合并 main（`b4d7e8f`）；FastAPI及在线API联调仍未实现，不阻塞离线查看 |

2026-10-26 证据审计修正：此前记录的“12 程序独立评估完成”和 1.0 指标只来自生产者输出及内部恒等式，未独立核验 ELF，不能证明 M2 已完成。原始运行文件保留作诊断数据；原评估报告实际路径为 WSL2 `/home/yyd/work/optipilot-gold/artifacts/evaluation-report.md`，不作为最终验收报告。旧运行器缺失的版本、输入快照及执行时 ELF 绑定已通过复用正式执行模块补齐；合格语料冻结后的正式运行仍待完成。

本次真实 CLI 检查位于 WSL2 `/home/yyd/work/optipilot-audit-evidence/final-check/check-c439068d55154bfc995acc0ebb8c91f7/`：3 程序、9 配置、27 次主要用例运行，6 个比较逐项与新运行的 GNU 参考核对，原始执行记录、报告和产物 SHA-256 清单齐全。另实测 O2-only 和缺 O2 的强制归因退出码均为 4，未注册程序返回 2。该证据属于登记冒烟语料，不替代留出评估。实施顺序与剩余验收条件见 [集成审计计划](INTEGRATION_AUDIT.md)。

2026-10-26 WSL2 真实 CLI 复核：在 Ubuntu-Dev / Python 3.12.3 / GCC riscv64 13.3.0 / binutils 2.42 / QEMU 8.2.2 中，`sum_u32`、`dot_i32`、`threshold_count` 分别执行 O0/O2/Os 和全部 3 个登记用例，共 27 次 CLI 编排运行；所有方案通过，推荐均为 Os。旧脚本报告 6 个比较 complete、各项比率 1.0；该版本只核对内部恒等式，不计为独立字节误差证据。后续独立核验见本节前述审计记录。原始记录位于 WSL2 `/home/yyd/work/optipilot-attr/artifacts/cli-real/`，未纳入 Git；当前数据只覆盖开发集 3 个程序，不构成留出集效果结论。

## 基线与兼容性

完整 `.text` 仍为唯一推荐目标，`kernel` 为单独诊断对象。编译配置、现有实验 Schema 及已登记 C 程序保持原版本，新增归因文件独立版本化。宿主耗时仅作诊断。

## 验证记录

既有基线的 Ubuntu CI 已验证公共文件与宿主 GCC 样例，记录见 [基线工作流](https://github.com/Yyd666/riscv-team-project/actions/runs/40102619442)。该历史记录未执行 RISC-V 交叉编译、QEMU、实际归因算法或独立评估；当前执行实测见下方记录。

设计整合本地检查环境为 Windows / Python 3.10，使用现有独立基础检查环境：

| 检查 | 结果 | 覆盖范围 |
| --- | --- | --- |
| `check_foundation.py` | 通过 | 3 个程序、9 组预期值、5 份实验 mock、请求/结果 Schema、23 个本地链接 |
| `check_design_contracts.py` | 通过 | 5 份归因 mock、10 个拒绝反例、字节恒等式、实验/策略哈希、证据引用与评估隔离 |
| 合成示例重新生成 | 通过 | 两次生成的 7 份新增示例逐字节一致 |
| `git diff --check` | 通过 | 文档及脚本空白检查 |
| 设计整合阶段的 RISC-V / QEMU / ELF 归因 / 独立评价 | 当时未执行 | 当前执行实测见下；归因和独立评价仍待实现 |

合并前远程 CI 以对应 PR 的实际检查结果为准。契约反例检查不计为实际归因准确率。

2026-10-24 分工调整的本地验证（Windows / Python 3.10）：`check_foundation.py`、`check_design_contracts.py` 和 `git diff --check` 均通过；任务权重核对为 yyd 40、sjs 60，总计 100。此次仅修改文档，未执行 RISC-V 编译、QEMU 或业务集成。

## 执行模块验证（2026-10-25）

本地环境：WSL2 Ubuntu-Dev / Ubuntu 24.04、Python 3.12.3；真实 GCC riscv64 13.3.0、GNU binutils 2.42、QEMU 8.2.2、跨架构 libc 2.39。执行工作副本位于 Linux 文件系统，原始记录保存于 `/home/yyd/optipilot-yyd-execution/artifacts/execution-final/`，不进入 Git。

已完成 `scripts/check_execution_real.py` 的两轮全语料运行：3 个程序、3 个档位、每程序 3 组输入，共 54 次真实 QEMU 校验，输出匹配且两轮各档 ELF 哈希一致。宿主耗时仅用于诊断，不作为目标性能结论。

执行行为检查覆盖 Linux 进程组、双流限额、输入/输出并行、超时、取消、KeyboardInterrupt、失败路径、路径/选项拒绝、原始字节、用例继续执行及记录投影。本地运行 `$HOME/.venvs/optipilot-check/bin/python -m unittest discover -s backend/tests -v`，30 项检查均通过且无跳过；远程证据以提交后的 CI 实际结果为准。

执行实现提交为 `d79a6bf`，交付见 [PR #2](https://github.com/Yyd666/riscv-team-project/pull/2)。[Linux 实测 CI](https://github.com/Yyd666/riscv-team-project/actions/runs/40178085276) 与 [公共基础 CI](https://github.com/Yyd666/riscv-team-project/actions/runs/40178085266) 均通过；独立 Ubuntu CI 中同样通过 30 项检查及 54 次 QEMU 校验。已下载该 CI 的运行产物，核对 504 份文件 SHA-256、实现/检查脚本哈希，并对 6 份迁移后的执行记录逐份运行原始证据检查。记录包验证范围仍限于执行数据。原始数据见该 CI 的 `execution-evidence-d79a6bf94e1b29b32e52922d4de930b6151d4403` artifact，保留期 30 天。

`INTEG-01` 已建立执行证据、结果投影和独立 GNU ELF 参考检查；参考检查通过 6 项定向用例，包括手写 3 指令/8 字节参考 ELF、缺失符号、未知编码、指标及操作数篡改。SJS 分析模块的后续交付与验证见 PR #5 集成验收记录；报告、归因、评估及第二位成员的独立复核记录仍待交付，M0/M1/M2 全流程尚未验收。

## 维护记录

- 保留 OptiPilot 主线、CLI 必需交付和 mock 不替代实测的要求。
- 整合编码归因、整体/函数范围分离、独立评估与证据约定，修正报告生成器与最终报告的依赖。
- 2026-10-24：按 sjs 60%、yyd 40% 重新分配必需任务；分析、归因、CLI 及评估由 sjs 主责，编译执行和集成复核由 yyd 主责。新增 ADR-013 和并行模块边界，不改变编译基线、Schema 或业务实现状态。

- 2026-10-25：实现 ENV-01、ENG-01、ENG-02，固定执行类型与共享受限执行器；INTEG-01 保持进行中，后续条件见 EXECUTION 和实施计划。

本次公共检查 `check_foundation.py`（27 个本地链接）、`check_design_contracts.py` 与 `git diff --check` 均通过。未执行独立 ELF 指标分析、真实归因、SJS 产品 CLI 或 M2 独立评估。


- 2026-10-26：修复真实 RV64GC 版本化 ISA 解析，拒绝 `.2byte`/`.short` 等伪指令编码；CI 增加真实 ELF 分析和拒判测试，ENG-03 待 yyd 复审。

## PR #5 集成验收

针对已合并的 ENG-03 提交 `d779581b40915000cf8f5311a3c480a1914170bc`，执行/分析边界检查已完成：3 个程序、3 个档位共 27 次 QEMU 校验，9 份 ELF 的静态指标与独立 GNU 参考一致；7 类真实 ELF 负例全部返回 `analysis_error`，不输出指标。候选源码、实际命令、原始输出和产物哈希均已归档。

PR #5 的独立 Ubuntu CI（[运行记录](https://github.com/Yyd666/riscv-team-project/actions/runs/40265388704)）通过 40 项检查、54 次执行回归及上述 27 次集成运行。下载归档后核对 568 份产物哈希、消费方实现和候选源码的 Git 哈希，并验证三份迁移后的执行记录，均通过。该集成检查覆盖执行/分析边界，不等同于 M0/M1/M2 全流程验收；推荐、CLI、报告、归因、独立评估及第二位成员复核仍待交付。

PR #5 已合并 main，合并提交为 `b603efe`。后续修正统一基础设施异常退出码为 5，并区分自动跟踪 sjs 头提交与使用完整 SHA 的最终验收；PR 自动检查的集成证据也纳入 CI artifact 上传。具体检查结果以对应后续提交和 CI 记录为准。

2026-10-26：本地 WSL2 通过 48 项检查，其中新增 CLI 子进程检查覆盖 SyntaxError、TypeError、RuntimeError、OSError 和 ValueError：均返回 5，保留 infrastructure_error 摘要、原始字节及其哈希。基础与设计契约检查、`git diff --check` 均通过。远程验证以本次后续 PR 的实际 CI 为准。

后续修正提交 `f5d4767` 的 [PR #7 CI](https://github.com/Yyd666/riscv-team-project/actions/runs/40292633330) 已通过 48 项检查、54 次执行回归与 27 次候选集成运行、7 类负例，并成功上传自动集成证据。下载后核对全部 568 份产物哈希及实现/候选源码哈希，均通过；实际候选为 `28c89beafe7186ff7b8b24c4b067321f6250de2e`。该运行只加载候选分析模块，不验证其选择器包。

## ENG-04 候选复核（2026-10-26）

PR #6 提交 `7b3e3339298b784384502586e1f89198b52e8699` 的选择函数通过 2,374 组独立组合对照；另对既有真实 ELF 指标运行三程序各六种配置排列，推荐均与独立最小体积结果一致。这些检查直接验证选择函数，不代表包入口或产品 CLI 已通过。

候选包未导出 `validate_baseline_policy`，其自带测试在导入时失败。PR 同时与最新 main 冲突，状态文档仍有“已实现推荐器”与“尚无推荐器”并存的问题。ENG-04 保持待修复、待复核，不标为已验收；未修改 sjs 分支。

SJS 随后提交 `28c89beafe7186ff7b8b24c4b067321f6250de2e` 补齐包导出；按该提交的包入口加载并运行 8 项自带测试，全部通过。选择器实现字节与前次复核版本相同，原有组合对照结果仍适用。主线冲突与文档状态仍待处理，完整 CLI 集成仍未验收。

SJS 提交 `d873312` 已同步主线并修正推荐器状态表述，选择器代码与已复核版本一致。PR #6 在全部 CI 通过后合并到 main（`96ee95b`）；其中 55 项检查、54 次执行回归和执行/分析集成均通过。ENG-04 模块已交付，完整 CLI 流程仍待验收。

## CI 工具安装时限

同步提交 `d83b142` 的执行 PR CI 通过 56 项检查、54 次执行回归及执行/分析集成；同一提交的 push 版 Analysis 也通过。PR 版 Analysis 长时间停留在 apt 安装阶段，原工作流未配置作业时限。后续将 Analysis 作业限定为 10 分钟，两个真实工具安装步骤限定为 3 分钟；apt 使用两次下载重试和 30 秒连接超时。安装失败仍使检查失败，不改为跳过测试或使用替代产物。


- 2026-10-26：CLI-01 已在 sjs 实现真实 run 闭环：执行登记样例、ENG-03 静态分析、ENG-04 有限候选推荐、Schema 结果组装、原子保存和退出码；report 命令保留给 REPORT-01，--require-attribution 保留给 ATTR-01。未提供 mock 回退。


- 2026-10-26：修复 CLI-01 入口回归：包初始化文件使用真实换行，CLI 从 backend.app.pipeline 导入；新增 --help、真实 pipeline 调度和工具链缺失退出码测试。编译诊断记录 status/exit_code，分析失败保留 analysis_argv；Windows 缺少 Linux/RISC-V 工具链时按 TOOLCHAIN_UNAVAILABLE 返回 5，不回退 mock。


- 2026-10-26：REPORT-01 已实现只读 JSON 到 Markdown 报告：校验结果结构、显示 mock/真实来源、推荐、方案状态、诊断、分析命令和结论边界；原子写入报告，非法结果返回 2，不重新执行实验。

- 2026-10-26：ATTR-01 已实现 R001/R002 sidecar、原始分析产物证据、实验 JSON/策略哈希关联、partial/unavailable 拒判和 `--require-attribution` 退出码 4；真实 ELF 正负例与独立评估待完成。

## 归因证据修复验证（2026-10-26）

- 直接读取 ELF64 的函数符号、所属节、地址、文件偏移和原始编码；归档符号表、节表及反汇编须与 ELF 一致。
- 真实 sidecar 绑定 execution.json 中的源码、配置、用例和 ELF 哈希，以及分析时的原始工具输出哈希；缺失或冲突时拒判。
- 报告重新验证 sidecar 的策略、证据、快照和变化分量；篡改不能靠保持恒等式逃过核验。O2-only 不再被误判为已完成归因。
- 评估区分内部恒等式误差与独立 GNU 字节误差，拒收 mock/重复实验，并将缺失程序保留在请求分母中；公布固定 O2/Os、穷举差额、失败和零收益原始计数。
- 初稿语料仍有来源隔离缺陷，冻结命令返回 3 并保留原清单；评估命令输出诊断但不通过验收门槛。自动核验不代替双方独立标注。
- WSL2 本地 `python -B -m unittest discover -s backend/tests -v`：82 项全部通过，无跳过；`check_cli_real.py` 的 27 次主要用例、6 个独立归因比较及实际退出码检查通过。公共基础、设计契约与 `git diff --check` 通过。远程 CI 另行核实，不以本地结果代替。

后续负例补齐：`run_attribution_negatives.py` 使用登记程序的明确派生夹具，执行两档全部原始 oracle 输入，逐类验证未知 16/32 位、截断编码、缺失符号、函数在其他节和证据冲突。12 配置、36 次运行均正确；归因 partial/unavailable 及 R001/R002 状态符合预期。摘要和 668 份证据文件哈希保存于 WSL2 `/home/yyd/work/optipilot-audit-evidence/negative-audit-03.json`。负例属于集成夹具，不计为独立评估语料。工具缺失、编译错误或错误输出不再计为有效拒判，另有两项定向门控回归通过。

独立环境复核：下载 [PR #17 Ubuntu CI 的真实 CLI 归档](https://github.com/Yyd666/riscv-team-project/actions/runs/40343631183)，核对 465 份实际上传文件 SHA-256、三份迁移后的原始执行记录与 6 份 sidecar；与本地 WSL 的九份 ELF 逐份比较，SHA-256 均一致。旧归档另列了 10 个空锁/启动标记，这些操作文件被上传工具排除，不计为收到的证据；已修复后续清单，使其不再列入这两类文件。比较记录保存于 WSL2 `/home/yyd/work/optipilot-audit-evidence/ci-local-comparison.json`。该独立环境结果覆盖登记语料，不覆盖 M2 留出集或双方标注。

负例补齐后的 WSL2 回归：`python -B -m unittest discover -s backend/tests -q` 共 84 项全部通过，无跳过；六份真实负例 sidecar 均另行通过结构及当前证据消费校验，公共基础、设计契约和空白检查通过。远程负例 CI 待本次 PR 核验。

PR #17（c4d8cc5）和 PR #18（1b58962）已合并。[main 的 Linux CI](https://github.com/Yyd666/riscv-team-project/actions/runs/40347776504)、Analysis 与 Foundation 均通过。PR #18 归档下载后另核对 656 份实际上传文件哈希和 6 份归因，并对 12 份 ELF 重新执行 GNU 参考：未知/截断、缺符号及非 `.text` 均按预期拒绝完整静态指标，证据冲突的两份原始 ELF 本身有效。记录位于 WSL2 `/home/yyd/work/optipilot-audit-evidence/ci-negative-audit.json`。

## 评估执行追溯修复

评估运行器只执行当前仓库登记清单，预先核对源码与完整用例集合，将字节封存为登记快照并调用正式执行模块。实际工具版本、基线预算、原始流、ELF 哈希、实现源码、Git 提交及 Python 包版本均保存；重复运行产生新批次，并由批次级文件锁串行化同一产物根目录。

本地开发诊断已完成 3 个登记程序、9 配置、27 次用例及 6 份 sidecar 的原始记录/独立 GNU 核验，开发批次位于 WSL2 `/home/yyd/work/optipilot-evaluation-provenance/evaluation-3700f705948a43c4bed90280ba11665f/`，实现的未提交变化如实列入快照，不计为正式评价。当前清单的正式命令返回 3 且不创建实验目录。编译失败、错误 oracle、缺工具、覆盖旧产物、用例缺失和锁冲突另由定向测试验证；本次 PR 的持续集成会保存三程序诊断的完整新归档。

WSL2 最终本地回归：`python -B -m unittest discover -s backend/tests -q` 共 95 项全部通过，无跳过；基础检查（33 个本地链接）、设计契约及 `git diff --check` 通过。远程结果以本次 PR 的实际 CI 为准。

## M2 语料与正式批次（2026-10-26）

开发集由原先的类型变体修订为六个不同算法家族：求和、点积、阈值、直方图、游程统计和滚动哈希；留出集保持校验和、查表/分支、函数调用、状态机、定点滤波和有界解析六个家族。每个程序登记源码 SHA-256、来源标识、MIT 许可标识、三组输入/预期输出原始字节及哈希，机器冻结器返回 `FROZEN`，交叉集合无家族、来源或程序 ID 重复。

在 WSL2 Ubuntu-Dev 运行提交后的干净正式模式：12 个程序、36 个 O0/O2/Os 配置、108 个 QEMU 用例全部通过；24 个 O2→O0/Os 归因比较均通过独立 GNU ELF 核对，独立字节误差 24/24 为 0，R001/R002 验证率均为 1.0，配置通过率和用例通过率均为 1.0，固定推荐与三档穷举差额均为 0，O2/Os 零收益计数分别为 0/12。批次原始证据位于 WSL2 `/home/yyd/work/optipilot-m2-formal-final/evaluation-23d0fbc17db84a1d8379bbc0ca0d2ddf/`；`formal_ineligible_programs` 为空、`automated_checks_passed=true`，报告位于批次父目录 `/home/yyd/work/optipilot-m2-formal-final/evaluation-report.md`。该段记录对应原始批次生成时的状态；后续许可证确认、双人标注和裁决已通过 PR #26/#28/#29/#30 完成，历史 `acceptance_ready=false` 保留。

该段文字记录的是正式批次生成时的状态：当时两位成员尚未签署原始 ELF/编码边界标注和分歧裁决。后续双人标注与裁决已完成；当前仍待最终 REPORT-02、录屏和官方材料核对。

双人复核工作表已加入 [M2 双人复核包](REVIEW_PACKET.md)。原始工作表用于复核过程留痕，最终 reviewer-a.json、reviewer-b.json 和 adjudication.json 已在 PR #26/#28/#29/#30 中完成并合并。

## M2 证据交接与复核门禁

正式批次原始 manifest 的 1,414 个文件哈希已重新核对；36 份 ELF 及归档 GNU 符号表、节表和 kernel 反汇编与重新执行结果一致。交接包保留原始批次，另附完整 `objdump -d -M no-aliases,numeric` 输出、相对路径索引、SHA-256 清单和生成迁移批次副本的工具，位于原项目的忽略目录 `artifacts/m2-review-evidence/`。压缩包逐文件核验及异目录解压/路径迁移检查通过；该包不含成员标注或签署。

双人复核校验器补齐完整 Schema/日期校验、双方相互独立声明、正式非 mock 批次与冻结语料绑定、文件哈希、绝对起止地址、节号、未知字节和原始 GNU 输出核对。引用必须覆盖同一程序/档位的 ELF、符号表、节表和反汇编；重复程序、复用实验目录、重复裁决及重复签署被拒绝。GNU 失败作为明确的退出码 3 返回，不输出未处理异常。

WSL2 定向检查 `python -B -m unittest discover -s backend/tests -p test_review_gate.py -v` 的 17 项通过，包括真实微型 ELF 和边界平移、节号、未知字节、引用/哈希、重复裁决等篡改反例。测试夹具不计为评估语料或双人成员标注。完整机器批次、双方原始标注和人类签署是不同交付状态；校验器只核对声明，不能验证实际人员身份，也不设置最终 `acceptance_ready=true`。后续 PR 的 CI 结果另行记录。

本次 WSL2 后端回归 `python -B -m unittest discover -s backend/tests -q` 共 112 项全部通过，无跳过；原正式批次的 12 个程序、36 份 ELF 和 1,414 项清单哈希通过新门禁的机器证据重验，记录保存于 `artifacts/m2-review-evidence/review-gate-audit.json`，未创建或读取任何成员标注。公共基础检查（39 个本地链接）、设计契约及 `git diff --check` 通过。

## M2 独立环境复现工作流

新增 `M2 formal reproduction` 工作流，使用全新 Ubuntu 24.04 runner 在已提交实现上执行完整 12 程序正式语料，独立核对原始记录、GNU 指标、正式资格和推荐差额，并上传版本/快照/ELF/原始输出/sidecar/报告与文件哈希清单。该工作流与常规 CI 的三程序诊断运行分开记录，保留 `acceptance_ready=false`，不生成成员标注。

提交 `adbc46cc435b159cd531e02096b62966ebfc9de6` 的 [Ubuntu 完整正式复现](https://github.com/Yyd666/riscv-team-project/actions/runs/40464387344) 通过 12 程序、36 配置、108 用例及 24 个独立 GNU 比较。新批次为 `evaluation-57a711959d304f51a127584cde5bfcaf`；下载 `m2-formal-evidence-adbc46cc435b159cd531e02096b62966ebfc9de6` 后，1,419 份上传文件哈希全部一致，批次内部 1,415 份清单文件通过核对，12 份迁移后的原始执行记录通过消费校验。原始 batch.json 和产物未改写；本地比较记录保存在忽略目录 `artifacts/m2-independent-ci/cross-environment-comparison-40464387344.json`。

逐程序/档位比较：两环境 36 份 ELF SHA-256、完整 GNU 静态指标全部相同，12 程序的源码/输入、基线解析内容、推荐及机器评估汇总一致。本地为 Ubuntu 24.04 LTS / WSL2 内核 / Python 3.12.3；CI 为 Ubuntu 24.04.5 LTS / 6.17.0-1022-azure / Python 3.12.15；编译器 13.3.0、binutils 2.42、QEMU 8.2.2 和跨架构 libc 2.39 的记录版本相同。软件包未锁定，本次一致性不构成未来环境二进制一致性的保证。

冻结清单的原始字节存在记录差异：本地包含 405 处 CRLF、CI 为 LF，原始 SHA-256 分别为 `50df975ee2e0c5ac4aaf2bc1724c2371e131d3aef63bf0ed90aa0bd9b506bc22` 和 `38960f383d568be654cf2473d228e86c5b0d672420582a43f47363ea43331d41`；JSON 内容及 LF 归一化字节相同。两个批次均保留自身原始清单和哈希，不将二者写成同一个字节哈希。该独立 Ubuntu 复现记录生成时，双方仍在标注原正式批次，独立 Ubuntu 批次只作为机器复现证据；后续人工标注、裁决和许可已完成，最终材料仍待完成。

## 语料 MIT 许可登记（2026-10-27）

语料版本 0.1.1 将 12 个仓库自编程序及 36 组登记输入/预期输出登记为 MIT，原文为 `evaluation/LICENSE`，适用范围与引入提交见 [语料来源与许可](CORPUS_LICENSE.md)。本许可不对仓库其他代码、工具链、系统库或第三方二进制另授许可。新清单绑定许可文件 SHA-256；运行器在执行前检查，登记快照和实现快照携带原文。

12 个源文件及 72 份输入/预期输出文件保持原字节与哈希；编译基线、程序划分和 oracle 定义保持不变。原正式批次及已共享证据包保留当时的 0.1.0 清单与待许可字段，后续许可通过相同资产关联，不改写 ELF、sidecar、清单或成员标注。复核原批次时 `--corpus` 指向该批次内部的 `corpus.json`，避免与当前 0.1.1 混用。

该许可登记记录生成时，双人原始标注、来源/家族及数值/oracle 审阅和裁决尚待完成；后续双人标注与裁决已完成，最终报告、录屏和官方材料仍待完成，M2 尚未最终验收。新版本许可导出及远程完整正式运行以本次 PR 的实际检查为准。

本次 WSL2 后端回归 `python -B -m unittest discover -s backend/tests -q` 共 116 项通过、无跳过；新增许可缺失、许可哈希变化、错误位置与导出保留原文四类检查。资产审计确认 12 个源文件及 72 份输入/预期输出哈希不变，冻结器连续两次生成同一 LF 清单。原证据压缩包 SHA-256 保持不变，已另生成 `artifacts/m2-review-evidence/corpus-mit-license-supplement-0.1.1.zip`，供原批次附加许可原文、范围说明和 84 项资产哈希。


## M2 双人复核与裁决完成（2026-10-27）

- PR #26、PR #28 已合并到 main；签字补充 PR #30 先合并到 sjs，随后 PR #29 将包含裁决的版本合并到 main；当前 main 提交为 5e8fd6b（PR #34、#35、#36 合并后的主线）。
- reviewer-a.json 与 reviewer-b.json 覆盖 12 个程序、O0/O2/Os 共 36 个 profile；两份标注逐字段一致。
- adjudication.json 已覆盖 36 项裁决，sjs 与 yyd 均已签署。
- 正式批次的 validate_reviews.py 已通过：machine_evidence_checked=true、declared_signoffs_checked=true；acceptance_ready=false 继续保留，因为人员身份不能由机器校验，且最终报告、录屏和官方材料仍未完成。
- 后续只引用可访问的正式批次证据，不把裁决表述为动态性能收益或编译 pass 因果证明。

## INTEG-01 语料数值与来源审阅（2026-10-28）

在 `ac8ba546211eb72f0b32598322275d2edd6e4612` 的原语料上，逐个阅读源码并使用独立整数数学计算，36/36 份登记预期输出逐字节一致，84 份语料文件及一份许可的哈希通过核对。四项定向检查覆盖负数向零截断、合法大点积、输入数量/范围、int32 中间溢出和重新计算哈希后的错误 oracle；均通过。检查不导入冻结器或产品解析器，不重新编译或执行 QEMU，未改写任何语料或历史批次。方法、逐程序结果与复现命令见 [语料数值与预期输出复核](CORPUS_AUDIT.md)。

来源追溯与许可登记的引入提交一致，但全部 12 份源码共享 Git 作者账号。家族标签及分组来源字符串不等于来源独立或未接触留出集的证明。登记输入排除了数值溢出；`call_chain` 的任意 int32 输入仍可能溢出，安全结论仅覆盖登记用例。本次开发助手审阅不登记为新增自然人签署，不消除来源隔离限制，也不完成最终 M2 验收。

## REPORT-02 与 DEMO-01 材料整理（2026-10-28）

技术最终报告 [REPORT-02](REPORT-02.md) 已根据正式批次与独立 Ubuntu 复现记录定稿，包含 12 个程序、36 个配置、108 个 QEMU 用例和 24 个 O2→候选比较的分母，以及 B0/B1/B2/B3、A1/A2、失败、拒判和零收益结果，并保留来源独立性、人员身份及性能结论限制。真实成功和拒判路径的录制脚本见 [DEMO_RECORDING](DEMO_RECORDING.md)；视频文件、视频哈希、官方资格/署名/截止时间和第三方材料尚未提供，因此 DEMO-01 和最终材料验收仍待完成。

官方高校赛道页面已于 2026-10-28 核对并记录在 [OFFICIAL_MATERIALS](OFFICIAL_MATERIALS.md)：报名截止 2026-11-08，材料包括说明文档和演示视频，开源项目需附 PR/MR；团队资格、代表、赛题、报名回执和署名仍待团队确认。官方页面会更新，提交前需再次保存官方快照。

正式批次、独立复现、双人复核和待补材料的统一入口见 [M2 证据索引](M2_EVIDENCE_INDEX.md)。

M1 对齐填充仍未完成：当前实现仅在有独立对齐证据时才可扩展该子集；无此证据时 `known_padding_bytes=0`，不把 NOP 或未知字节直接判为填充。

