# 数学建模工作台与 Skills

[![workbench-ci](https://github.com/yuyuyu-li/math-modeling-workbench/actions/workflows/ci.yml/badge.svg)](https://github.com/yuyuyu-li/math-modeling-workbench/actions/workflows/ci.yml)

面向国赛（CUMCM）和美赛（MCM/ICM）的个人数学建模工作台，整合项目管理、模型选择、编程求解、科研可视化、论文写作与专项检查。支持中文、英文工作材料，通过项目配置管理赛事、届次、工作语言、提交语言和权威主稿。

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

在有仓库访问权限的 GitHub 账号下克隆，准备 Git 和 Python 3.9 及以上（工作台只用标准库，路径校验依赖 `Path.is_relative_to`）。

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
git add .
git diff --cached --stat
git commit -m "更新工作台和 skills"
git push
```

`linkcheck` 只校验入口文档与 `workbench/` 下 Markdown 的相对链接，发现失效引用时以非零退出，避免把死链推上去。推送到 `main` 或提出 PR 时，GitHub Actions 会在 Windows + Python 3.13 上依次运行 doctor、`check --all`、linkcheck 和完整测试套件；CI 不安装 LaTeX/LibreOffice/poppler，因此不启用 `doctor --strict`。

新增根目录共享文件时，在 `.gitignore` 中添加对应的放行条目。技能自带的模板、示例数据和配套资源随技能一起维护。

现有指南中的部分学习记录、历史报告及项目链接指向作者本地目录。克隆后的项目列表以本机登记表为准。

## 结果与规则

所有计算结果、引用和检查记录应保留可追溯来源。正式参赛前，按目标赛事当届官方要求重新核验规则。中英文稿件共用真实结果、符号、单位和一份权威主稿，派生稿随来源变化重新复核。生成的论文与提交材料由队伍人工核对，并通过官方平台完成提交确认。
