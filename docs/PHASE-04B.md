# Phase 04B: RAR sets and compatibility

Status: delivered on Windows x64, awaiting the owner's review. Nothing was committed, pushed or published.

BlooRAR now lists, verifies and extracts RAR 4 and RAR 5 archives split over several files, whole or by selection, solid or not, in the GUI and the CLI. Any part can be opened. A missing, foreign, repeated or damaged part is reported by name when the format allows it. An archive that changes after it was listed is now refused, for ZIP and RAR. **Passwords stay blocked**, and split ZIP files are still not supported.

![A set opened from one of its parts](screenshots/phase-04b-selection-light-en.webp)

## Deliverables

| Item | Location |
| --- | --- |
| GUI | `dist/phase-04b/BlooRAR.exe` (2,976,256 bytes, SHA-256 `7e09d93f…`) |
| CLI | `dist/phase-04b/bloorar-cli.exe` (1,159,680 bytes, SHA-256 `edac0c9f…`) |
| Licenses that ship with them, and all checksums | `dist/phase-04b/*LICENSE.txt`, `THIRD-PARTY-NOTICES.md`, `SHA256SUMS.txt` |
| Origin and notice of the RAR code | [THIRD-PARTY-RAR.md](THIRD-PARTY-RAR.md) |
| Measurements | [PHASE-04B-BENCHMARK.json](PHASE-04B-BENCHMARK.json) |

No dependency or external component was added. Compared with Phase 04, the executables grew by about 35 KB.

## Language rule

Blood stays the main language. Components in other languages are now allowed when they bring compatibility, security or another justified technical benefit. Each one must first be evaluated for origin, license, maintenance, security, platforms and effect on the build. A dependency with significant distribution restrictions must be presented to the owner first. `AGENTS.md`, `README.md` and the roadmap say so. The other rules were kept, including the ban on Electron, Qt, Tauri and WebView.

This phase did not need the new freedom: sets use the existing decoder.

## How sets work

1. The name of the chosen file gives the place in the set, and BlooRAR starts from the first part. The supported names are `name.part1.rar`, with or without padding zeros, and `name.rar`, `name.r00`, `name.r01` and so on.
2. Every part is read once to build the list. Each must be a RAR part of the same format, carry the expected number when it has one, and continue the same file, with the same name, size, method and time.
3. Content is decoded as one stream across the parts. The checksum of each piece is checked, and then the checksum of the whole file. Only then does the file get its final name.
4. If a part is missing, nothing is listed or extracted, and the message names the part.

Progress and cancellation work as for single archives.

![A missing part](screenshots/phase-04b-missing-part-light-en.webp)

![A damaged part, named by its file](screenshots/phase-04b-damaged-part-dark.webp)

## Feature matrix

This replaces the matrix of Phase 04.

- **Approved**: tested with real archives and compared with the original contents by SHA-256.
- **Unsupported**: refused with a message. The refusal was tested unless noted.
- **Blocked**: held back by a project rule.
- **Not tested**: no claim is made.

### Sets

| Case | RAR 4 | RAR 5 |
| --- | --- | --- |
| `.partN.rar` names, padded or not | Approved | Approved |
| `.rar`, `.r00`, `.r01` names | Approved up to 44 parts. Continuing from `.r99` to `.s00` is only covered by a naming test | Implemented, not tested. RAR did not write these names for RAR 5, even when asked |
| List, verify, extract all, extract selection | Approved | Approved |
| Opening the first, a middle or the last part | Approved | Approved |
| Solid sets | Approved | Approved |
| Stored, normal, best, text model (RAR 4), filters (RAR 5), 64 MiB dictionary (RAR 5) | Approved | Approved |
| BLAKE2sp checksums | Not in the format | Approved |
| Recovery record inside the parts | Reads normally, not used to repair | Same |
| `.rev` recovery volumes | Unsupported. Ignored, refusal not applicable | Same |
| Set with any part missing | Unsupported. The whole set is refused, even if the chosen files lie in the parts that exist | Same |
| Set whose first part is a self-extracting `.exe` | Unsupported, not tested | Same |
| Parts with other names, or spread over several folders | Unsupported. Renamed parts were tested, separate folders were not | Same |
| Password-protected set, hidden names | Blocked | Blocked |

### Archives in general

