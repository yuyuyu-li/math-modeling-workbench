# 中英文共用证据与主稿

## 一份结果，两种表达

`project.json` 分开记录 working、submission 与 enabled 语言。两种语言的目录是可用能力，不代表已经写完双语论文。选定一个权威主稿与其源格式；另一语言从它和同一证据账本派生。跨语言改动模型、数据或数值时，回到计算源处理，再更新两份表达，禁止两边独立手工调数。

`results/claims.json` 的每条结果记录 `id`、`value`、`unit`、`scope`、`source`、`source_sha256`、`verification`。value 保持语言无关的 JSON 数值或规范十进制字符串，不采用本地千分位/小数逗号。可另记录 baseline、denominator、uncertainty、command、seed 和参数。`source` 是本项目实际输出文件，不是引用别人结果后冒充本机计算；verification 反映实际验证状态。

`references/terms.csv` 用 `id,symbol,zh,en,unit` 对齐术语，区别 SOC 的物理定义、预测值/实测值、可行/最优、误差/不确定性等；不从英文模型名称臆测数学含义。

对 JSON 输出可加 `source_key`（逐级键名列表），检查器会将登记的标量与源字段比较。旧结果导入标为 PROVIDED，不能因登记和哈希匹配改成 VERIFIED。已知跨文件等价关系可在 project.json 的 consistency_checks 中声明两侧 JSON 字段和有依据的绝对容差；例如最终汇总与旧独立校验不一致时，先核对是否同一版本/口径，不以宽松容差掩盖差异。

## 翻译版本绑定

`paper/translations.json` 的 artifacts 每项记录：

```json
{
  "source_language": "en", "source_path": "paper/en/main.tex", "source_sha256": "actual-file-hash",
  "target_language": "zh", "target_path": "paper/zh/companion.tex", "target_sha256": "actual-file-hash",
  "result_contract_sha256": "actual-claims-json-hash", "result_ids": ["q1.cost"],
  "review_status": "HUMAN_REVIEW_PENDING"
}
```

这是字段示意，不能复制示例哈希冒充记录。source 是当前权威主稿；若需从工作语言草稿反向整合，应先修订权威稿再生成对应伴读稿。两侧文件、结果账本任一变化，该绑定过期，必须重新核对。不得仅更新哈希就声称译文正确。HUMAN_REVIEWED 需要真实人工语义核对，不由脚本设置。

## 双语检查与失效

- 对照结论范围、日期、样本、阈值、正负、概率、单位、公式条件和比较分母；百分数与百分点严格分开。
- 对 LaTeX 做纯语言润色或翻译时，默认保持数学环境、引用键、`\label` 和 `\ref`/`\eqref` 的标识及模板宏语义；可按目标语言改显示题注、字体和明确的语言设置。通过源文件差异与实际编译检查识别意外改动，不能仅凭文字更顺或编译成功认定公式和引用正确。若任务本来包含公式或结构修正，在已有授权范围内单独记录这些改动及其双语影响，不把原本的润色扩大成隐式改模型。
- 中文说“数值实验中最好”不能变成 English “globally optimal”；英文的 may/under tested scenarios 不能在中文中消失；相关不是因果。
- 中文图与英文图复用同一数据和绘图函数，语言字典只改标签/题注；重新导出后检查中文字体与英文长标签溢出。
- 翻译或排版变化至少使相应语言/格式的渲染检查失效；事实变化使两种语言及其下游检查失效。无事实变化不为翻译重跑大规模数值计算。
- 中文摘要按对应国赛规范；英文 Summary Sheet 按对应美赛规范。伴读稿仍须明确非提交稿，不能把两种摘要叠加到有限页数中。
- 在 `check` 中未注册、过期、待人工校对的双语版本保持 PENDING/FAIL；没有翻译需求时，这个状态不阻止单语科研工作，但不能据此宣称双语交付已完成。
