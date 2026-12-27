# 一周期库存决策、配对仿真与敏感性

练习一家快闪店的备货问题。开门前只能下一次订单，闭店后多余品报损，当日缺货无法补救。管理者先问“哪个订货量能把期望损失降到最低”，再问“缺货代价或服务偏好变了，是否还选它”。[自建输入](../../../workbench/examples/scenarios/inventory.json)中的需求、概率和单价均为练习假设。真实应用需要单独估计需求，注意缺货时销量会截断真实需求。

## 跑一次

在仓库根目录用新项目 ID 初始化。Windows PowerShell 可直接运行，macOS 或 Linux 将第二行换成 `cp workbench/examples/scenarios/inventory.json projects/stock/inputs/`。已有项目只需将输入放在未占用的文件名下，替换最后一行的项目 ID 和相对路径。

```powershell
python -X utf8 workbench/manage.py init stock --contest practice --year 2027 --working-language zh --submission-language en --mode practice
Copy-Item workbench/examples/scenarios/inventory.json projects/stock/inputs/
python -X utf8 workbench/manage.py scenario-check stock --spec inputs/inventory.json
```

复跑用最后一行。模块只用标准库。独立复核可运行 `python -m pytest workbench/tests/test_scenarios.py -q`，测试逐次重放配对需求、直接枚举成本，覆盖并列解、确定性需求及稀有事件。

## 输入与范围

所有字段必填，不接受未知字段、布尔值或数字字符串。数组上限 128 项，除概率外均严格递增。单价、权重和概率保留至多 9 位小数。

| 字段 | 含义 |
| --- | --- |
| `demand`、`probabilities` | 至少一个整数需求量，逐项对应正概率，概率之和严格等于 1 |
| `orders`、`baseline` | 至少两种整数订货量，包含预先指定的基线。需求和订货量均在 0 到 1,000,000 件之间 |
| `holding_cost`、`shortage_cost` | 每件余货损失 h 与每件缺货损失 s，单位相同，本例为 USD/件，均大于 0 且不超过 1,000,000 |
| `shortage_costs` | 至少两种缺货罚金，含原始 s，范围同上 |
| `cost_weights` | 至少两种成本偏好权重，范围 [0, 1] |
| `seed`、`trials` | 整数种子 0 到 2³²−1，预先固定的独立需求抽样次数 2 到 1,000,000 |

## 独立计算与论文解读

1. **精确枚举。** 订 q 件，需求 D，损失为 h·max(q−D, 0) + s·max(D−q, 0)。按给定概率直接求和，并用期望销售量 E[min(q,D)] 复验余货与缺货守恒。基线 100 件的期望损失是每周期 41 USD，订 120 件为 31 USD，期望节省 10 USD。仅在给定分布和候选集内最优。`best_orders` 保留所有并列，`best_order` 取其中最小值。比较用有理数，JSON 里的非整数结果按浮点展示。
2. **配对复核。** 每次独立抽取一个需求，所有方案共用。以“基线损失减当前损失”为节省，按样本差计算均值与标准误。种子 2027，20,000 次抽样，120 件方案模拟节省 9.605 USD，配对标准误约 0.323 USD。对 m 个方案同时给出至少 95% 置信区间，按 Hoeffding 不等式和并集界，半宽为 R·√(ln(2m/0.05)/(2n))。R 取该方案在**全部可能需求**下节省的极差，n 是抽样数。本例区间约 [8.454, 10.756] USD。区间只量化设定分布下的模拟误差，不能涵盖需求估计偏差。检查 `demand_counts` 及 `warnings`，即使状态为 `CHECKS_PASS`，也可能有未抽中的需求点或区间未覆盖解析值。保留异常结果并检查假设，避免换种子挑结果。
3. **单参数扰动。** 固定需求分布与 h。s 取 1、2、4、8、12 时，最优订货量分别为 100、100、120、120、140 件。`sensitivity[].nominal_order_regret` 比较继续订 120 件和各情景重选的期望损失，额外支出依次为 8、2、0、0、6 USD。未模拟不同参数的相关变动。
4. **多目标决策。** 同时最小化期望损失与缺货概率 P(D>q)，后者描述发生频率，区别于缺货件数。用于成本的缺货罚金已包含部分服务代价，另加服务权重必须说明管理依据。两指标在全部候选方案内分别做 min-max 归一化，常数列记 0。从非支配集 `pareto_orders` 中按 w·成本分数 + (1−w)·缺货分数取最小并保留并列。120 件的缺货率为 10%，140 件为 0，但期望损失增加 10 USD。成本权重从 0.5 升至 0.75 时选择从 140 件切换到 120 件。权重是情景设定，更换候选集也可能改变排序。完整前沿与指定权重下的优选应分开报告。

若允许多期补货、存在起订费、保质期或历史需求依赖，需另建状态转移和成本模型。实测比较应在决策前冻结候选方案、基线和可用信息，再到新时间段验证。
