# Phase 05 — Compact operation window

BlooRAR now opens a compact native window for ZIP creation, extraction and verification. It can start as the only window in the process and can open the archive browser on request. The Windows x64 builds and notices are in [dist/phase-05](../dist/phase-05). The existing CLI command syntax is unchanged.

## Window and lifecycle

- The main window and operation window have separate IDs in Blood 0.0.28's `ui.app.Runner`. The pinned toolkit supplies independent top-level windows, per-window close handling, focusable controls and logical minimum sizes. The renderer, title bar theme, palettes and approved logo use the same UI and assets as the archive browser.
- The compact window opens at 520 × 418 logical points, with a minimum client area of 495 × 418. It supports EN-US and PT-BR. In an existing session it follows the selected theme and language. A standalone run defaults to the Windows preferences and accepts theme and language overrides.
- The title bar Close button or Escape opens a confirmation while the operation runs. **Keep working** dismisses the prompt. **Cancel operation** requests cooperative cancellation and keeps the window open through cleanup and the final report. The standard **Cancel** button requests the same cancellation directly. Once the worker reports its result, **Close** dismisses the window.
- **Open BlooRAR** creates a main window in the same process. **Return to BlooRAR** brings the existing one forward. The main window can close while the compact window remains open. Its **Show operation** action brings the compact window forward. One archive job at a time uses the shared worker.
- A completed report shows processed files or checked entries and their bytes. Incomplete extraction reports how many files were saved. Published files remain in place. On ZIP cancellation before publication, the staging file is discarded and no ZIP is published. The service's existing collision, integrity and publication rules still govern both entry points.

## Requests and progress

`gui/operation.blood` defines the archive descriptor and the standalone startup adapter. Both windows submit a typed job to the existing bounded command channel. The worker invokes the same service calls and replies with the existing report or typed failure. The main window sends a snapshot of the listed files, which the service revalidates. Standalone jobs list the requested path, then use the resulting origins and the same archive and destination policies. An input path can identify any supported RAR volume.

The internal startup syntax uses `BlooRAR.exe --operation [--light|--dark] [--en-us|--pt-br] COMMAND`. These commands exercise the future integration boundary.

```powershell
.\dist\phase-05\BlooRAR.exe --operation --light --en-us verify .\notes.zip
.\dist\phase-05\BlooRAR.exe --operation --dark --pt-br extract .\notes.zip .\out notes/todo.txt
.\dist\phase-05\BlooRAR.exe --operation create .\notes.zip .\notes
```

For a protected archive, the worker requests the existing native masked password dialog. The operation window owns that prompt when present. Password bytes are borrowed by the worker and cleared by the existing cleanup path. The startup adapter has no password option. Password entry is outside the transfer-rate sample.

- Overall progress uses measured uncompressed payload bytes. ZIP creation counts bytes after packing. Verification and extraction count decoded bytes. Selective solid RAR extraction also counts the prerequisite bytes it decodes to reach selected members. Preflight, integrity checks and final publication can take time outside the byte count.
- Creation counts files processed, extraction counts files published and verification counts entries checked. The recent item is a bounded sample of work started by the service. With parallel jobs it can be one of several items and may already have completed by the time it is displayed. Reliable per-item progress is unavailable with the current worker interfaces.
- A percentage appears only with a positive byte total. Preparation and zero-byte work have a textual status. When the bytes are processed, the display can show **Finishing** until the worker reports the result. That result determines success.
- The elapsed clock is monotonic. Recent speed uses byte deltas over a sample of at least one second after bytes first arrive. Estimated remaining time uses remaining bytes and that rate. The display says **Calculating** when a rate is unavailable or the sample has stalled. The estimate excludes unmeasured finalization. A password retry begins a new attempt and resets the counters.
- The Windows SDK calls added here read a monotonic tick count, restore a minimized BlooRAR window and ask Windows to activate that same window. Rendering stays in `pkg/ui`. The compiler pin, dependency lock and vendor notices carry forward.

