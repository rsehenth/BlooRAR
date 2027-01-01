# Phase 03: multiple selection and selective extraction

The archive list now supports multiple selection, and both applications can extract only the chosen files and folders. Full extraction is still available and behaves as before. No new formats, dependencies, native bindings, releases, commits or pushes.

## Deliverables

| Item | Path |
| --- | --- |
| GUI | `dist/phase-03/BlooRAR.exe` (2,843,648 bytes, SHA-256 `9ddb77ac…`) |
| CLI | `dist/phase-03/bloorar-cli.exe` (1,033,728 bytes, SHA-256 `8c10e0a6…`) |
| Checksums | `dist/phase-03/SHA256SUMS.txt` |
| Screenshots | `docs/screenshots/phase-03-*.webp` |
| Raw measurements | `docs/PHASE-03-MEMORY-STARTUP.json`, `PHASE-03-MEMORY-ZIP.json`, `PHASE-03-SELECTION.json` |

The 24 files that were already in `dist` keep their hashes.

![Selection, light theme](screenshots/phase-03-selection-light.webp)

![Extracting the selection, dark theme](screenshots/phase-03-extract-dark.webp)

## Selection

| Action | Mouse | Keyboard |
| --- | --- | --- |
| Select one | Click | Arrows, Page Up/Down, Home, End, Space |
| Add or remove one | Ctrl+click | Ctrl+arrows move the focus only; Ctrl+Space toggles |
| Range from the last selected or toggled item | Shift+click | Shift with the keys above |
| Select all | Edit > Select all | Ctrl+A |
| Clear | Edit > Clear selection | Esc |

**Rule: the selection only ever holds items of the current list.** Nothing stays selected in a place the user cannot scroll to.

| Event | Selection |
| --- | --- |
| Scroll | Kept. The status bar shows the count, because selected rows may be off screen. |
| Sort | Kept. The focus and the range start follow their items; the list returns to the top. |
| Change the search text, or clear it | Cleared |
| Open another folder, go back, forward or up | Cleared |
| Open another archive | Cleared |
| Extract | Kept |

- Entering a folder puts the keyboard on its first item without selecting it. Before, the first item was selected, which would now offer an unintended extraction.
- With a search active, Esc clears the search first, and the selection with it.
- Ctrl+Shift+click replaces the selection with the range. It does not add to it.
- An Edit menu was added. The other menus, colors and layout are unchanged.

## Selective extraction

