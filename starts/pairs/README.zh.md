# Trial Pairs · 复查机器人评测

[导入两份报告](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/#mine) · [三个公开例子](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/) · [400 次独立启动](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/#probe) · [English](README.md)

**手边有录像？** [直接回看丢掉的试次](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/zh/#mine)，对照两轮动作，标记可疑时刻。录像在服务器上，可以[按清单取回](replay/README.zh.md)。[先看八次仿真推动](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/zh/)

![两份公开报告里，成功次数净增 9 次，原先成功的试次中有 13 次变成失败。](cover-zh.png)

**该先回看哪几段录像？** 把已有的两份 LeRobot `eval_info.json` 放到一起，找到原来成功、现在失败的试次。可以查看哪些记录无法对应，也可以换一种对齐规则，看结论是否改变。支持离线网页和命令行，无需模型、显卡或账号。

## 一分钟试用

1. 打开[对比页](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/#mine)，或将[中文单文件](zh/index.html)的原始内容保存到本机。选择虚构演练，或导入 [A](examples/before.json) 和 [B](examples/after.json)。B 的试次顺序被故意打乱。
2. 保住 2 次，新增 2 次，失去 3 次，两次都没成功 1 次。展开“查看从成功变失败的试次”能看到编号。互换 A、B，新增和失去也会互换。
3. 换成自己的文件，先按种子和试次序号共同对齐，再切换到单个字段。若只有放宽条件才能对齐，建议[核对首帧或开局清单](https://tryu-ai.github.io/robot-shiftmix/starts/zh/#tools)。
4. 计数摘要保留统计、规则和覆盖情况，不含任务名、文件名。CSV 含所有已配对结果、未对齐的行和具体编号，分享前请检查。文件在浏览器本机解析，切换语言或刷新会清空输入。打开外部链接需要联网。

| 从公开文件中挑选的例子 | 能确认的范围 |
|---|---|
| [73/100 → 82/100](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/#nine) | 相同任务、种子和序号下，保住 60 次，新增 22 次，失去 13 次，两次都没成功 5 次。 |
| [两边都是 82/100](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/#tie) | 只看序号会出现 10 次新增和 10 次失去，100 对的种子却都不同。加上种子后无法确认任何一对。 |
| [两边都是 34/60](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/#old) | 只有旧格式的成功标签。如果各任务覆盖相同试次，可能失去 3–15 次。实际失去哪几次无法判断。 |

这是事后选取的对照。只复算公开记录，没有重跑原作者的策略。[五份固定来源与复算说明](study/README.md)还包含另一次独立实验，使用 LeRobot 的 `LiberoEnv` 比较第一帧。两个输入都不改，100 对都一致。只换种子或者只换初始状态行，各有 100 对画面改变。结果只针对实验版本和配置，无法推断原作者的开局画面。

## 命令行

在 `starts/pairs` 下运行，需要较新版本的 Node.js，实测版本为 26，无需安装第三方包。

```sh
node compare.cjs examples/before.json examples/after.json
node compare.cjs examples/before.json examples/after.json --by both --csv > trials.csv
node compare.cjs examples/before.json examples/after.json --aggregate --require-full
```

- 始终要求任务组和任务编号相同。默认 `both` 再核对种子与序号，`slot` 只核对序号，`seed` 只核对种子，`state` 核对种子和记录的初始状态编号。编号相同无法保证状态库、取模规则、环境版本和画面一致。
- 默认 JSON 包含每个任务的统计。`--aggregate` 略去分任务表，`--csv` 导出逐次明细，两者选一。没有匹配时，变化次数为 `null`。若只有部分记录可配对，变化次数只描述这部分，成功率仍用各自的完整报告计算。
- 加上 `--require-full` 后，只要有未配对的行或已配对的其他编号冲突，会输出结果并返回退出码 3。缺可选字段本身不触发此条件。输入或参数异常返回 2，正常返回 0。
- CSV 中 `kept`、`gained`、`lost`、`missed` 依次表示保住、新增、失去、两次均失败。`disagree` 列出双方都填了却不相等的编号。`unconfirmedState` 统计缺至少一个初始状态编号的配对。
- `absent_A` 指 B 缺此任务。共同任务里，`missing_A` 指 A 缺对齐字段，`duplicate_A` 指任一侧对此键有多条记录，`other_A` 指 B 没有相同键。B 方向同理。发生重复时整组排除。

## 输入范围

UTF-8 JSON，每份最多 16 MiB、50,000 次、2,048 个任务、48 层嵌套和 120 万个对象字段。拒绝重复字段、重复任务、空任务和不能确认的结果。

- 标准结构为 `per_task[]`，内含 `task_group`、`task_id`、`metrics`。在 `metrics.per_episode[]` 里读取布尔 `success`，以及可选的 `seed`、`episode_ix` 或 `episode_index`、试次内的 `metrics.init_state_id`。编号缺省或为 `null` 视作缺失。只有 `metrics.successes` 时仅按任务汇总，两份标签列表同时出现时必须按顺序相符。
- 组名需满足 `[a-zA-Z0-9][a-zA-Z0-9_./:-]{0,95}`。编号为非负十进制整数，种子上限 2³²−1，其他编号上限 2³¹−1。允许小数部分全为零。校验汇总时，百分比最多允许 0.005 个百分点的舍入误差。
- 还支持以 `task` 为组名、按任务编号建立 `per_task` 字典、任务内和顶层两份 `per_episode` 互相吻合的格式。每行需要任务编号。没有任务归属的单独列表不在支持范围内。
- 只有双方都缺逐次明细，任务相同且每个任务两边次数都相等，才显示条件范围。假设同一任务都做了相同的 n 次，成功数为 a、b，失去的次数从 max(0, a − b) 到 min(a, n − b)。逐任务分别求上下界后相加，交换 a 和 b 得到新增次数的范围。试次集合不同时这个前提不成立。

检查可运行 `node tests/core.cjs`、`python3 -S build.py --check` 和 `python3 -S study/reset/verify.py`。浏览器流程、复现命令见[英文说明](README.md)。

原创内容采用 [Apache 2.0](../../LICENSE)。[来源与许可](NOTICE)列出了上游项目。此工具独立开发。