## Captures

Actual windows captured with Win32 `PrintWindow` on a private desktop. Screenshots do not include the password dialog.

- [Light, EN-US, verification result](screenshots/phase-05-light.webp)
- [Light, EN-US, ZIP creation with recent speed and an estimated time remaining](screenshots/phase-05-light-progress.webp)
- [Dark, PT-BR, extraction in progress](screenshots/phase-05-dark-progress.webp)
- [Dark, PT-BR, close confirmation](screenshots/phase-05-dark-confirmation.webp)
- [Dark, PT-BR, cancellation result](screenshots/phase-05-dark.webp)

## Verification

The pinned compiler is Blood 0.0.28 (`905363dd`, store vintage `b6a0044a`). Test machine was Windows 11 Pro x64 build 26300 with local NTFS and one 100 percent display.

| Check | Observed result |
| --- | --- |
| `blood --frozen check --offline` | Exit 0. |
| `blood --frozen lint` | Exit 0. The baseline exited 1 with three warnings in `engine/rar_tests.blood`. Advisory diagnostics remain. |
| `BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --offline` | Exit 0. 24 executed, 24 passed, 0 skipped and 0 refused. |
| Release builds, Blood CPU target `generic` | Exit 0 for both GUI and CLI. |
| ZIP interoperability and protections | Independent ZIP checks, single and selected entries, folders, collisions, integrity, limits and partial output. Two filesystem symlink cases skipped with WinError 1314. The optional real entry larger than 4 GiB was outside this run. |
| CLI RAR interoperability | Variants and rules suite with 36 RAR variants. Multipart sets and faults suite used 23 sets from RAR 6.24 and 7.30. |
| CLI protected RAR | 52 RAR 5 archives and sets and 18 RAR 4 archives and sets, including confirmation of the existing RAR 4 password boundary. The fixtures use safe password input by the application. |
| GUI standalone and main window | Verified a small ZIP in an initially standalone window. Opened the main window, closed and reopened it, returned to that same window, and ran Verify from its toolbar to open the compact window. |
| GUI ZIP | Created a ZIP from a folder and one from a single file. Compared contents with Python's independent ZIP reader. Extracted only a selected folder and checked for an omitted sibling. Attempted creation over an existing ZIP and observed refusal. |
| GUI progress and close | A ZIP creation of 2 GiB of synthetic input showed a measured recent rate and estimated time remaining. In a separate run, confirming **Cancel operation** stopped creation before publishing the ZIP and removed the staging file. |
| GUI multipart and partial error | Extracted from part 2 of a four-volume set and compared contents byte for byte. For a separate ZIP, an existing destination file stayed intact, two other files were published, and the window reported the error and the two saved files. |
| GUI protected RAR and cancellation | The private-desktop test checked the native password field's mask and entered the fixture's existing password. Closing the operation window brought up a confirmation. Enter activated **Keep working**. Cancel stopped active extraction, leaving four complete published files in the final run. Their SHA-256 hashes matched, and no staging files remained. |
| Keyboard, UI Automation and size | Read the native UI Automation tree for the real compact windows and their button names. Tab moved focus from **Open BlooRAR** to **Close**. Enter confirmed the safe continuation action in PT-BR. Native close and the final Close button were exercised. A request below the logical minimum clamped the client size to 495 × 418. |

The lint fix propagates malformed fixture data. The damage test now requires more than 100 truncation checks across the fixtures and requires every tested truncation to fail cleanly. A mutation may be accepted when it leaves the checked result intact. The test checks that successful decoded names and sizes still match the fixture, and the fixture reader checks content checksums. The existing solid and filter cases still run.

The comparison suites used already available vendor executables for test fixtures, kept outside the distribution. Window automation sent input only to BlooRAR on a private desktop without switching the interactive desktop. No screen reader was run. Local command and automation logs are in `%TEMP%\bloorar-phase05`.

## Startup and memory

