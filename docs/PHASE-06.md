# Phase 06 — Multi-source ZIP creation

BlooRAR creates one ZIP from several files and folders on Windows x64. The **New ZIP** dialog accepts a native Windows file multi-selection, one folder per folder-picker invocation, and individually typed paths. It shows the accumulated sources in pages of three, with a remove action for each item. The first addition suggests an output path. A failed or cancelled job leaves the draft available when **New ZIP** is reopened.

The GUI sends the selected paths to the Phase 05 compact operation window and the shared creation service. The CLI uses its existing multi-input syntax.

```powershell
.\dist\phase-06\bloorar-cli.exe create .\out.zip .\photos .\notes .\todo.txt
```

## Paths in the archive

Each selected file or folder appears under its filesystem name at the ZIP root. The service preserves folder structure, Unicode spelling, empty files and empty folders. It refuses the entire operation when two selected roots are the same path or filesystem identity, when one root is already inside another, or when member names collide under the same Unicode case mapping as extraction. File and folder names share one namespace. Resolve a conflict by removing a selection or renaming a source before retrying. Distinct directory entries that are hard links inside a folder are archived under their own names as ordinary files.

The service rejects an empty input list, unsafe member names, missing or unreadable sources, and any reparse point encountered while opening a source, one of its ancestors, or a descendant. The service rejects saving to a selected file or anywhere under a selected folder. Before creating the staging file it builds a manifest, including file identity, type, size, modification and change timestamps. Destination comparison uses the normalized Windows destination parent and normalized source paths, including expansion of short names. The default remains exclusive publication. If another publisher wins the destination name, its bytes are preserved.

On Windows, checked source path components stay open while their names are being traversed or read. Components are opened without following their reparse points. The worker checks metadata against the manifest, then checks the sources again before publication. The destination parent needs write sharing to allow sibling staging, and the held path components deny delete sharing. Cooperative cancellation uses the existing checks and discards the staging file before publication. Read, write, and publication failures follow the same cleanup path. The ZIP encoder, compact operation UI, and ZIP/RAR readers carry forward.

## Builds

The release-mode Windows x64 GUI, CLI, and distribution notices are in [dist/phase-06](../dist/phase-06). See the [SHA-256 manifest](../dist/phase-06/SHA256SUMS.txt). The local builds use Blood 0.0.28 (`905363dd`, store vintage `b6a0044a`) and `BLOOD_CPU=generic`.

## Captures

Actual BlooRAR windows captured with Win32 `PrintWindow` on private desktops.

- [Light, EN-US, two files and a folder added through the native pickers](screenshots/phase-06-light-en.webp)
- [Dark, PT-BR, two folders and a file added by path](screenshots/phase-06-dark-pt.webp)

## Verification

The checks ran on Windows 11 Pro x64 build 26300 and local NTFS. Local command logs are under `%TEMP%\bloorar-phase06`.

| Check | Result |
| --- | --- |
| `blood --frozen check --offline` | Exit 0. |
| `blood --frozen lint` | Exit 0. Advisory diagnostics remain. |
| `BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --offline` | Exit 0. 24 executed, 24 passed, 0 skipped and 0 refused. |
| Both release builds | Exit 0. |
| [Multi-source ZIP regression](../benchmarks/phase06_create.py) | Exit 0. Files, folders and mixed selections passed with independent Python ZIP CRC and byte comparisons. Covered empty and Unicode members, duplicate and overlapping roots, case collisions, missing and exclusively locked files, an existing destination, an output under a source, junctions, and a changed source after staging began. The changed source left neither an archive nor a staging file. File symlink creation skipped with WinError 1314. |
| Existing Windows ZIP suite | Exit 0. Includes list, verify, full and selective extraction, independent Windows `bsdtar`, Unicode, long paths, ZIP64 descriptors, corruption, containment, and a late ZIP publication race. Two filesystem symlink checks skipped with WinError 1314. The optional real entry above 4 GiB was outside this run. |
| CLI RAR variants and rules | Exit 0. 36 variants generated with RAR 6.24. |
| CLI multipart RAR sets and faults | Exit 0. 23 sets generated with RAR 6.24 and 7.30. |
| CLI password-protected RAR matrix | Exit 0. 52 archives and sets in the existing matrix. |
| GUI creation dialog | Exit 0 for the private-desktop checks. Added two files in one native picker and a folder in a separate native picker. Added typed paths with Enter, inspected list and pagination labels using UI Automation, removed a source, confirmed focus returned to the path field, and reached and activated Create ZIP with Tab and Enter. Compared the resulting archive with the selected originals. In Auto theme, checked the empty state, paged in both directions using the keyboard, and confirmed the Create ZIP button fit at a 736 × 519 outer window size. Exercised light EN-US and dark PT-BR. |
| GUI ZIP and RAR regression | Opened and verified ZIP and RAR from the main window. Extracted both from the compact window and compared the payload bytes. |
| GUI cancellation and Auto theme | Started creation from two inputs with the Windows theme setting, waited for the staging file, then confirmed cancellation from the compact window. No ZIP or staging file remained. |

