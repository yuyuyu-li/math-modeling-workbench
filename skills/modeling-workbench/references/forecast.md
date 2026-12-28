# 从历史序列到多步预测

用于一个对象、等间隔、每期结束立即获得真实观测的单变量点预测。先确认观测频率、发布时间、修订历史、预测发出时点及业务所需步长。数据有补报、发布滞后或需要多实体、外生变量、预测区间时，须另行设计回测。已有外部逐样本预测需要复算时使用 [prediction 模式](solution-check.md)。

## 可以直接运行的练习

在已登记练习项目的 `inputs/demand.json` 保存以下合成月度销量。月份编号连续跨年，不能用 202612、202701 这样的编码代替连续期号。

```json
{"periods":[1,2,3,4,5,6,7,8,9,10],"values":[10,12,14,16,18,20,22,24,23,23]}
```

在项目的 `workflow_control/forecast.json` 保存以下契约。

```json
{
  "schema_version":1, "kind":"forecast", "unit":"箱",
  "series":"inputs/demand.json", "horizon":2, "validation_blocks":2,
  "windows":[2,3]
}
```

从工作区根目录执行，替换已登记的项目 ID。报告语言可切换为 en。该命令仅输出 JSON，不写回数据、论文或验收记录。

```powershell
python -X utf8 workbench/manage.py solution-check demo --contract workflow_control/forecast.json --report-language zh
```

| 阶段 | 本例使用的历史 | 输出 |
| --- | --- | --- |
| 第一次验证 | 1–4 期 | 预测 5–6 期 |
| 第二次验证 | 1–6 期 | 预测 7–8 期 |
| 留出检验 | 1–8 期 | 选定的趋势模型对 9–10 期预测为 26、28，实测均为 23 |
| 未来外推 | 1–10 期 | 沿用同一模型重新拟合，11–12 期点预测为 27、28.6 箱 |

本例验证 MAE 为 0，但留出 MAE 为 4 箱，末值法仅为 1 箱。结论应写明留出期未胜过基线。未来数值仍未验证，不应直接当作采购量或后验检验结果。若根据这两期再改模型，它们就已参与选择，需另留新数据。

## 模型、基线与选择

每折从首期扩展训练至预测起点，整块预测后才纳入该块实测。每块长度为 `horizon`，不同块的目标期互不重叠。先根据业务确定候选和步长，再看结果。

| 报告名称 | 方法与边界 |
| --- | --- |
| last | 末值保持，始终列入对照 |
| seasonal | 仅在提供 `season` 时启用，循环使用最近一个完整周期。周期要有数据或业务依据 |
| mean_N | 取最近 N 期均值，在同一预测块中保持不变 |
| ses_0.2、ses_0.5、ses_0.8 | 一次指数平滑，以首项初始化，每次更新只使用当时的观测 |
| trend | 以期序为自变量做一元最小二乘拟合，再沿直线外推，留意突变和不合理负值 |
| gm11 | 对正序列一次累加，按相邻累加值均值拟合灰微分方程，再差分还原。适用于考察近指数趋势 |

按上表顺序、窗口从小到大比较相同验证期的总体 MAE，完全相等时保留排在前面的模型。某折拟合失败会列出原因并将该方法从本次选择中剔除。选定后在最后一块上与末值及可选季节基线同台检验，结果不会改变已选模型。若留出前拟合或最终重拟合失败，报告明确失败并保留已有证据，不暗换模型。

GM(1,1) 禁止非正训练数据，不擅自平移。按所读讲义第 14 页，n 个训练值的相邻前后比应落在 exp(−2/(n+1)) 和 exp(2/(n+2)) 之间。这里将越界次数记作诊断 `ratio_violations`，不强制丢弃样本。选中该法且存在越界时要复核趋势、异常点及外推合理性。拟合参数 a、b 对应原值加 a 倍背景值等于 b 的方程。指数绝对值超过 400 时停止该次计算。不会自动裁剪或取整。

## 读报告与核稿

- `details.validation` 保存各模型的评分、逐步长指标和逐折记录。`origin` 为最后可见期，`target` 为目标期，`step` 从 1 开始。`by_step` 第一个元素对应预测第 1 步。各折训练数据有重叠，不能据此推断误差独立。
- `details.test` 为最后一块的逐期预测和实测。MAE、RMSE 及平均有符号误差 bias 均与原单位一致，bias 为预测减实测的均值。`comparison` 仅比较留出 MAE 与末值法，正的 `mae_gain` 表示改善。另看 `seasonal_gain` 和 `details.warnings`。检查通过也可能比基线差。
- `details.future` 为全量重拟合的外推结果，实测栏为空。逐条 `prediction_fraction` 保留参与评分的数值，展示值取六位小数。平滑和灰色模型用 50 位十进制精度计算，分数表示计算值，精度不等同于预测准确度。
- 论文可核对 `validation_mae`、`test_mae`、`test_rmse`、`test_bias`、`last_mae`、`last_rmse`、`mae_gain`，可选季节基线的 `seasonal_mae`、`seasonal_rmse`、`seasonal_gain`，以及 `forecast_1` 至 `forecast_H`。例如给权威文本主稿“留出期 MAE 为 4.0 箱。”增加下面的契约字段，具体锚点、文件锁定与退出码见[主稿核对](solution-check.md)。