The pre-change executable was built before editing from the starting working tree using the pinned compiler and the same release and CPU options. The Phase 05 executable was built with those same options. [The benchmark](../benchmarks/phase05_startup.py) uses a private Windows desktop and measures from process creation to a visible window whose message queue replies to `WM_NULL`. It takes working set, process-lifetime peak working set and private commit two seconds later. Each case runs once to warm caches. Measured runs rotate through the three cases. The compact case verifies a one-file ZIP containing a 25-byte synthetic note. The two main-window cases open the empty archive browser.

```powershell
python benchmarks/phase05_startup.py "$env:TEMP\bloorar-phase05\baseline.exe" dist/phase-05/BlooRAR.exe docs/PHASE-05-STARTUP.json --runs 9
```

The nine measured runs per case used an Intel Core i7-12700KF with 32 GiB of RAM. Values are median (minimum–maximum). The [raw results](PHASE-05-STARTUP.json) retain every run. The pre-phase executable has SHA-256 `b911c0698d5107cb3fa2b02e3a98bf08f2880034d6c51b0edc53af248b9ee8ba`.

| Case | Window response (ms) | Working set (MiB) | Peak working set (MiB) | Private commit (MiB) |
| --- | ---: | ---: | ---: | ---: |
| Pre-phase main window | 435 (324–739) | 139.1 (138.8–139.3) | 139.1 (138.8–139.3) | 183.6 (182.0–184.0) |
| Phase 05 main window | 466 (361–1117) | 139.2 (138.9–139.4) | 139.2 (138.9–139.4) | 183.3 (181.7–184.7) |
| Phase 05 standalone verification | 459 (349–769) | 138.9 (138.8–139.3) | 138.9 (138.8–139.3) | 180.6 (179.5–181.2) |

The equivalent main-window cases differed by 32 ms at the median and had overlapping startup ranges. Their median working sets and private commit were within 0.3 MiB. The standalone verification run represents a different startup workload. These observations do not establish a startup or memory improvement.

## Limitations and next step

- Closing is cooperative. Filesystem enumeration and archive listing can delay cancellation, including bounded key derivation for encrypted headers. The window waits for the worker and continues to report cancellation as pending while cleanup runs.
- Pause and background controls remain pending. The service has neither a tested pause/resume contract nor a separate background workflow. Explorer menus, file associations and Registry changes are outside Phase 05.
- The operation window shows one error detail and the number of additional problems. Independent screen reader behavior, high contrast, display scaling beyond 100 percent, multiple monitors and other Windows builds were outside the checks.
- The initial startup benchmark characterizes empty-window overhead and a small standalone operation. Its memory data does not characterize large archive dictionaries or the resource cost of two simultaneous windows.

Recommend an owner review on a second Windows configuration, including higher DPI and preferred real archives. After approval, use the standalone request path for a narrowly scoped Explorer proof of concept and validate launch, close, cancellation and unregistration behavior before changing file associations.

## Workspace changes

The starting branch was `main` at `8a46576`, with 25 modified tracked files and 61 untracked entries. The initial Git status is included below. All 68 pre-existing files under `dist` matched their original SHA-256 hashes after the phase. The new distribution folder contains just the builds and notices.

- Added `gui/operation.blood`, `gui/operation_view.blood`, `benchmarks/phase05_startup.py`, this report, the captures and `docs/PHASE-05-STARTUP.json`.
- Updated `gui/main.blood`, `gui/view.blood` and `gui/package.blood` for job dispatch, the two-window lifecycle and the return action. Updated `services/progress.blood`, `services/create.blood`, `services/extract.blood`, `services/read.blood` and `services/rar.blood` for counters, sampling and progress ownership. Updated `cli/main.blood` to close that progress value.
- Updated `engine/rar_tests.blood` for the three lint warnings and `services/cancel_tests.blood`, `services/crypt_tests.blood`, `services/scope_tests.blood` and `services/volume_tests.blood` for progress ownership. Updated `README.md` and `docs/ROADMAP.md`.
- Local build output is under `dist/phase-05`. There was no commit, push or release.

