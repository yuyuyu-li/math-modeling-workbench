# 数学建模工作台与 Skills

[![workbench-ci](https://github.com/yuyuyu-li/math-modeling-workbench/actions/workflows/ci.yml/badge.svg)](https://github.com/yuyuyu-li/math-modeling-workbench/actions/workflows/ci.yml)

面向国赛（CUMCM）和美赛（MCM/ICM）的个人数学建模工作台，整合项目管理、模型选择、编程求解、科研可视化、论文写作与专项检查。支持中文、英文工作材料，通过项目配置管理赛事、届次、工作语言、提交语言和权威主稿。

## 先跑通一次完整练习

[直接看英文 PDF](workbench/examples/inventory-report/0000000.pdf) · [图表与可复算数据](workbench/examples/inventory-report/README.md) · [逐阶段验收记录](workbench/UPGRADE.md)

一家临时商店只能在开门前备一次货。自建案例从分问和数据可用时点出发，比较 5 个订量。订 120 件的期望损失为 31 USD，比 100 件基线低 10 USD。若等权考虑成本和缺货风险，则选 140 件。重新运行可核对每个方案、配对模拟、权重敏感性和英文稿件。

在含本次升级的仓库根目录执行。首次用一个没被占用的项目名，练习会自行创建它。

```powershell
python -m pip install -r workbench/requirements-optional.txt
python -X utf8 workbench/manage.py practice shop
python -X utf8 workbench/manage.py evidence-check shop
python -X utf8 workbench/manage.py pdf-check shop --ai-tool Codex
```

打开 `projects/shop/submission/v1/0000000.pdf`。练习使用自写摘要页、虚拟队号和 AI 使用说明，不能直接参赛。机器检查 5 个指标在英文主稿与 PDF 的摘要、结论共 20 处。中断后重跑首条 practice 命令。用 `practice shop --status` 查看断点，`practice shop --run v2` 保留旧版另跑。更多命令和 Windows 环境设置见[工作台指南](workbench/使用指南.md)。

| 当前要做的事 | 入口 | 能回答的问题 |
| --- | --- | --- |
| [审题与数据](skills/modeling-workbench/references/planning.md) | `plan-check` | 分问依赖、基线和退路是否明确？决策时资料已可用吗？ |
| [运筹优化](skills/modeling-workbench/references/operations.md) | `solution-check` | LP、MILP 和网络流的解是否可行？独立界能否证明最优？ |
| [配对仿真与多目标决策](skills/modeling-workbench/references/scenarios.md) | `scenario-check` | 解析值与仿真有何差异？改变罚金或权重会不会推翻建议？ |
| [论文交付](skills/modeling-workbench/references/evidence.md) | `evidence-freeze`、`evidence-check`、`pdf-check` | 数据、代码、表图、稿件是否同版？关键数值和单位是否吻合？ |

## 功能

- **项目管理** —— 创建项目、登记结果来源、检查文件与证据、维护中英文稿件的版本关系。
- **建模与求解** —— 题目分析、路线选择、模型适配、Python / MATLAB 实现与结果核验。
- **图表与论文** —— 科研绘图、Word / LaTeX / PDF / Excel 工具，以及论文组织与修订。
- **专项检查** —— 摘要、假设、符号、模型求解、格式、参考文献、附录与 AI 工具使用披露。

建模与求解沿用统一的 [模型验证协议](.agents/skills/math-modeling/references/模型验证协议.md)，针对优化、预测、机理仿真和综合评价选择检验方法。模型和图表按任务需要组织，论文关键结论回到实际结果与验证范围。

用 [`solution-check` 复算结果并核对论文](skills/modeling-workbench/references/solution-check.md)。两个可运行示例分别展示如何找到比候选方案更优的整数解，以及如何从逐样本预测复算 MAE、RMSE 并定位稿件中的数字或单位错误。

[单车巡回示例](skills/modeling-workbench/references/tour.md)演示如何从站点成本矩阵生成路线，核对已有方案的漏点与返程，并判断能否将结果写为最短距离。

[滚动预测示例](skills/modeling-workbench/references/forecast.md)用一条销量序列演示如何比较移动平均、指数平滑、趋势回归与灰色预测，检验模型在新数据上能否胜过基线。

## 目录

| 路径 | 内容 |
| --- | --- |
| [AGENTS.md](AGENTS.md) | 工作区指令与技能调用约定 |
| [使用指南.md](使用指南.md) | 统一文档入口，包含原工作区学习记录的索引 |
| [workbench/使用指南.md](workbench/使用指南.md) | 工作台命令、项目配置和结果登记说明 |
| [skills/](skills/) | 工作台、竞赛总控、美赛备赛、论文编辑四个入口 |
| [.agents/skills/](.agents/skills/) | 建模、编程、文档、可视化与专项审查技能及配套资源 |
| [workbench/](workbench/) | 管理脚本、赛事配置与行为测试 |
| [utils/](utils/) | 共享辅助工具 |

## 开始使用

使用 Git 和 Python 3.9 或更新版本。基础管理只用标准库。含可选依赖的全流程建议使用 Python 3.12 或 3.13。升级合并前，克隆后在新目录中执行 `git switch upgrade/2027-evidence`。已有比赛工作区请保留原样。

```powershell
git clone https://github.com/yuyuyu-li/math-modeling-workbench.git
cd math-modeling-workbench
python workbench/manage.py doctor
python workbench/manage.py list
```

`doctor` 会列出 Python 包和文档工具的可用情况。建模、绘图与文档解析用的第三方包见 [workbench/requirements-optional.txt](workbench/requirements-optional.txt)，缺失时执行 `python -m pip install -r workbench/requirements-optional.txt` 后重跑 `doctor`。`xelatex`、`latexmk`、`soffice`、`pdftoppm` 属外部工具，需按目标交付链路另行安装。两项结果都只表示可用性，不代表已实际编译或渲染。

创建一个本地练习项目，再检查配置。

```powershell
python workbench/manage.py init practice-demo --contest practice --year 2026 --working-language zh --submission-language zh --mode practice
python workbench/manage.py check practice-demo
```

项目创建于 `projects/practice-demo/`，包含输入、代码、结果、图表、论文和流程状态目录。首次创建项目时，工作台会生成本机的 `workbench/registry.json`。每个项目的 `project.json` 管理赛事、语言与文件路径。

在 Codex 中打开仓库，按根目录 `AGENTS.md` 的约定调用技能。可以直接描述任务，例如“对 practice-demo 进行题目分析，并结合附件选择建模路线”或“检查这段摘要并按优先级列出修改意见”。

## 技能入口

| 任务 | 入口 |
| --- | --- |
| 工作台维护、项目初始化与语言配置 | [modeling-workbench](skills/modeling-workbench/SKILL.md) |
| 完整解题、恢复项目与最终验收 | [cumcm-champion-workflow](skills/cumcm-champion-workflow/SKILL.md) |
| 美赛备赛与赛事适配 | [mcm-icm-preparation](skills/mcm-icm-preparation/SKILL.md) |
| 论文写作、整合与修订 | [modeling-paper-editor](skills/modeling-paper-editor/SKILL.md) |
| 建模、编程和文档生产 | [math-modeling](.agents/skills/math-modeling/SKILL.md) |
| 选题与建模路线比较 | [math-modeling-contest-route-selection](.agents/skills/math-modeling-contest-route-selection/SKILL.md) |
| 基于绘图模板制作科研图表 | [modelviz-skill](.agents/skills/modelviz-skill/SKILL.md) |

专项审查技能集中在 `.agents/skills/bzd-*/`，按对应任务读取其 `SKILL.md`。当前竞赛总控入口为 `skills/cumcm-champion-workflow/SKILL.md`。

## Git 同步与本地比赛资料

仓库跟踪共享工作台、两处 Skills、辅助工具和入口文档。根目录的 [.gitignore](.gitignore) 默认忽略其他文件与目录，并将项目登记表、比赛项目、原始附件、计算结果、论文、规则下载存档和历史备份保存在各自本机。

修改共享内容后，在仓库根目录检查并推送。

```powershell
python workbench/manage.py linkcheck
git status
git add -p
# 新文件逐个确认可公开后，按路径单独添加。
git diff --cached --stat
git commit -m "更新工作台和 skills"
git push
```

`linkcheck` 校验入口文档、`skills/` 与 `workbench/` 下 Markdown 的相对链接，发现失效引用时以非零退出，避免把死链推上去。推送到 `main` 或提出 PR 时，GitHub Actions 会在 Windows + Python 3.13 上依次运行 doctor、`check --all`、linkcheck 和完整测试套件；CI 不安装 LaTeX/LibreOffice/poppler，因此不启用 `doctor --strict`。

新增根目录共享文件时，在 `.gitignore` 中添加对应的放行条目。技能自带的模板、示例数据和配套资源随技能一起维护。

现有指南中的部分学习记录、历史报告及项目链接指向作者本地目录。克隆后的项目列表以本机登记表为准。

## 结果与规则

所有计算结果、引用和检查记录应保留可追溯来源。正式参赛前，按目标赛事当届官方要求重新核验规则。[2027 美赛规则复核记录](skills/mcm-icm-preparation/references/official-rules.md)保留了来源与待确认事项。国赛当前配置限 2026，后续届次须依据新的官方文件建立对应配置。中英文稿件共用真实结果、符号、单位和一份权威主稿，派生稿随来源变化重新复核。生成的论文与提交材料由队伍人工核对，并通过官方平台完成提交确认。
