# 从审题到可核对的分问计划

通过[选题与路线比较](../../../.agents/skills/math-modeling-contest-route-selection/SKILL.md)确定题目后，将分问链落到项目的 `workflow_control/plan.json`。先明确“谁在什么时点用哪些信息做什么决策”，再确定指标、路线与退路。以下练习使用[自建需求分布](../../../workbench/examples/scenarios/inventory.json)和[两问计划](../../../workbench/examples/scenarios/plan.json)。日期仅用于演示业务先后。

## 跑通计划

在工作台根目录执行一次以下 PowerShell 命令。示例用新项目名，避免把练习复制到已有比赛项目。

```powershell
python -X utf8 workbench/manage.py init plan-demo --contest practice --year 2027 --working-language zh --submission-language en --mode practice
Copy-Item workbench/examples/scenarios/inventory.json projects/plan-demo/inputs/raw/inventory.json
Copy-Item workbench/examples/scenarios/plan.json projects/plan-demo/workflow_control/plan.json
python -X utf8 workbench/manage.py plan-check plan-demo --plan workflow_control/plan.json
python -X utf8 workbench/manage.py scenario-check plan-demo --spec inputs/raw/inventory.json
```

Bash 中将 `Copy-Item` 换为 `cp`。计划核对通过后，再按[配对仿真与决策](scenarios.md)检查实际结果。更换数据前保留原件和旧版计划，在新版本上重新识别单位、时点和假设。

| 分问 | 基线和改动 | 先看什么证据 | 哪种结果会改变建议 |
| --- | --- | --- | --- |
| Q1 选订量 | 固定 100 件，对比所有订单档位 | 分布加权的损失要与库存恒等式一致，再看配对区间 | 复算冲突时暂停。抽样偏差大时保留警告，检查抽样方法 |
| Q2 权衡服务 | 沿用 Q1 的最低成本方案，对比成本与风险各 50% 的选择 | 先排除受支配方案，再检查罚金和权重扰动 | 若排名翻转，按偏好报告不同决策及代价，保留并列 |

## 替换为自己的问题

1. `inputs` 每项声明唯一 `id`、项目相对 `path`、来源 `source`、清洗政策 `cleaning`、最早可用时间 `available_at` 和 `sha256`。原始材料只读，清洗后另存，保留脚本和剔除记录。混有未来真值的文件先按决策可见范围切分。训练期决定插补、标准化和筛选规则，测试期不可回流。
2. 默认 `hash_mode` 为 `bytes`。在 PowerShell 用 `(Get-FileHash -Algorithm SHA256 projects/plan-demo/inputs/raw/inventory.json).Hash` 读取原始字节摘要。示例显式使用 `utf8-lf`，仅将 UTF-8 文件的 CRLF 视为 LF 以适应 Windows 检出。报告顶层 `sha256` 始终记录实际字节，含计划本身。对照时应区分两种口径。
3. 可选 `required_fields` 检查 UTF-8 JSON 顶层对象的键或带表头的 UTF-8 CSV 列。CSV 还核对列名重复、行宽和空表。缺值、重复样本、概率和、量纲及异常业务值另交领域检查。文件哈希变化先查来源和影响范围，避免自动刷新摘要掩盖变更。
4. `tasks` 按执行次序列出。每问使用唯一 `id`，声明 `question`、`constraints`、`inputs` 及 `depends_on`。后两项是 ID 数组，至少有一项非空。依赖必须排在当前问之前。时间均用带 UTC 偏移的 ISO 8601 格式。数据最早可用时间、依赖问决策时间均不得晚于本问 `decision_at`。
5. `baseline` 与 `candidate` 在同一批样本、决策空间、预测步长和单位上比较。用 `rationale` 解释为什么另一条路线不足，`validation` 写出能推翻选择的检验，`fallback.trigger` 与 `fallback.action` 指明何时切换、切到什么方案。`metrics` 用全局唯一的结果 ID 列出各问要向论文交付的数值，复用前问结果时引用依赖关系。

## 读报告与续做

- 退出 0 时每问为 `PLANNED`，表示声明的计划和版本检查通过。仍须人工核对题意、来源授权、清洗质量、实际信息可得性和备选模型是否合理。检查器不执行清洗或求解。
- 退出 1 看 `issues`。例如 `FUTURE_INPUT` 指向信息晚于决策的任务，`STALE_INPUT` 给出文件和新旧哈希，`TASK_ORDER` 表示依赖顺序错误或成环。先修最早失败的输入或任务，再重验被它阻断的后续各问。
- 退出 2 检查 JSON 结构、重复 ID、缺少的字段或越界路径。原计划、登记表和历史结果不会被命令改写。变化后重新核对[模型验证协议](../../../.agents/skills/math-modeling/references/模型验证协议.md)，并复算受影响的论文数字。