<details>
<summary>Starting Git status</summary>

```text
## main...origin/main
 M AGENTS.md
 M README.md
 M assets/bloorar.ico
 M assets/logo.webp
 M assets/make_assets.py
 M benchmarks/phase01_windows.py
 M benchmarks/phase02_memory.py
 M cli/main.blood
 M cli/package.blood
 M docs/DEPENDENCIES.md
 M docs/ROADMAP.md
 M engine/directory.blood
 M engine/names.blood
 M engine/problem.blood
 M gui/assets.blood
 M gui/browse.blood
 M gui/icon_res.lib
 M gui/main.blood
 M gui/package.blood
 M gui/view.blood
 M gui/win_picker.blood
 M i18n/text.blood
 M services/extract.blood
 M services/package.blood
 M services/read.blood
?? assets/source/logov2.webp
?? benchmarks/phase03_selection.py
?? benchmarks/phase04_compare.py
?? benchmarks/phase04_rar.py
?? benchmarks/phase04b_compare.py
?? benchmarks/phase04b_volumes.py
?? benchmarks/phase04c_password.py
?? benchmarks/test_phase04_cleanup.py
?? cli/password.blood
?? dist/RARDECODE-LICENSE.txt
?? docs/PHASE-02.2-MEMORY-STARTUP.json
?? docs/PHASE-02.2-MEMORY-ZIP.json
?? docs/PHASE-02.2.md
?? docs/PHASE-03-MEMORY-STARTUP.json
?? docs/PHASE-03-MEMORY-ZIP.json
?? docs/PHASE-03-SELECTION.json
?? docs/PHASE-03.md
?? docs/PHASE-04-BENCHMARK.json
?? docs/PHASE-04.md
?? docs/PHASE-04B-BENCHMARK.json
?? docs/PHASE-04B.md
?? docs/PHASE-04C-EVALUATION.md
?? docs/PHASE-04C-R.md
?? docs/PHASE-04C.md
?? docs/THIRD-PARTY-RAR.md
?? docs/screenshots/phase-02.2-dark.webp
?? docs/screenshots/phase-02.2-light-en.webp
?? docs/screenshots/phase-02.2a-dark.webp
?? docs/screenshots/phase-02.2a-light.webp
?? docs/screenshots/phase-03-done-light-en.webp
?? docs/screenshots/phase-03-extract-dark.webp
?? docs/screenshots/phase-03-extract-light-en.webp
?? docs/screenshots/phase-03-selection-dark.webp
?? docs/screenshots/phase-03-selection-light.webp
?? docs/screenshots/phase-04-done-dark-en.webp
?? docs/screenshots/phase-04-progress-dark.webp
?? docs/screenshots/phase-04-refused-light.webp
?? docs/screenshots/phase-04-selection-light.webp
?? docs/screenshots/phase-04b-damaged-part-dark.webp
?? docs/screenshots/phase-04b-missing-part-light-en.webp
?? docs/screenshots/phase-04b-selection-light-en.webp
?? docs/screenshots/phase-04c-cancelled-dark.webp
?? docs/screenshots/phase-04c-password-again-en.webp
?? docs/screenshots/phase-04c-password-refused-pt.webp
?? engine/blake2sp.blood
?? engine/rar.blood
?? engine/rar_bits.blood
?? engine/rar_filter.blood
?? engine/rar_ppm.blood
?? engine/rar_tests.blood
?? engine/rar_unpack.blood
?? engine/rar_volume.blood
?? engine/rar_volume_tests.blood
?? gui/select.blood
?? gui/select_tests.blood
?? gui/win_password.blood
?? services/crypt_tests.blood
?? services/rar.blood
?? services/rar_crypt.blood
?? services/scope_tests.blood
?? services/volume_tests.blood
```

</details>
