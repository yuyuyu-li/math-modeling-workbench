# 从分问计划核对到论文中的数字

## 先用自建案例练习

在工作台根目录执行。完整练习用 Matplotlib 导出图和 PDF，用 pdfplumber 读取实际 PDF，依赖见[安装清单](../../../workbench/requirements-optional.txt)。`practice` 会创建 `projects/shop/`，无需先初始化。若该 ID 被其他项目占用，请换一个新 ID。

```powershell
python -X utf8 workbench/manage.py practice shop
python -X utf8 workbench/manage.py plan-check shop
python -X utf8 workbench/manage.py evidence-check shop --ledger workflow_control/v1/evidence-ledger.json
python -X utf8 workbench/manage.py pdf-check shop --ai-tool Codex
python -X utf8 workbench/manage.py check shop
```

首行完成库存练习，后四行用于分别复核。以下路径均相对 `projects/shop/`。

| 在哪里查看 | 复核要点 |
| --- | --- |
| `inputs/raw/inventory.json` 和 `workflow_control/plan.json` | [两问计划](planning.md)使用自建需求分布和假定的决策时点 |
| `results/v1/` 下的 `inventory.json`、`claims.json` 和 `policies.csv` | 100 件基线的期望损失为 41 USD。120 件为 31 USD，节省 10 USD。等权服务方案订 140 件，期望损失为 41 USD。参见[模型与配对仿真](scenarios.md) |
| `figures/en/v1/policies.svg`、`paper/en/v1/inventory.md` 和 `submission/v1/0000000.pdf` | 5 个指标各查摘要和结论，在主稿与 PDF 共定位 20 处。解答 3 页，第 4 页为练习 AI 说明 |
| `workflow_control/v1/` 下的 `run.json` 和 `evidence-ledger.json` | 前者记录计算与核对位置，后者固定文件哈希 |

练习使用虚拟队号和自写摘要页，AI 说明也提示缺少完整交互记录。即使数值核对通过，项目级 `check` 仍可显示 `PENDING`。练习文件不能直接参赛。比赛材料、队号、回执和含身份信息的检查报告留在私有目录，勿提交到公开仓库。

## 用于自己的项目

以下使用另一个已登记项目 `my-stock`，示例中的计算输出沿用上表的文件名。命令参数中的文件路径相对该项目根目录。练习入口已自动登记结果，无需对 `shop` 重复登记。

### 1. 求解前核对计划，求解后登记结果

```powershell
python -X utf8 workbench/manage.py plan-check my-stock --plan workflow_control/plan.json
```

检查每问的输入来源、清洗方式、基线、候选路线、验证方法和决策时点。通过后自行求解并保存原始输出。计划检查只验证所声明的时间顺序和文件版本等条件，仍需核查原始数据的可得性、实际切分和预处理是否引入未来信息。

按每问 `metrics` 的 ID 逐项登记 JSON 标量。下例登记 `best_cost`。嵌套键逐级重复 `--key`，数组索引从 0 开始。登记状态为 `PROVIDED`，需独立复算后再判断结果是否可信。

```powershell
python -X utf8 workbench/manage.py result-add my-stock --result-id best_cost --source results/v1/inventory.json --key best_cost --unit USD --scope "Expected loss per synthetic day"
```

### 2. 写明论文中的核对位置

在 `project.json` 确认 `paths.result_contract` 指向实际登记表，`manuscript.authoritative_source` 指向 UTF-8 主稿。尚未导出时将 `deliverables.solution` 留为 `null`，只核对主稿中的文字。指定 PDF 后还会核对提取的逐页文字，需重新冻结。可参考[无 PDF 的手写测试样例](../../../workbench/tests/test_evidence.py)。

参照练习生成的 `workflow_control/v1/run.json` 编写核对规格。

- `schema_version` 填 1。`plan` 指向分问计划，`command` 写实际命令，`code` 列出实际代码文件的路径。`environment` 和 `parameters` 是非空对象，记录软件版本与参数。`seed` 为整数，无随机性可填 `null`。
- `table` 指向有表头的 CSV，`figure` 指向 SVG 或 PNG。主稿用 Markdown 图片链接引用该图，链接相对主稿所在目录。通用检查核对链接、格式特征和版本，图中的数值、坐标轴、单位和可读性需另行复核。
- `claims` 的键与计划中所有指标 ID 一一对应。下例是其中 `claims.best_cost` 的值。`row` 从 CSV 首条数据行 1 开始，按 `column` 取未舍入值与来源比较。`places` 为论文显示小数位数，范围 0 到 12，恰好一半时向远离零方向舍入。

```json
{
  "places": 2,
  "row": 4,
  "column": "expected_loss_usd",
  "summary": {"anchor": "Expected loss is", "page": 1},
  "conclusion": {"anchor": "Daily loss averages", "page": 3}
}
```

每个 `anchor` 要唯一，后接空格、数字、空格和登记单位，如 `Expected loss is 31.00 USD`。大小写要一致，允许断行。`page` 按 PDF 物理页序从 1 开始，无 PDF 时仍填写计划页码。主稿按全文定位，需人工确认语境和实际章节。

### 3. 冻结后复查

登记全部指标、核对原件后运行以下两行。冻结会先检查，再向新文件写入 `schema_version`、规格路径 `spec` 和各文件实际字节的 `sha256`。检查不会执行规格中记录的代码。省略 `--ledger` 时优先读 `paths.evidence_ledger`，否则读 `workflow_control/evidence-ledger.json`。

```powershell
python -X utf8 workbench/manage.py evidence-freeze my-stock --spec workflow_control/v1/run.json --output workflow_control/v1/evidence-ledger.json
python -X utf8 workbench/manage.py evidence-check my-stock --ledger workflow_control/v1/evidence-ledger.json
```

退出 1 时查 `issues`。遇到 `STALE_SPEC`、`STALE_INPUT` 或 `STALE_ARTIFACT`，先查种子、输入、代码或产物变化，再复算受影响部分并另存新版本。遇到 `TABLE_VALUE` 查行列，`ANCHOR_COUNT` 或 `VALUE_OR_UNIT` 查指标、段落和页码，`FIGURE_LINK` 查主稿相对路径。退出 2 时检查参数、路径、文件结构及输出重名。通过只表示所选数值和版本相符。

## 2027 美赛 PDF 预检

实际导出后运行开头的 `pdf-check`，替换为自己的项目 ID 和真实工具名。仅支持 `mcm-icm-2027`，提交语言及权威主稿均为英语。在 `deliverables` 填单个 `solution` PDF 的路径和字符串 `control_number`。使用 AI 时填 `ai_used` 为 `yes` 和实际 `ai_report_start`，可重复 `--ai-tool` 核对文中、文献与末尾报告的工具名。确实未用则填 `no`，起始页为 `null` 并省略工具名。

查看 `errors`、`warnings` 和 `manual_review_required`，按[美赛规则与预检说明](../../mcm-icm-preparation/SKILL.md)逐页核对。机器通过仍保留 `full_compliance=NOT_VERIFIED`。当届题面、规则更新、数学与来源、匿名性、真实 AI 记录和平台回执都需另行确认。
