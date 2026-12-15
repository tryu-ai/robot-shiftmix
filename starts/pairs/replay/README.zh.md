# Trial Pairs / 录像回看

**换了模型，之前能做对的哪一次失败了？** 打开一轮 LeRobot 评测，直接看失败片段。加上第二轮，同一次尝试的两段录像会并排显示。遇到可疑标签，暂停、点一下，记下具体时刻。

[播放 2.6 秒示例](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/zh/) · [打开自己的评测](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/zh/#mine) · [下载两轮示例](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/demo/runs.zip) · [English](README.md)

[![同一个起点，两次推动的结果。A 进圈，B 错过。](cover-zh.png)](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/zh/)

## 一分钟试用

1. 按「播放」。两轮各过两关，只有一关两次都过了。把筛选切到「失败 → 成功」，就能看见另一关如何补回这一分。
2. 在电脑上选择下面的 `run-A` 目录。浏览器直接读取本机文件。离线使用可在 [中文版 HTML](zh/index.html) 点 GitHub 的 **Download raw file**，下载后双击打开。需要浏览器支持选目录并能解码录像。
3. 暂停或拖动时间条，在对应一侧点「与标签相符」「标签可疑」或「再看一次」。再点记录的时间就能跳回去。两边按经过的秒数大致对齐，短片先结束就停在末尾。
4. 关页前点「保存标记」。重新打开原文件，点「恢复标记」。只有报告和录像的 SHA-256 都相同，标记才会回到对应记录。「导出当前清单 TSV」按每侧一行，包含任务、编号、相对路径、原始成败以及已做的标记。

```text
run-A/
  eval_info.json
  videos/
    libero_spatial_0/
      eval_episode_0.mp4
      eval_episode_1.mp4
    libero_spatial_1/
      eval_episode_0.mp4
```

## 录像还在服务器上

先点「仅报告」，分别打开两次运行的原始 `eval_info.json`。选「成功 → 失败」。部分试次缺路径时，勾选「仅保留路径齐全的试次」。导出清单，把它和 [collect.py](collect.py) 放到存录像的机器上。下列命令只用 Python 3.11 或更新版本的标准库。替换成自己的目录名。

```sh
python3 collect.py replay-lost.tsv --a run-A --b run-B
python3 collect.py replay-lost.tsv --a run-A --b run-B --write review.zip
```

第一行只查数量和大小。第二行核对原始报告，打包两份完整报告和入选录像，再校验压缩包。示例里这一对只需要 **2 段录像，共 144,075 字节**。解压后分别选 `A` 和 `B` 文件夹。没有取回的片段会显示缺失。

单轮选「失败」，用 `python3 collect.py replay-fail.tsv --a run-A`。成功退出码是 0，预查缺片为 3，输入或写入错误为 2。运行期间保持源文件不变。目标目录需支持硬链接。缺片、空文件、路径冲突或输出文件已存在时停止写入。

**复核文件请留在自己的环境里。** 原始报告可能包含用户名、绝对路径等元数据。TSV 有任务名。标记 JSON 有文件指纹、行号、判断和时间。网页在本机读文件，不设埋点或远端存储。访问在线页面会向网站发起页面请求，点击外部链接会访问对应网站。

## 回放如何对应到试次

- **一轮。** 支持 `per_task` 数组，读取 `metrics.successes` 或 `metrics.per_episode`。逐条核对 `metrics.video_paths` 末三段是否为 `videos/<组名>_<任务号>/eval_episode_<行号>.mp4`。每个任务从第 0 行算起，显式试次编号也要与行号相符。前缀可以变化。只使用本轮原始文件夹，跳过多出的录像。
- **两轮。** 同一任务组、任务号、种子和试次编号均唯一对齐，才比较成败。已知初态编号冲突时分开列出，缺少初态编号会提示。要核对起始画面，可用[开局对照](../../README.zh.md)。
- **旧报告。** 如果只有成败数组，逐轮查看。要估算最多和最少可能丢几次，或读取支持的分组格式，打开[逐次配对](../README.zh.md)。
- **验证。** 找到文件、读出首帧、人工确认标签分别记录。[一份公开报告](study/README.md)里，10 条 `eval_episode_1.mp4` 的结果是 4 次成功、6 次失败，靠目录才能区分。[另一份公开评测](study/compatibility.json)标为失败的 8 次各自找到了对应原片。网页示例全部用独立仿真生成。

每轮报告上限 16 MiB、2,048 个任务、50,000 条试次、110,000 个所选文件。匹配录像的组名用英文字母和数字，首字符后可含 `_`、`-` 和 `.`。单片播放上限 512 MiB。标记需在支持 Web Crypto 的本机文件或 HTTPS 页面操作，单片最多 128 MiB，每次恢复最多读取 4 GiB。

## 本地复验

在仓库的 `starts/pairs/replay` 目录执行。构建和数据检查只需要 Python 和 Node.js。

```sh
python3 -I -S build.py --check
node tests/core.cjs
python3 -I -S tests/collect_cases.py
node study/verify.cjs
```

浏览器测试需要 Python Playwright 和对应浏览器。运行 `python3 tests/browser.py --channel chrome`，再把最后一项换成 `firefox`、`webkit`。第一项需装好 Chrome。[抽样方法和两份原始输入的核对方式](study/README.md)。

[仿真](demo/simulate.py)以两根滑动轴控制推杆。两轮从相同的四种摆放开始，使用不同的预设偏移。种子 41 到 44 只作配对标识。最后保存的一帧里，圆盘中心距目标 26 毫米以内算成功。全程不用训练权重。

```sh
python3 demo/simulate.py
python3 demo/simulate.py --save new-runs
python3 demo/freeze.py new-runs new-runs.zip
```

复验环境为 Python 3.11、MuJoCo 3.3.0、NumPy 1.26.4 和可编码 H.264 的 FFmpeg 8.1。渲染需要 OpenGL。平台和编码器版本可能改变产物字节，构建脚本按摘要核对随附的[示例包](demo/runs.zip)。

[Apache 2.0](../../../LICENSE) · [来源](NOTICE) · [用虚构的小例子反馈问题](https://github.com/tryu-ai/robot-shiftmix/issues)