| Feature | RAR 3/4 | RAR 5 |
| --- | --- | --- |
| Detection by content, not extension | Approved | Approved |
| List, verify, extract all, extract selection | Approved | Approved |
| Stored and all compression levels | Approved | Approved |
| Text model (PPMd) | Approved | Not in the format |
| x86 and delta filters | Approved | Approved |
| Audio and true color filters | Approved | Not in the format |
| Itanium filter (RAR 4), ARM filter (RAR 5) | Implemented, not tested | Implemented, not tested |
| Custom filter programs | Unsupported, refusal not tested | Not in the format |
| Solid archives, including selection | Approved | Approved |
| Dictionary | Approved up to 4 MiB, the format's limit | Approved with 128 KiB to 1 GiB declared. An entry that would really need more than 256 MiB is refused (not tested with a real archive) |
| Checksums | Approved: CRC-32 | Approved: CRC-32 and BLAKE2sp |
| Folders, empty files and folders, Unicode names | Approved | Approved |
| Archives written by RAR 6.24 | Approved | Approved |
| Archives written by RAR 7.22 and 7.30 | Not applicable, they no longer write RAR 4 | Approved |
| Archives written by other RAR versions or other programs | Not tested, apart from the libarchive samples of Phase 04 | Same |
| Password-protected contents, encrypted names | Blocked | Blocked |
| Symbolic links, junctions, hard links, file copies (`-oi`) | Unsupported. Other entries are extracted | Same |
| Self-extracting archives | Unsupported. Not recognized as RAR | Same |
| Archives compressed by RAR 1.5 to 2.x | Unsupported, refusal not tested with a real archive | Not applicable |
| RAR 7 algorithm (dictionaries above 4 GiB) | Not applicable | Unsupported, refusal not tested with a real archive |
| Comments, NTFS streams, permissions, owners | Ignored | Ignored |
| Creating or changing RAR files | Out of scope | Out of scope |

## Compatibility results

Contents were generated by the test scripts for this project. The archives were written on the spot by the real programs and deleted afterwards. **No sample or vendor executable is in the repository.**

| Program | Origin | Use |
| --- | --- | --- |
| RAR and UnRAR 6.24 | Installer downloaded from rarlab.com | Writes RAR 4 and RAR 5, reference reader |
| RAR 7.22 and RAR and UnRAR 7.30 | Official installers already on this machine, with valid signatures from win.rar GmbH. Unpacked, not installed | Writes RAR 5, reference reader |
| RustyRAR 0.3.19 | Already installed on this machine | Time comparison only |

| Check on the delivered CLI | Result |
| --- | --- |
| 31 sets of 10 to 44 parts: 7 kinds of RAR 4 by RAR 6.24, and 8 kinds of RAR 5 by each of 6.24, 7.22 and 7.30 | All pass. Each was listed from the first, middle and last part, verified, extracted and compared by SHA-256, extracted again to confirm that nothing is replaced, and extracted by selection |
| 24 single-file RAR 5 archives: the same 8 kinds by each of 6.24, 7.22 and 7.30 | All pass. Verified, extracted and compared by SHA-256, and one file selected |
| 36 single-file variants written by RAR 6.24 (Phase 04 suite) | All pass |
| ZIP regression suite | Pass. Two symbolic link cases were skipped because Windows does not allow this account to create them |

The Phase 04 suite had 38 variants. The two that required sets to be refused were removed, because sets now work and have their own suite.

`blood check` passes and 20 of 20 Blood tests pass, 2 of them new. `blood lint` reports no errors, only advisory messages and warnings, and returns exit code 1 because of them.

### Interface

The GUI was driven on a private Windows desktop with real input messages, and checked through screenshots and the files on disk. Narrator was not used and no screen reader validation is claimed.

- A set opened from part 2 and from part 3 loads from part 1. All 317 files (220 MB) were extracted and equal. A second extraction refused them and changed nothing.
- Selecting one folder extracted exactly its 314 files, all equal.
- Cancelling kept 316 files, all complete and equal, with no temporary left.
- Replacing a part, a RAR or a ZIP after opening it: verify and extract were both refused and nothing was written. After opening the archive again, extraction worked.
- Missing and damaged parts showed the messages above, in English and Portuguese, light and dark.

## Security results

