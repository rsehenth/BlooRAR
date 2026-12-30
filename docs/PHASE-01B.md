# Phase 01B validation on Windows x64

## Recommendation

**GO with caveats for Windows x64 interface implementation, after owner approval.** The pinned GUI now has working native selectors, and the full ZIP and cancellation paths were exercised. Begin Phase 02 with the existing local NTFS extraction contract and the native `pkg/ui` primitives below. Symlink coverage, untested reparse behavior, filesystem coverage beyond NTFS, driver-specific memory attribution, accessible virtual-list behavior and Windows icon validation remain open. Release readiness requires a separate decision. Phase 02 was not started.

## Toolchain and dependencies

The workspace still pins Blood 0.0.28 (`905363dd`, store vintage `b6a0044a`). Its bundled official skill and installed guides were used for Blood ownership, effects and Win64 FFI. The existing LLVM 21.1.8 toolchain built both release executables with `BLOOD_CPU=generic`. `blood pkg fetch` verified 15 dependencies. All pinned packages still resolve to source commit `c3b7430d145ebedb7248e0b92a86780d14c8c211`. The SHA-256 of `package.lock` is `5fd733153c398c8c2c8e45492b76630c1fa7a90631efe99c66a13564c7913ff9`, identical to the supplied workspace. The picker and archive publication add Win32 OS bindings only. The GUI renderer remains `pkg/ui`. The supplied directory has no Git metadata.

## Contention and cleanup

The first instrumented run against the delivered Phase 01 executable reproduced the final assertion failure on trial 14. The harness saw `.bloorar-20956-32026125-0.tmp` while extracting. Windows denied ordinary renames of the active member directory, destination and destination ancestor with sharing violation 32. A competing writer created `contended`. Extraction exited 1 and reported a file-exists conflict. The first directory observation showed `.BLOORAR-20956-32026125-0.TMP.tmp` (zero bytes, ordinary file attributes) beside the 12-byte competing file. The next observation, 1.88 ms later, showed only the competitor. Phase 01's original failed run had no recorded residual name, so this is a reproduction of the symptom and a candidate explanation for that run. The data do not identify which filesystem or filter component produced the temporary alias.

The harness now records the exact staging name, path and timing of each operation, Windows and Python error codes, process status and output, and directory entries with size, attributes and reparse tag where available. An immediate observation is still taken. Only an observed staging name's matching uppercase `.tmp` alias can receive up to 250 ms for a second check, and only if it is zero length or vanishes between enumeration and stat. Other entries and a persistent alias fail. Two of 50 trials on the original executable and one of 50 trials on the Phase 01B executable observed the alias. It disappeared within 3.25 ms of first observation in those samples. There was no persistent residue or overwritten competitor in either set. These finite tests establish a reproducible transient and leave the original unlogged failure and the origin of the alias unresolved. The handle-based extraction implementation is unchanged.

The Windows fixture passed ordinary and verbatim long paths, preflight rejection of path and case collisions, archive symlinks, corrupt data and local CRC disagreement, data descriptors, truncation, and the expansion limit. Junctions at the destination, an ancestor and a member directory were refused. A junction already occupying the requested output leaf was preserved, an independent member was published, and the junction target stayed empty. An ordinary two-process publication check gave one successful writer per target. The corrupted-member fixture retained the good file and left no failed output or temporary. File and directory symlink creation each failed with WinError 1314 (`ERROR_PRIVILEGE_NOT_HELD`). The harness marks them skipped separately. A Windows test session already permitted to create these symlinks can rerun the same fixtures, including the output leaf and destination ancestor.

The tested extraction contract is on local NTFS with ordinary unprivileged directory mutations and file publication conflicts. Junctions were pre-existing fixtures. Live reparse-point retagging or replacement, other reparse tags and mounted-volume junctions, operations requiring elevated privileges, case-sensitive NTFS directories, 8.3 aliases, POSIX-style replacement, other Windows versions, hostile filesystem filters, network paths and other filesystems remain outside this run's coverage. The service still uses handle-relative extraction with exclusive rename and rejects unsupported destinations. Files already published and directories already created may remain after failure or cancellation. Forced process exit, power loss and a cleanup error can leave staging files. Each rename publishes one file independently.

