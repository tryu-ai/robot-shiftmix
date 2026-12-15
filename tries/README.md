# Three Tries · Would you accept one win?

**[Compare the two designs per course](https://tryu-ai.github.io/robot-shiftmix/tries/)** · [Check your own table](https://tryu-ai.github.io/robot-shiftmix/tries/#mine) · [Look at handoffs](https://tryu-ai.github.io/robot-shiftmix/tries/#flow) · [中文](README.zh.md)

[![The same two agents clear eight courses at least once. Require all three records to show a crossing and their designs clear six and eight.](cover.png)](https://tryu-ai.github.io/robot-shiftmix/tries/#three)

Which results would you review before the next test? Inspect 188 real crossing records from [RoboBuilder](https://arxiv.org/abs/2611.23855), or paste a small table from your spreadsheet. The analysis runs locally. Saving [index.html](index.html) is enough to use it offline. Opening a source link takes you to the publisher’s website.

### Take 30 seconds

1. [Start with the 11 common courses](https://tryu-ai.github.io/robot-shiftmix/tries/). GPT-6 Astra and GPT-6.1 Sol each submitted robots that cleared 8 at least once.
2. Choose **All 3**. The counts change to 6 and 8. Select Bumps L1 or Steps L1. You can follow each record back to its original file.
3. Try the stricter 9-course sample with IDs 0, 1 and 2. The difference shrinks to one course. The cases were chosen after seeing the data, on problems where all four agents had qualifying designs. This cannot rank general model capability.
4. [Review the 49 designs that crossed](https://tryu-ai.github.io/robot-shiftmix/tries/#all). Requiring three wins gives 37 supported, 6 with an observed miss, and 6 with insufficient evidence. The latter have ten unfilled slots. Look for original records before rerunning anything. One successful crossing was sufficient under the original rule.

### Bring a table

Choose a mode. Paste the header and rows from a spreadsheet or drop a UTF-8 CSV or TSV. Keep just the required columns and use anonymous letter-prefixed IDs. Up to 12,000 rows and 1 MB. Use `pass`, `fail` or `unknown` for results. The page rejects contradictory steps, duplicates and unrecognized values. Use the planned count to flag missing cases, then verify the actual roster yourself.

| Mode | Columns | Interpretation |
| --- | --- | --- |
| [Repeat tests](repeat.csv) | `case_id,record,result` | One unchanged design under the same conditions, up to three distinct observations. The numbers identify records, not an execution order. |
| [Retries and handoffs](flow.csv) | `job_id,step,route,result` | A job starts at step 1 with `primary`. A failure can be followed by another primary attempt, `backup` or `human`. Steps must be consecutive. A completed job with any human involvement stays human-assisted. |

The handoff example is fictional. Out of 10 jobs, 5 finish on the first attempt, 1 after a primary retry, 1 with backup, 1 with human assistance, 1 has no recorded pass, and 1 is pending. Crediting all 8 completions to the first system would conflate different paths.

Export an ID-free count summary or a per-case CSV that contains your IDs. The app has no remote parser, trackers or persistence API. Clear both inputs before leaving a shared computer. The browser, extensions, clipboard and downloaded files are separate. Keep sensitive records out.

### Verify the work

[What changed and what did not](study/README.md) · [All 67 designs](study/crossings.csv) · [Every comparison](study/thresholds.csv) · [Independent SQL](study/recount.sql) · [Attribution](NOTICE)

```sh
python3 build.py
node tests/core.cjs
python3 tests/browser.py
```

The builder uses the standard library. Core checks use Node.js 22 or newer. Browser checks need Playwright, Chrome, Firefox and WebKit. See [the reproduction notes](study/README.md) for the pinned sources and a second calculation from raw inputs.

Software under the [Apache 2.0 license](../LICENSE). Adapted data from Ghadi Nehme, Dahyun Nam, Akshay Govind Srinivasan and Faez Ahmed, *RoboBuilder* (2026), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We selected and regrouped source records. This is independent work.
