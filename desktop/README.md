# OptiPilot 本地桌面工作台

桌面界面复用既有 CLI、正确性门控和离线查看器，运行限于 Linux / WSL2。源码启动、依赖修复、环境配置、历史快照范围及验证命令见 [桌面使用说明](../README-Teacher.md)。

## 组成

- `app.py`：原生窗口、实验目录、已核验报告与快照的桥接入口。
- `data.py`：完整记录校验、摘要计算及历史 HTML 内嵌数据读取；不执行输入 HTML 的脚本。
- `runtime.py`：环境前置检查、单任务启动、限额日志、取消及关窗清理。
- `worker.py`：在 Linux / WSL2 中调用不变的产品 CLI；SIGINT 使既有 ProcessRunner 回收工具进程组。
- `bootstrap.py`：检查并修复桌面专用 Python 环境，保留启动诊断。
- `ui/`：窗口内部界面。

当前普通 run 菜单只开放机器基线登记的3个样例；其他评估程序沿用各自评估入口。没有独立 EXE、原生窗口和 Windows/WSL 实测记录时，不将其写为已交付或已验收。
