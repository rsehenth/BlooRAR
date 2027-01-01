# Phase 04: RAR and RAR5 reading

Status: delivered on Windows x64, awaiting the owner's review. Nothing was committed, pushed or published.

BlooRAR now lists, verifies and extracts unencrypted, single-file RAR archives in the RAR 3/4 and RAR 5 formats, in the GUI and the CLI, whole or by selection. Solid archives work. **Passwords and archives split into volumes do not**: BlooRAR recognizes them and says so. It does not create RAR files. ZIP creation is unchanged.

![Selecting folders in a solid RAR 5 archive](screenshots/phase-04-selection-light.webp)

## Deliverables

| Item | Location |
| --- | --- |
| GUI | `dist/phase-04/BlooRAR.exe` (2,941,440 bytes, SHA-256 `51c75653…`) |
| CLI | `dist/phase-04/bloorar-cli.exe` (1,127,424 bytes, SHA-256 `81ce5a61…`) |
| Licenses that ship with them | `dist/phase-04/*LICENSE.txt`, `dist/phase-04/THIRD-PARTY-NOTICES.md` |
| Origin and notice of the RAR code | [THIRD-PARTY-RAR.md](THIRD-PARTY-RAR.md) |
| Measurements | [PHASE-04-BENCHMARK.json](PHASE-04-BENCHMARK.json) |

Compared with Phase 03, the executables grew by about 95 KB. Building the current source again gave byte-identical files.

## Engine choice

