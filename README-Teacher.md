# OptiPilot 本地桌面版使用说明

桌面版通过原生窗口浏览实验、生成报告，并在已核验的 Linux / WSL2 环境中运行登记程序。HTML 是窗口内部的展示方式；本 PR 提供源码启动器，尚未交付无需 Python 的独立 EXE 安装包。

## 启动与依赖修复

Windows 安装 Python 3.10 或更新版本，勾选 Add Python to PATH；完整解压源码后双击 `Start-Desktop.cmd` 或 `启动桌面版.cmd`。路径可以包含空格。

启动器先执行版本探测；`python.exe` 只是不可用的 Store 别名或版本不足时，会继续探测 `py -3`。启动器使用专用 `.venv-desktop`，每次检查固定依赖版本及导入是否可用。缺失或安装失败后会重新安装，已有的 foundation 环境不代替桌面依赖。首次准备需要联网；依赖就绪后浏览本地报告不需要外部网络。Windows 还需要 Microsoft Edge WebView2 Runtime。

启动错误会留在控制台，原生窗口的启动日志位于 `artifacts/desktop-launch.log`。可运行 `desktop/run-desktop-console.cmd` 查看完整诊断。

Windows 默认最大化启动，窗口定位和显示缩放由原生框架处理；可以用标题栏还原窗口。当前电脑上的最大化及还原显示已复验，其他屏幕和缩放组合仍需各自检查。

## 选择实验与快照

- 源码检出不包含 `artifacts/` 和教师包；首次列表为空是正常状态。用“打开本地文件夹分析”选择解压后的实验目录，其中应包含 `result.json` 及相应原始证据。
- M2、EVAL-02 和本次桌面运行分别分组；已经提供便携清单的教师包可浏览预生成 HTML。
- 实时记录每次打开或刷新报告均复用完整 Schema、登记输出、推荐及现有归因证据校验；顶部摘要来自同一次生成的报告数据。已有 HTML 缓存不能绕过校验。
- 便携 HTML 只能说明历史快照的记录。窗口显著标记“历史快照，当前证据未重验”，顶部摘要从内嵌数据重算；不将清单中的旧摘要当作已验证结果，不执行原 HTML 自带的脚本。
- “用例执行”按登记输入数乘实际配置数统计计划执行数；另显示已执行次数及配置通过数。编译失败导致未执行的用例不会从计划分母消失。全部配置失败时仍可打开记录，显示无推荐和缺失体积，不补写为0。
- “浏览器”打开本次生成的完整报告，保留证据及结论边界。窗口与报告均不能自动持续监测后来改变的外部文件。
- “批次总览”只汇总登记批次内语料版本、基线、记录类型一致的非合成三档结果。本地导入和多次桌面运行只逐项展示语料版本及配置状态，不合并通过率、推荐分布或平均体积差额；演示数据、类型混合或缺少版本信息时也不汇总。历史快照的汇总只表示生成时记录，不代表当前证据已重验。
- 报告加载中切换总览后，可以再选择其他记录；切换前的旧响应不会覆盖当前页面。

## 可运行程序与环境

运行菜单与 `benchmarks/manifest.json` 保持一致，目前仅有 `sum_u32`、`dot_i32`、`threshold_count`。M2 12 程序和 EVAL-02 外部程序的浏览能力不代表它们都可通过普通 CLI 的 run 命令直接执行。

Windows 运行需要 WSL2、目标发行版、Linux Python 依赖及 RISC-V GCC/QEMU/binutils/静态 libc。后台通过参数数组检查并启动，不执行拼接的 shell 命令。任一条件缺失或检查超时都会禁用运行并显示原因；已有结果仍可浏览。

左侧底部单独显示运行环境状态。Windows 环境检查的首次探测与全部候选探测共享30秒总预算，Linux检查仍为8秒；这不改变编译、QEMU或实验总预算。检查期间禁用运行，超时会提示重试。环境安装完成或暂时故障恢复后，点击“重试环境”即可重新核验，无需重启应用；“刷新实验列表”也会重验环境。运行中的任务不允许并行环境重试。只有本次检查明确通过才启用运行，启动实际任务时后台仍重新检查工具链。

默认发行版为 `Ubuntu-Dev`，可在启动前设置 `OPTIPILOT_WSL_DISTRO`。Linux Python 默认 `python3`，如依赖安装在虚拟环境中，设置 `OPTIPILOT_WSL_PYTHON` 为该环境的绝对 Linux Python 路径。未显式设置 Python 时，会依次核验 `~/.venvs/optipilot-check`、`~/optipilot-wsl`、项目 `.venv-execution` 和 `.venv-foundation` 中存在的解释器，某个候选缺依赖或不可执行时继续下一项，直到成功或总预算用完。显式指定的解释器不会自动替换。Windows 的 `.venv-desktop` 不能替代 Linux 环境。例如在已安装系统工具的 WSL 终端内：

```sh
python3 -m venv ~/optipilot-wsl
~/optipilot-wsl/bin/python -m pip install -r requirements-foundation.txt
```

随后在 Windows PowerShell 设置路径（按实际用户名填写）再启动：

```powershell
$env:OPTIPILOT_WSL_PYTHON='/home/yourname/optipilot-wsl/bin/python'
.\Start-Desktop.cmd
```

Linux 桌面使用当前 Python 和同一工具链检查。新实验写入 `artifacts/desktop-runs/`，不改写历史批次；同时只允许一个任务。退出码3且已生成有效 `result.json` 的失败运行也会刷新并打开诊断记录，状态仍为失败。取消请求由 Linux 适配器交给原 CLI，以中断现有 ProcessRunner 并清理工具进程组，清理完成后才报告“已取消”。关闭窗口也请求清理；超时和输出超限不计为成功。

## 验证与交付范围

```sh
python -B -m unittest backend.tests.test_desktop backend.tests.test_viewer -v
python -B desktop/app.py --smoke --experiment contracts/examples/experiment.mock.json
```

上述 mock 命令只检查入口与报告生成，不属于真实实验。Linux 安装既有 RISC-V 工具链后，使用新目录执行：

```sh
python -B scripts/check_desktop_real.py --output artifacts/desktop-real
```

该检查覆盖真实三档/九次执行、报告重验及取消，不增加正式评估分母。2026-11-29 的本机 Windows/WebView2/WSL2 冷启动、三档九次真实运行和环境恢复复验见 [原生联调修复记录](docs/DESKTOP_NATIVE_ACCEPTANCE.md)。该单机记录不替代其他电脑、独立 EXE 或最终教师包验收，不得仅凭无窗口测试通过就声称这些已全部完成。

`new_batch_human_review=not_assessed`、`external_human_review=not_assessed`、`human_identity_verified=false`、`official_upload_verified=false`、`acceptance_ready=false` 保留。正确性仅覆盖登记输入，有限三档推荐不构成自研编译优化算法；QEMU 宿主耗时只作诊断，不宣称目标硬件性能或一般程序的普遍收益。
