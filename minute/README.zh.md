# Frame Clock · 给演示视频加计时条

[**在浏览器生成静音 MP4**](https://tryu-ai.github.io/robot-shiftmix/minute/zh/) · [同样的 869 次成功，三种计时](https://tryu-ai.github.io/robot-shiftmix/minute/zh/#study) · [English](README.md) · [成片示例](demo/sim-2x.mp4)

[![仿真推盘演示，计时条显示 2 倍速和原片时间](cover-zh.png)](https://tryu-ai.github.io/robot-shiftmix/minute/zh/)

选本机视频，设好倍速，下载一份带标注的新片。**计时条加在下方，原画面没有遮挡。** 内置 65 帧的仿真示例可以直接试。把[完整网页](https://raw.githubusercontent.com/tryu-ai/robot-shiftmix/main/minute/zh/index.html)另存为 `frame-clock.html` 即可离线用。

## 该选哪一个？

| 手里有什么 | 选择 | 成片会显示什么 |
| --- | --- | --- |
| 一段原速录像 | 加速并标注，填 2 到 120 的整数 N | 从第 0 帧起，每 N 帧保留一帧。显示 N 倍速和原片中的时间 |
| 已经剪好，整段倍速已知且固定 | 只加标签，填 0.001 到 1,000 之间的倍数 | 保持现有速度，显示所填倍数和当前片内时间 |
| 录像中的每一帧都能对上设备采集时间 | 逐帧时间 | 相对首帧的采集时间，以及下次采样间隔与单帧播放时长之比。最后一帧标 END |

例如，25 fps 下相邻画面只隔 0.04 秒。如果设备的两次采样隔了 0.8 秒，这一帧会写 **20x**。空档里机械臂怎么动，单靠两帧无法得知。剪过、抽过帧的录像需要重新对齐。不能用文件帧率倒推真实采集时间。

仿真请勾选「仿真」。中途变速请按段分别处理，成片再核对一次。[RoboCup@Home 评分项 S-V7](https://athome.robocup.org/rules/submission-review-criteria/)关注加速片段是否全程标倍速。[IEEE RAS 的演示建议](https://www.ieee-ras.org/publications/how-to-make-a-good-robot-video/)还涉及剪辑和外部辅助信息。

## 用自己的片子

网页版处理从时间零开始的单路恒定帧率 H.264 MP4。方形像素、无旋转、标准动态范围。宽 320–1,920、高 128–1,920，宽高均为偶数，总像素最多 2,073,600。每秒 1–60 帧，片长不超过 3 分钟，输入不超过 256 MiB，预估编码体积上限 132 MiB。需要浏览器支持 WebCodecs 和 H.264 编解码。导出时重新编码、移除音频，画面整体变高。提交前核对主办方的分辨率和音频要求。

视频和时间表只在浏览器内处理，无需账号。示例、程序和公开统计都在同一个文件里。工具不保存使用记录。分享统计图的条件链接只包含机型分组和时限。导出成片仍能看到原片里的人脸、屏幕和环境，发布前请自行检查。

### 有逐帧采集时间时

用 UTF-8 的纯数字 CSV 或 TSV，每行一帧，按原始顺序从 0 连续编号。以下三帧示例对应 25 fps。

```csv
frame_index,capture_s,timestamp
0,135.70,0
1,135.74,0.04
2,136.54,0.08
```

- `capture_s` 可写作 `observation.capture_timestamp`，秒数严格递增。可选的 `timestamp` 核对播放时间是否等于帧号除以播放帧率。
- 只保留这些列，无引号。2 至 120,000 帧，最多 10 MiB，时长不足一天。准确帧率可直接写 `30000/1001`。
- 只想导出 SRT 或 WebVTT 字幕时不用选视频。每帧一条字幕，毫秒精度。播放器可能跳过短字幕，需要保证逐帧显示时请导出 MP4。

## 批量处理前先试一段

以下命令在 `minute/` 目录运行，使用 Python 3.11 以上版本。CSV 转字幕只需要标准库。MP4 导出需要 Pillow 10.1 以上版本、FFmpeg、ffprobe 和 libx264，读取 Parquet 需安装 PyArrow。

```sh
unzip -n ../starts/pairs/replay/demo/runs.zip A/videos/puck_0/eval_episode_0.mp4 -d example
python render.py example/A/videos/puck_0/eval_episode_0.mp4 --speedup 2 --simulation --out demo-out.mp4

# 换成自己的文件
python render.py edited.mp4 --label 1.5 --out labeled.mp4
python render.py clip.mp4 --times times.csv --out timed.mp4
python stamp.py times.csv --fps 25 --format vtt --out times.vtt
python stamp.py file-000.parquet --episode 0 --fps 15 --format csv --out relative.csv
```

`render.py` 还接受 MOV，尺寸单边最大 4,096 像素，1–240 fps，最多 120,000 帧。输出请用支持硬链接的文件系统和新文件名。加速后按原帧率播放，帧数按原帧数除以 N 向上取整，因此总时长最多比精确相除多出不足一帧。

Parquet 需在同一文件中包含一段完整记录。表中有 `episode_index` 时用 `--episode` 选一段。默认读 `observation.capture_timestamp`，其他真实采集秒数列可用 `--capture` 指定。导出的 CSV 只带帧号和相对时间。合成前先确认片段和逐帧顺序一致。

## 同样的成功，一分钟内有多少条？

在[这版公开记录](https://huggingface.co/datasets/RoboColosseum/RoboColosseum-25K/tree/92ce78c1e34068547a8a7759736671081373316b)中，7,669 条已配对的试验同时有三种时间，其中标为成功的有 869 条。设上限为 60 秒，按帧数除以标称帧率计有 **869** 条，首帧至末帧的采集跨度有 **207** 条，按记录的起止时间差有 **89** 条。受 800 帧上限和 15 或 30 fps 影响，播放一栏全过是必然结果。三者都不能确定完成动作的时刻。[自己改时限](https://tryu-ai.github.io/robot-shiftmix/minute/zh/#study/pooled/60) · [复算方法和未通过检验的选型假设](study/README.md) · [构建和测试](README.md#build-and-check)

原创代码、分析与示例采用 [Apache-2.0](../LICENSE)。视频组件 Mediabunny 保留 [MPL-2.0](vendor/MPL-2.0.txt)。[来源与署名](NOTICE)