- **GUI:** the Extract dialog offers "Everything" and "Selected items", each with its file count and size, and names the first selected paths. The Extract button starts on the selection when there is one. Ctrl+E and "Extract all" start on everything, as before.
- **CLI:** `extract ZIP DIRECTORY [ENTRY ...]`. Without entries it extracts everything.
- A folder includes everything inside it. Items keep their full path from the archive: selecting `docs/images` creates `docs\images` in the destination.
- Each archive entry is marked once, so a folder selected together with its contents is extracted once. The count in the dialog follows the same rule.
- Names are matched exactly, including case. `/` and `\` are equivalent.
- A name that matches nothing stops the job before anything is written. This also covers an archive that lost a selected item after it was listed.
- After a failure or cancellation, both applications say that files already extracted remain. The CLI did not say so before.

The browser now splits names on `\` as well as `/`, as extraction already did. Otherwise, a folder on screen could differ from what selecting it extracts.

## Security and integrity

There is one extraction service. A scope (everything, or a list of names) only decides which planned entries are written. Destination handles, junction refusal, exclusive publication, and CRC and size checks are the same code for both.

| Check | Applied to |
| --- | --- |
| Directory structure, overlapping entries, entry count, total size and expansion limits | Whole archive |
| Duplicate names, names differing only in case, file and folder with the same name | Whole archive, even when the conflict is outside the selection |
| Unsafe names and links | Never written. Reported only when selected. |
| Local header, data descriptor, size and CRC-32 | Extracted entries only |

**The two adapted decisions:**

1. **Unsafe names and links left out are not reported.** Full extraction skips them and reports each one. Nothing is written for them in either mode, so repeating the warning would only mark a clean selection as incomplete.
2. **Contents left out are not decoded.** Damage in an unselected file goes unnoticed. A successful selection says nothing about the rest of the archive; Verify does.

The size limits count the whole archive, so an archive that is refused in full is also refused for one small file.

## Validation

Windows 11 Pro x64 build 26300, 96 DPI, local NTFS, on the delivered binaries unless noted. The real window ran on a separate, non-visible Windows desktop, with input posted to that window only. The owner's desktop was not used. Narrator was not used.

| Check | Result |
| --- | --- |
| `blood --frozen check --offline` | Pass |
| `blood --frozen lint` | The same three earlier advisories |
| `blood --frozen test --offline`, no verdict cache | 14 executed, 14 passed (8 earlier, 6 new) |
| `package.lock`, `workspace.blood` | Unchanged |
| `benchmarks/phase01_windows.py`, five contention runs | Pass, including the new selection cases. Two symlink cases skipped (`WinError 1314`). |

New CLI cases, checked against ZIP files written by Python: one file, several items, folders, a folder with its child, `\` in names, Unicode names, unknown name, existing file, junction, corrupt member inside and outside the selection, case and file/folder conflicts, unsafe names, and overlapping entries outside the selection.

GUI cases on the real window:

| Case | Result |
| --- | --- |
| Click, Ctrl+click, Shift+click after scrolling hundreds of rows | Pass |
| Search, select all matches, sort inside the search | Pass |
| Select all of 100,000 entries, clear | Pass |
| Shift, Ctrl and Ctrl+Space from the keyboard; focus outline on an unselected row | Pass |
| Dialog: focus starts on the destination, Tab stays inside, options work from the keyboard | Pass |
| Two folders with 2,000 files, compared byte for byte | Pass |
| Same extraction again | Refused, files intact |
| Files selected inside a folder | Path kept |
| Corrupt member in the selection | Other file kept, message shown |
| Cancel an extraction of 99,999 selected entries | 3,066 complete files remained, no temporary file, message shown |
| Full extraction of 100,000 entries with one row selected | Identical byte for byte (24.7 s) |
| Create, verify, open | Pass |
| Light and dark, EN-US and PT-BR, 720x480 | Pass |

**Accessibility.** The `pkg/ui` UI Automation provider at this pin exposes neither the selected state of rows nor the state of radio buttons. The accessible names therefore end in "selected" or "selecionado". This was checked in the UI Automation tree. It is not a screen reader validation.

## Memory and responsiveness

Method of Phases 02.1 and 02.2 (`benchmarks/phase02_memory.py`), release builds with `BLOOD_CPU=generic`, both builds alternated, five launches. Median (range), MiB of private commit.

| Point | 02.2A | 03 |
| --- | --- | --- |
| Empty window, 3 s idle | 183.5 (181.4–184.1) | 183.9 (183.3–184.7) |
| 100,000 entries open | 197.4 (195.4–197.4) | 196.8 (194.6–198.1) |
| Replaced by a one-entry ZIP | 187.4 (185.4–187.4) | 186.8 (184.6–188.1) |
| Second open | 197.8 (195.8–198.4) | 197.9 (195.7–199.1) |
| Open and maximized | 215.7 (213.7–215.8) | 215.6 (213.2–216.7) |

Idle working set is 138.8 and 138.9 MiB. **No memory regression was found.** The selection takes one byte per listed item.

Actions on a flat ZIP with 100,000 files (`benchmarks/phase03_selection.py`), five launches with seven repetitions. The time runs from the input until the process goes quiet, including the next frame but not the display delay. Median, ms:

| Action | 02.2A | 03 |
| --- | ---: | ---: |
| Sort by size, one item selected | 13.4 | 17.9 |
| Sort by size, all selected | not available | 13.2 |

A shorter run of three launches with five repetitions gave, for the other actions:

| Action | 02.2A | 03 |
| --- | ---: | ---: |
| Next row, End, Home | 2.0–2.2 | 2.0–2.1 |
| One search letter | 4.1 | 4.0 |
| Select all; Shift+End over the whole list; clear | not available | 2.1–2.2 |
| Open the Extract dialog with everything selected | not available | 3.6 |

- Single samples reached 73 ms in 03 and 42 ms in 02.2A. Tracing showed the same sorting work in both builds (roughly 30 to 60 million cycles), with an isolated later wake-up in some samples of either build.
- The non-visible desktop is a difference from earlier phases. Compare the columns with each other, not with older reports.
- These are two synthetic archives on one machine: 100 folders of 1,000 files, and one folder of 100,000. They do not validate every archive size or shape. The 1,000,000-entry limit was not exercised in the GUI.

## Limitations and remaining risks

- Extraction still needs local NTFS. Existing files are never replaced, and there is no option to skip or rename.
- Partial results stay after a failure or cancellation. Folders already created can also stay.
- The GUI reads the archive again when extraction starts. If the file changed but the selected names still exist, the new contents are extracted.
- Selecting a folder in a file with conflicting names is refused as a whole. There is no way to extract the sound part.
- **Slow close under heavy disk load.** While another program was reading 100,000 new files, closing the window took up to 17 s. The 02.2A build did the same (up to 19 s), and both close in under 0.1 s otherwise. The cause was not isolated.
- **The transient uppercase `.tmp` alias from Phase 01B appeared in one of five contention runs** and vanished. It remains unexplained.
- Not run: 125–200% scaling, high contrast, Windows 10, several monitors, native pickers (unchanged code), the real ZIP64 fixture above 4 GiB, and any screen reader.

## Changes

Already present when this phase started, uncommitted, and kept: `AGENTS.md`, `README.md`, `assets/` (icon, logo, script, `source/logov2.webp`), `benchmarks/phase02_memory.py`, `docs/DEPENDENCIES.md`, `docs/PHASE-02.2*`, `docs/screenshots/phase-02.2*`, `gui/assets.blood`, `gui/icon_res.lib`, `gui/package.blood`, and the title bar changes in `gui/main.blood` and `gui/view.blood`.

| Changed in this phase | What |
| --- | --- |
| `services/extract.blood`, `services/scope_tests.blood` (new) | Scope, whole-archive planning, tests |
| `engine/names.blood`, `engine/problem.blood` | Shared path form, "not in the archive" problem |
| `gui/select.blood`, `gui/select_tests.blood` (new) | Selection model and tests |
| `gui/main.blood`, `gui/view.blood`, `gui/browse.blood` | Input, dialog, Edit menu, status, path splitting |
| `cli/main.blood`, `i18n/text.blood` | Entry arguments, messages |
| `benchmarks/phase01_windows.py`, `benchmarks/phase03_selection.py` (new) | Selection fixtures, timing |
| `README.md`, `docs/ROADMAP.md`, `docs/PHASE-03*`, `docs/screenshots/phase-03-*` | Documentation. Format expansion moved to Phase 04 in the roadmap. |

## Recommendation

1. **Before anything else:** commit the reviewed work of Phases 02.2 to 03. It exists only in the working tree.
2. **Next phase:** what to do when a file already exists (skip, or keep both), several sources in New ZIP, and saved theme and language. These complete daily use without new untrusted parsers.
3. **After that:** the format expansion now listed as Phase 04.

No further phase was started.
