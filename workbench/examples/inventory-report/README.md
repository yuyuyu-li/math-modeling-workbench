# 一日备货练习 · 英文交付样本

问题分成两问。需求揭晓前如何在五个可行订量中控制期望损失？如果更看重不缺货，结论会怎样变？

- [输入分布](../scenarios/inventory.json)和[分问计划](../scenarios/plan.json)均为自建练习。按[模型说明](../../../skills/modeling-workbench/references/scenarios.md)复算期望，再用种子 2027 的 20,000 个共同需求样本做配对比较。
- [完整计算结果](inventory.json)包含需求抽样频数、非支配集、权重、罚金敏感性及遗憾值。[图表源数据](policies.csv)中正节省额指相对 100 件基线的期望改善。
- [英文稿](inventory.md)与 [4 页 PDF](0000000.pdf)均由工作台生成。[本次环境、哈希和预检摘要](validation.json)基于 Linux，文本哈希以仓库 LF 字节为准。公开副本只将主稿图片链接改为同目录，并清理 SVG 行尾空格。字体、库版本和换行可能改变再生成文件的字节。
- 前三页是解答，第 4 页是练习 AI 说明。虚拟队号、自写摘要页和未附完整交互记录的说明均不能直接参赛。项目级审核、匿名性、披露真实性、官方模板和提交回执需另行核实。

![期望损失在订 120 件时最低，缺货概率在订 140 件时降为零](policies.svg)

100 件基线的期望损失为 41 USD。订 120 件时为 31 USD，缺货概率为 10%。若将期望成本与缺货概率归一化后等权计算，选择 140 件，在设定的需求范围内不缺货，期望损失回到 41 USD。仿真节省 9.605 USD 的同时 95% 区间约为 [8.454, 10.756] USD，只反映给定分布下的抽样误差。

在仓库根目录执行。首次使用选择空闲项目名，不需要预先 init。

```powershell
python -m pip install -r workbench/requirements-optional.txt
python -X utf8 workbench/manage.py practice shop --through solve
python -X utf8 workbench/manage.py practice shop --status
python -X utf8 workbench/manage.py practice shop
python -X utf8 workbench/manage.py evidence-check shop
python -X utf8 workbench/manage.py pdf-check shop --ai-tool Codex
```

在本机 `projects/shop/` 查看版本化产物。完整映射和如何用于自己的项目见[论文证据核对](../../../skills/modeling-workbench/references/evidence.md)。