## ZIP creation by sibling rename

On Windows, creation writes the existing exclusive sibling staging file, closes it, then calls `MoveFileExW` with zero flags. The filesystem arbitrates name conflicts. The flags leave replacement and cross-volume copy/delete disabled. The same-directory requirement applies to the staging and target paths. Windows errors 80 and 183 are reported as file-exists conflicts. Cleanup failures surface as filesystem errors. Creation uses path-based output and should run in a directory controlled by the operator. The extraction boundary does not apply to ZIP creation. Other hosts retain the existing exclusive hard-link implementation.

On C:, D:, E: and F: (each local NTFS), independent CPython ZIP/CRC checks and Windows bsdtar ASCII interoperability passed. A competing writer created `NEW.ZIP` after staging appeared and before publication of `new.zip`. Its bytes survived intact and staging disappeared. The existing ZIP64 stress check ran again because the publication path changed. The real 4,296,015,889-byte stored entry passed create, list, verify and extract, plus independent CRC and full SHA-256 comparison. FAT32, exFAT, ReFS and network volumes were unavailable. The GUI and CLI help expose the NTFS-only validation of ZIP creation and the local NTFS requirement for extraction. [MoveFileExW semantics](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw)

## Native file and folder selectors

The Phase 01 report traced the `ui.desktop` block to the pinned compiler's external native-source validation on Windows x64 MSVC. A new isolated probe added the dependency with `blood pkg add ui.desktop --allow-ffi --offline` and built a minimal entry calling `ui.desktop.open_files` in `ui.desktop.DesktopSys` and `ui.desktop.Host.Live`. The frozen build reproduced the refusal of `win/desktop_win.c` for `inline assembly keyword __asm__ is not allowed on MSVC x86 targets`. Compiling the same source as a local member in Phase 01 had bypassed that external-package validation path. Adding a local package copy would introduce a maintenance and review burden. An upstream compatibility fix and verified new pin remain an option when available.

The Phase 01B GUI instead calls `GetOpenFileNameW` for ZIP and source files and `SHBrowseForFolderW` with `SHGetPathFromIDListEx` for source and destination folders. The binding is Blood with Win64 ABI declarations. It runs owned dialogs on the GUI thread outside the renderer's callback, handles UTF-16 paths and releases all dialog resources. Selected paths are fed into the same editable fields as typed paths and still go through the archive service checks. The GUI accepts one existing source file or folder per selection. The CLI already accepts multiple source arguments. The file-save path for a new ZIP is still editable by hand. BlooRAR localizes the buttons, prompts and file filters. Native Shell controls use the OS language. [File picker](https://learn.microsoft.com/en-us/windows/win32/api/commdlg/ns-commdlg-openfilenamew) · [Folder picker](https://learn.microsoft.com/en-us/windows/win32/api/shlobj_core/nf-shlobj_core-shbrowseforfolderw)

An interactive PowerShell 7 and Python 3.13 run validated owned dialog opening, ZIP and source file selection, folder selection with Unicode paths, dialog cancellation with the previous field restored, and a picker-driven ZIP round-trip with matching SHA-256. The run checked the Portuguese ZIP prompt and all three theme states. Typed paths still worked for create, list, verify and extract. A corrupt Portuguese extraction kept its verified output and removed the failed member's temporary file. A separate Portuguese run cancelled extraction after `keep.txt` was published and while another member's temporary existed. The destination ended with only `keep.txt`, byte-for-byte intact. These desktop tests ran here without owner interaction. Keyboard and assistive-technology coverage beyond the automated actions still needs a dedicated desktop review.

## Interface primitives at the pinned revision

