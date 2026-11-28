# OptiPilot 本地桌面版

这是项目内的本地桌面外壳，用原生窗口承载已有结果查看器。它不是新的分析实现，也不改变编译、QEMU、归因或验收逻辑。

## 功能

- 左侧浏览 M2 12 个程序和 EVAL-02 3 个外部程序
- 按“全部 / M2 / EVAL-02 / 运行结果 / 本地”分组筛选，支持搜索
- **打开本地文件夹分析**：选择包含 `result.json` 的实验目录，自动加入“本地”分组并打开分析页
- 点击程序，在窗口内嵌显示对应的结果页
- 搜索、刷新实验列表
- 重新生成报告（调用现有 `optipilot view`）
- 浏览器打开当前报告
- 打开报告目录、项目目录
- **运行实验**：选程序与 O0/O2/Os，通过 WSL2 `Ubuntu-Dev` 调用真实 RISC-V GCC/QEMU，日志实时回传，结果进入“桌面运行”分组

## 启动

先安装一次桌面依赖（已有 `.venv-foundation` 时）：

```powershell
cd C:\Users\yyd\Desktop\riscv-team-project
.\.venv-foundation\Scripts\python.exe -m pip install -r desktop\requirements-desktop.txt
```

双击：

```text
desktop\run-desktop.cmd
```

调试时用带控制台的版本：

```text
desktop\run-desktop-console.cmd
```

也可以直接运行：

```powershell
.\.venv-foundation\Scripts\python.exe desktop\app.py
```

自检（不打开窗口，验证 15 个实验和报告读取）：

```powershell
.\.venv-foundation\Scripts\python.exe desktop\app.py --smoke
```

## 数据来源

- M2：`artifacts/m2-independent-ci/40464387344/evaluation-57a711959d304f51a127584cde5bfcaf`
- EVAL-02：`artifacts/project-delivery/eval-02-evidence/evaluation-96add3de45344eb98bcec357f0aa5bbb`
- 已生成页面：`artifacts/ui-view/`
- 重新生成缓存：`artifacts/desktop-cache/`

页面只读，不访问网络，不重新执行 QEMU。`human_identity_verified=false`、`official_upload_verified=false`、`acceptance_ready=false` 等验收边界保持不变。

## 范围

当前桌面版是**结果浏览、报告生成与实验运行工作台**。运行实验使用 WSL2 `Ubuntu-Dev`，Windows 侧需要有可用的 RISC-V GCC/QEMU 工具链；桌面版不会把未验证的环境伪装成可执行环境。运行结果写入 `artifacts/desktop-runs/`，不会改动原 M2/EVAL-02 证据目录。
