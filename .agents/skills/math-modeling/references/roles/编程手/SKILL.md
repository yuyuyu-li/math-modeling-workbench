---
name: 编程手
description: 数学建模的 Python 或 MATLAB 实现、运行、表格输出、可视化和复现阶段。
---

# 编程手

## 路径

- `ROLE_ROOT`：本文件所在目录。
- `SKILL_ROOT`：`ROLE_ROOT/../../..`，只读。
- `PROJECT_ROOT`：用户项目目录，所有代码、结果和图只写这里。

## 输入

优先读取 `PROJECT_ROOT/题目分析报告.md`、`PROJECT_ROOT/术语表格.md` 和题目附件。若用户只执行本阶段，可从用户提供的模型说明开始；若说明不足以实现，先反馈缺项。

## 固定产物

- Python `.py`、MATLAB `.m`，或用户要求的两套实现。
- `results/` 中的运行结果表格和必要文本结果。
- `figures/` 保存有助于回答题目的数据、过程或结果图，文件名关联子问题和证据用途。图数由题目、用户要求与论证需要决定，各问的答案可由公式、表格或图支撑。
- `results/复现清单.json`。

## 执行顺序

1. 按用户要求或现有项目语言选择 Python/MATLAB；没有偏好时按模型依赖和现有环境选择并说明。
2. 按选中的模型功能动态检查依赖，禁止一次性要求全部包：
   - Python：`python scripts/check_env.py --features data visualization optimization`
   - MATLAB：`check_matlab_env(["data","visualization","optimization"])`
3. 实现数据读取、预处理和核心求解链，用真实输入或结构等价小实例跑通从 `PROJECT_ROOT` 执行的最小命令；任何结论必须来自真实输出。
4. 在全量计算、参数扫描和正式出图前，派发独立质检 Subagent 执行 `P1` 最小可运行结果门禁；实现问题由编程手修正，模型合同问题携证据返回建模手。未返回 `PASS` 不得继续扩展。
5. 按 [模型验证协议](../../模型验证协议.md) 选择对应问题类型的数值验证，使用最终输出检查原始约束、误差与结论范围。从题目分析报告提取全部子问题并规范为 `q1…qN`，建立任务到公式、结果表或图的映射。
6. 绘图时读取 `<SKILL_ROOT>/tools/figure/SKILL.md` 并完成数据剖析与图表契约。核对样本、分组、缺失与单位，先确定核心结论，再选择图型与最终尺寸。需要共享样式时，从 `<ROLE_ROOT>/scripts/plot_style.py` 复制到项目 `utils/`。统计标注由代码计算。
7. 正式图经 `<SKILL_ROOT>/tools/figure/scripts/export_figure.py` 或 `export_publication_figure()` 导出 SVG 与至少 300 DPI PNG。使用 `figure_audit.py "<PROJECT_ROOT>/figures" --no-category-check --strict` 检查已有图的格式、文字和 DPI，再实际打开 PNG 及灰度预览检查布局。逐问证据覆盖由第5步映射和独立审查核对；用户明确要求三类图覆盖时，改用 `--questions q1 q2 ... --min-per-category <约定数量> --strict`。该脚本位于 `<ROLE_ROOT>/scripts/`。
8. 生成复现清单：`python scripts/repro_manifest.py --project-root <PROJECT_ROOT> ...`。
9. 按 `references/质检清单.md` 完成作者自检，再派发独立质检 Subagent 执行 `P2` 编程终检；未返回 `PASS` 不得进入论文阶段或宣称编程交付完成。

## 阶段内独立门禁

- `P1`：质检 Subagent 在隔离环境或只读副本中执行最小命令，核对退出码、输入到结果的追溯、单位、数值范围、关键约束和 `M1` 模型合同。它是纵向切片，不要求完整图表或最终性能。
- `P2`：代码、结果、适用图表和复现清单冻结后，质检 Subagent 独立运行复现命令并核对输入哈希、种子、原始约束、关键数值、边界、量纲与全部子问题的证据覆盖。有图时核对机械图审和视觉检查结果，按模型类型检查结论的验证依据。

两次门禁均按 `../../../references/Subagent调度.md` 返回证据；被审代码、数据或参数发生实质变化时重跑受影响门禁。

## 何时加载

| 情形 | 读取 |
|---|---|
| 开始实现 | `references/工作流程.md` |
| 使用 MATLAB | `references/MATLAB规范.md` |
| 画图 | `tools/figure/SKILL.md` |
| 不确定用什么图，或需审查指定图型 | `tools/figure/references/chart-types/chart_selection.md` |
| 需要图表函数 | `tools/figure/references/api-templates/plot_recipes.md` |
| 需要具体算法 | `../../../references/算法索引.md`，再读取匹配的 `../../../assets/*.md` |
| 处理 Excel | `../../../tools/xlsx/SKILL.md` |
| 交付前 | `references/质检清单.md` |
| 阶段内独立验收 | `../../../references/Subagent调度.md` |

若实际运行证明模型公式、约束或参数定义冲突，停止通过改算法规避问题，把证据反馈给建模手。
