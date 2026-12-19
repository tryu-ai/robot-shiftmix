# 同样一推，能差多少？

[**挪一下工件**](https://tryu-ai.github.io/robot-shiftmix/sideways/zh/) · [停在 7.1 秒](https://tryu-ai.github.io/robot-shiftmix/sideways/zh/#v2=10,-10,10,10,50,95,71,1,0) · [中英离线包，30.5 MB](https://tryu-ai.github.io/robot-shiftmix/sideways/classroom.zip) · [English](README.md)

[![00 号录完即停。左边工件进了白框，右边推歪了。](cover-zh.png)](https://tryu-ai.github.io/robot-shiftmix/sideways/zh/)

[50 号录完了](https://tryu-ai.github.io/robot-shiftmix/sideways/zh/#v2=10,-10,10,10,50,95,71,1,0)。左边的 T 字盖住白框的 **94.68%**，差一点过关。点「再追 0.1 秒」，再看末步。[现在呢？](https://tryu-ai.github.io/robot-shiftmix/sideways/zh/#v2=10,-10,10,10,50,95,72,1,1)

多给推杆一步，还是追同一个目标，覆盖率变成 **96.84%**。没人再动鼠标。100 段里有 11 段这样过了关。换到右边，给足 15 秒也没有一段过关。

## 你会在哪一步停表？

把工件从原位往两个方向挪一样远。推杆起点保持不变。画面上一次看一段，数字是 100 段里严格超过 95% 的段数。过了就停。

| 工件起点 | 偏移（右、下为正） | 录完即停 | 再追 0.1 秒 | 追到总长 15 秒 |
|---|---|---:|---:|---:|
| 原位 | (0, 0) | 100 | 100 | 100 |
| A，朝目标挪 | (+10, −10) | **87** | **98** | 98 |
| B，横着挪 | (+10, +10) | 0 | 0 | 0 |
| 退后 | (−10, +10) | 39 | 51 | 52 |
| 往另一边横挪 | (−10, −10) | 0 | 0 | 0 |

多给时间未必越推越准。[86 号在 A 处](https://tryu-ai.github.io/robot-shiftmix/sideways/zh/#v2=10,-10,10,10,86,95,85,1,2)，8.5 秒达到 94.83%，到第 15 秒只剩 92.80%。按全过程最高值计分，仍然没过。

[全部 500 行](study/finish.csv) · [三种时间和三道过关线](study/finish.json)。把工件起点换遍地图上的 961 格，严格过 95% 的次数依次是 3,241、3,864、4,124。不同时间按同一次回放截取。改变收尾规则的影响，取决于你选了哪个起点。

**给同伴留一道题。** 拖右边的工件，也可以选中地图用方向键。选好以后，点「把这个位置留在左边」。再往右挪一格，有多少段会从成功变成失败？挑一段最出人意料的，停在你有疑问的那一步，复制链接给同伴。也可以导出两边逐段对照表。教室没网时，解压离线包，打开 `sideways-zh.html`。两个网页放一起才能离线切换语言。复制出来的链接通往在线版。

## 试自己的动作

下面都在 `sideways/` 里运行。用 macOS 和 CPython 3.12 试过。装好依赖以后，下面的例子不必联网。它会自己写一条推法，先绕到 T 字尾部正后方，等一会儿，直线向前推。

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: -r study/requirements.txt
python study/waypoints.py cursor.csv
python study/run.py --csv cursor.csv
python study/run.py --csv cursor.csv --grid --out mine
python study/printmap.py mine/grid-custom.csv mine/starts.svg --zh
```

打开[这条推法的起点图](study/waypoints-zh.svg)。原位能过，上下左右挪一格却都没过。总共过了 43 格。图里的叉号标出所有离原位最近的失败点。两格之间的起点没测。写动作时我看过那 100 段的结果。这条推法只用来示范如何换动作，没计入前面的数字。[五个位置](study/waypoints.json) · [全部 961 个位置](study/waypoints.csv)

换成自己的 `cursor.csv`，首行 `x,y`，下面 1 到 150 行。每秒 10 个鼠标目标，横、纵都填 0 到 512 之间的绝对坐标。给输出换个新目录。如果模型会根据看到的画面重新规划，照放一串指令只能测这串动作。要知道模型自己能不能纠回来，需要让它重新观察并作决定。这里仅接收仿真坐标。

网页版从「录完即停」开始。命令行不指定时沿用最长 15 秒，对应 `--ending to_150`。另外两种是 `--ending as_recorded` 和 `--ending one_more`。命令行加一步最多也只到第 150 步。上面的 43 格按三种规则复跑，计数相同。

## 究竟动了什么

[原始录制](https://huggingface.co/datasets/haohw/pusht-controlled-mixed/tree/b62ef52359f143c33b9745e5dac4a83bb8fbd51f)本来就把工件固定在一个起点，方便研究两种绕法，每边各 50 段。这里给那套设定换了一个条件。数字仅描述这次仿真，不能拿去给常规 PushT 排名，也推不出真机器的毫米公差。

- 拿 [gym-pusht 0.1.8](https://github.com/huggingface/gym-pusht) 从录制时的开局重放了 8,060 步。原来 100 段都在各自的最后一步首次过线。重置时先设位置还是先设角度，会影响工件原点。[代码](study/tabletop.py)补偿了这段偏移，逐次核实起点。
- 画地图时，推杆从 (327,185) 出发。工件从 (185,327) 加上偏移出发，两轴都取 −30 到 +30，步长 2。目标在 (256,256)。工件与白框初始角度都为 45°。推杆按自身位置和速度追踪录下来的鼠标目标。需要延长时，录制结束后继续追最后一个目标。工件不能把推杆反推回去。两边都还在运行时，逐步检查过，白色推杆的位置相同。
- 覆盖率用重叠面积除以白框面积。首次严格超过 95% 或到所选末步就停，最多 150 步。调低过关线只查同一段轨迹有没有超过新线。先结束的那边停在末步。画面在每秒 10 个控制步之间插值。显示用压缩坐标，判定用原始数值。从第 1 步起，覆盖率与峰值相差不超过 10⁻¹⁰ 的控制步视作并列，点峰值跳到最早的一步。
- 我先看了两段的方向差异，才决定比较这两种等距离的移动。每段有 961 个起点，一共是 100 段录制的 96,100 次仿真。用整张图算一个成功率，换取样范围、步长和各点权重，数都会变。

**如果只变推杆起点呢？** 另做一轮，在两个坐标上分别从 ±15 的范围内均匀抽样，取 128 个推杆起点。工件在原位，12,800 次全过。检查 00 和 01 号，推杆起点在每个坐标上的跨度都超过 29 个单位，到接触前一步已经相差不到 10⁻⁹。沿用这批推杆起点，再让工件独立随机偏移，各坐标也取 ±15，过了 777 次。又从另外 32 个推杆起点复测表中四个偏移，全部 12,800 次与对应记录的过线结果一致。[复验记录](study/verified.json)

## 怎么复算

只看数字，用标准库跑 `python study/verify.py`，保持断言开启。它会核对[逐次记录](study/outcomes.csv.gz)、[每格汇总](study/summary.csv)、[另取的起点](study/checks.csv.gz)和过线表。输出里的 `x,y` 是偏移量。`peak` 和 `last` 分别为峰值和结束时覆盖率，`n` 是停止步数，`side` 记录推杆先往哪侧绕行。

要从录制重新仿真，在上面的环境里跑下列命令。只有第一条去下载资料。它会核实[五个数值数组的 146 个文件](study/data.sha256)，不需要视频、模型权重或显卡。

```sh
python study/source.py inputs
python study/replay.py inputs > original.json
python study/run.py --inputs inputs --tape 86
python study/run.py --inputs inputs --grid --random --tape 0 --stop 100 --out check
python study/verify.py --run check
```

要重建每一帧，用下面五条替换上面最后两条。中间文件约 700 MB。不同软件版本压缩出的文件可能不同，先核对数字再编码。

```sh
python study/run.py --inputs inputs --grid --random --stop 100 --out motion --save-motion
python study/verify.py --run motion
python study/encode.py motion study/outcomes.csv.gz new-takes
python study/finish.py inputs motion study/outcomes.csv.gz new-takes/finish.bin new-takes
python build.py --takes new-takes --manifest new-takes/run-0-100.json --out rebuilt
```

用现有材料重建网页只需 `python build.py`。完整离线文件用 `python build.py --offline --out offline`。标准页内置 00、01、50、65、86 号和整张计数地图，选择其他编号才从同一个站点读取那条轨迹。离线包已含全部回放。页面没有访问统计脚本。

```sh
python tests/smoke.py
python tests/test_printmap.py
python build.py --classroom
python -m pip install playwright
python -m playwright install chromium firefox webkit
python tests/browser.py chromium firefox webkit --all
python tests/classroom.py chromium firefox webkit
```

[PushT 原项目](https://github.com/real-stanford/diffusion_policy) · [录制来源与许可](NOTICE) · [程序和绘图许可](LICENSE)
