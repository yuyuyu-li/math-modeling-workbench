# 2027 升级验收记录

分支 `upgrade/2027-evidence` 基于 `56f3eec4621b7102f161822f3a273f9f6e51eda9`。每阶段提交包含本文件的续做条目。用 `git log --oneline -- workbench/UPGRADE.md` 定位提交，用 `git status -sb` 查看当前检查点。保留基线与旧项目，不在公共版本中保存项目登记、比赛原件和本机日志。

## A · 基线审计（2026-12-27）

在独立 Linux 克隆运行 Python 3.12.16。原环境 `doctor` 提示缺 pytest，虚拟环境补装 pytest 9.2.0 后 `doctor --strict` 返回 0（只验证导入及工具可见）。`python -m pytest workbench/tests -q` 228 项通过，13.26 秒，anyio 发出一条兼容性警告。`linkcheck` 检查 4 份文档 34 链接，7 条本机引用，0 失效。另查 `linkcheck --path skills` 为 26 份文档 50 链接，9 条本机引用，0 失效。`check --all` 返回空数组，不能作为项目验收。

| 风险 / 收益顺序 | 已观察到的缺口 | 验收方法 |
| --- | --- | --- |
| P0 结果与论文 | 既有 solution-check 可核对选定文字，result-add 只登记单值。缺跨输入、代码、表图、主稿、PDF 的复算与失效链 | 变更单位、参数、图表或稿件，重验应定位错误，禁止带病恢复 |
| P0 交付 | 配置检查只看文件名、大小等，独立 PDF 检查没有与项目入口联动。可用性与渲染容易混淆 | 复核当届 COMAP，测试错误边界、真实 PDF，保留人工核对 |
| P1 求解 | 整数枚举、单车闭环及滚动留出已有实现。缺混合变量、守恒、配对仿真与多目标稳定性 | 复用 solution-check，小例对照、约束回代、负例、不能证明时保留界限 |
| P1 恢复 | init 的状态停在 PREPARATION，空列表可绿，写 JSON 中断可能损坏旧登记 | 在含中文及空格的目录跑 CLI，模拟缺件、过期、中断和重复执行 |
| P1 维护 | 旧流程草案与现总控重复。四个主技能未纳入默认链接检查。refresh 误收本机 registry 和规则副本哈希，verify 漏示例 | 保留旧草案但不路由。只维护一套总控，校验四入口、排除私有路径、双平台 CI |

下一步先修复入口和验证边界，再并行验证模型与 PDF，最后贯通练习并检查远端。当前无真实参赛项目、报名或提交验证。

## B · 工作区安全与验证范围

上个远端检查点 `f5ece94`。JSON 先序列化再同目录原子替换，拒绝 Windows 设备名，忽略虚拟环境。默认链接检查覆盖四个共享技能，历史本地引用单列。verify 绑定示例、可选依赖清单与 CI，refresh 不再发布本机登记和规则存档哈希。

`python -m pytest workbench/tests/test_manage.py workbench/tests/test_linkcheck.py workbench/tests/test_verification_evidence.py workbench/tests/test_cli_integration.py -q` 在 Linux 通过 100 项，含替换失败、中文路径与项目保护。下一步接入求解及交付。仍须在 Windows 重跑，原子写入不支持多进程并发修改同一本账。

## C · 仿真与决策

上个远端检查点 `4bb3c85`。按[配对仿真](../skills/modeling-workbench/references/scenarios.md)从管理入口运行自建数据。种子 2027，20,000 次，订 100 与 120 件的期望损失分别为 41 和 31 USD。解析节省 10，模拟 9.605，95% 同时区间约 [8.454, 10.756] USD。成本权重变化会使最优选择从 140 切换到 120。区间仅衡量抽样误差。

`python -m pytest workbench/tests/test_scenarios.py workbench/tests/test_cli_integration.py -q` 通过 32 项，含逐次重放和 CLI 拒绝重复键。下一步加入运筹证据和论文实物，保留真实数据外推限制。

## D · 美赛真实 PDF 检查

上个远端检查点 `42e85d2`。2026-12-27 重新核对[规则与来源](../skills/mcm-icm-preparation/references/official-rules.md)。`pdf-check <id> --ai-tool <工具名>` 直接解析项目指定 PDF，报告 SHA-256、计页、摘要和文献定位、AI 附录分界、工具名出现页及人工审阅清单。错误年份拒绝运行，国赛保留原届次。

