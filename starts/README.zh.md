# Same Start? · 跑机器人评测前，先比两次开局

**[比两张 PNG](https://tryu-ai.github.io/robot-shiftmix/starts/zh/#png) · [核对两份清单](https://tryu-ai.github.io/robot-shiftmix/starts/zh/#logs) · [查任务](https://tryu-ai.github.io/robot-shiftmix/starts/zh/#banks) · [下载 Python 工具包](https://tryu-ai.github.io/robot-shiftmix/starts/startcheck.zip) · [English](README.md)**

如果已有两份 LeRobot `eval_info.json`，可用 [Trial Pairs](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/#mine) 定位哪些试次从成功变为失败，检查缺失的编号。另有 [LeRobot 环境的 400 次独立启动记录](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/zh/#probe)。

任务、种子、稳定后的状态向量全都相同，两次开局的灶台却相差 15.62 毫米。主画面 65,536 个像素里，有 7,590 个值不同。[拖动阈值看差异](https://tryu-ai.github.io/robot-shiftmix/starts/zh/#first)，也看看[只差九个像素的反例](https://tryu-ai.github.io/robot-shiftmix/starts/zh/#tiny)。

比较两个策略前，先留下**各自第一次出手前**看到的画面。可以在加载模型之前做这一步。

## 按手头材料选入口

- **两张图片**。从同一台相机按原始尺寸导出两张不透明的 8 位 RGB 或灰度 PNG。网页逐像素计算 `max(|ΔR|, |ΔG|, |ΔB|) > 阈值`，可导出 256 档计数。浏览器解码到 sRGB，色彩配置可能影响结果。阈值调到 1 会滤掉一级的差异。任何阈值都不能证明整个场景一致。
- **一份代码目录**。用命令行对照 [160 个任务的文件记录](study/banks.csv)。文件缺失或哈希不符保留为未知。实测版本有四个初始状态数组为空，只查文件存不存在会漏掉。
- **两份运行清单**。按任务组、任务编号、种子和重复号配对。加上计划还能看出两边都没执行的任务。网页或命令行都可用。内置实测有 50 对存在画面等差异，26 对只有状态字节不同，4 对已比项目一致。
- **已安装模拟器**。开两个独立进程，对比起始场景，不需要模型。

网页可保存到本地断网使用。代码和示例随页面提供，输入留在浏览器中。首次下载工具包和打开外部链接需要网络。任务组名、位姿、摘要与导出表仍可能暴露信息，请自行保管。

## 两种不需要额外装包的检查

解压后进入 `startcheck/`，或在源码的 `starts/` 目录运行。需要 Python 3.10 及以上。

```sh
python3 startcheck.py diff examples/left.csv examples/right.csv --plan examples/plan.csv
python3 startcheck.py banks /path/to/LIBERO-PRO
python3 startcheck.py banks /path/to/LIBERO-PRO --suite libero_spatial_task --task 3
```

CSV 写入标准输出，计数写到标准错误。只看计数可加 `--summary`。退出码 **0** 代表本次可比项一致，或识别出非空文件组合。**1** 表示有记录需要核对。**2** 表示输入或执行错误。使用随包示例及对应版本目录，上面三条命令都应返回 1。`banks` 只比文件哈希，不反序列化数组，不能据此确认代码、场景资产或运行环境的版本。

## 可选的模拟器检查

只运行可信的代码和资产。实测系统是 macOS arm64、Python 3.11、robosuite 1.5.2、MuJoCo 3.3.0 和 NumPy 1.26.4。详见[环境记录](https://github.com/tryu-ai/robot-shiftmix/blob/main/starts/study/env-mac.txt)与[复核步骤](https://github.com/tryu-ai/robot-shiftmix/tree/main/starts/study)。模拟器依赖远大于工具包。

```sh
# 在依赖就绪、能正常渲染的独立环境中运行
git clone https://github.com/RLinf/LIBERO-PRO.git LIBERO-PRO
git -C LIBERO-PRO checkout --detach d1e11fb181b8544487d27742c0caa3a4d46452ad
export PYTHONPATH="$PWD/LIBERO-PRO"
python3 repeat.py --suite libero_spatial_swap --task 1 --seed 4 --control --save openings
python3 startcheck.py diff openings/normal-left.csv openings/normal-right.csv
```

`--save` 要写进**新目录**，其中只保留清单。脚本在本机临时目录比较画面，先比对所选的两个文件哈希，再读取对应初始状态。文件缺失、变化或初始状态为空都会中止。`--verbose` 可能显示本地路径，请只在私有环境开启。

常规组启动两个进程，各自重置、恢复选中的向量并执行 15 步稳定动作。`--control` 额外启动两个隔离的进程，在重置前多固定一次 NumPy 旧版随机流。这会改变实验条件。请勿直接照搬到多个任务共用的进程，其他随机行为也可能改变。每次实测的位移可能不同。

## 在现有评测循环中采集

采集数组需要 NumPy。以下函数适合直接使用 LIBERO-PRO 包装器的情况，传入的是稳定后的原始观测。如果还有裁剪、翻转、缩放或编码，另存模型实际收到的数据再查一次。

```python
from pathlib import Path
import startcheck as sc

def capture(env, obs, selected_vector, definition_path, suite, task, seed, row, rep):
    return sc.libero_opening(
        env, obs, suite=suite, task=task, seed=seed, row=row, repeat=rep,
        spec=Path(definition_path).read_bytes(), initial=selected_vector,
    )

# 每次开局将返回的一条记录加入 records，最后写入新文件
# sc.save("run-a.csv", records)
```

其他模拟器可调用 `sc.opening`，传入 `state`、`rgb` 和可选的 `depth`、`wrist`、`wrist_depth`。`fixtures` 是从稳定的静物名称到 `[x, y, z, qw, qx, qy, qz]` 的字典。位置单位为米，单位四元数的实部排在最前，两次使用同一坐标系。确实没有静物传空字典，未知传 `None`。名称取 UTF-8 编码的 SHA-256 十六进制前 32 位。哈希无法防止别人猜出常见名称。

## 怎样判断

- `changed` 表示行号、任务定义、初始向量、某路画面、静物集合或位姿出现了差异。有其他缺项时仍优先报告已见差异。
- `unknown` 表示缺少证据、只跑了一边、两边都没跑或不在计划里。
- `state_only` 代表只有稳定后的状态字节出现差异。极小的浮点变化也会触发。
- `match` 的范围仅限已比较的字段。静物平移用欧氏距离，容差 0.001 毫米。四元数允许等价的正负表示，转角容差 0.000001 弧度。最大平移和最大转角可能来自不同物体。

文件采用受限的 ASCII CSV，表头见[示例清单](examples/left.csv)和[计划](examples/plan.csv)。不加引号，可带单个 UTF-8 BOM。每份最多 8 MiB、4,096 条，每条最多 20,000 字符、64 个静物。键不能重复。任务组名满足 `[a-z][a-z0-9_]{0,63}`。下标从零开始，不加多余前导零，最大为 2147483647。`?` 表示未知，`none` 表示确认没有静物。允许双方同时省略同一可选画面通道。定义文件按原始字节计算小写 SHA-256。数值数组先写入小端 NumPy 类型字符串、冒号、用 `x` 连接的各维长度、冒号，再加入 C 序字节。研究表中的原始数组摘要没有这个前缀。

## 实测与复算

在四组 LIBERO-PRO Swap 的 80 对常规开局中，37 对的稳定状态字节完全相同。**其中 33 对的主画面有差异。** 任务集合固定，最初 24 对在运行前就确定了。另一次用 RPent 本地接口的独立实验中，14 对主画面有变化，其中两对只差 5 或 9 个像素。[上游先前的发现](https://github.com/RLinf/RPent/issues/317#issuecomment-7606478592)启发了这组实验。[完整数据、成因与局限](https://github.com/tryu-ai/robot-shiftmix/tree/main/starts/study)。

在源码目录运行 `python3 study/verify.py` 可检查配套数据。`python3 tests/test_start.py` 跑标准库测试，安装 Node 与 NumPy 后有额外项目。`python3 build.py` 重建中英文页面和工具包。`python3 tests/browser.py` 需要 Playwright 及三种浏览器引擎，`--channel chrome` 可改用本机 Chrome。

[声明](NOTICE) · [Apache 2.0](https://github.com/tryu-ai/robot-shiftmix/blob/main/LICENSE) · [LIBERO 署名](study/LICENSE-LIBERO-PRO.txt)