| Surface | Available in `pkg/ui` | Work for the visual phase |
| --- | --- | --- |
| Action bar | `View.row`, styled buttons, icons, click labels and keyboard activation | Compose commands, disabled states and overflow behavior. |
| Archive browser | `View.grid`, `View.list` and `VList` for a bounded slice of rows and measured heights | Design columns, sorting, focus and selection with virtualization. The current prototype previews up to 500 rows in a regular scroll view. |
| Navigation | Row and column compositions, buttons, text fields, `View.key` and focus/input events | Maintain breadcrumbs, history, expanded folders and keyboard state in the application. |
| Detail panel | Rows and columns, wrapping text, images, headings, pane titles and polite live regions | Bind selected entries to metadata and verify keyboard and screen-reader traversal. |

The local concept and action asset inventory were reviewed for those four surfaces. The logo and file-association art require Windows icon preparation and small-size tests during the visual phase. The prototype kept its existing layout apart from the selector controls and filesystem note. Accessibility coverage for a virtualized archive browser, high contrast and a screen reader remains a Phase 02 validation item.

## GUI memory

Measurements used Windows 11 Pro x64 build 26300 and an NVIDIA RTX 3080 Ti with driver 32.0.16.2147. The existing `gui_startup` function from [phase01_startup.py](../benchmarks/phase01_startup.py) measured five fresh launches per variant. The order rotated over the three variants on the same desktop. The timer ends at a visible, responding window. Each memory column reports a separate median of the process counters.

| Build | Window visible, ms | Current WS at +350 ms, MiB | Peak WS at +350 ms, MiB | Private commit at +350 ms, MiB | Current WS at +2 s, MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Phase 01 | 409.23 | 135.71 | 135.71 | 179.68 | 135.71 |
| Phase 01B | 374.48 | 136.14 | 136.14 | 180.76 | 136.14 |
| One text node | 370.52 | 102.70 | 102.70 | 130.15 | 102.70 |

The one-node probe used a scratch copy of the locked workspace. Its GUI entry opened `ui.app.Runner<u8, u8>` with a standard 820×560 window titled BlooRAR, rendered a single text node with the default style and supplied a no-op update callback. To reproduce, build the isolated entry with the same release flags and call `gui_startup(Path(...))` for each executable. The production app and the one-node probe use the same pinned window and renderer stack.

Working set counts resident process pages. Private commit includes private committed pages that may be nonresident. These counters exclude dedicated GPU memory and separate compositor processes. The pinned Win32 backend initializes DirectWrite, a D3D12 device, swap chain and upload resources. The one-node result measures those layers together with the minimum Blood UI process. Device, driver mappings, text resources and app allocations are not individually attributed. Phase 01's separate worker-free probe had already measured 135.14 MiB at +350 ms. Together the probes did not justify a change to the graphics configuration or idle worker. Virtualizing the file list is a concrete opportunity to limit UI nodes for large archives in Phase 02. No idle-memory optimization was shipped.

## Checks and reproduction

```powershell
blood --version
blood pkg fetch
blood --frozen check --offline
blood --frozen lint
$env:BLOOD_NO_VERDICT_CACHE = '1'
blood --frozen test --offline
python benchmarks/phase01_windows.py dist/phase-01/bloorar-cli.exe --race-only --race-runs 50
python benchmarks/phase01_windows.py dist/phase-01b/bloorar-cli.exe --race-runs 50 --zip64
python benchmarks/phase01_windows.py dist/phase-01b/bloorar-cli.exe --scratch-directory 'D:\'
pwsh -NoProfile -File benchmarks/phase01_gui.ps1 -Exe dist/phase-01b/BlooRAR.exe -NativePickers
```

Check and builds passed. All five Blood tests executed and passed with verdict caching disabled. Lint exited successfully with three existing advisories. The ZIP64 run uses about 13 GiB of temporary disk space. The GUI script needs PowerShell 7, Python 3.13 and an interactive foreground Windows desktop. Extra volume runs use a uniquely named directory under the specified existing parent and remove only that test directory.

The locally built binaries and their SHA-256 manifest are in [dist/phase-01b](../dist/phase-01b). Both PE headers identify x64 (`0x8664`). `BlooRAR.exe` uses the Windows GUI subsystem and `bloorar-cli.exe` uses the console subsystem. The Phase 00 and Phase 01 artifacts and the bundled notices remain in `dist`. No release or remote push was performed.
