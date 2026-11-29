# Windows 原生联调修复记录

## 范围与修复

日期为2026-11-29，基线为 PR #44 合并提交 `1589e98d610dfaa6b1c0dff1302d42c1db486423`，修复分支为 `codex/desktop-native-acceptance-fixes`。本记录描述修复分支的本机复验，合并状态以 PR 为准。

- 原窗口把 `GetSystemMetrics` 的物理像素坐标传给会再次缩放的原生后端，当前屏幕下右侧超出边界。修订移除手动坐标和 DPI 设置，交由框架居中和缩放，Windows 默认最大化；还原窗口保留原生控制。
- 原探针固定限时8秒，多次原生启动时超时后运行按钮持续禁用。Windows 检查改为30秒，Linux仍为8秒；超时不判成功。左侧常驻环境状态，独立“重试环境”及列表刷新均可重新检查；同一时间只允许一个界面环境检查，运行期间不重试，后台启动任务仍独立重验。
- 本轮不调整 GCC/QEMU、编译配置、正式实验限额、推荐规则和原始证据。

## 环境与结果

Windows 11 build 26200.9974、Windows Python3.11.9、pywebview5.4/WebView2、WSL3.0.5、Ubuntu-24.04/WSL2、Linux Python3.12.3、GCC13.3.0、binutils2.42、QEMU8.2.2。原生显示复验仅覆盖本机当前屏幕和缩放。

| 检查 | 观察结果 |
| --- | --- |
| 停止本次 Ubuntu 后的原生冷启动 | 默认最大化，环境检查通过，运行按钮可用 |
| 还原窗口 | 标题栏、右侧操作和左侧环境状态完整可见 |
| 原生窗口发起 `sum_u32` | O0/O2/Os、3组登记输入，9次QEMU执行通过，自动打开新报告 |
| 新实验原始记录及独立 GNU 指标 | `check_execution_integration.py` 退出码0，完整Schema、哈希、推荐及指标核对通过 |
| 环境恢复 | 独立临时探针先返回不可用，报告仍可阅读；移除故障标志后同一窗口点击重试恢复就绪和运行按钮 |
| 桌面/报告回归 | Windows35项：34通过、1项Linux检查跳过；WSL35项全部通过 |
| 前端行为回归 | 8项通过，含超时后恢复、并发检查拦截、失效后撤销就绪状态和运行中禁用重试 |

真实新实验为 `exec-8675e2f438b14fc5a8ccaa9d967944a3`，`is_mock=false`，推荐 Os，完整 `.text` 为329574字节。结果、执行记录、原始ELF及两份归因sidecar保存在该实验目录；摘要哈希和环境恢复证据标识见 [机器记录](evidence/desktop-native-20261129.json)。原始产物没有改写或并入正式评估分母。

环境恢复使用的临时探针明确返回受控故障，其后通过 `execv` 转入真实 Linux Python；它没有替换系统工具、修改产品代码或生成实验数据。该项证明原生窗口的状态恢复链路，不能当作额外一次真实编译或超时稳定性实验。实际 Windows 超时分支另有定向回归覆盖。

## 界面证据

冷启动后默认最大化：

![冷启动后环境就绪](assets/desktop-native-20261129/cold-maximized.jpg)

还原窗口完整显示：

![还原窗口](assets/desktop-native-20261129/restored-window.jpg)

受控不可用时保留真实报告并禁用运行：

![环境暂时不可用](assets/desktop-native-20261129/retry-unavailable.jpg)

同一个窗口点击重试后恢复：

![环境恢复](assets/desktop-native-20261129/retry-recovered.jpg)

## 复验与限制

在仓库根目录执行桌面使用说明中的环境配置，再运行：

```sh
python -B -m unittest backend.tests.test_desktop backend.tests.test_viewer -v
node --test desktop/tests/ui.test.cjs
```

原生复验需实际启动桌面窗口，检查环境状态、重试入口及登记样例的真实执行；无窗口测试不代替上述步骤。其他屏幕/多显示器/缩放组合、其他电脑、独立EXE和最终教师包仍需分别验收。

`new_batch_human_review=not_assessed`、`external_human_review=not_assessed`、`human_identity_verified=false`、`official_upload_verified=false`、`acceptance_ready=false` 保留。QEMU宿主耗时仅诊断，不作为目标硬件性能或推荐指标。
