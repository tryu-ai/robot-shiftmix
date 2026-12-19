# ShiftMix · 换了机器人策略，哪一次值得回看？

打开 LeRobot 评测目录，比较两轮动作，找出之前成功、这次失败的录像。做真机选型时，换一批任务、改变重试规则或加上时限，看看结论会不会变。所有计算在本机完成。

**[同样一推，能差多少？](https://tryu-ai.github.io/robot-shiftmix/sideways/zh/)** · [播放 2.6 秒示例](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/zh/) · [给录像标倍速和采集时间](https://tryu-ai.github.io/robot-shiftmix/minute/zh/) · [打开我的评测](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/zh/#mine) · [试算任务组合](https://tryu-ai.github.io/robot-shiftmix/#zh) · [English](README.md)

[![录完即停，在 A 有 87 段过线。横着挪同样远，0 段过线。](sideways/cover-zh.png)](https://tryu-ai.github.io/robot-shiftmix/sideways/zh/)

## 先选你要回答的问题

| 想查什么 | 打开 | 复验结果 |
|---|---|---|
| 一段动作换个起点还能用吗？ | [推一推工件](https://tryu-ai.github.io/robot-shiftmix/sideways/zh/) · [再给 0.1 秒呢？](https://tryu-ai.github.io/robot-shiftmix/sideways/zh/#v2=10,-10,10,10,50,95,71,1,0) | A 处多追一步，87 段过关变 98 段。[换你的动作](sideways/README.zh.md) · [中英离线包](https://tryu-ai.github.io/robot-shiftmix/sideways/classroom.zip) |
| 一分钟里能放下多少？ | [给 MP4 加计时条](https://tryu-ai.github.io/robot-shiftmix/minute/zh/) · [换个时限](https://tryu-ai.github.io/robot-shiftmix/minute/zh/#study) | 同样 869 次成功，按播放时长有 869 次在一分钟内，按采集跨度有 207 次，按记录起止有 89 次。[复算](minute/study/README.md) · [本机脚本](minute/README.zh.md) |
| 该看哪段录像？ | [并排回看](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/zh/) · [按清单取片](starts/pairs/replay/README.zh.md) | 同一份报告里有 10 条 `eval_episode_1.mp4`，按任务目录区分后，4 次成功、6 次失败。[原始出处与播放验证](starts/pairs/replay/study/README.md) |
| 净增 9 次成功，中间换了哪些？ | [比较两份报告](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/#mine) · [命令行](starts/pairs/README.zh.md) | 从 73/100 到 82/100。按任务、种子和试次编号对齐，22 次转好，13 次变差。[复算和 400 次启动](starts/pairs/study/README.md) |
| 两次开局一样吗？ | [对比两张图](https://tryu-ai.github.io/robot-shiftmix/starts/zh/#png) · [Python 工具](starts/README.zh.md) | 80 对 LIBERO-PRO 开局中，37 对的稳定状态向量字节相同，其中 33 对主相机画面变化。[方法](starts/study/README.md) |
| 成功一次算过关吗？ | [看 188 条实测](https://tryu-ai.github.io/robot-shiftmix/tries/zh/#all) · [按交接重算](https://tryu-ai.github.io/robot-shiftmix/tries/zh/#flow) | 两组都至少一次通过 11 关中的 8 关。改成三次都过，各剩 6 关和 8 关。[复算](tries/study/README.md) · [RoboBuilder](tries/NOTICE) |
| 要在十分钟内完成呢？ | [比较计时](https://tryu-ai.github.io/robot-shiftmix/clock/zh/) | 两组装配都完成了 5/5。用不同事件作为完工时刻，限时排名会变。[记录](clock/study/README.md) · [Agent as Policy](clock/NOTICE) |
| 提升 10% 和提高 10 个百分点，差别多大？ | [导入两版统计](https://tryu-ai.github.io/robot-shiftmix/audit/#zh) | 在 42 个有方向的比较中，7 个达到前者却未达到后者。[全部结果](audit/README.md) |

## 换一批任务，第一名会换吗？

[任务组合试算](https://tryu-ai.github.io/robot-shiftmix/#zh)内置来自 Armnet 的 **3,118 次 SO-101 真机尝试**。改变频率，核对分母，比较单一策略家族、两种家族的候选组合和人工接手。可使用本地汇总表，无需账号、显卡、机器人或上传数据。

[单文件应用](index.html) · [示例表](data/armnet.csv) · [复算和方法](METHOD.md)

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
