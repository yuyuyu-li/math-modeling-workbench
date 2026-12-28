# 有界线性规划、混合整数规划与最小费用流

先确认决策单位是否可分、资源是否共享、目标方向和基线是否可行。连续配方可用 LP，整批生产或开关决策用 MILP。给定供需、单一货物、可分流与逐弧线性成本时可用最小费用流。逐站访问再返回起点见[单车巡回](tour.md)。多车时间窗、固定启用费用、非线性折扣需另行建模。

## 跑通三个合成例子

从仓库根目录使用 PowerShell。首次练习用新项目名，避免覆盖已有文件。仅这两种新增模式需要 SciPy 1.9 或更新版，缺少时运行 `python -m pip install "scipy>=1.9"`。基础管理命令和[小规模整数枚举](solution-check.md)不依赖 SciPy。

```powershell
python -X utf8 workbench/manage.py init ops-demo --contest practice --year 2027 --working-language zh --submission-language en --mode practice
Copy-Item -Recurse workbench/examples/operations projects/ops-demo/operations
python -X utf8 workbench/manage.py solution-check ops-demo --contract operations/lp.json
python -X utf8 workbench/manage.py solution-check ops-demo --contract operations/milp.json --report-language en
python -X utf8 workbench/manage.py solution-check ops-demo --contract operations/flow.json
```

在 Bash 中将复制命令换为 `cp -R workbench/examples/operations projects/ops-demo/operations`。契约与基线路径均相对项目根目录。求解命令只向终端输出 JSON，复跑可使用已复制的文件。将报告另存至项目时用新的 UTF-8 文件名并保留输入哈希、环境和命令。在 Windows PowerShell 5.1 中避免默认 UTF-16 重定向，可用 `| Set-Content -Encoding UTF8 -Path projects/ops-demo/results/lp-001.json`，先确认目标文件不存在。

| 自建契约 | 基线目标 / USD | 候选目标 / USD | 独立下界、上界 / USD | 验收 |
| --- | ---: | ---: | --- | --- |
| [LP](../../../workbench/examples/operations/lp.json) | 10 | 11.5 | 11.5，11.5 | 模型内已证最优 |
| [MILP](../../../workbench/examples/operations/milp.json) | 10 | 11 | 11，11.5 | 可行，独立界未闭合 |
| [最小费用流](../../../workbench/examples/operations/flow.json) | 40 | 30 | 30，30 | 模型内已证最优 |

前两例为同一组资源的生产收益最大化。标准品 x、高档品 y 的收益为 3x + 2y，工时和库存分别限制 2x + y ≤ 7、x + y ≤ 4.5。[原计划](../../../workbench/examples/operations/production-base.json)各生产 2 单位。两约束相加给出 11.5 的上界，可分时 x = 2.5、y = 2 取到。若只有标准品须按整批生产，LP 计划不可用。此时 x = 2、y = 2.5 与 x = 3、y = 1 都能取得 11，测试应比较可行性与目标。独立证明还可按 x ≤ 2 和 x ≥ 3 分别用库存与工时消去 y，两个分支均至多 11。报告中的通用独立界没有执行这一步，仍保留 0.5 的间隙。

第三例须从工厂向门店送 8 吨。[全量直送](../../../workbench/examples/operations/flow-base.json)每吨 5 美元。经转运站每吨共 3 美元，进站与出站容量分别为 6、5 吨。守恒要求两段流量相同，最多转运 5 吨。剩余 3 吨直送，总成本 30 美元。检查 `details.plans` 的每个节点余额和每条弧的容量违规，不将中转流量重复计作最终送达量。

## 契约和验收口径

- `kind=linear` 逐变量声明有限闭区间 `bounds`、完整线性目标 `objective`、方向 `direction`（min 或 max）及整数变量名数组 `integer_variables`。空数组为 LP。二元变量需声明整数且界为 [0,1]。约束 `constraints` 的 ID 唯一，支持 `<=`、`>=`、`=`，缺省系数为零。
- `kind=min_cost_flow` 固定最小化。节点 `balances` 为流出减流入，供给为正、需求为负，合计为零。每条有向弧有唯一 ID、首尾节点、非负容量和单位成本，允许平行弧，流量连续。请把逐弧成本折算到同一货币与流量单位。
- 两模式均要求 `baseline` 文件逐项给出变量或弧流量，支持 `path` 与 `sha256` 冻结。每次调用 SciPy 的 `time_limit` 默认 10 秒，可设 0.001 至 300 秒。MILP 会先解连续松弛，再解整数模型，两次各有该预算。可附加非负 32 位整数 `node_limit` 限制分支节点。当前使用稠密矩阵，变量数乘以行数（至少按一行）上限为 1,000,000。大模型需换稀疏实现。
- `details.solver` 给出 [SciPy LP](https://docs.scipy.org/doc/scipy/reference/optimize.linprog-highs.html) 或 [MILP](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html) 状态、时间、版本、原始点、目标。可用时另列整数求解器自报界 `reported_bound` 和自报相对间隙。状态 0 仅表示求解器报告最优，状态 1 要看停止原因和是否有可行点。不可行、无界、求解失败或没有可用点时退出 1。业务上判断无解仍需单独证明与排查模型。
- `details.candidate` 是交付点。整数坐标距整数不超过 1e-7 才投影，原始基线不投影。按输入精度对交付点复算所有变量界、约束、节点守恒和成本。量纲各异的绝对容差都为 1e-7，请先选择合适的单位。等式报绝对残差，不等式报正部违反量。仅容差内可行的点标为 `exact_feasible=false`，不参与精确界或增益。只有双方精确可行时才计算方向校正的 `gain`，正值表示候选更好。
- `details.certificate` 单独记录有理数形式的验证界。把最大化目标取负后统一最小化，对每行左端减右端乘以对应乘子并加至目标。小于等于行用非负乘子，大于等于行用非正乘子，等式乘子不限。这样在任一可行点，新目标均不超过原最小化目标。乘子从松弛解的边际量取得并校正符号，松弛求解未成功时全取零。对每个变量分别选使新目标最小的区间端点，以分数精确求和得到有效下界。最后换回原方向。另一侧界来自最佳精确可行点，可能是基线。`gap` 为上界减下界。六位显示值可能掩盖非零差异。
- 只有候选精确可行且达到独立界时，`optimality=OPTIMAL_IN_MODEL` 才提供 `optimum`。限时有解可为 `FEASIBLE_ONLY`，仅容差可行为 `WITHIN_TOLERANCE_ONLY`。验收只覆盖输入模型。另查遗漏条件、单位和原始数据。沿用[主稿锚点核对](solution-check.md)绑定 `candidate`、`baseline`、`gain`、`lower_bound`、`upper_bound`、`gap` 或有证据的 `optimum`，不可把候选目标绑定到“最优值”字样。
