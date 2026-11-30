# 实验输出比较 / Experiment evidence checking

用于已有真实实验输出后，检查候选能否在相同口径下作为改进保留。国赛、美赛使用同一比较器；报告语言只改解释文字，不改数值、单位或决策。此工具不运行求解器，也不自动搜索参数、修改代码、回退文件、翻译主稿或提交论文。

## 使用已有输出

从工作区或项目子目录都可以用共用工具的绝对路径：

```powershell
python <工作区绝对路径>/workbench/manage.py experiment-check <项目ID> --contract workflow_control/experiments.json
python <工作区绝对路径>/workbench/manage.py experiment-check <项目ID> --contract workflow_control/experiments.json --report-language en
```

契约路径相对目标项目，不能越出项目。默认报告语言来自 `project.json` 的 working，独立于 submission。美赛的中文工作报告不改变英文提交要求。命令只读，不创建契约和实验结果；缺少实际输出时先按建模/编程入口执行已授权的计算，不能填示例数值冒充实测。

由编程阶段根据真实输入和运行元数据组织这些文件，不要求用户逐项手填。新实验开始前先确定指标、单位、约束、输入、评估器、划分、重复和改进阈值，运行后登记真实输出版本；不能看完结果再改比较规则迎合候选。历史输出若缺执行时版本记录，保留缺口，不能拿当前文件的哈希倒填成当时的运行来源。

## 契约字段

`schema_version=1`，主要字段如下。以下仅说明格式，不是已完成的运行记录。

| 字段 | 含义 |
|---|---|
| `metric` | `name`、`unit`、`direction`（`min`或`max`）；所有重复运行必须一致 |
| `evaluation_mode`、`selection_split` | 统计任务用 `holdout` / `validation`；固定优化基准用 `fixed_benchmark` / `benchmark`。最终 `test` 不参与候选选择 |
| `evaluator` | 实际评估程序的项目相对路径 `path` 和真实 `sha256` |
| `inputs` | 固定输入的文件引用列表；版本字段与 evaluator 相同，不允许重复同一文件 |
| `repetitions` | 正整数；基线和每个候选必须有这么多份不同输出，完成的配对运行须用同一组种子 |
| `minimum_improvement` | 可选，和主指标同单位、非负，默认0；同时要求严格改善，平局不替换 |
| `constraints` | 可为空；每项 `id, unit, operator, limit`，operator 为 `eq/le/ge`；每次完成运行均需通过 |
| `baseline` | `id` 和 `outputs`：真实输出文件引用列表 |
| `trials` | 有顺序的候选列表，每项 `id, hypothesis, outputs`；与此前保留的结果比较，不只挑最佳随机种子 |

文件引用格式为 `{"path":"results/<真实输出文件>.json","sha256":"<该文件实际SHA-256>"}`。使用实际数据和哈希，不能原样复制尖括号示意。基线和候选 ID 不重复；文件路径不同也不证明实验独立，仍需真实运行记录。

每份输出 JSON 包含：

- `status`：`completed`、`failed` 或 `timeout`。失败记录仍要绑定文件版本；不会把其中的指标当成功结果。
- 成功时还需 `split`、`seed`（整数或字符串）、`metric`（`name,unit,value`）、`constraints`、`provenance`。
- `constraints` 按约束 ID 索引，值为 `{"value":实际值,"unit":"约定单位"}`。无约束时可为空对象。
- `provenance.evaluator_sha256` 和 `provenance.inputs` 记录运行报告的评估器哈希与输入路径—哈希映射，必须与固定文件一致。它们是运行方自报，核对相符不证明代码确实执行。

确定性运行可用种子标识 `"deterministic"` 且 repetitions 为1。随机任务应依据波动和资源设计重复次数，不能把“种子不同”说成已经证明统计独立。时间、成本等预算可作为带单位的约束登记；检查器不独立计时，也不检查外部计算资源。

## 如何解释结果

`CHECKS_PASS` 表示提供的材料满足本工具的版本和比较约定。可行基线建立后，候选依次得到：

- `RETAIN`：完成、配对、约束通过，均值达到约定改进阈值。
- `REJECT_CONSTRAINT`：指标再好也不能抵消约束违反。
- `REJECT_NO_IMPROVEMENT`：未严格改善或未达到约定阈值。
- `FAILED`：有失败/超时输出，不进入指标比较；失败记录继续保留。
- `NOT_COMPARABLE`：缺字段、版本/单位/口径/种子不一致等，不能排序；报告状态为 FAIL。

报告提供均值、最小值和最大值，不伪造置信区间或显著性检验。原结果为零或负数仍可比较；布尔值、NaN 和无穷数不是有效指标。过期的评估器/输入直接拒绝，过期候选输出标为不可比较。只读命令不接受“回滚整个目录”的指令，不会触碰用户并行编辑。

均值、改进量和阈值的决策使用精确有理数，避免大幅正负数抵消、无限循环小数和重复舍入改变排序。`mean_exact`、`improvement_exact`、`retained_mean_exact` 的分子/分母保留精确值；普通小数字段仅用于展示，按28位有效数字显示，不能把显示值重新读回后作判断。

读取结果时，用同一份字节核对哈希和解析JSON；结束前再核契约、评估器、输入和已读输出的版本。如果检查过程中发现文件变化，报告FAIL并清空当前保留项，原先的临时判断仅放在`snapshot_decision`作追溯。用户的并行编辑保留，不回滚、不覆盖。报告绑定本次实际读取的契约哈希；这只是截至复核时的文件状态，不保证未来文件不再变化。

同一路径在不同角色中出现时，先前的版本绑定不能被后来引用覆盖。观察到同路径多版本冲突时拒绝比较；如果已开始比较，则清空保留项。配置初读阶段已冲突会直接退出2，不产生候选推荐。

退出0也可能所有候选都被拒绝：这是如实比较，不代表目标完成。契约无法读取或配置非法时退出2；具体实验证据错误报告 FAIL 并退出1。`verification=PROVIDED_OUTPUTS_ONLY` 始终保留。未验证数学正确性、分组/时序泄漏、统计显著性、独立复算、译文语义、赛事合规或获奖；需按核心主张另行检查。

## 两种语言的结果使用

只有本项目真实输出和证据满足生产要求后，才用既有 `result-add` 把选定指标登记到共用结果账本；登记仍标 PROVIDED。论文两种语言引用同一结果 ID、单位、数据划分和适用范围。英文的 “best mean on this validation set” 不得扩张成 “globally optimal”；中文也不能省略验证集范围。输出排序变化后，复核相关主稿、伴读稿和图表的版本绑定，不自动改稿。

English: this is a read-only audit of provided outputs. Use paired repetitions, frozen inputs and evaluator, matching units, and feasibility before metric improvement. A retained candidate is the best observed candidate under this contract, not a proof of global optimality or contest readiness. Both languages share the same result identifiers and evidence.