The rules of Phase 04 hold for sets: the same name, path, conflict, count, size and expansion checks, exclusive temporaries, and no name until the checksum passes. **No limit was raised and no check was relaxed.** Extracting a selection still shows that only the chosen items were checked.

| Check | Result |
| --- | --- |
| Missing first, middle or last part, swapped, repeated, renamed, renumbered, empty, cut or non-RAR part, damaged header or contents. RAR 4 with both naming styles, RAR 5 with both checksums | All refused with the expected message. Files kept were complete and equal to the originals |
| Handmade headers that RAR would not write: another file name or size in the next part, a new file in place of the rest, wrong part number, a set that starts in the middle or never ends, unsafe names, wrong final checksum | All refused |
| 240 sets with random damage in one part | No wrong output reported as good, no crash, no hang |
| 420 damaged single-file archives and the Phase 04 hostile archives | Same |
| Password-protected sets, with and without hidden names, from every part | All refused with the password message |

### Archive changed after listing

Phase 04 left this open: the archive was read again when extracting, so a replacement was used silently. BlooRAR now records the file identity, size and modification time of the archive, or of every part, when it is listed.

| Moment | Protection |
| --- | --- |
| Between listing and verify or extract | The archive must have the same identity, size and time as when it was listed. If not, the job is refused, nothing is written, and the message names the file that changed. Opening the archive again accepts the new version |
| During the job | Checked each time an archive or part is opened. If it changed, the job stops and is reported as failed. Files already finished are kept, and all belong to the listed version |

In the tests, a part changed during extraction stopped a set with 57 of 60 files done, and a ZIP with 4 of 60. All kept files were right.

**What is still not covered:**

- A program that edits the archive in place and restores its size and time is not noticed by this check. The checksums from the listing still apply, so altered contents fail unless the change was made to match them.
- The CLI lists and extracts in one command. It cannot know about a change made before the command started.
- **RAR has no set identifier.** A foreign part with the same file names, sizes, times and part number cannot be told apart. Files that cross into it fail, so the job ends in error. Files that lie entirely inside it are extracted from it. If no file crosses into that part, the job could succeed.
- Checksums detect accidents, not forgery. RAR signatures are not checked.

### Memory safety statement

The Phase 04 report said that a fault in Blood code could not corrupt memory. That was too strong and was removed. Blood checks bounds and overflow, and the decoder package has no file, process or network capability. This makes such faults less likely, but the compiler and runtime are pre-alpha and the application calls native Windows functions.

### Origin of the RAR code

The license text matches the original at the pinned commit. The files used have no headers of their own and name no other source. The new set code is covered by the same notice. [THIRD-PARTY-RAR.md](THIRD-PARTY-RAR.md) has the details. This was not legal advice. Before the first release, the owner should confirm that every download includes the notice.

## Performance

### Where the time went

An instrumented copy measured each step on 5,000 small RAR 5 files. The machine was busy with other work, so only the proportions are useful.

| Step | Share of verify | Share of extraction |
| --- | --- | --- |
| Opening the archive again for each file | 30% opening, 15% closing | 7% |
| Reading in small separate requests | 23% | Not separated |
| Decoding | 20% | 3% |
| Checking the destination folders | None | 12% |
| Creating the temporary | None | 23% |
| Writing | None | 7% |
| Finishing and renaming | None | 31% |

So reopening was a real cost when verifying, but not the main one when extracting: there, publishing took about three quarters of the time and decoding almost nothing.

### What was changed

- The archive stays open during a job and is read ahead in blocks of 256 KiB.
- Independent RAR 5 entries that need a window of up to 4 MiB, and stored ones, are processed in parallel, as ZIP already was. Solid archives, larger windows and RAR 4 stay serial, because each decoder may need much memory or depends on the previous entry.

The exclusive temporary, the folder checks and the checksum before publication were kept, although they cost the most.

### Comparison

Intel Core i7-12700KF, Windows 11, archives and output on an NVMe drive, antivirus active. Five runs each, in rotating order. All archives use normal compression (`-m3`), with a dictionary of 128 KiB for the small files, 4 MiB for the solid archive and 32 MiB for the large files. The commands were `verify` and `extract` for BlooRAR, `t -idq` and `x -idq` for UnRAR, and `test` and `extract` for RustyRAR. The first extraction by each tool was compared with the originals by SHA-256, and the others by file count and size.

