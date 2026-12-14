# Five for five. By when?

**[Move the ten-minute cutoff](https://tryu-ai.github.io/robot-shiftmix/clock/)** · [Change the arm mix](https://tryu-ai.github.io/robot-shiftmix/clock/#mix) · [Use your CSV](https://tryu-ai.github.io/robot-shiftmix/clock/#own) · [中文](README.zh.md)

Two robot configurations each passed five of five assembly trials. With the same ten-minute limit, A leads on the first report, they tie on the last report and B leads at session end. **Which event counts in your acceptance test?**

[![A scores 5, 4, 3 and B scores 4, 4, 4 on three clocks at ten minutes. Both have five final successes.](cover.png)](https://tryu-ai.github.io/robot-shiftmix/clock/)

These are ten released two-pair assembly trials from [Jia et al., Agent as Policy for Robotic Manipulation](https://arxiv.org/abs/2609.12541). A is GPT-6 Astra high and B is medium. Every score combines a final success label with an event logged by the cutoff. **These logs cannot tell us when assembly physically finished.** The authors did not set this ten-minute requirement. This is an independent, retrospective check.

## See what changes the decision

1. Open **Cross cutoff** under the results. At ten minutes just two trials change their count. A02 has reports at about 591 and 637 seconds, then the session ends at 660. A04 has a report at about 581 and ends at 615. Buttons round up to the earliest whole-second cutoff that includes the event.
2. Try [eleven minutes](https://tryu-ai.github.io/robot-shiftmix/clock/#eleven). All three counts become 5 vs 4. Only two of the 15 pairs with complete reports reverse order across clocks at any whole-second cutoff.
3. Return to ten minutes and [compare arms](https://tryu-ai.github.io/robot-shiftmix/clock/#mix). At session end the left arm gives 2/2 vs 4/4, the right 1/3 vs 0/1. Pooled rates are **60% vs 80%**. With the same 50/50 mix they become **66.7% vs 50%**. One cell has just one trial. Weights cannot control for unobserved differences.
4. Read the [check with 15 additional runs](study/README.md#extra). The change of order disappears when we expand the sample and measure **session endings alone**. Those additional runs lack comparable human labels. No inference about overall model quality follows.

## Check your own records

Download the [English](index.html) or [Chinese](zh/index.html) file and open it offline. Everything needed is in one HTML file. The optional command line requires Node 20+ and this directory, with no package installation.

```sh
node check.cjs 600 arm-example.csv
node check.cjs 660 example.csv
```

Paste a table or open a file. [Five-column example](example.csv) · [With arm codes](arm-example.csv) · [Eight configurations with missing slots](comparison.csv)

```csv
group,success,first_s,last_s,end_s,stratum
alpha,1,50.8,51,61,left
alpha,0,50,55,68,right
beta,1,52,55,57,left
beta,?,?,?,?,right
```

- One row per planned trial, including failures and unknowns. Use `1`, `0` and `?` for final outcomes. A missing time is `?` or empty. Enter elapsed seconds from **one agreed start** in chronological order. Times may repeat. Use ordinary decimals without exponents or leading zero padding.
- Omit the entire sixth column or fill every category code. Use up to eight categories such as station or difficulty. The same categories must occur on both sides for a common mix. With two, use the slider. Otherwise the weights are equal. Match definitions across teams before using a rate.
- UTF-8, comma or tab separators, no quotes or interior blank lines. Codes begin with a letter or number and can include combining marks, spaces, `_`, `.`, `-` and parentheses. Use at most 40 characters per code. Limits are 2 MiB, 20,000 rows, 32 groups, 604800 seconds and six fractional digits.
- A final failure or known late time rules out a hit. Otherwise a missing outcome or event remains unresolved. Bounds are conservative per clock. The app never infers a missing event from a different clock. Group rates use all planned rows, including placeholders. A definitive lead requires disjoint bounds.
- JSON lists counts in group order. `yes` is the definite count and `maybe` the extra possible count. `split` counts rows crossing the cutoff, `open` counts rows with an unresolved event. These sets can overlap. The row filter does not change totals. A comparison of `1` favors A, `-1` favors B, `0` is a tie and `null` is unresolved. For two groups with categories, `common_mix` uses session end, with category codes sorted in UTF-16 order and stripped from the output. Divide each weight by the sum of weights. The CLI uses equal weights and lists all groups. Pairwise comparisons require exactly two. The UI exports only the displayed group selection.

There is no telemetry, persistent app storage or data upload. Visiting the site, downloading files or opening links uses the network. Keep private records offline on a trusted device. Use aliases. Totals for small groups can be identifying even without labels. Review exports before sharing.

## Reproduce

From this folder, run Python 3.10+ without optimization and Node 20+.

```sh
python3 -I study/audit.py
python3 -I study/extension.py
python3 -I build.py --check
node --test tests/check.cjs
```

Run `python3 -I build.py` after changing the app. Optional UI checks use Python Playwright with local Chrome, Firefox and WebKit. Set `CLOCK_CHROMIUM_CHANNEL` to an empty string for bundled Chromium. Run `python3 -I tests/browser.py` and `python3 -I tests/cover.py`. Browser tests include disconnected file import, exports, 20,000 rows and both languages.

[Data, reference replay and limitations](study/README.md) · [Source notices](NOTICE) · [Apache-2.0 code](../LICENSE) · [Task mix](../README.md)

Adapted from Agent as Policy by Jia, Lin, Zhang, Zhang and Jiang, 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and the AgP metrics and result tables. Please retain the attribution and change notes when reusing the data. If a real acceptance rule is missing, an invented five-row example is enough for an [issue](https://github.com/tryu-ai/robot-shiftmix/issues). Never submit logs or identifying details.