```json
{"claims":[{"metric":"test_mae","anchor":"留出期 MAE 为","places":1}]}
```

`periods` 是逐次加 1 的整数期号，`values` 等长，最多 5000 期。缺失期先核实，不能自动填零。H 为 1 至 100，验证块数 B 为 2 至 30。最初训练长度为总期数减去 (B+1)H，至少为 4。窗口数量为 1 至 10，默认 [3]。窗口和季节周期均为不小于 2 且不超过首次训练长度的整数。

## 公开数据压力测试与逐步复算

在仓库根目录执行。第二行在 macOS 或 Linux 可换成 `cp -R workbench/examples/benchmarks projects/bench/inputs/`。若已按[有向巡回示例](tour.md)准备同一练习项目，只需运行第三行。

```powershell
python -X utf8 workbench/manage.py init bench --contest practice --year 2027 --working-language zh --submission-language en --mode practice
Copy-Item -Recurse workbench/examples/benchmarks projects/bench/inputs/
python -X utf8 workbench/manage.py solution-check bench --contract inputs/benchmarks/forecast.json --report-language en
```

[输入](../../../workbench/examples/benchmarks/bls.json)为美国劳工统计局（BLS）经季节调整的美国失业率，按**月度发布顺序**编号。2019 年 1–11 月来自 [2019 年 12 月公报 Table A 的首发列](https://www.bls.gov/news.release/archives/empsit_01102020.htm)，12 月取同一公报开头的 3.5%。2020 年 1–5 月来自 [2020 年 12 月公报 Table A 的 As First Computed 列](https://www.bls.gov/news.release/archives/empsit_01082021.htm)。使用 14.7% 等首次发布值，避免将后续修订带回当时的信息集。原百分数乘 100 换算成基点（bp），1 个百分点等于 100 bp。2026-12-27 核对了上述来源及 [BLS 公有领域说明](https://www.bls.gov/opub/copyright-information.htm)。

[练习契约](../../../workbench/examples/benchmarks/forecast.json)按 8 期初始训练、两折各 3 期验证，再留出 2020 年 3–5 月。预测起点取[2 月数值实际发布时](https://www.bls.gov/news.release/archives/empsit_03062020.htm)，不能提前到 2 月末。时间段和步长为回顾性演示挑选，不能声称曾在当时发布预测，或把这里的结果当成模型一般表现。

| 与末值法比较 | 线性趋势 MAE（bp） | 末值法 MAE（bp） | 基线减模型（bp） |
| --- | ---: | ---: | ---: |
| 滚动验证 | 7.445166 | 10 | +2.554834 |
| 留出 | 738.725275 | 730 | −8.725275 |

`validation_last_gain` 与 `mae_gain` 的符号发生反转。两者均使用未舍入误差计算。对第 k 个留出期，可核对 `test_ae_k`（入选模型绝对误差）、`last_gain_k`（末值法绝对误差减入选模型绝对误差）。指定季节基线时还有 `validation_seasonal_gain`、`seasonal_gain_k`。将 k 换成从 1 起的步数，例如稿件中的第二步增益 −8.725 bp 对应 `last_gain_2`，核稿时用 ASCII 负号。单次留出中每步只有一个样本，不能据此推断置信区间。逐行证据见 `details.test` 中入选模型的 `rows`。

执行 `python -m pytest workbench/tests/test_benchmarks.py -q` 可独立重算趋势拟合与逐步误差。测试还会替换全部留出值，核对每折验证、模型选择和留出预测保持不变，同时检查最终重拟合结果随新数据更新。

## 学习范围

参考 [MathModel 算法讲义固定版本](https://github.com/zhanwen/MathModel/tree/cd5be91735ebf11d5ee52eb170e86a6d07131977/数学建模算法)，按 `ANALYSIS_ONLY` 使用。选读《时间序列模型》PDF 第 2–3、8–9 页，《回归分析》第 3 页，《灰色系统理论及其应用》第 11、14、16–17 页。采用移动平均、平滑、最小二乘与灰色预测的数学方法。相同验证日期、留出检验和未来重拟合由工作台实现。未执行外部程序。
