# OptiPilot 教师版使用说明

这是 RISC-V OptiPilot 的本地桌面版与完整源代码包。桌面版用于浏览 15 个已生成的真实实验结果，也可以在具备 WSL2 工具链的 Windows 上运行新的 RISC-V 实验。

## 一、最快打开方式

1. 把压缩包完整解压到一个**普通目录**（路径尽量不含空格）。
2. 双击根目录的：

```text
Start-Desktop.cmd
```

`启动桌面版.cmd` 是同一脚本的中文文件名版本。

首次运行会创建本地 `.venv-desktop` 并安装依赖，需要联网；之后启动不再重复安装。

如果电脑没有 Python，请先安装 **Python 3.10 或更高版本**，安装时勾选 `Add Python to PATH`：

https://www.python.org/downloads/windows/

Windows 10/11 通常已自带 Microsoft Edge WebView2 Runtime；如果桌面窗口提示 WebView2 缺失，请安装微软官方运行时后重试。

## 二、界面说明

- 左侧：实验列表，可按“全部 / M2 / EVAL-02 / 运行结果 / 本地”筛选，也支持搜索。
- **打开本地文件夹分析**：点击侧栏按钮，选择包含 `result.json` 的本地实验目录，软件会读取该目录并打开分析页。
  - 目录没有 `result.json` 时会明确提示，不会静默显示空页面。
  - 本地目录的结果和证据只在本机读取，不上传网络。
- 右侧：所选实验的离线结果页，包含三档配置、推荐、R001/R002 和证据。
- 顶栏：
  - `项目`：打开项目目录
  - `报告`：打开当前报告所在目录
  - `浏览器`：用默认浏览器打开当前报告
  - `运行`：运行新实验（需要 WSL2，见下文）
  - `重生成`：重新生成当前报告（便携包内为预生成页面，此按钮不可用）
- 页面为本地只读快照，不访问网络。

## 三、运行新实验（可选）

“运行”面板通过 WSL2 的 `Ubuntu-Dev` 调用真实 RISC-V GCC/QEMU。需要：

- Windows 已安装 WSL2；
- WSL 发行版名称是 `Ubuntu-Dev`（如不同，修改 `desktop/app.py` 中的 `WSL_DISTRO`）；
- 该发行版内有 `riscv64-linux-gnu-gcc`、`qemu-riscv64` 和 Python 3。

不满足这些条件时，桌面版仍可正常浏览预生成结果，“运行”会自动禁用并显示浏览模式。

## 四、包内内容

- `backend/`、`optipilot/`、`scripts/`：分析与执行源码
- `evaluation/`、`benchmarks/`、`config/`、`contracts/`：登记语料、配置和契约
- `docs/`：设计、状态、报告和复核说明
- `desktop/`：本地桌面版源码、界面、便携目录和启动脚本
- `artifacts/ui-view/`：15 个预生成结果页面- `requirements-foundation.txt`、`desktop/requirements-desktop.txt`：依赖清单

压缩包不包含 `.venv/`、`.git/`、缓存和测试运行产物。首次启动会在本地生成 `.venv-desktop/`。

## 五、验收边界

这是技术演示和结果浏览工具，不替代比赛官方验收、人员身份验证或独立人工复核。结果页中的 `acceptance_ready=false` 等限制保持不变；QEMU 宿主耗时只作诊断，不宣称目标处理器性能或普遍优化收益。