**Decision: a decoder written in Blood, ported from [rardecode](https://github.com/nwaples/rardecode) (Go, BSD-2-Clause).**

| Candidate | Reads | Main gaps | Language and integration | Maturity and security history | License and effect on BlooRAR |
| --- | --- | --- | --- | --- | --- |
| UnRAR 7.x (RARLAB) | RAR 1.5 to 7, solid, volumes, passwords | None relevant | C++. Extracts files itself, so its output would need to be redirected through a callback | The reference reader, actively maintained | **Freeware with a restriction.** The source may not be used to build a RAR-compatible archiver or to recreate the compression algorithm, and that paragraph must be carried in the license and documentation. Not an open source license. Distribution would no longer be MIT only |
| libarchive 3.8 | RAR 4 partly, RAR 5 | RAR 4: refuses solid archives and filters in text-model blocks. No decryption | C, streaming, portable | Mature and widely used. Its RAR readers have had memory-safety bugs: [CVE-2018-1000877](https://nvd.nist.gov/vuln/detail/CVE-2018-1000877), [CVE-2025-5914](https://nvd.nist.gov/vuln/detail/CVE-2025-5914), [CVE-2026-14164](https://nvd.nist.gov/vuln/detail/CVE-2026-14164) | BSD-2-Clause. Compatible |
| 7-Zip 26.07 | RAR 4, RAR 5, solid, volumes, passwords | None relevant | C++, large codebase | Mature | LGPL plus the UnRAR restriction for the RAR code |
| dmc_unrar 1.8.0 | RAR 1.5 to 5 | No volumes or passwords | C, single file, all in memory | Small project | GPL-2.0. Would impose GPL on the distributed program |
| The Unarchiver (XADMaster) | RAR 1.5 to 5, solid, volumes, passwords | macOS-oriented | Objective-C | Mature, last release in 2023 | LGPL-2.1 |
| rars 0.13 | RAR 1.5 to 7, volumes, passwords | None found | Rust. Adds a second toolchain and an FFI layer | First published in May 2026 | Apache-2.0. Compatible |
| rar-reader 0.1 | Same as libarchive, which it ports | Same as libarchive | Rust | New | BSD-2-Clause. Compatible |
| **rardecode, ported to Blood** | RAR 1.5 to 7, solid, volumes, passwords in the original. The port covers RAR 2.9 to 5 without passwords or volumes | See the matrix | Blood. No new toolchain, library or FFI | The original is maintained since 2015. **The port is new code** | **BSD-2-Clause. Compatible.** Its notice must ship with source and executables |

The table is based on each project's source, documentation and license. Only UnRAR 6.24 was run, as an independent reference, together with BlooRAR. The performance of the other candidates was not measured.

Reasons for the choice:

1. **Safety.** Blood checks bounds and overflow, and the decoder package has no file, process or network capability. This makes memory corruption from a decoder bug less likely, but does not rule it out: the compiler and its runtime are pre-alpha, and the application also calls native Windows functions.
2. **The existing policies apply.** The decoder only turns compressed bytes into a stream. The code that already protects ZIP extraction decides names, paths, conflicts, limits and publication. No engine writes to the destination.
3. **License.** BSD-2-Clause only requires the notice. No license conflict was found, so the work did not have to stop for a decision.
4. **Portability.** The engine has no Windows code. Linux and macOS were not built or tested.
5. **Path to completion.** The same source covers volumes, passwords and the older and newer methods.

The cost is ownership: BlooRAR now maintains about 2,000 lines of decoder that few people have used. The tests below reduce that risk but do not remove it. If it proves too costly, rars is the best alternative, at the price of a Rust toolchain. UnRAR would need the owner's decision because of its license.

When this phase was delivered, `AGENTS.md` still said that application code must not use other languages, and this phase complied. Phase 04B updated the rule.

## Feature matrix

**Approved** means tested with real archives and compared with the original contents. **Unsupported** means refused with a message, and the refusal was tested unless noted. **Not tested** means that no claim is made. Nothing is blocked by a license. Passwords are **blocked** by a project rule, which requires an approved, audited cryptographic implementation.

| Feature | RAR 3/4 | RAR 5 |
| --- | --- | --- |
| Detection by content, not extension | Approved | Approved |
| List, verify, extract all, extract selection | Approved | Approved |
| Stored and all compression levels | Approved | Approved |
| Text model (PPMd) | Approved | Not in the format |
| x86 and delta filters | Approved | Approved |
| Audio and true color filters | Approved | Not in the format |
| Itanium filter (RAR 4), ARM filter (RAR 5) | Implemented, not tested. No test file triggered it | Implemented, not tested |
| Custom filter programs | Unsupported, refusal not tested | Not in the format |
| Solid archives, including selection | Approved | Approved |
| Dictionary | Approved up to 4 MiB, the format's limit | Approved with 128 KiB to 1 GiB declared. **An entry that would really need more than 256 MiB is refused** (refusal not tested with a real archive) |
| Checksums | Approved: CRC-32 | Approved: CRC-32 and BLAKE2sp |
| Recovery record | Archive reads normally. The record is not used to repair | Same |
| Folders, empty files and folders, Unicode names | Approved | Approved |
| Password-protected contents | Blocked. Lists, then refuses to extract | Same |
| Encrypted names | Blocked. Refuses to open | Same |
| Volumes | Unsupported. Refuses to open | Same |
| Symbolic links, junctions, hard links, file copies (`-oi`) | Unsupported. Other entries are extracted | Same |
| Self-extracting archives | Unsupported. Not recognized as RAR | Same |
| Archives compressed by RAR 1.5 to 2.x | Unsupported, refusal not tested with a real archive | Not applicable |
| RAR 7 algorithm (dictionaries above 4 GiB) | Not applicable | Unsupported, refusal not tested with a real archive |
| Archives written by WinRAR 7 or third-party tools | Not tested, apart from the libarchive samples below | Same |
| Comments, NTFS streams, permissions, owners | Ignored | Ignored |
| Creating or changing RAR files | Out of scope | Out of scope |

## Extraction security

RAR uses the ZIP extraction path, so the same rules hold:

- Output is created relative to an open destination handle. Reparse points inside it are refused.
- Absolute paths, `..`, reserved Windows names, stream names and names that differ only by case are refused.
- Existing files are kept. Each file is written to an exclusive temporary, checked, and only then given its name.
- Limits are unchanged: 1,000,000 entries, 64 MiB of headers, 64 GiB of output and 200:1 expansion beyond 256 MiB.
- Cancelling or failing keeps finished files, removes the temporary and says that the result is partial.

**New limits, specific to RAR.** A header can hold at most 2 MiB. An entry can use at most 256 MiB of dictionary, because the archive chooses this amount of memory. The memory taken is the smaller of the declared dictionary and the data that can refer to it, so a small archive that declares 1 GiB still opens. No existing limit was raised.

RAR entries are decoded one at a time, unlike ZIP, because each decoder can need hundreds of MiB. The text model can take about 360 MB if an archive asks for its maximum.

### What the integrity check covers

- **Extracting** checks the checksum of each extracted file before it gets its name. This says nothing about the other entries.
- **Extracting a selection** shows a note that only the extracted items were checked. In a solid archive, earlier entries are also decoded but not written. Damage there is reported only if it affects a selected item.
- **Verify** decodes and checks every entry. It is the only operation that covers all contents.
- None of them proves who made the archive. A checksum detects accidents, not tampering. RAR signatures and recovery records are not checked.

## Validation

`blood check` passes and 18 of 18 Blood tests pass, 4 of them new. `blood lint` reports no errors. Its new messages are advisory, or are about tests that intentionally discard an error, and were left as they are.

The new tests embed three archives of about 1 KB, made with RAR 6.24 from text generated for this project. No third-party sample is in the repository.

| Check | Result |
| --- | --- |
| 38 archive variants written by RAR 6.24 from the same 213 files | All pass. Each was listed, verified, extracted in full and compared by SHA-256, extracted again to confirm that nothing is replaced, and extracted by selection |
| Hostile and unsupported archives, mostly built by hand: unsafe names, duplicates, links, bombs, wrong checksums, cut files, extreme dates, a junction in the destination | All refused or limited as expected |
| 420 damaged archives through the CLI | No wrong output reported as good, no crash, no hang |
| More than 60,000 damaged archives inside one process, over six kinds of archive | No crash or hang |
| 138 test files from libarchive, kept outside the repository, compared with UnRAR 6.24 | No wrong output. Every difference comes from a refusal listed in the matrix or from malformed files |
| A RAR renamed to `.zip`, a RAR without extension and a ZIP renamed to `.rar` | All opened by content |
| Names of 9,000 and 70,000 characters, and a header above 2 MiB | Refused. Other entries are extracted |
| ZIP regression suite | Pass. Two symbolic link cases were skipped because Windows does not allow this account to create them |

Reproduce with `python benchmarks/phase04_rar.py CLI RAR_EXE`, where `RAR_EXE` is RAR 6.24, a version that can still write RAR 4.

### Interface

The delivered GUI was driven on a private Windows desktop with real input messages. Results were read through UI Automation, screenshots and the files on disk. Narrator was not used and no screen reader validation is claimed.

- RAR 4 solid and RAR 5: opened, extracted in full, all 213 files equal. A second extraction refused all 213 and changed nothing.
- Selection from a 235 MB solid archive: exactly the 318 files of the two chosen folders, all equal.
- Cancelling during extraction, three archives: 1,765 and 1,875 of 2,618 files were kept, all complete and equal, with no temporary left. Cancelling inside a single 24 MB file left nothing. The window could be used normally afterwards.
- Passwords, encrypted names, volumes, a link, a cut archive, a wrong checksum and an unsafe name: each showed its own message.
- English, Portuguese, light and dark were exercised.
- An archive with 100,000 entries opened in about 0.1 s, with 14 MiB more private memory.

![Progress and cancellation](screenshots/phase-04-progress-dark.webp)

![Selected items extracted, in English](screenshots/phase-04-done-dark-en.webp)

![A volume is refused with a clear message](screenshots/phase-04-refused-light.webp)

## Time and memory

Intel Core i7-12700KF, Windows 11, archives and output on an NVMe drive, antivirus active. Median of three alternated runs, and highest peak working set. The 235 MB set has 2,618 files: LLVM binaries and libraries, and source code.

| Archive | Verify: BlooRAR | Verify: UnRAR 6.24 | Extract: BlooRAR | Extract: UnRAR 6.24 | Peak when extracting: BlooRAR / UnRAR |
| --- | --- | --- | --- | --- | --- |
| RAR 5, normal, 32 MiB dictionary | 1.88 s | 1.44 s | 6.38 s | 4.04 s | 40 / 55 MiB |
| RAR 5, solid | 1.78 s | 1.43 s | 6.11 s | 3.74 s | 41 / 55 MiB |
| RAR 5, stored | 0.50 s | 0.33 s | 4.86 s | 2.61 s | 7 / 17 MiB |
| RAR 4, normal | 1.85 s | 1.46 s | 6.33 s | 3.80 s | 12 / 20 MiB |
| RAR 4, solid | 1.76 s | 1.74 s | 6.88 s | 4.67 s | 13 / 20 MiB |
| RAR 4, text model, one 24 MB file | 2.23 s | 2.02 s | 2.34 s | 2.23 s | 44 / 61 MiB |
| RAR 5, 5,000 small files, 15 MB | 1.13 s | 0.33 s | 7.07 s | 3.75 s | 8 / 20 MiB |

**BlooRAR was slower than UnRAR in every scenario.** Verifying the other archives took 1% to 52% longer. Extracting many files took 1.5 to 1.9 times as long, and verifying many small files 3.4 times. BlooRAR opens the archive again for each entry and publishes each file through a temporary, but how much each step costs was not measured. BlooRAR's peak working set was lower in every case, but its peak committed memory was slightly higher for the RAR 4 and stored archives.

These are three runs on one machine with a few archives. They do not compare BlooRAR with WinRAR or with current UnRAR versions.

## Earlier open issues

| Issue | What was checked now | State |
| --- | --- | --- |
| Slow close under heavy disk load | Two programs created and read thousands of files while BlooRAR closed. It took 1.0 s and 3.8 s, against about 0.1 s in most idle runs (0.7 s in one). In the same period, unrelated Windows commands (`cmd /c exit`, `tar --version`) took up to 6 s to start and end | **Open.** The delay is not exclusive to BlooRAR, which points to the system or the antivirus. The exact cause was not isolated |
| Transient `.TMP.tmp` name in contention tests | It appeared in 2 of 12 runs, right after BlooRAR exited, and vanished within 3 ms. A separate probe that creates and deletes similar files without BlooRAR and without contention did not show it in 581 attempts | **Open and unexplained.** No file was left behind |
| Archive changed between listing and extraction | Not fixed. The GUI reads the archive again when extracting, so a file replaced after listing is extracted with its new contents, under all the security rules. This applies to ZIP and RAR | **Open** |

## Limitations

- The decoder is new and has only been tested on one Windows 11 machine.
- Almost all test archives come from one writer, RAR 6.24.
- RAR extraction needs a local NTFS drive, like ZIP.
- A selection near the end of a large solid archive takes about as long as extracting everything before it.
- Damaged archives are refused as a whole when a header is wrong. BlooRAR does not search for the readable part.
- Some refusals show a technical detail in English, such as `Error.Malformed`, also in the Portuguese interface.

## Changes

New files:

- Engine: `engine/rar.blood`, `rar_bits.blood`, `rar_unpack.blood`, `rar_ppm.blood`, `rar_filter.blood`, `blake2sp.blood`, `rar_tests.blood`
- Service: `services/rar.blood`
- Tests and measurements: `benchmarks/phase04_rar.py`, `benchmarks/phase04_compare.py`
- Documents: `docs/PHASE-04.md`, `docs/PHASE-04-BENCHMARK.json`, `docs/THIRD-PARTY-RAR.md`, `dist/RARDECODE-LICENSE.txt`, four `docs/screenshots/phase-04-*.webp`
- Local output, not tracked: `dist/phase-04/`

Modified files:

- `engine/directory.blood`, `engine/problem.blood`: new error kinds
- `services/read.blood`, `services/extract.blood`: choose the ZIP or RAR reader
- `cli/main.blood`, `gui/main.blood`, `gui/view.blood`, `gui/win_picker.blood`, `i18n/text.blood`: texts, file filter, destination name
- `README.md`, `docs/ROADMAP.md`, `docs/DEPENDENCIES.md`

The uncommitted work from Phases 02.2 and 03 was kept. SHA-256 sums taken before this phase confirm that every other uncommitted file and every earlier file in `dist` is unchanged. `workspace.blood` and `package.lock` are the committed versions.

## Recommendation

Approve this phase after trying it on your own RAR files, which is the variety these tests lack. Then complete RAR in this order:

1. **Volumes.** They are common, need no new cryptography, and use the same decoder.
2. **Passwords.** This depends on the owner approving an audited implementation of AES and the key derivation. Blood's own cryptography is documented as unaudited.
3. **RAR 2.x and RAR 7 methods**, then self-extracting archives.
4. **Links**, with an explicit policy, and faster handling of many small files.

Extracting the archive that was listed, not a later replacement, is a small fix that could go into the same phase.