**Extract**, median seconds (fastest to slowest run):

| Archive | BlooRAR 04B | BlooRAR 04 | UnRAR 6.24 | UnRAR 7.30 | RustyRAR 0.3.19 |
| --- | --- | --- | --- | --- | --- |
| 1,000 small files, RAR 5 | 0.77 (0.35 to 1.00) | 1.54 (1.43 to 1.89) | 0.76 (0.74 to 1.05) | 0.74 (0.62 to 0.79) | 1.04 (0.96 to 1.08) |
| Same files, RAR 5 solid | 1.46 (1.21 to 2.72) | 1.63 (1.36 to 1.97) | 1.20 (1.00 to 1.61) | 1.26 (0.99 to 1.35) | 1.53 (1.25 to 5.11) |
| Same files, RAR 4 | 1.20 (1.15 to 1.20) | 1.47 (1.39 to 1.53) | 0.81 (0.81 to 1.07) | 0.83 (0.70 to 1.03) | 1.18 (1.02 to 1.40) |
| 317 files, 220 MB, RAR 5 | 1.36 (1.35 to 1.44) | 1.94 (1.92 to 2.11) | 1.49 (1.43 to 1.67) | 1.64 (1.61 to 1.70) | 1.67 (1.63 to 1.67) |
| Same 317 files, RAR 5 in 3 parts | 1.43 (1.40 to 1.44) | Refused | 1.62 (0.88 to 1.65) | 1.61 (0.92 to 1.69) | 1.75 (1.64 to 4.21) |

**Verify**, median seconds (fastest to slowest run):

| Archive | BlooRAR 04B | BlooRAR 04 | UnRAR 6.24 | UnRAR 7.30 | RustyRAR 0.3.19 |
| --- | --- | --- | --- | --- | --- |
| 1,000 small files, RAR 5 | 0.08 (0.07 to 0.09) | 0.20 (0.14 to 0.24) | 0.15 (0.14 to 0.22) | 0.16 (0.12 to 0.22) | 0.14 (0.13 to 0.18) |
| Same files, RAR 5 solid | 0.07 (0.07 to 0.10) | 0.24 (0.22 to 0.29) | 0.15 (0.15 to 0.20) | 0.18 (0.16 to 0.20) | 0.12 (0.11 to 0.14) |
| Same files, RAR 4 | 0.10 (0.09 to 0.13) | 0.25 (0.23 to 0.27) | 0.14 (0.12 to 0.16) | 0.14 (0.10 to 0.16) | 0.13 (0.08 to 0.14) |
| 317 files, 220 MB, RAR 5 | 1.29 (1.22 to 1.42) | 1.35 (1.32 to 1.49) | 1.16 (1.13 to 1.19) | 1.21 (1.19 to 1.25) | 1.15 (1.12 to 1.16) |
| Same 317 files, RAR 5 in 3 parts | 1.27 (0.82 to 1.54) | Refused | 1.23 (1.14 to 1.31) | 1.18 (0.67 to 1.35) | 1.21 (0.65 to 1.32) |

**Highest peak working set when extracting**, MiB:

| Archive | BlooRAR 04B | BlooRAR 04 | UnRAR 6.24 | UnRAR 7.30 | RustyRAR 0.3.19 |
| --- | --- | --- | --- | --- | --- |
| 1,000 small files, RAR 5 | 23 | 7 | 20 | 20 | 13 |
| Same files, RAR 5 solid | 10 | 10 | 24 | 23 | 16 |
| Same files, RAR 4 | 7 | 7 | 16 | 16 | 9 |
| 317 files, 220 MB, RAR 5 | 50 | 39 | 55 | 56 | 51 |
| Same 317 files, RAR 5 in 3 parts | 53 | Refused | 55 | 56 | 51 |

What this shows, for these five archives on this machine:

- Compared with Phase 04, extraction takes about half the time for many small independent RAR 5 files, 30% less for the mixed archive, and 18% less for the RAR 4 archive. The solid archive was 10% faster, which is within the variation between runs.
- Compared with UnRAR, extraction was about equal for the independent small files, slightly faster for the mixed archive and the set, and **slower for the solid and RAR 4 archives**, by about 20% and 45%. Those are the serial cases.
- Verifying was faster than the others for the small files and up to 12% slower for the large ones.
- Peak memory for small independent files rose from 7 to 23 MiB, the price of working in parallel.