GUI checks ran against BlooRAR on private Windows desktops using native UI Automation and window messages. The interactive desktop stayed in place.

## Limitations and next step

- ZIP creation uses local drive-letter paths. UNC paths, device paths, substituted drives, and volume-root sources are refused. Windows drive formats other than NTFS were outside validation.
- The native file picker uses a 32,768 UTF-16-unit selection buffer. Large selections may need several picker invocations. The folder picker adds one folder per invocation.
- The manifest relies on Windows sharing and metadata checks. A change after the final check, or a change invisible to the recorded identity and timestamps, can escape detection. An OS call already underway can delay cancellation. Forced termination can leave a staging file.
- Live screen reader behavior, high contrast, DPI above 100 percent, other Windows builds, and other filesystems were outside validation.

Recommend owner review on a second Windows configuration with typical large folder sets, higher DPI, and real naming conflicts. A later, separately approved desktop integration can submit paths through the same job descriptor.

## Workspace changes

- Started on `main` at `8a46576` with 28 modified tracked files and 71 untracked entries. The starting status is reproduced below. All 76 pre-existing distribution files matched their starting SHA-256 hashes.
- Updated `gui/main.blood`, `gui/view.blood`, `gui/win_picker.blood`, and `gui/package.blood` for the source list and native picker. Updated `services/create.blood`, `services/win_output.blood`, `services/package.blood`, and `services/cancel_tests.blood`, and added `services/create_paths.blood` for validation and Windows path guards.
- Added typed errors to `engine/problem.blood` and translations to `i18n/text.blood`. Added the multi-source regression, this report, captures, and the new local build folder. Updated the README and roadmap. The compiler pin and lockfile carry forward.


<details>
<summary>Starting Git status</summary>

```text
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
 M services/cancel_tests.blood
 M services/create.blood
 M services/extract.blood
 M services/package.blood
 M services/progress.blood
 M services/read.blood
?? assets/source/logov2.webp
?? benchmarks/phase03_selection.py
?? benchmarks/phase04_compare.py
?? benchmarks/phase04_rar.py
?? benchmarks/phase04b_compare.py
?? benchmarks/phase04b_volumes.py
?? benchmarks/phase04c_password.py
?? benchmarks/phase05_startup.py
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
?? docs/PHASE-05-STARTUP.json
?? docs/PHASE-05.md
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
?? docs/screenshots/phase-05-dark-confirmation.webp
?? docs/screenshots/phase-05-dark-progress.webp
?? docs/screenshots/phase-05-dark.webp
?? docs/screenshots/phase-05-light-progress.webp
?? docs/screenshots/phase-05-light.webp
?? engine/blake2sp.blood
?? engine/rar.blood
?? engine/rar_bits.blood
?? engine/rar_filter.blood
?? engine/rar_ppm.blood
?? engine/rar_tests.blood
?? engine/rar_unpack.blood
?? engine/rar_volume.blood
?? engine/rar_volume_tests.blood
?? gui/operation.blood
?? gui/operation_view.blood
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
