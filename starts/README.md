# Same Start? · Catch reset differences before running a robot policy

**[Compare two PNGs](https://tryu-ai.github.io/robot-shiftmix/starts/#png) · [Check paired logs](https://tryu-ai.github.io/robot-shiftmix/starts/#logs) · [Find a task](https://tryu-ai.github.io/robot-shiftmix/starts/#banks) · [Download the Python kit](https://tryu-ai.github.io/robot-shiftmix/starts/startcheck.zip) · [中文](README.zh.md)**

Already have two LeRobot `eval_info.json` files? [Trial Pairs](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/#mine) locates gains and losses and flags missing trial IDs. See [400 independent resets](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/#probe) on the LeRobot wrapper.

Same task, same seed, same settled state bytes. The stove is 15.62 mm away from its first position. The main view differs at 7,590 of 65,536 pixels. [Move the threshold](https://tryu-ai.github.io/robot-shiftmix/starts/#first) or inspect a separate [nine-pixel counterexample](https://tryu-ai.github.io/robot-shiftmix/starts/#tiny).

If you are comparing two policies, save what each saw **before its first action**. These checks work without a model. You can run them before spending time on a full evaluation.

## Pick what you have

- **Two frames** · Choose opaque 8-bit RGB or grayscale PNGs at the same native resolution. The page reports `max(|ΔR|, |ΔG|, |ΔB|) > threshold` per pixel and exports counts for all 256 thresholds. Browser decoding to sRGB can affect the result. A threshold of 1 hides single-level changes. No threshold proves that two starts are equivalent.
- **One checkout** · Compare task definitions and initial-state files against the 160-task [catalog](study/banks.csv). Missing or different files stay unresolved. On the measured revision four arrays are empty. File existence alone misses these.
- **Two logs** · Join by suite, task, seed and repetition. Add a plan to catch cases absent from both sides. View flags in your browser or use the CLI in a test job. The example has 50 changed pairs, 26 with only a state discrepancy and 4 matches.
- **An installed simulator** · Run two fresh processes and inspect the first differing signals. There is no policy dependency.

Save the page for offline use. Its code and examples are embedded. It does not upload inputs. External links and downloading the separate kit require a connection. Fingerprints, transforms, suite names and exported results can still expose details. Keep your own files private.

## No dependencies for the first two checks

Unpack the kit, open `startcheck/`, or run in this repository's `starts/` directory. Use Python 3.10+.

```sh
python3 startcheck.py diff examples/left.csv examples/right.csv --plan examples/plan.csv
python3 startcheck.py banks /path/to/LIBERO-PRO
python3 startcheck.py banks /path/to/LIBERO-PRO --suite libero_spatial_task --task 3
```

Each command writes CSV to stdout and counts to stderr. Add `--summary` to omit the CSV. Exit **0** for agreement on the recorded checks or recognized nonempty banks, **1** for review, **2** for malformed input or an error. All three commands above should return 1 with the supplied logs and matching checkout. `banks` checks byte hashes, never deserializes arrays and cannot certify code, asset or environment versions.

## Optional simulator probe

Only run trusted simulator code and assets. The recorded setup used macOS arm64, Python 3.11, robosuite 1.5.2, MuJoCo 3.3.0 and NumPy 1.26.4. See the [tested environment](https://github.com/tryu-ai/robot-shiftmix/blob/main/starts/study/env-mac.txt) and [reproduction procedure](https://github.com/tryu-ai/robot-shiftmix/tree/main/starts/study) for the exact packages and platform limitations. The simulator has much larger dependencies than the kit.

```sh
# In an environment with those dependencies and a working renderer
git clone https://github.com/RLinf/LIBERO-PRO.git LIBERO-PRO
git -C LIBERO-PRO checkout --detach d1e11fb181b8544487d27742c0caa3a4d46452ad
export PYTHONPATH="$PWD/LIBERO-PRO"
python3 repeat.py --suite libero_spatial_swap --task 1 --seed 4 --control --save openings
python3 startcheck.py diff openings/normal-left.csv openings/normal-right.csv
```

The optional `--save` takes a **new** directory. Only small manifests persist there. The probe uses temporary local frame files for counting pixels. It verifies the two selected file hashes, then reads the known state array locally. A missing, unexpected or empty bank stops the probe. Use `--verbose` only in private logs.

The two normal processes each reset, restore the selected vector and settle for 15 steps. `--control` adds two isolated processes with NumPy's legacy stream additionally seeded immediately before reset. This changes the protocol and is a diagnostic comparison. Setting process-global random state inside shared workers could change other experiments. Fresh runs can produce different shifts.

## Record a check in an existing loop

Capture actual arrays with NumPy available. The helper below assumes a direct LIBERO-PRO wrapper and the raw observation after settling. Capture processed model inputs separately if your evaluation crops, flips, rescales or encodes them.

```python
from pathlib import Path
import startcheck as sc

def capture(env, obs, selected_vector, definition_path, suite, task, seed, row, rep):
    return sc.libero_opening(
        env, obs, suite=suite, task=task, seed=seed, row=row, repeat=rep,
        spec=Path(definition_path).read_bytes(), initial=selected_vector,
    )

# Collect each returned string in records, once per start.
# sc.save("run-a.csv", records)  # new file only
```

For another simulator use `sc.opening` directly. Pass `state`, `rgb`, optional `depth`, `wrist`, `wrist_depth`, and `fixtures` as a mapping of stable names to `[x, y, z, qw, qx, qy, qz]` in metres and scalar-first unit quaternions. Compare in the same frame. Use an empty mapping for a verified empty set or `None` when unknown. Each fixture name becomes the first 32 hex characters of its UTF-8 SHA-256. Names can be guessed from hashes.

## Read the result

`changed` means a recorded difference in row, definition, initial state, camera stream, fixture set or pose. It takes precedence over missing evidence. `unknown` flags missing information, one-sided runs, unplanned keys or a missing pair. `state_only` isolates changed settled state bytes when the other recorded checks agree. Even tiny floating-point changes can do this. `match` covers only the fields inspected. Translation uses a Euclidean tolerance of 0.001 mm. Quaternion signs are interchangeable. Rotation tolerance is 0.000001 rad. Reported translation and rotation maxima can come from different fixtures.

The restricted ASCII CSV uses the exact headers in [left.csv](examples/left.csv) and [plan.csv](examples/plan.csv). No quoting. One optional UTF-8 BOM. File limit 8 MiB, 4,096 records, 20,000 characters per record and 64 fixtures. Keys must be unique. Suite names match `[a-z][a-z0-9_]{0,63}`. Indices are zero-based integers up to 2147483647, with no redundant leading zeros. `?` means missing. `none` means an observed empty fixture set. Both sides may omit the same optional camera streams. Other omissions are unresolved. SHA-256 hashes are lowercase. Definitions use raw bytes. Numeric arrays include the little-endian NumPy dtype string, a colon, dimensions joined with `x`, another colon and C-order bytes. The study's raw array fingerprints omit the prefix.

## Evidence and checks

In 80 ordinary pairs from four LIBERO-PRO Swap suites, 37 matched on settled state bytes. **33 of those 37 differed on main RGB.** This was a fixed sweep, with the first 24 specified before running. In a separate local RPent factory check, two of the 14 image differences involved only 5 or 9 pixels. The [prior upstream report](https://github.com/RLinf/RPent/issues/317#issuecomment-7606478592) motivated these measurements. [Full tables, mechanisms and limitations](https://github.com/tryu-ai/robot-shiftmix/tree/main/starts/study).

In the source tree, `python3 study/verify.py` checks the bundled evidence. `python3 tests/test_start.py` runs standard-library tests with optional Node and NumPy cases. `python3 build.py` regenerates both pages and the kit. `python3 tests/browser.py` uses Playwright with Chromium, Firefox and WebKit installed. Optional `--channel chrome` uses a local Chrome installation for Chromium.

[Notice](NOTICE) · [Apache 2.0](https://github.com/tryu-ai/robot-shiftmix/blob/main/LICENSE) · [LIBERO credit](study/LICENSE-LIBERO-PRO.txt)
