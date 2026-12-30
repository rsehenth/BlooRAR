# Phase 02.1: private commit regression

**The cause was one line in `gui/main.blood`: `capacity: 4096` in the window specification.** It made `pkg/ui` reserve buffers for 4,096 interface nodes at startup. The framework default is 256, with growth on demand. Removing the line cut idle private commit from 221.6 to 182.6 MiB, with no change in behavior found. Phase 01B measures 179.4 MiB in the same run.

## Final comparison

Empty window, 3 s after the first frame, median of five alternating launches (range), MiB.

| Measure | 01B | 02 | 02.1 |
| --- | --- | --- | --- |
| Private commit | 179.4 (179.1–179.8) | 221.6 (220.1–222.8) | **182.6 (181.3–184.8)** |
| Working set | 135.8 (135.8–136.2) | 139.7 (139.6–139.7) | 139.0 (138.5–139.4) |
| Private working set | 96.7 (96.6–97.0) | 99.3 (99.3–99.4) | 98.7 (98.2–99.1) |
| Virtual size | 6,860 | 6,891 | 6,863 |
| Threads | 21 | 21 | 21 |
| First frame, ms | 416 (392–1,169) | 394 (362–421) | 406 (385–450) |

- The increase over 01B falls from 42.2 to 3.2 MiB of commit.
- The working set barely moves, because the reserved buffers were committed but almost never touched. The regression cost commit charge (RAM plus page file budget), not physical memory.
- About 3.2 MiB of working set over 01B remains. Startup time shows no conclusive difference.

## Builds

| Build | SHA-256 of the GUI |
| --- | --- |
| 01B original, `dist/phase-01b` | `1115f1160fab8f2c86420e06a4765ef2485cdaa6ba18599374a42029414ccf85` |
| 02 original, `dist/phase-02` | `cc45b5387fd3309fe637e6286dd5785b2a0d49ea9005ebc60b2d3d7d26cc65cf` |
| **02.1 final, `dist/phase-02.1`** | `fbde085357b7720d84d205cbfedd3cc2756ee31da720c50961b6abd745496b3b` |
| Experiment `rebuild`: 02 source, unchanged | `7e26686f6bb028dfe8ed308b49616bad45c43a6200e99ed4e85df50b07db1096` |
| Experiment `cap256`: without `capacity: 4096` | `c7e960ec22f2891dc4b02cc226c18a997e30cfc828934a146095bbad39d996af` |
| Experiment `win820`: 820x560 window | `8a580f8321cfb84445f2b57b51ff9126cd0b305901f83988c296b498b981d3e4` |
| Experiment `noart`: image upload skipped | `c2534c4fe4bd643915b9bb0458762a5f3db5c935afdbce5d436d935e3727bc59` |
| Experiment `combo`: all three changes | `5a13f1578284a1123ff045661d43fc7b0afc1938616f05b11eb734c5d1b9cea1` |

- The CLI in 02 and 02.1 is byte-identical: `27bc19d6a807390dff7e450ad380b608324a1ec77b9320991e343acfb5f6d50c`. The 01B CLI is `33b76ea3e6e738fd2ea1e4dd5233a284919ec7f335414b5188cab48e6b0f61e1`.
- All 15 files that were in `dist` before this stage still have their original hashes.
- `rebuild` differs from the delivered 02 GUI in 29 bytes: the output file name in the version resource and a 4-byte build value stored twice. The delivered 02 therefore matches its source. A build's hash depends on its output file name.
- Experiments were built in scratch copies under `%TEMP%\bloorar-phase021`, not in the project.

## Method

- Windows 11 Pro x64 build 26300, Core i7-12700KF, 32 GB, NVIDIA RTX 3080 Ti driver 32.0.16.2147.
- Display 2560x1440 at 96 DPI. Theme follows Windows, which was dark. Client area: 820x560 for 01B, 1080x700 for 02 and 02.1.
- Blood 0.0.28, LLVM 21.1.8, `--release`, `BLOOD_CPU=generic`, the build settings documented for 01B and 02.
- `benchmarks/phase02_memory.py` launches one process at a time and rotates the order. It reads process counters and walks the address space with `VirtualQueryEx`. No diagnostic tool was installed.

| Term | Meaning here |
| --- | --- |
| Private commit | Private memory Windows has promised to back with RAM or page file (`PrivateUsage`) |
| Working set | Pages resident in RAM, including shared ones |
| Private working set | Resident pages that belong only to this process |
| Virtual size | All reserved address space. Most of it is never committed. |

