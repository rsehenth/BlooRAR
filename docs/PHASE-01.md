# Phase 01 technical report

## Decision

**NO-GO for Phase 02.** The Windows x64 build is suitable for continued local testing on a controlled NTFS destination. The handle-based implementation passed the local race and ZIP64 fixtures. Confidence in the containment boundary still depends on the filesystem, Windows behavior and the concurrent operations exercised. The platform matrix, native picker and several reparse and sharing scenarios remain open.

The build uses Blood 0.0.28, compiler commit `905363dd`, and the Phase 00 dependency lock. The lock is byte-identical to the input copy. No Git metadata was available in the supplied workspace. The original Phase 00 executables were kept for measurement.

## Extraction boundary

- Windows x64 resolves a local drive to a volume GUID and requires NTFS. Ordinary paths and explicit `\\?\X:\` paths work on the tested volume. UNC, substituted drives, volume-GUID input paths and non-NTFS destinations are outside the supported output contract. Archive names and destination path components use the portable name restrictions.
- The service opens one component per request relative to its parent handle with `NtCreateFile` and `OBJ_DONT_REPARSE`. It checks directory type and reparse attributes on the returned handle. Read sharing is allowed. Write-data and delete opens that conflict with the sharing mode are refused. The chain to the extraction root is held for the job. Member directory handles are held through publication or cleanup. There is no fallback to concatenated pathname I/O for extraction.
- Each member streams to a newly created sibling temporary file. After CRC and size checks, the service renames that open file by a simple name in the same directory with replacement disabled. The filesystem decides late conflicts and aliases. Extraction uses no hard links. Archive **creation** still uses exclusive hard-link publication through Blood's filesystem API. Creating archives on filesystems without hard links, such as FAT32 and exFAT, can fail at publication. The extraction backend explicitly refuses those filesystems pending validation.
- Preflight folds Unicode case and checks exact normalized name collisions and file/directory prefixes before opening the destination. It rejects traversal, absolute names, stream syntax, devices, trailing dots or spaces, reserved temporary names and archive symlinks. NTFS distinguishes NFC and NFD names on this host. Case folding is conservative and can reject otherwise distinct names. On-disk aliases such as short names follow NTFS rules during relative lookup and exclusive publication. Directory aliases can converge under the same held parent. Overwrite mode is unavailable for extraction, and the GUI and CLI both refuse conflicts.
- Independent members may have been published before cancellation or failure. Successfully published files and created directories remain. The temporary file of a failed member is marked for deletion and closed by handle. A failure to mark it for deletion is reported. Forced process termination, filesystem errors during cleanup and power loss can leave temporary files. Publication is per file, without a transaction or crash-durability guarantee.
- The policy covers ordinary unprivileged pathname races on the tested Windows/NTFS configuration. The tests do not establish behavior for live reparse-tag mutation, POSIX-style replacement semantics, hostile filesystem filters, privileged namespace manipulation or other filesystems. Use a controlled destination. Linux and macOS handle backends and native target validation remain pending. Extraction has no unsafe fallback there.

See Microsoft's documentation for [NtCreateFile](https://learn.microsoft.com/windows/win32/api/winternl/nf-winternl-ntcreatefile), [OBJECT_ATTRIBUTES](https://learn.microsoft.com/windows/win32/api/ntdef/ns-ntdef-_object_attributes) and [FILE_RENAME_INFORMATION](https://learn.microsoft.com/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information).

## ZIP coverage

- Stored (0) and DEFLATE (8), single-volume ZIP and the standard single-volume ZIP64 end record. BlooRAR writes Stored or raw DEFLATE, with UTF-8 names. Verification accepts signed and unsigned data descriptors with 32-bit and ZIP64 sizes. It compares local CRC and sizes, ZIP64 extra fields, descriptor data and the central directory, then checks the decoded size and CRC.
- Unsupported resources include encrypted members, split archives, other compression methods, ZIP64 extensible end records, central-directory encryption and unsupported general-purpose flags. File links, NTFS alternate data streams and permission or ACL restoration are outside extraction support. Comment data is ignored. Name decoding uses UTF-8 where valid and falls back to CP437 for invalid unflagged UTF-8. Additional name overrides in ZIP extra fields are ignored.
- Defaults remain 64 MiB for the central directory, 1,000,000 entries, 64 GiB declared extracted data and a 200:1 aggregate expansion limit beyond 256 MiB. Services accept `engine.Limits` for resource policy. The CLI and GUI use the defaults. Entry names are limited to 4,096 bytes, 64 components and 255 UTF-8 bytes per component. Decoding streams in 256 KiB steps per worker. There is no free-space reservation or fixed total process-memory limit.

## Validation on Windows x64

| Status | Check | Evidence and limits |
| --- | --- | --- |
| Passed | Compiler gates | Frozen offline check and test. Five Blood tests passed. Lint returned success with advice on existing code. Both Windows x64 executables linked. |
| Passed | Names and collisions | Traversal, drive names, absolute names, device names, alternate streams, trailing dot/space, archive symlink and duplicate member collisions were refused. Exact/case/prefix and directory/file archive conflicts left the destination absent. Distinct NFC and NFD files retained their bytes on NTFS. Configurable 8.3 aliases were not exercised. |
| Passed | Destination containment | Junctions at the destination, an ancestor and a member directory left the outside target empty. With a temporary file present, ordinary rename attempts against the active child, root and ancestor were denied. A late competing output kept its bytes, extraction failed and the temporary was removed in the passing runs. One earlier run failed its final directory-content assertion without capturing the unexpected item. Later runs captured diagnostics and passed. |
| Passed | Integrity and cleanup | Local CRC disagreement, inconsistent descriptor CRC, corrupt data, truncation and the expansion fixture failed. The verified file in a mixed archive remained and the corrupt file and its temporary were absent. |
| Passed | Independent ZIP and ZIP64 | Python 3.13 checked BlooRAR output. BlooRAR verified and extracted Python streaming DEFLATE, including 32-bit and ZIP64 data descriptors. Signed and unsigned descriptors passed verification. A 4,296,015,889-byte stored entry passed create, list, verify and extract. Python checked its ZIP CRC, and SHA-256 matched across the entire input and extracted file. Unicode paths and two destinations over 260 characters passed with ordinary and verbatim paths. Windows bsdtar 3.8.9 also passed bidirectional ZIP interoperability for ASCII names. |
| Limited | Windows bsdtar Unicode | On the same host, bsdtar skipped a UTF-8 member containing Japanese characters as an unreadable filename. Its own creation from that source folder exited with a Windows access violation. Python read the BlooRAR archive and extracted the same member successfully. |
| Passed | GUI workflow | Windows UI Automation plus actual keyboard and pointer input exercised paths, create, open/list, verify and extract. The English success flow checked output SHA-256. Portuguese partial extraction showed the failure and retained the verified file. A running Portuguese extraction showed byte progress, accepted cancellation and left neither a final file nor a temporary. Auto, Light and Dark states were checked through labels and background pixels. |
| Passed | Console subsystem | PE header is Windows GUI (2), previously Windows CUI (3). The CLI remains CUI (3). The GUI opened through ordinary `Start-Process` during the interactive test. |
| Blocked | Filesystem symlink fixture | Windows returned error 1314 when creating a directory symlink. Junction and archive symlink fixtures both ran. |
| Blocked | Native file picker | Blood 0.0.28 rejects the external locked `ui.desktop` native source on this MSVC target. Paths can be entered directly in the GUI. |
| Pending | Platform and sharing matrix | Other Windows builds and filesystems, POSIX-style rename replacement or live retagging, directory symlink fixtures, and high-contrast or screen-reader workflows. The Linux CLI cross-link failed because Clang could not execute the linker. The macOS GUI cross-link failed during the external-package Clang probe of `pkg/ui` with no verifiable depfile. Neither target ran. |
| Not applicable | 7-Zip/WinRAR performance comparison | Phase 01 remeasured the BlooRAR builds locally. The previous vendor comparison remains in the Phase 00 report. |

The Windows regression driver is [phase01_windows.py](../benchmarks/phase01_windows.py). Run it with the CLI path and `--zip64` to include the real large member. The [GUI automation](../benchmarks/phase01_gui.ps1) takes `-Exe` and needs an interactive foreground Windows desktop with Python 3.13. The pinned UI provider exposes text-field values as read-only through UI Automation. The test uses native keyboard input and reads back the resulting values. The ZIP64 regression uses about 13 GiB of temporary disk space.

### Picker reproduction and options

In an isolated copy of the workspace, run `blood pkg add ui.desktop --allow-ffi --offline` from `gui`. Use `provide { ui.desktop.DesktopSys, ui.desktop.Host.Live }` in the GUI entry and call `ui.desktop.open_files(ui.desktop.OpenFileOptions {})` from that scope. A frozen Windows build of the GUI reports:

```text
refused external package `ui.desktop` (.../win/desktop_win.c): inline assembly keyword `__asm__` is not allowed on MSVC x86 targets: errno 1
```

The pinned external-package preprocessed-source check refuses the input during native linking. The same pinned source compiled as an isolated local workspace member, which distinguishes the external validation path from an unresolved picker symbol. The deliverable keeps the locked dependency policy and uses editable path fields. Options are an upstream compatibility fix followed by revalidation of a new pin, or a separately reviewed native Windows dialog binding in Blood.

To exercise the fallback by hand, launch the GUI, enter a new ZIP path and an existing source file, and use **Create ZIP**, **Open ZIP** and **Verify**. Enter a new destination in the second field and use **Extract**. The language button and theme button can be tested from the same window.

## Startup and memory

Measured on Windows 11 Pro x64 build 26300 with an Intel Core i7-12700KF and an NVIDIA GeForce RTX 3080 Ti (driver 32.0.16.2147). The [startup harness](../benchmarks/phase01_startup.py) alternated build order across five GUI launches and nine CLI launches per build. Each GUI launch started a fresh process. The timer stopped at the first visible, responsive window titled BlooRAR. The script sampled the application process through `GetProcessMemoryInfo` at detection, 350 ms later and 2 seconds later. Peak working set is the high-water mark at each sample. Current working set counts resident pages. Private commit measures committed private virtual memory, some of which may be nonresident. The samples exclude Console Host, compositor processes and dedicated GPU memory. Launches used the same desktop and a warm filesystem cache. CLI startup measures time to exit with `--help`.

| Median unless noted | Phase 00 | Phase 01 |
| --- | ---: | ---: |
| GUI executable bytes | 2,449,920 | 2,460,160 |
| CLI executable bytes | 1,009,664 | 1,027,072 |
| GUI startup, ms | 372.01 | 368.61 |
| GUI startup range, ms | 347.12 to 441.49 | 358.18 to 372.68 |
| GUI current working set at window detection, MiB | 95.37 | 95.39 |
| GUI current working set at 350 ms, MiB | 135.75 | 135.68 |
| GUI peak working set at 350 ms, MiB | 135.75 | 135.68 |
| GUI current working set at 2 s, MiB | 135.75 | 135.68 |
| GUI private commit at 350 ms, MiB | 180.30 | 179.59 |
| CLI startup, ms | 33.43 | 30.48 |
| CLI peak working set at exit, MiB | 5.45 | 5.47 |

The Phase 00 peak of 135.71 MiB was reproducible. In the paired runs the application was still using approximately that amount at two seconds. Two isolated builds used the same Blood and `pkg/ui` pins and window size. A window rendering only one text node used 102.87 MiB at 350 ms. The BlooRAR view and state with the job worker, queues and archive operations omitted used 135.14 MiB. The full Phase 01 build used 135.68 MiB. The probes place most of the observed idle footprint in the native UI stack and its initialized view, with little difference attributable to the idle job worker in this setup. They do not separate framework allocations from graphics-driver mappings. No performance change was justified by the small differences between full builds. [Raw launch samples](PHASE-01-STARTUP-WINDOWS.json)

### Local ZIP workload

The two BlooRAR builds ran the same Phase 00 mixed corpus on local NTFS temporary storage. It contains 131 files and 57,773,952 input bytes. Five trials per build alternated build order. Each trial wrote a unique archive and destination. Both builds used DEFLATE level 6 with 1 MiB chunks and produced 35,705,431-byte archives. CPython checked every ZIP CRC and the driver checked all extracted SHA-256 hashes outside the timed intervals. Medians below use the process-based timers and peak working-set counter from the Phase 00 harness. The result describes this corpus and warm-cache setup. [Corpus and counters](../benchmarks/windows.py) · [Raw ZIP samples](PHASE-01-ZIP-WINDOWS.json)

| Operation | Phase 00 wall ms | Phase 01 wall ms | Phase 00 peak MiB | Phase 01 peak MiB |
| --- | ---: | ---: | ---: | ---: |
| Create | 206.92 | 170.59 | 48.11 | 48.15 |
| Verify | 75.81 | 75.87 | 7.93 | 8.13 |
| Extract | 452.43 | 117.85 | 8.04 | 7.34 |

## Local artifacts

- `dist/phase-01/BlooRAR.exe`
- `dist/phase-01/bloorar-cli.exe`
- Original upstream and project notices in `dist/`
- [Phase 00 baseline report](PHASE-00.md) and [dependency notes](DEPENDENCIES.md)

No release, push or Phase 02 work was performed.
