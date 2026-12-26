# 从模型复算到论文核对

从历史序列开始选模、检验和预测时，见[滚动预测示例](forecast.md)。已有真值与外部预测文件时使用下文的 prediction 模式。

要求访问各站一次并返回起点时，转到[单车闭合巡回](tour.md)。这一模式可从成本矩阵生成基线和推荐路线，已有方案可选。

已有整数方案或逐样本预测时，先选对项目，确认候选与基线使用同一目标、单位和样本口径。用原题或数据字典独立整理约束与真值，避免从求解器的输出反推要求。没有可靠基线时先说明缺口，不虚构对照。仅有汇总指标和重复试验时可用 [实验比较](experiment-evidence.md)。

从工作区运行下列命令。将 `demo` 换为现有项目 ID，所有输入路径相对项目根目录。报告默认使用项目工作语言，改用 `--report-language en` 可生成英文摘要。命令只读，报告输出到终端，不运行外部求解器。

```powershell
python -X utf8 workbench/manage.py solution-check demo --contract workflow_control/solution.json --report-language zh
```

## 示例一　检查整数方案

以下均为合成示例。将选用的 JSON 保存为项目的 `workflow_control/solution.json`，并按说明准备相应文件。

```json
{
  "schema_version": 1, "kind": "integer_linear", "unit": "元", "direction": "max",
  "bounds": {"x": [0, 4], "y": [0, 3]},
  "objective": {"x": 3, "y": 5},
  "constraints": [
    {"id": "hours", "coefficients": {"x": 2, "y": 3}, "op": "<=", "rhs": 8}
  ],
  "candidate": "results/plan.json", "baseline": "results/base.json"
}
```

| 文件 | 完整内容 |
| --- | --- |
| `results/plan.json` | `{"x": 2, "y": 1}` |
| `results/base.json` | `{"x": 3, "y": 0}` |

1. 目标为线性加权和，填全每个变量的系数，方向选 `min` 或 `max`。上下界为闭区间整数。约束可用 `<=`、`>=`、`=`，缺省系数为零。检查实际拟采用的方案，不能先替工具把小数舍入。连续或非线性模型转交专项工具。
2. 查看 `details.plans`。负松弛量表示违反约束，等式按负绝对偏差记录。示例候选目标为 11 元，基线为 9 元，方向校正后 `gain` 为 2 元。正增益表示改进。
3. 变量组合至多 50,000 且组合数乘以每点检查规模（变量数加约束系数项数）至多 2,000,000 时执行完整穷举。示例会找到 `x=1, y=2`，目标为 13 元，候选距最优值 `gap` 为 2 元。只有 `OPTIMAL_IN_MODEL` 支持候选在声明模型内最优。`BETTER_POINT_FOUND` 时复查 `optimal_point` 与现实条件，`UNVERIFIED_LIMIT` 时改用独立界或专项求解验证。多个最优点只展示其中一个。

## 示例二　检查预测结果

```json
{
  "schema_version": 1, "kind": "prediction", "unit": "kg",
  "train_ids": "inputs/train.json", "truth": "inputs/truth.json",
  "time_index": "inputs/time.json",
  "candidate": "results/forecast.json", "baseline": "results/naive.json"
}
```

| 文件 | 完整内容 |
| --- | --- |
| `inputs/train.json` | `["a", "b"]` |
| `inputs/truth.json` | `{"c": 10, "d": 14}` |
| `inputs/time.json` | `{"a": 1, "b": 2, "c": 3, "d": 4}` |
| `results/forecast.json` | `{"d": 15, "c": 10}` |
| `results/naive.json` | `{"c": 12, "d": 12}` |

按字符串 ID 配对，训练与测试必须互斥。时间外推请提供覆盖这些 ID 的数值型 `time_index`，要求训练时间全部早于测试时间。非时序任务可省略该字段。发现重叠、缺样、额外样本或时间倒置时不输出比较指标。

示例候选 MAE 为 0.5 kg，RMSE 约为 0.707107 kg，基线两项均为 2 kg。`comparison` 只按 MAE 判断，`mae_gain` 为基线 MAE 减去候选 MAE。还需检查误差最大的样本、分组泄漏、特征可用时间和独立外推表现，不能据此宣称泛化能力已获证明。

## 核对权威主稿

可在上述 JSON 顶层添加 `claims` 数组。下例适用于预测示例，主稿对应文字为“测试集 MAE 为 0.50 kg。”。优化可选 `candidate`、`baseline`、`gain`、`optimum`、`gap`，预测可选 `candidate_mae`、`baseline_mae`、`candidate_rmse`、`baseline_rmse`、`mae_gain`。

**先读原句，再绑定指标。** “最低成本”或“最大收益”要绑定 `optimum`。“本方案的成本”才绑定 `candidate`。示例一写成“最大收益为 11 元”时，误选 `candidate` 会通过数值检查，选对 `optimum` 才会提示应为 13 元。若原句还声称候选达到了最优值，须同时核实 `details.optimality` 为 `OPTIMAL_IN_MODEL`。脚本不推断自然语言含义。

```json
{"claims": [{"metric": "candidate_mae", "anchor": "测试集 MAE 为", "places": 2}]}
```

- 在 `project.json` 的 `manuscript.authoritative_source` 选好 UTF-8 的 Markdown、TXT 或 TeX 主稿。每个锚点在原文中须唯一，后面同一行紧接固定小数和原单位，允许空格或制表符。小数位数 0 至 12，恰好一半时向远离零的方向舍入。单位后用标点、空白或行结束。复杂公式、宏、图表、DOCX/PDF 与文字含义仍须另查。
- `paper.checks` 给出行号和期望值。没有列出的主张不在核对范围内，未请求时显示 `NOT_REQUESTED`。摘要 `summary` 仅作写作底稿，检查失败时不生成。中英文报告共用同一单位与数据。
- 输入用独立 JSON 文件，数值最多 100 位有效数字，十进制指数绝对值至多 100。计算和比较采用精确分数，RMSE 按均方根直接舍入。报告数字显示六位小数，微小差异以比较状态为准，不凭显示为零认定最优。
- `sha256` 记录输入版本。要冻结某份结果或真值，可把契约中的路径字符串换成含 `path` 和 `sha256` 的对象，填入已核对的摘要。输入变化后须重查依据。保留对应报告，正式主张沿用 `result-add` 与写作底稿的来源管理。
- 退出码 0 表示已请求的检查通过，仍要看 `comparison`、`optimality` 和检查范围。1 表示发现数据、可行性或稿件问题，按 `issues` 定位。2 表示契约、路径或版本有误。命令不会改变项目验收状态。
