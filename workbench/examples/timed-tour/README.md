# 16 站配送练习 · 限时搜索和断点恢复

一辆车从 Hub 出发，各访问 S01 至 S15 一次并返回。每段时间固定，去程与回程可不同。目标是最短总行车时间。第一次只允许展开 10 个搜索节点，此时能向调度员承诺什么？再给一次搜索预算，能否缩小上下界并验证路线？

[模型契约](tour.json)和[分钟矩阵](roads.json)都是自建练习材料。按 Hub、S01、…、S15 的行列顺序，取 Python `random.Random(2027)`，对角填 0，其他位置依次调用 `randint(1, 90)`。求解读取已保存的矩阵，无需随机生成。这里没有真实地点、容量限制、时间窗或随时间变化的路况。

## 在仓库根目录运行

只需要 Python 标准库。第一次选择未占用的练习 ID，以下用 `fleet`。先创建项目并复制输入。Linux 与 macOS 将第二行换成 `cp -R workbench/examples/timed-tour projects/fleet/inputs/`。

```powershell
python -X utf8 workbench/manage.py init fleet --contest practice --year 2027 --mode practice
Copy-Item -Recurse workbench/examples/timed-tour projects/fleet/inputs/
python -X utf8 workbench/manage.py solution-check fleet --contract inputs/timed-tour/tour.json
python -X utf8 workbench/manage.py tour-run fleet --contract inputs/timed-tour/tour.json --nodes 10
python -X utf8 workbench/manage.py tour-run fleet --contract inputs/timed-tour/tour.json --status
```

查看 `metrics` 和 `last_slice.stop`。登记的节点数是已拆分的前缀个数，同路线的站点数无关。继续同一版并做独立复核。

```powershell
python -X utf8 workbench/manage.py tour-run fleet --contract inputs/timed-tour/tour.json --seconds 5
python -X utf8 workbench/manage.py tour-run fleet --contract inputs/timed-tour/tour.json --verify
```

| 步骤 | 下界（分钟） | 可行路线（分钟） | 允许的结论 |
| --- | ---: | ---: | --- |
| 原有 `solution-check` | 147 | 209 | 最近邻与局部改良同价，最优性未证 |
| 第一段 10 个节点 | 156 | 209 | 最短用时位于 156 至 209 分钟之间 |
| 再展开 100 个节点 | 164 | 164 | 给定模型的最小值为 164 分钟，较最近邻节省 45 分钟 |
| `--verify` | 164 | 164 | 按原矩阵复算路线与分区界，另用子集动态规划确认最优值 |

最短路线之一为 Hub → S04 → S06 → S14 → S02 → S15 → S11 → S12 → S13 → S05 → S01 → S09 → S08 → S07 → S03 → S10 → Hub。若时间预算先耗尽，重复同一条 `--seconds` 命令。续跑不会重复已经拆分的 10 个节点。

## 用于自己的练习

沿用[单车巡回输入规范](../../../skills/modeling-workbench/references/tour.md)。支持 3 至 25 站，须提供完整、非负、对角为零的固定成本矩阵。候选路线可选，须包含返程，错漏、重复或未知点将阻止运行。禁行边不能用零代替。更大实例仍可用 `solution-check` 复算与检查启发式方案。

- `--seconds` 为单次分支搜索的秒数，默认 5。使用单调时钟，在完整节点之间检查预算。启动、载入与复算旧状态、最终验证和落盘另计。整条命令的用时可能略长，给比赛交付预留余量。`--nodes` 可同时限制本次展开次数，先到的限制生效。
- `TIME_LIMIT`、`NODE_LIMIT` 或 `IN_PROGRESS` 允许续跑。`PARTITION_LIMIT` 表示达到本工具的本地证书容量边界（最多 50,000 个分区），请保留现有界，改用适合更大问题的方法。只有 `status=OPTIMAL_IN_MODEL` 才提供 `metrics.optimum`。`FEASIBLE` 时报告 `best`、`lower_bound` 和绝对间隙 `bound_width`。退出码 0 包括正常返回的可行解，错误输入或损坏状态返回 2。
- 默认检查点为 `projects/fleet/results/tour-v1.json`。开始搜索前先保存可行路线，在完整节点间约每 2 秒保存一次，正常结束另存当前进度。中途断电或 Ctrl+C 后，从最近一次完整写入继续。同一版本只运行一个写入进程。`--status` 和 `--verify` 只读，已闭合的版本不再重写。
- `--run v2` 另开一版。每个版本绑定模型契约、成本矩阵、可选候选和求解代码的文件摘要。更改输入或算法后，旧版拒绝续跑。需复验旧版时，请使用原来版本的代码和输入。文件摘要只能发现版本变化，资料来源与业务约束仍需另核。
- `--verify` 对每一分区独立重算下界，按原始站名检查路线与总价。至多 16 站时另跑 Held–Karp 动态规划，可能增加时间和内存。未闭合时只核实动态规划最优值是否在界内，保留原检查点的状态。17 至 25 站显示 `held_karp=SIZE_LIMIT`。

## 下界为什么成立

固定起点和访问前缀后，剩余路径必须从当前点出发，经过所有未访站并返回起点。先按[行列势方法](../../../skills/modeling-workbench/references/tour.md)给每条弧的成本减去对应的行势和列势。每条完整路线恰好使用每行每列一次，故所有巡回都扣除了同一个常数。

在剩余可用弧中，逐行取最小值相加，逐列也如此。两者分别是剩余成本的下界，取较大者，再加上前缀的已付成本和扣除的常数。剔除自环与提前返回起点的弧。算法优先拆分下界最小的前缀，每次保留所有合法的下一站分支。所有分区下界的最小值就是全局下界。

检查点用 `prefixes` 保存每个前缀，起点索引为 0，其余站名排序编号，每站用两位十六进制表示。长度为 k 的前缀覆盖 (n−k)! 条路线。重载时检查前缀合法性、互不包含、覆盖总数等于 (n−1)!，再重算各分区界。本例最终 855 个分区覆盖 1,307,674,368,000 条排列，实际拆分 110 次。全过程按共同分母缩放至整数，判断界相等时不使用显示舍入。

## 登记结果与回归

确认 `--verify` 成功后，以下命令将闭合值登记为 `PROVIDED`，留给论文证据流程复核。`tour-run` 的 `paper=NOT_CHECKED` 提醒尚未核对稿件。若运行中途只登记可行成本，应使用 `best` 并写清适用范围，续跑导致文件变化后必须重新审查登记。

```powershell
python -X utf8 workbench/manage.py result-add fleet --result-id route_minutes --source results/tour-v1.json --key result --key metrics --key optimum --unit min --scope "16 stops, fixed directed costs"
python -m pytest workbench/tests/test_timed_tour.py -q
```

[自动测试](../../tests/test_timed_tour.py)覆盖真实命令入口、对称与非对称小例全排列、证书缺块或重叠、伪造界、超时与中断、原子写入失败和旧版本保护。