`python -m pytest workbench/tests/test_preflight_pdf.py workbench/tests/test_cli_integration.py -q` 通过 41 项，覆盖真实生成的合成 PDF 与伪 PDF。未验证实时提交表单、官方模板版本或团队真实披露。下一步用英文练习稿串联导出及项目检查。

## E · 线性规划、混合整数和网络流

上个远端检查点 `dd18168`。按[运筹示例](../skills/modeling-workbench/references/operations.md)实跑三个 solution-check。SciPy 1.17.0 下，LP 收益 10 → 11.5 USD，流费用 40 → 30 USD，精确核验证明两者在给定模型内最优。MILP 收益 10 → 11 USD，求解器报告最优，独立区间仍为 [11, 11.5]，不能宣称独立证实最优。

`python -m pytest workbench/tests/test_operations.py workbench/tests/test_solutions.py workbench/tests/test_forecasting.py workbench/tests/test_tours.py -q` 通过 115 项。覆盖无解、限时、非整点及界冲突。下一步将计划、复算、稿件和实物交付接到同一个练习项目。

## F · 预测反例和非对称路线

上个远端检查点 `62c5aea`。[BLS 首发序列](../skills/modeling-workbench/references/forecast.md)实测趋势法相对末值的验证 MAE 增益 2.554834 bp，留出增益 −8.725275 bp。保留退步并逐步定位，改变留出观测不会改动选模和留出预测。[有向路线](../skills/modeling-workbench/references/tour.md)候选 93、最近邻 71、最优 46 分钟，界从 38 收紧至 44，120 条路径枚举独立核实最优。

`python -m pytest workbench/tests/test_benchmarks.py workbench/tests/test_scenarios.py workbench/tests/test_tours.py workbench/tests/test_forecasting.py -q` 通过 89 项，两例均用 solution-check 运行。下一步测试审题契约和可恢复练习，历史预测只作回顾。

## G · 审题、数据和决策时点

上个远端检查点 `f5cfd02`。按[两问计划](../skills/modeling-workbench/references/planning.md)实跑 `plan-check bench`，Q1 与 Q2 为 PLANNED，输入版本匹配。计划保存候选、基线、约束、可用时点、反证测试和回退条件。

`python -m pytest -q workbench/tests/test_planning.py workbench/tests/test_operations.py` 通过 54 项，含标准库环境、未来信息、中文路径、错误退出码和变更传播。声明时点需另核原始记录。下一步让计划的指标 ID 贯穿 CSV、摘要、结论及 PDF。

## H · 论文证据冻结与重验

上个远端检查点 `dc2e259`。evidence-freeze 将计划、运行规格、源数据和代码、登记的精确 JSON 数值、CSV、图、摘要、结论及已选 PDF 逐项绑定，evidence-check 只读重验。外部项目不执行用户代码。修正 result-add 高精度小数和数组键，缺少实际回执文件或回执哈希不再回显已确认。

`python -m pytest -q workbench/tests/test_evidence.py` 13 项通过，`test_manage.py` 73 项通过，覆盖 9 份依赖、10 个定位点及篡改负例。下一步演练 PDF 内 10 处额外定位、断点与回滚，验证实际图形。文件绑定不能证明来源真实性。

## I · 完整演练、断点和旧版保护（2026-12-28）

上个远端检查点 `f07c9ad`。临时克隆在计算额度恢复后已重置，按远端前 8 个提交与上轮记录恢复未推送的练习。运行 `python workbench/manage.py practice supply --through solve`，查询 `--status` 后省略选项续做。实际导出 PDF 56,800 字节，SHA-256 为 `d0866bea3a9751281973bc2e149fa0f6d8d646135d21c4624b3b61b35295a50a`，与中断前一致。Poppler 逐页渲染查看了英文摘要、正文表格、双图及文献、AI 说明四页，未见裁切。机器预检计 3 页解答，第 4 页为 AI 说明。

`python -m pytest -q workbench/tests/test_practice.py workbench/tests/test_evidence.py` 20 项通过。通过禁用 site-packages 触发绘图中断，恢复依赖后续跑，比较原始求解文件时间和哈希、两版产物、坏检查点及人工改稿保护。英文主稿和 PDF 5 指标共 20 处数字与单位吻合。check --all 对练习返回 PENDING，保留规则、独立审核和翻译状态。下一步发布轻量练习实物、核对技能版本与全套 CI。未使用官方模板或真实日志，无实际提交。