| Sampling point | Exact moment |
| --- | --- |
| Suspended | Process created, no instruction executed |
| Before window | Last sample before the process owns any top-level window |
| Window created | First sample with a top-level window, possibly hidden or internal to `pkg/ui` |
| First frame | Window visible, responding and uncloaked. `pkg/ui` uncloaks it after a frame renders. |
| +350 ms, +2 s, idle | Time after the first frame |

Runtime initialization cannot be separated from outside the process. "Before window" is the closest observable point.

## When the memory appears

Private commit, median MiB, empty window:

| Point | 01B | 02 | 02.1 |
| --- | ---: | ---: | ---: |
| Suspended | 0.4 | 0.4 | 0.4 |
| Before window | 5.1 | 5.2 | 5.2 |
| Window created | 5.1 | 5.2 | 5.3 |
| First frame | 177.5 | 218.9 | 178.9 |
| +350 ms | 179.4 | 221.6 | 182.6 |
| +2 s | 179.4 | 221.6 | 182.6 |
| Idle, 3 s | 179.4 | 221.6 | 182.6 |

The versions match until the window exists and diverge before the first frame is shown. A separate 30 s idle run per build stayed within 0.1 MiB of its 2 s value.

Individual values at +350 ms:

| Build | Private commit | Working set |
| --- | --- | --- |
| 01B | 179.4, 179.8, 179.2, 179.7, 179.1 | 136.2, 135.8, 136.0, 135.8, 135.8 |
| 02 | 221.6, 222.6, 222.8, 221.6, 220.1 | 139.7, 139.6, 139.7, 139.7, 139.6 |
| 02.1 | 183.6, 182.6, 184.8, 181.8, 181.3 | 138.5, 139.4, 139.1, 139.0, 138.7 |

## Component experiments

Private commit at +350 ms, five alternating launches, MiB. All seven builds were measured in one session.

| Build | Individual values | Median | Against `rebuild` |
| --- | --- | ---: | ---: |
| 01B | 179.6, 181.5, 179.3, 181.7, 179.7 | 179.7 | |
| 02 | 222.0, 222.2, 222.3, 222.3, 222.2 | 222.2 | +0.7 |
| `rebuild` | 226.3, 219.7, 219.9, 221.5, 222.7 | 221.5 | |
| `cap256` | 187.5, 181.8, 183.6, 184.7, 184.2 | 184.2 | **-37.3** |
| `win820` | 224.3, 220.3, 220.4, 219.7, 221.9 | 220.4 | -1.1 |
| `noart` | 224.6, 220.4, 220.3, 218.2, 219.8 | 220.3 | -1.2 |
| `combo` | 185.9, 180.0, 180.5, 179.6, 179.9 | 180.0 | -41.5 |

- **Capacity** accounts for about 90% of the increase, and its range does not overlap the control.
- **Window size and images** are each within run-to-run noise. With all three changes together, 02 lands within 0.3 MiB of 01B.
- The first launch of each new executable read high (about 15 MiB more working set). It is included in the values above.

## Cause

`WindowSpec.capacity` is a starting reservation. When the window opens, `Session.open_in` sizes dozens of per-node arrays from it: layout, accessibility, routing, focus and drafts. That is roughly 10 KiB per node, or 37 to 39 MiB for the extra 3,840 nodes.

It is not a limit. `Scene.ensure_capacity` doubles the reservation when a frame needs more nodes. Phase 02 builds only the visible rows, so 4,096 nodes were never needed in the states tested.

Other suspects:

| Suspect | Finding |
| --- | --- |
| D3D12 renderer buffers | Fixed sizes in the pinned `pkg/ui`, which all builds use |
| Fonts, native libraries | Mapped memory differs by 0.2 MiB and image pages by 2.6 MiB. Neither explains private commit. |
| Runtime, allocator, threads | Same commit before the window, same thread count, one process heap reported |
| Virtual list, state | No growth across repeated opens |

The 01B source was not preserved. Its 256-node capacity is inferred from a Phase 01 source copy that used `WindowSpec.standard(820.0, 560.0)`, the measured 820x560 window and the match with `combo`.

## Opening and replacing a ZIP

Neither version can close an archive. The closest test opens a 5,000-entry ZIP, then replaces it with a one-entry ZIP. This shows whether the old list is retained, not what an explicit close would free.

Private commit, median of five alternating launches (range), MiB:

| Point | 01B | 02 | 02.1 |
| --- | --- | --- | --- |
| Empty window | 180.0 (178.9–181.9) | 222.3 (220.5–222.7) | 183.9 (181.8–184.6) |
| First open | 191.4 (190.2–193.3) | 225.9 (223.7–226.3) | 186.4 (184.3–186.6) |
| First replacement | 191.4 (190.2–193.3) | 225.9 (223.7–226.3) | 186.4 (184.3–186.7) |
| Second open | 192.7 (191.5–193.6) | 225.9 (223.7–226.3) | 187.9 (185.7–188.2) |
| Second replacement | 192.7 (191.5–193.6) | 225.9 (223.7–226.3) | 186.7 (184.2–188.0) |
| Open and maximized, 2560x1440 | 206.4 (205.2–208.4) | 239.7 (237.5–240.1) | 203.4 (201.2–203.8) |

With an archive open, 02.1 commits less than 01B. 01B builds up to 500 rows as nodes, so it grows the same reservation on demand.

Retention over 20 cycles (40 opens), one process per build, private commit after replacement:

| Cycle | 1 | 2 | 3 | 5 | 10 | 15 | 20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 01B | 192.1 | 193.4 | 193.3 | 193.3 | 193.3 | 193.3 | 193.3 |
| 02 | 225.2 | 225.2 | 225.2 | 225.1 | 225.1 | 225.7 | 225.7 |
| 02.1 | 185.7 | 185.7 | 187.1 | 187.0 | 187.0 | 187.0 | 186.9 |

Usage levels off after the first cycles, so there is no sign of a leak. This does not cover hours of use, very large archives or repeated extraction.

The first ZIP series and the first 01B retention run were discarded. The script typed faster than the 256-event input queue of `pkg/ui`, so 01B received truncated paths. After the fix, 01B was confirmed by screenshot, and the ZIP series was repeated for all three builds. The 02 and 02.1 retention runs were kept, because the script checks the window title after every open.

## Correction and files

```diff
         theme: if is_light(s) { .Light } else { .Dark },
-        capacity: 4096,
     }
```

| File | Change |
| --- | --- |
| `gui/main.blood` | One line removed |
| `benchmarks/phase02_memory.py` | New measurement script |
| `README.md` | Build instructions no longer write to `dist/phase-02`, which would overwrite that build |
| `dist/phase-02.1/` | Final GUI, CLI and `SHA256SUMS.txt` |
| `docs/PHASE-02-MEMORY*` | This report and the raw samples |

## Validation of 02.1

| Check | Result |
| --- | --- |
| `blood --frozen check --offline` | Pass |
| `blood --frozen lint` | Pass, with the same three earlier advisories in `cli`, `engine` and `services` |
| `blood --frozen test --offline`, no verdict cache | 8 executed, 8 passed |
| `package.lock` | Unchanged |
| Pixel comparison with 02 | Identical in nine states: welcome, File menu, About, archive open, end of list, search, sort, extract dialog, maximized |
| Verify 5,000 entries in the GUI | No problems reported |
| Extract 5,000 files in the GUI | All files match the ZIP contents byte for byte |

Not checked again on 02.1: creating a ZIP from the GUI, native pickers, cancellation, the light theme, other DPI settings, and the 100,000-entry archive from the Phase 02 report.

## Remaining difference

The last 3.2 MiB over 01B are consistent with the larger window and the embedded images, which are intended parts of Phase 02. Their individual shares are too small to separate from noise. No further change is justified.

The roughly 180 MiB common to all versions was not reduced. Phase 01B measured 130 MiB for a single line of text on the same window and renderer.

## Reproduce

```powershell
python benchmarks/phase02_memory.py startup.json 01B=dist/phase-01b/BlooRAR.exe 02=dist/phase-02/BlooRAR.exe 02.1=dist/phase-02.1/BlooRAR.exe --idle 3
python benchmarks/phase02_memory.py zip.json 01B=dist/phase-01b/BlooRAR.exe 02=dist/phase-02/BlooRAR.exe 02.1=dist/phase-02.1/BlooRAR.exe --zip big.zip small.zip --cycles 2
```

The ZIP scenario needs 96 DPI and archive paths shorter than 100 characters.

Raw samples: [startup](PHASE-02-MEMORY-STARTUP.json), [ZIP](PHASE-02-MEMORY-ZIP.json), [experiments, retention and 30 s idle](PHASE-02-MEMORY-EXPERIMENTS.json).

## Conclusion

The cause was isolated by experiment, removed and measured again. Phase 03 was not started.

**MEMORY REGRESSION — RESOLVED**
