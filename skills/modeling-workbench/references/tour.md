# 单车闭合巡回的求解与论文核对

适用于从一个起点出发、访问其余每个点恰好一次、最后回到起点的任务。每段成本固定且可相加。起终点不同、多车、允许跳点、禁行、时变路况、容量、取送顺序或时间窗会改变模型，需另行建模。单纯求两地最短路时无需访问全部点。

## 最小示例

在已登记的练习项目内准备下面两个 UTF-8 文件。这里用合成配送网络演示，距离单位为千米。

`workflow_control/tour.json`

```json
{
  "schema_version": 1, "kind": "tour", "start": "D", "unit": "km",
  "costs": "inputs/roads.json"
}
```

`inputs/roads.json`

```json
{
  "D": {"D": 0, "A": 2, "B": 4, "C": 3},
  "A": {"D": 2, "A": 0, "B": 2, "C": 4},
  "B": {"D": 4, "A": 2, "B": 0, "C": 8},
  "C": {"D": 3, "A": 4, "B": 8, "C": 0}
}
```

从工作区根目录运行，将 demo 换成自己的项目 ID。

```powershell
python -X utf8 workbench/manage.py solution-check demo --contract workflow_control/tour.json --report-language zh
```

行表示出发点，列表示到达点。要求 3 至 150 个点，每行列名与点集一致，对角为零，其他成本非负。允许方向不对称。零表示免费通行，缺边不能填零。原始路网如需转成点对最短路矩阵，先确认途经其他站点是否计作访问，再将求出的顺序展开回原路网复查。

本例最近邻基线 D → A → B → C → D 共 15 km。最短巡回 D → B → A → C → D 共 13 km，反向同价。工具给出一条路线，不断言唯一。查看 `details.best_route` 与 `best_legs`，后者以整数或分数保存每段精确成本。

## 复核已有方案

在第一个 JSON 中增加 `"candidate": "results/route.json"`，文件内容可用 `["D","A","B","C","D"]`。要求明确写出返程。漏点、重访、陌生点或端点不符会触发失败，仍可查看求解器独立生成的路线。候选保留原始顺序，求解器只在内存中尝试改良。文件路径、可选 SHA-256 锁定与退出码沿用[结果复算说明](solution-check.md)。

| 要回答的问题 | 报告字段与判断 |
| --- | --- |
| 原方案成本是多少 | `candidate` 为输入路线的成本。未传路线时采用求解结果，`candidate_source` 标明来源 |
| 比基线省多少 | `gain` 等于最近邻基线 `baseline` 减去 `candidate`。比较针对候选，不自动改成改良结果 |
| 可交给现场复核的方案 | `best` 是已找到的最低可行成本，`heuristic` 是局部改良后的成本 |
| 能否称为最短 | `proof` 为 `HELD_KARP` 或 `BOUND_MATCH` 才输出 `optimum`。候选本身还须满足 `optimality=OPTIMAL_IN_MODEL` |
| 还差多少 | `gap` 等于候选成本减去已证最优值。`bound_width` 等于最佳可行成本减去独立下界，仅体现两界间距，即使已精确求解也可能大于零 |

如需核对论文，可在契约顶层加入下面这组字段，同时按项目配置选择权威文本主稿。示例检查“最短距离为 13.0 km。”，可用 `--report-language en` 输出英文结果摘要。

```json
{"claims":[{"metric":"optimum","anchor":"最短距离为","places":1}]}
```

未证明最优时该项核对会失败。此时只报告可行成本、下界、适用条件，避免用显示值舍入相等推断最优。`metrics` 显示六位小数，`details.exact_metrics` 保留整数或精确分数。报告只查选定文字后的数字与单位，锚点和指标的语义仍需人工确认。未指定路径的候选由工具生成，不得描述成独立外部对照。

## 算法与适用边界

- 最近邻以点名排序打破平局。逐次选择降幅最大的区段反转，检查全部内部边换向后的差额。以基线和不同的有效候选为初值，每条最多接受 60 次改良。停止原因见 `searches`。局部没有改进不能证明全局最优。
- 含起点在内至多 15 点时，按“已访集合、末点”做子集动态规划。每个状态取前驱成本加最后一段的最小值，终态加返程，再沿前驱回溯。时间量级为 O(n²·2ⁿ)，存储量级为 O(n·2ⁿ)。
- 对称网络删去一个点，巡回剩余部分是一条生成路径，成本至少等于剩余点的最小生成树。被删两条边的成本至少等于该点最便宜的两条关联边之和。相加得到下界，对所有删点结果取最大值。非对称网络采用下述行列约减。
- 16 至 150 点用上述启发式搜索。仅在可行成本与下界精确相等时证明最优，其他情况标记 `UNVERIFIED`。小数按共同分母转为整数运算。该证明仅覆盖给定矩阵和访问规则。

## 学习来源

以 [MathModel 固定版本](https://github.com/zhanwen/MathModel/tree/cd5be91735ebf11d5ee52eb170e86a6d07131977/数学建模算法) 为学习材料，标记为 `ANALYSIS_ONLY`。阅读《图与网络》第 20 至 23 页的改良圈、巡回约束和算例，《动态规划》第 4 页的状态递推，以及《现代优化算法》第 3、5、6 页的区段交换与停止条件。页码为 PDF 页序。上面的下界方向来自删点推导。原示例的对称边差分在有向成本下需要修正。本工作台独立实现算法，未执行外部脚本。

## 有向路网的可核查下界

每个点 i 恰好发出一条弧，也恰好收到一条弧。若所有不同点 i、j 都满足 uᵢ + vⱼ ≤ cᵢⱼ，将整条巡回各段不等式相加，即得下界 Σuᵢ + Σvⱼ。先取各行最小值作 u，再取扣除 u 后的各列最小值作 v。交换行列顺序也计算一次，排除自环，取两个下界中较大者。若提高了原有出入边最小值下界，`bound_method` 为 `ROW_COLUMN_REDUCTION`，相等时沿用 `IN_OUT_MINIMA`。在 `details.bound_certificate.outgoing` 和 `incoming` 可按点名分别读出 u 和 v 的精确值，直接对照输入矩阵逐弧验算。

[练习矩阵](../../../workbench/examples/benchmarks/roads.json)是自建的 6 点非对称行驶时间表，单位为分钟，仅用于固定弧成本测试。在仓库根目录执行。macOS 或 Linux 将第二行换成 `cp -R workbench/examples/benchmarks projects/bench/inputs/`。若已完成[预测压力测试](forecast.md)的准备，只需运行第三行。

```powershell
python -X utf8 workbench/manage.py init bench --contest practice --year 2027 --working-language zh --submission-language en --mode practice
Copy-Item -Recurse workbench/examples/benchmarks projects/bench/inputs/
python -X utf8 workbench/manage.py solution-check bench --contract inputs/benchmarks/tour.json
```

[候选路线](../../../workbench/examples/benchmarks/candidate.json)按字母顺序访问，成本 93 分钟，最近邻基线 71 分钟。逐段成本分别见 `candidate_legs`、`baseline_legs`。局部改良得到 47 分钟，原有简单下界为 38，行列约减提高至 44。子集动态规划证实 H → B → E → C → A → D → H 用时 46 分钟，逆向需 89 分钟。报告的 `comparison=WORSE` 针对原候选，`gap=47` 为候选与最优之差，`bound_width=2` 是独立下界与最优之差。

执行 `python -m pytest workbench/tests/test_benchmarks.py -q` 对照全部 120 条巡回，检查返程、反向成本及所有非对角不等式。另一个 16 点构造例在精确动态规划规模之外，用可行路线与下界相等验证最优性。
