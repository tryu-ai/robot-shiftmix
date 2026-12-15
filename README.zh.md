# ShiftMix · 换一批任务，第一名会换吗？

**[在线试算任务组合 ↗](https://tryu-ai.github.io/robot-shiftmix/#zh)** · [English demo](https://tryu-ai.github.io/robot-shiftmix/#en)

**[多成功 9 次，又丢了 13 次。](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/)** 两份 LeRobot 公开报告里，成功次数从 73/100 升至 82/100。按任务、种子和序号对齐，22 次由失败变成功，另有 13 次反过来。[导入自己的 eval_info.json](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/#mine) · [核对另一种对齐方式](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/#tie) · [命令行](starts/pairs/README.zh.md) · [报告来源和 400 次启动](starts/pairs/study/README.md)

**[种子和向量一样，场景怎么变了？](https://tryu-ai.github.io/robot-shiftmix/starts/zh/)** 在 80 对 LIBERO-PRO 开局中，37 对稳定后的向量字节相同，其中 33 对主画面却有差异。加载策略前，先[比两张 PNG](https://tryu-ai.github.io/robot-shiftmix/starts/zh/#png)、[核对两份清单和原计划](https://tryu-ai.github.io/robot-shiftmix/starts/zh/#logs)，也可使用 [Python 工具包](starts/README.zh.md)。[实测数据和局限](starts/study/README.md)

**[都过了 8 关，三次都过呢？](https://tryu-ai.github.io/robot-shiftmix/tries/zh/)** 两种方案各有 8 关至少通过一次。改成每关三条实测全过，变为 6 关和 8 关。查 [188 条真机记录](https://tryu-ai.github.io/robot-shiftmix/tries/zh/#all)，核对自己的试验，或[看失败后谁接手](https://tryu-ai.github.io/robot-shiftmix/tries/zh/#flow)。[口径与限制](tries/README.zh.md) · [RoboBuilder 数据署名](tries/NOTICE)

**[最终都是 5/5，限时十分钟呢？](https://tryu-ai.github.io/robot-shiftmix/clock/zh/)** 两组公开装配试验，按首次报告 A 领先，按末次报告打平，按会话结束 B 领先。找出改变计数的两条记录，换个[左右臂比例](https://tryu-ai.github.io/robot-shiftmix/clock/zh/#mix)，或用自己的表离线核对。[复算与反例](clock/README.zh.md) · [Agent as Policy 数据署名](clock/NOTICE)

一个可以完全离线使用的机械臂试验比较工具。面向需要决定“下一轮复测哪几种方案”的产品经理、集成商、研发和开源团队。内置来自 Armnet 的 3,118 次策略试验。可换成本地汇总表，无需账号、显卡、机器人或上传数据。

**[提升 10% 和增加 10 个百分点，哪一项达到了？](https://tryu-ai.github.io/robot-shiftmix/audit/#zh)** 严格成功、任务等权下，42 个有方向的家族比较有 7 个答案不同。切换权重、检查缺测与最低次数，或在本地核对两版匿名统计。[方法与全部结果](audit/README.md)

[English](README.md) · [单文件应用](index.html) · [示例表](data/armnet.csv) · [复算和方法](METHOD.md)

## 试试这四步

1. 从 GitHub 下载 `index.html`，用浏览器打开。点右上角切换语言。选“12 项均分”，π0.5 严格达标率 47.7%，Diffusion Policy 为 26.7%。
2. 只做“开灯门”，同一批里的 π0.5 是 7/30，Diffusion Policy 是 22/30。换成“双臂传递方块”，两者又变成 25/29 和 4/30。这里包括按任务单独训练的模型。
3. 选择“线缆入夹”。七类策略合计 270 次，没有一次严格达标。这个场景下更值得先改工序或试别的方案。
4. 恢复均分，比较两种候选搭配。再展开看分开选型与计分的结果。每格拿 15 次做选择，剩余的单独打分。试验少时，按任务逐个挑第一名，很容易挑中一次偶然的好成绩。

## 策略多一点，一定更好吗？

每组 10,000 次随机拆分。只在选择集上挑出一对策略，再用选出的分工在其余记录上计分。和同样预算下选一类策略相比，留出试验的平均差异如下。

| 数据 | 候选 | 任务 | 两类相对一类 |
|---|---:|---:|---:|
| Armnet 公开真机 | 7 | 12 | +7.74 个百分点 |
| WorldFailBench · RoboTwin 仿真 | 5 | 20 | +6.46 个百分点 |
| WorldFailBench · LIBERO 仿真 | 3 | 10 | −1.97 个百分点 |

最后一组为同一策略训练数据量不同的变体。任务、熟练度和候选差异都有可能影响结果，无法定位唯一原因。重复拆分不能增加独立实测量。现场重新试验还要计算切换、值守、待机和集成成本。

## 自用与复核

点“导入实测表”，下载示例，按任务和策略各一行填写。表头依次为任务名、策略名、严格达标次数、实现目标但质量欠佳次数、失败次数、全部尝试的总秒数。时长包含失败，排除复位与人工补救。各行至少一次，所有策略覆盖相同任务。请先剔除人工示范。数据只在当前标签页计算。导出的文本包含输入名称及计数，敏感项目不要外传。

不得根据示例直接采购、判断设备安全或承诺收益。按场景复测后再判断。若反馈问题，只需说明遇到的决策和缺少的字段，无需发送任何内部数据。

本工具独立制作。原始公开数据、适用许可和汇总处理说明见 [NOTICE](NOTICE)。[3,718 条数据说明](https://arxiv.org/abs/2611.03168)含 600 次人工示范，已剔除。[WorldFailBench](https://huggingface.co/datasets/ACERobotics/WorldFailBench) 两个仿真套件与前者分开统计。

## 反馈

如果某种任务组合难以表达，可用几行虚构的成功数和总数说明。请勿上传客户信息、场地资料或机器人日志。 [项目反馈区](https://github.com/tryu-ai/robot-shiftmix/issues)