These numbers do not show that BlooRAR is faster in general. The runs vary, BlooRAR uses several threads where UnRAR may not, and the tools do not do the same work: BlooRAR writes every file through a checked temporary. RustyRAR reads RAR through the UnRAR library, so that column compares applications, not decoders.

The first series for the 1,000 small files ran while another program was using the disk heavily and varied up to ten times (0.60 to 6.05 s for BlooRAR). It was repeated on a quiet machine. The table has the repeated series, and the JSON file has both.

## Earlier open issues

| Issue | What was checked now | State |
| --- | --- | --- |
| Archive replaced after listing | See above | **Fixed for ZIP and RAR**, with the exceptions listed |
| Slow close under heavy disk load | 20 closes, 14 of them under load. The window and the threads were gone in 0.04 to 0.06 s. The process ended after 0.14 to 0.51 s, close to what `cmd /c exit` took at the same moments (0.07 to 0.78 s) | **Open.** The delay of several seconds did not come back, so its cause was not isolated. The evidence points outside BlooRAR |
| Transient `.TMP.tmp` name in contention tests | Not seen in this phase | **Open and unexplained.** It was not reproduced, which does not mean it was fixed |

## Limitations

- Everything was tested on one Windows 11 machine, on local NTFS drives.
- When the damage is in the last piece of a file, the message names the file but not the part, because that piece has no checksum of its own.
- Damaged or incomplete sets are refused as a whole when a header is wrong. BlooRAR does not search for the readable part and does not repair.
- Parallel RAR 5 extraction uses more memory than before.
- Some refusals show a technical detail in English, also in the Portuguese interface.

## Changes

### Already changed before this phase

The work of Phases 02.2, 03 and 04 was uncommitted: 23 modified files and all the new files of those phases, over commit `8a46576`. SHA-256 sums of 178 files, including the earlier builds, were taken before starting. At the end, 159 were identical, among them **every earlier file in `dist`**. The other 19 are listed below. `workspace.blood` and `package.lock` are the committed versions.

### Changed in this phase

New files:

- `engine/rar_volume.blood`, `engine/rar_volume_tests.blood`, `services/volume_tests.blood`
- `benchmarks/phase04b_volumes.py`, `benchmarks/phase04b_compare.py`
- `docs/PHASE-04B.md`, `docs/PHASE-04B-BENCHMARK.json`, three `docs/screenshots/phase-04b-*.webp`
- Local output, not tracked: `dist/phase-04b/`

Modified files:

- Engine: `engine/directory.blood`, `problem.blood`, `rar.blood`, `rar_tests.blood`
- Services: `services/extract.blood`, `rar.blood`, `read.blood`
- Interface: `gui/main.blood`, `view.blood`, `win_picker.blood`, `select_tests.blood`, `i18n/text.blood`
- Tests: `benchmarks/phase04_rar.py`
- Documents: `AGENTS.md`, `README.md`, `docs/ROADMAP.md`, `docs/DEPENDENCIES.md`, `docs/PHASE-04.md`, `docs/THIRD-PARTY-RAR.md`

## Reproducing

```sh
python benchmarks/phase04b_volumes.py CLI RAR_6_EXE [RAR_7_EXE ...] [--part sets|faults|damaged]
python benchmarks/phase04b_compare.py OUTPUT.json --bloorar NAME=CLI --unrar NAME=EXE --set ARCHIVE=FOLDER
```

The first RAR must be 6.x or older, because RAR 7 cannot write RAR 4.

## Recommendation

Approve this phase after opening some of your own sets. Then choose the next phase:

1. **Passwords (recommended).** This is now the largest gap in reading RAR. The new language rule allows an established cryptographic library instead of Blood's own unaudited one. Windows CNG is the first candidate to evaluate: it ships with the system and adds no file to the download. The phase should start with that evaluation and stop for your approval before any decryption code.
2. **Self-extracting archives, split ZIP and RAR 2.x**, if you meet them in practice.
3. **Release preparation**: signing, installer and tests on other machines. This is what most limits confidence today, and could come first if you want other people to try BlooRAR.
