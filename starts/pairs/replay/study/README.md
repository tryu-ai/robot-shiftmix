# Can you find the clip behind a failure?

In [this report](https://github.com/Prithvijai/vla_panda_arm/blob/87751a722f7044490a0b75562c2a69ef9bf142d6/results/libero_eval/eval_info.json), **four passes and six misses** share the filename `eval_episode_1.mp4`. It is the second recorded episode of ten different tasks. The task directory is the part of the path that tells them apart. [Try the ten labels](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/#why) · [Derived values](collision.json)

## How many reports had this property?

We reused the [two search samples](../../study/README.md) from 15 December 2026, deduplicated by Git blob. Of the 89 reports, 87 had `per_task` arrays with 3,398 trials. We set aside the two grouped reports (20 trials). For each report we checked references in their original order, task by task. We kept a reference only if its final three segments matched the expected directory and zero-based position in the task. All 3,141 references agreed. We grouped them **within each report** by basename alone to measure ambiguity.

| Condition | Reports | Repositories | References | Among those, reported failures |
|---|---:|---:|---:|---:|
| Has a standard reference | 83 | 27 | 3,141 | 1,291 |
| Shares a filename with another trial | 52 | 13 | 2,963 | 1,165 |
| Shares a filename with a different outcome | 44 | 9 | 2,628 | 1,061 |
| File listed beside the report at the expected relative path | 18 | 10 | 113 | 60 |

These are overlapping sets. The first three concern strings and labels. The last uses the Git tree for each report's revision, starting at the directory containing that report. We checked for a blob named exactly `videos/<group>_<id>/eval_episode_<row>.mp4` with a positive size up to 512 MiB. All relevant trees reported complete listings. A matching entry says nothing about its contents or playability. A missing entry can reflect selective publishing, a different folder layout or separate video storage.

In the [73 → 82 comparison](../../study/README.md) we could identify **13 lost wins and 26 requested paths**. None of the 26 matched that public tree check. The tool can produce a retrieval list in this case. A person with the original folders can complete the review.

There were 306 filename groups with mixed outcomes. Three repositories contributed 860, 860 and 556 of the 2,628 references in those groups. The two examples on this page were chosen after inspection. The sample describes particular files and makes no estimate of how often people open the wrong clip.

## A separate playback test

We used [one complete public directory](https://github.com/Mohsin-Ali-Mirza/vla-research/tree/7eb384288e1d5a5a1577c9dfa9f4cb8810cf6c0c/videos/smolvla/only_pick_up_the_soup_for_10_tasks) containing ten recordings called `eval_episode_0.mp4`. They were filed under ten task directories. Each video and its Git blob matched the [manifest](compatibility.json).

- Reading the original JSON alone selected eight failures, with task IDs 1, 2, 3, 4, 5, 6, 7 and 9. Collecting that list gave the original 6,264-byte report and 1,034,206 bytes of selected media. Two pass clips stayed out of the archive.
- All ten original H.264 files played to the end locally in Chrome, Firefox and WebKit. A separate full decode with FFmpeg checked 2,561 frames in 1,191,261 bytes of media. This verifies selection, retrieval and playback. The underlying labels are the report authors' observations.

## Check the numbers

Run from `starts/pairs/replay`. Node.js is sufficient, with no package install.

```sh
node study/verify.cjs
node study/verify.cjs /path/to/only_pick_up_the_soup_for_10_tasks /path/to/libero_eval/eval_info.json
```

The first command checks [the per-report counts](slots.csv) against the [survey](../../study/survey.csv), recalculates totals and checks manifest arithmetic. The second also checks the two original examples above, including media digests, and exercises the same matcher as the page. Supply your own copies of the pinned input files. The public counts use the survey's anonymous repository numbers and blob IDs. Repeating the entire tree search requires the original repository and path mapping. It is not included with the counts.

| CSV field | Unit per report |
|---|---|
| `id`, `repository` | IDs from the parent sample |
| `trials`, `refs`, `fail_refs` | Outcome rows, valid references, failure references |
| `reused_leaf`, `reused_failures` | References sharing a basename, failures among those references |
| `mixed_sets` | Distinct basenames used by both outcomes |
| `mixed_refs`, `mixed_failures` | All references in those groups, failures among them |
| `standard_blobs`, `standard_fails` | Tree matches at the expected location, failures among those matches |

LeRobot source for [render filenames](https://github.com/huggingface/lerobot/blob/8912ef53d00283fb39fcceeeda51c014ad547f6a/src/lerobot/scripts/lerobot_eval.py#L690-L714), [task folders](https://github.com/huggingface/lerobot/blob/8912ef53d00283fb39fcceeeda51c014ad547f6a/src/lerobot/scripts/lerobot_eval.py#L1086-L1090) and [per-episode outcomes](https://github.com/huggingface/lerobot/blob/8912ef53d00283fb39fcceeeda51c014ad547f6a/src/lerobot/scripts/lerobot_eval.py#L765-L797). [Replay guide](../README.md) · [中文使用说明](../README.zh.md) · [Credits](../NOTICE)