## J · 可直接检查的样本

上个远端检查点 `9dae225`，已在原仓库创建 [PR #1](https://github.com/yuyuyu-li/math-modeling-workbench/pull/1)。只发布[自建练习](examples/inventory-report/README.md)的数值、图、表、英文稿、PDF 和不含本机路径的摘要。未发布项目目录、登记、原始比赛材料或控制台全日志。`python -m pytest workbench/tests/test_published_report.py -q` 通过，包含对照复算和 LF 规范化文件摘要。练习目录 11 个文档链接全部有效。下一步更新使用入口、验证清单，核对最终提交的 Windows CI 和文件差异。

## K · 使用入口和恢复检查

上个远端检查点 `a82480f` 的 [Windows CI](https://github.com/yuyuyu-li/math-modeling-workbench/actions/runs/52208620604) 在 Windows Server 2025、Python 3.13.17 通过 369 项测试（46.83 秒）。该环境没有 xelatex、latexmk、pandoc、soffice 和 pdftoppm，练习仍通过 Matplotlib 实际生成 PDF 并由 pdfplumber 提取检查。没有在 Windows 上验证外部转换器。

四个主技能已接通分问、模型、证据与交付。补充中文快速开始、Windows 虚拟环境、工具版本、只读步骤与检查点错误定位。Linux 实跑 doctor --strict、linkcheck（37 文档，169 链接，16 个本机引用，0 缺失）、check --all（3 个练习均 PENDING，0 项错误）、practice handout、plan-check、evidence-check 和 pdf-check。20 项文件版本和 20 处论文数值匹配。项目管理、链接、验证证据和练习回归 106 项通过。下一步以 verify.py、refresh.py 及最终 PR 的 Windows 日志为准。

## 复验和续做

1. 在干净克隆激活隔离环境，按工作台指南安装可选依赖。运行 `python workbench/verify.py --evidence-dir work/2027-final-01`。已占用的本机路径须换新编号。
2. 用同一目录运行 `python workbench/refresh.py --evidence-dir work/2027-final-01`。汇总计数保存到技能清单，含项目路径的详细日志仅保存在本机。最终提交、Windows 构建和对照结果见 PR #1。
3. 续做前先看 `git status -sb` 和 `git log -1 --oneline`。重验公开案例时使用新的练习 ID。新赛季先核对官方规则及模板，再建立对应配置。不得沿用国赛 2026 或把摘要页、AI 记录、旧检查状态直接复制为当届通过。

## L · 全量验收与交接

上一个提交 `0b1c65b`。Linux Python 3.12.16 通过 374 项，0 失败、0 错误、0 跳过，计时 19.93 秒。anyio 在加载 pytest 插件时提示一条上游弃用警告。verify.py 实际执行全套测试，refresh.py 校验四个主技能均返回 0，失效链接为 0。共享清单只记录本机验证的范围与计数，不能充当独立审稿或比赛通过记录。此记录写入后重新运行验证，最终版本见清单和 PR #1 的 CI。

阶段验收后保留本分支，未合并 main。后续维护包括按当届通知核对正式规则及模板、使用真实项目复核人工门禁，以及在需要时单独测试 Word/LaTeX 导出。没有给练习生成真实比赛资格、官方回执或获奖判断。

## M · 限时巡回与独立验算（2026-12-30）

分支 `upgrade/2027-timed-practice` 以尚未合并的 [PR #1](https://github.com/yuyuyu-li/math-modeling-workbench/pull/1) 的 `411ab41` 为基线。前 374 项属于上一轮。自建[16 站有向配送练习](examples/timed-tour/README.md)实跑 `tour-run`，超时返回区间 [147, 209] 分钟，10 次展开后为 [156, 209]，再展开 100 次闭合到 164 分钟。独立重算 855 个前缀分区和 Held–Karp 动态规划的结果一致。状态与独立验证只读，登记为 PROVIDED。单一版本仅一个写入进程，限时仅限分支搜索，启动、复核与落盘另计。

Linux Python 3.12.16 执行 `python -m pytest workbench/tests/test_timed_tour.py workbench/tests/test_tours.py workbench/tests/test_benchmarks.py -q`，67 项通过，含 32 个新增用例。下一步接 Windows 一键入口、依赖和交付核对，最后检查全套回归和 PR 状态。
