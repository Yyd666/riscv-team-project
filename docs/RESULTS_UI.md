# 本地实验结果界面

## 范围

UI-01提供只读、离线、可交互的HTML结果界面。它复用现有实验Schema、推荐重算和归因证据校验；不新增HTTP接口，不在浏览器执行编译器或QEMU，不接收任意C源码。实验及归因Schema、RV64GC/LP64D目标、O0/O2/Os基线均不变。

实现位于`backend/app/reporting/viewer.py`与`viewer_assets/`，入口为`python -m optipilot view`。HTML内置CSS、脚本与数据，不依赖CDN、网络服务或Node运行时。使用系统字体；Python依赖沿用requirements-foundation.txt，无新增运行依赖。

## 生成与查看

已有正式点积批次的界面截图如下。截图对应历史ELF的只读重验，不表示本轮重新编译。

![点积实验概览](images/results-ui-overview.png)

![点积R001与R002解释](images/results-ui-attribution.png)

先通过原CLI在Linux/WSL2生成真实实验。完整实验目录可移至Windows后生成界面，目录中的原始文件与哈希须保持不变。

```sh
python -m optipilot view \
  --experiment artifacts/EXPERIMENT_ID/result.json \
  --output views/EXPERIMENT_ID.html
```

双击输出HTML，用现代浏览器打开。用配置按钮切换用例及诊断，用下拉框选择O2→O0或O2→Os；可展开符号表、节表和反汇编的原始输出，或通过浏览器打印保存PDF。界面适配桌面和窄屏。

默认发现实验目录内`attribution/*/attribution.json`。也可重复指定`--attribution PATH`以限定展示的比较；sidecar必须位于该实验目录内，最多三个且不得重复比较对。错误sidecar直接使生成失败，不静默隐藏或回退mock。

```sh
python -m optipilot view \
  --experiment artifacts/EXPERIMENT_ID/result.json \
  --attribution artifacts/EXPERIMENT_ID/attribution/O2-Os/attribution.json \
  --output views/dot-i32.html
```

输出须为新建`.html`，且位于实验目录之外。已有输出文件和实验目录内的任意输出都会被拒绝，避免覆盖result、sidecar或证据。成功返回0，非法记录或输出返回2，基础设施I/O错误返回5。输出先写临时文件再原子发布，不覆盖已存在目标。用户须选择自己的输出目录，不要把HTML写进另一个实验的证据目录。

## 校验状态的含义

| 状态 | 实际范围 |
| --- | --- |
| 记录校验 | 完整实验Schema、登记stdout哈希与固定三档推荐重算；不单独证明原始ELF完好 |
| 归因文件与当前证据已重验 | 真实sidecar通过现有load_attribution，重新核对当前ELF、执行绑定、分析证据和策略，再与归因逐项比较 |
| 合成演示 | is_mock=true，显著标记；不宣称执行过编译、QEMU或真实证据核验 |
| partial / unavailable | 保留真实状态与原因；对应规则弃权或不适用时，不画完整成功分解图 |
| 未提供归因 | 可以看记录及有限推荐，但明确显示原始ELF证据未重验 |

“已重验”描述生成HTML时对该sidecar的核对，不表示比较必然complete。HTML是生成时快照，外部文件之后发生变化不会被打开HTML自动发现。修改实验或证据后须用新文件名重新生成。查看器不替代独立GNU复核、人工身份核对或最终比赛验收。

## 展示与数据安全

- 推荐只使用完整.text；kernel大小用于解释，失败配置不以零体积排名。
- R001按16/32位字节组成展示，R002按目标函数、函数外及完整.text差额展示；所有数值直接来自已校验记录。
- QEMU宿主耗时只在用例展开项作诊断，不作性能图或Pareto指标。
- 不重新定义填充、动态指令数或编译pass因果关系。
- 页面不访问外部资源；CSP以哈希允许自带样式和脚本。诊断、路径、原始输出使用textContent呈现，JSON转义尖括号，避免输入内容变为HTML或脚本。
- JSON输入上限16 MiB；可展开的工具输出只保存前64 KiB并注明截断；原件仍是证据依据。
- HTML包含实验输入输出、命令、环境和证据路径。分享前自行核对这些信息，生成器不上传文件。

## 验证与审阅

```sh
python -m unittest backend.tests.test_viewer -v
python scripts/check_foundation.py
python scripts/check_design_contracts.py
```

Linux/WSL2安装既有工具链后执行新增真实集成检查。输出目录必须尚不存在：

```sh
python -B scripts/check_viewer_real.py --output artifacts/ui-real-check
```

该检查新运行真实成功、缺O2、未知16位编码和缺失符号路径，并生成HTML与哈希索引；它们是UI回归，不增加独立评估样本。Analysis CI运行上述检查并归档产物。远程执行是否通过以本PR的实际CI为准。

审阅要点：点积已有批次的O2→Os应显示.text为−60 B、kernel为+2 B、函数外为−62 B；未知编码不显示完整R001；缺O2不生成完整归因；篡改ELF/符号证据或归因绑定应拒绝生成；is_mock不得混入实测声明。历史批次只读验证，不冒充本次新执行。
