# Phase 00 technical report

## Decision

**GO for Phase 01 engineering, pending owner approval.** The pinned compiler built both Windows x64 applications. ZIP creation, listing, CRC verification, and extraction worked with independent tools and a real entry above 4 GiB. Phase 01 should start with extraction containment, platform validation, and continued evaluation of the Blood pre-alpha runtime. Use this PoC with local archives and a destination under the operator's control.

## Verified development environment

| Item | Observed Windows configuration |
| --- | --- |
| OS and CPU | Windows 11 Pro x64 build 26300, Intel Core i7-12700KF, 12 cores and 20 logical processors |
| Compiler | Blood 0.0.28, banner commit `905363dd`, store vintage `b6a0044a`. Workspace dependency source commit `c3b7430d145ebedb7248e0b92a86780d14c8c211`. |
| Compiler archive SHA-256 | `096ab95093b94792736121437f43f5eed7a240d14030196c126db79dd1f6aa0b`, matched release `SHA256SUMS.txt` and installer record |
| LLVM archive SHA-256 | `749d22f565fcd5718dbed06512572d0e5353b502c03fe1f7f17ee8b8aca21a47`, matched the official release asset digest for LLVM 21.1.8 Windows x64 |
| Link prerequisites | Windows SDK 10.0.26100.0 and MSVC tools 14.44.35207 were already available |
| Editor and skill | Kiro lists `anomalyco.blood@0.1.0`, packaged from the pinned upstream TextMate extension. It provides syntax highlighting and editing rules. The official 0.0.28 skill, examples, and references are installed in the workspace and under the user's Codex skills directory. |
| Build method | `BLOOD_CPU=generic`, optimized Windows x64 builds, frozen lock, offline compilation after the first dependency fetch. This pins tool and package inputs. Bit-identical output across hosts was outside this run. |

Toolchain references include the [Blood website](https://blood-lang.org/), [upstream source](https://github.com/anomalyco/blood), [Blood releases](https://github.com/anomalyco/blood/releases), [matching release](https://github.com/anomalyco/blood/releases/tag/v0.0.28), [official skill](https://github.com/anomalyco/blood/tree/dev/skills/blood), and [LLVM 21.1.8](https://github.com/llvm/llvm-project/releases/tag/llvmorg-21.1.8).

## Architecture and runtime

The engine validates the ZIP directory and local payload positions, normalizes entry paths, and writes ZIP and ZIP64 structures. It declares zero capabilities. The archive services take filesystem, clock and scheduling effects where needed. Linear file handles have explicit close and cleanup paths. The GUI uses a structured worker with a bounded command and reply channel, with cooperative cancellation via a shared flag. The checked incremental store is used through the normal Blood check/build workflow.

Creation compresses 1 MiB chunks and joins their raw DEFLATE streams using byte-aligned block boundaries. The write batch is capped at 32 MiB of raw chunks or 4,096 chunks. Listing loads the bounded central directory and reads no file payloads. Verification and extraction process independent entries in parallel and decode within 256 KiB steps per worker. Total RAM still depends on metadata, file counts and worker count. ZIP compatibility was cross-checked against [PKWARE APPNOTE](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT), 7-Zip, WinRAR and the Python standard library.

The native GUI has EN-US and PT-BR labels, crimson actions, Light and Dark modes, and Auto that samples Windows app appearance at launch. The attempted optional `ui.desktop` picker failed during native linking with an upstream inline-assembly diagnostic. The PoC uses native `pkg/ui` text fields in its place. Linux and macOS builds, their Auto appearance integration, and native pickers remain milestones. The Windows build emits a console-subsystem executable, so a console can accompany the GUI when started from Explorer. The test host verified startup via Windows process and main-window state. The interactive UI automation bridge lacked its native pipe, so a click-through of the final GUI was unavailable.

## Correctness and limits

| Check | Result |
| --- | --- |
| Test suite | Five targeted Blood tests passed, covering portable paths, joined DEFLATE and CRC, first-party ZIP interoperability, cancellation cleanup, and alternate codec feasibility. |
| Multi-chunk round-trip | A nested archive with 28,682,912 input bytes, including a random file, text and an empty file, passed BlooRAR and independent 7-Zip CRC verification. All three extracted SHA-256 hashes matched the inputs. |
| ZIP cross-tool | BlooRAR verified archives produced by WinRAR and 7-Zip. Every timed extraction was checked against the source SHA-256 hashes. An independent ZIP reader also accepted each timed archive. |
| ZIP64 | A real stored entry of 4,296,015,889 bytes passed create (3.57 s), list (0.02 s), verify (0.93 s) and extract (1.89 s). The independent Python reader verified its CRC and size. Extracted size and ending bytes matched. These are individual warm-run timings. |
| Unicode and long paths | Nested `olá.txt` and a 350-character ordinary Windows path with `gravação_東京.txt` round-tripped. Creation from a 354-character explicit verbatim path succeeded. Extraction to that verbatim path failed with Invalid argument. |
| Malformed or corrupt archives | Truncated ZIP rejected at listing. A single accidental-payload-change fixture failed verification and extraction. The failed output file was absent after cleanup. |
| ZIP expansion limits | A valid ZIP containing 270 MiB of zero bytes was rejected by the aggregate expansion limit. The defaults are 64 MiB of central-directory bytes, 1 million entries, 64 GiB total output, and a 200:1 aggregate ratio past 256 MiB of output. |
| Traversal and overwrite | Pure-name tests reject absolute and parent components, Windows device names, alternate stream delimiters and trailing dot/space components. Calling create or extract again with an existing output refused publication, and pre-existing bytes were preserved. |
| Cancellation | A cancelled create under the deterministic task layer left no published archive. Runtime checks are between batches and decode chunks. A full interactive cancellation timing run remains pending. |

## Extraction threat model

Untrusted ZIP bytes cross into the engine at listing and decode. Member names cross into filesystem services only after normalization, reserved-name checks and extraction planning. Size and offset bounds, entry-overlap checks, CRC and output limits address malformed input and expansion. ZIP entries that represent symbolic links are refused. Each completed file is published from a sibling temporary file using an exclusive hard link. This test covered NTFS. A filesystem without hard links currently fails output publication.

The PoC uses path-based operations after filesystem checks. It lacks a directory-handle-relative root and a cross-platform no-reparse guarantee against concurrent destination changes. Case folding is applied to archive names, but aliasing through platform normalization and reparse variants needs platform-specific coverage. The job may publish some files before a later entry fails. An abrupt process termination can leave temporary files. There is no free-space reservation, recursive archive handling, or cryptographic authentication. The pinned Blood release identifies its cryptography as unaudited. CRC-32 is used for corruption detection only. These findings bound the Phase 00 result. [OWASP file handling guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

## Other formats

| Format | Evidence from Blood 0.0.28 | Phase recommendation |
| --- | --- | --- |
| TAR | First-party `pkg/tar` streamed reader and writer for USTAR, GNU and PAX. A write/read test passed. | First expansion. Define link, permissions and PAX limits before extraction. |
| GZIP | `std.compress.gzip` round-trip passed. Bounded streaming decode is available. | Pair with TAR. Verify concatenated-member and streaming encode behavior. |
| Zstandard | `std.compress.zstd` round-trip passed. Streaming encoder and bounded decoder APIs are available. | Pair with TAR or support standalone streams. Establish window and dictionary limits. |
| XZ | First-party `pkg/xz` LZMA2 round-trip passed. Its pinned API requires in-memory decode input and supports a subset of filters. | Start with a bounded single-file mode only after sizing work. |
| LZ4 | First-party `pkg/lz4` frame round-trip passed. Frame APIs accept bounded in-memory results. | Confirm a bounded frame streaming approach before exposing large files. |
| 7z | Signature classification and upstream API inventory. No first-party container package was found at the pinned revision. XZ's LZMA2 codec covers only part of the work. | Scope read-only, unencrypted subsets first. Evaluate coder pipelines, LZMA1 and solid archives. [7z format](https://www.7-zip.org/7z.html) |
| RAR 4 and RAR5 | Distinct signatures. No first-party reader or writer was found. RARLAB documents RAR5 framing separately from algorithm details. | Defer implementation pending a clean design, license review, and independent fixtures for unencrypted reads. [RARLAB technical note](https://www.rarlab.com/technote.htm) |

The fixture checks establish candidate libraries. The BlooRAR executables handle ZIP only.

## Benchmark method

The reproducible [Windows harness](../benchmarks/windows.py) generated a fixed mixed corpus under the Windows temporary directory on the Corsair MP600 PRO XT SSD. The applications were timed in alternating order with three trials per tool and operation. Paths were unique for each output. BlooRAR used DEFLATE level 6 with 1 MiB chunking. 7-Zip Extra 26.07 used its ZIP normal setting (`-mx=5`). WinRAR 7.30 used its ZIP normal setting (`-m3`). These are default-style profiles, with different encoders and no cold-cache claim. Measured fields include process wall time, total user plus kernel CPU time, peak working set, archive bytes, and source MiB per wall second. The raw samples are in [BENCHMARK-WINDOWS.json](BENCHMARK-WINDOWS.json).

The 7-Zip Extra archive SHA-256 `085ccc68e773f0ab98de0cd67460f1cc942c43302182e1c03f2b909de7886f4b` matched the official release digest. The WinRAR installer and extracted executable each passed Windows Authenticode verification under win.rar GmbH. The installer SHA-256 was `fd96b506f92e06f5875734f7804ac8352058b892e547f6809f5c9946b83730b5`. The signed WinRAR executable and 7-Zip binaries were used locally for comparison. [7-Zip downloads](https://www.7-zip.org/download.html) · [WinRAR downloads](https://www.rarlab.com/download.htm)

## Measurements

The measured corpus contained 131 files and 57,773,952 source bytes. Values below are medians of three runs.

| Tool | Operation | Wall ms | CPU ms | Peak MiB | Source MiB/s | ZIP bytes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BlooRAR | create | 85.36 | 390.62 | 49.24 | 645.50 | 35,705,431 |
| BlooRAR | verify | 51.65 | 62.50 | 7.87 | 1066.68 | 35,705,431 |
| BlooRAR | extract | 200.22 | 156.25 | 7.87 | 275.18 | 35,705,431 |
| 7-Zip | create | 1746.32 | 2234.38 | 105.66 | 31.55 | 35,738,418 |
| 7-Zip | verify | 74.27 | 31.25 | 9.11 | 741.89 | 35,738,418 |
| 7-Zip | extract | 144.13 | 109.38 | 9.13 | 382.29 | 35,738,418 |
| WinRAR | create | 418.10 | 2546.88 | 30.72 | 131.78 | 35,840,644 |
| WinRAR | verify | 200.78 | 171.88 | 25.87 | 274.41 | 35,840,644 |
| WinRAR | extract | 256.46 | 234.38 | 25.82 | 214.84 | 35,840,644 |

The BlooRAR CLI was 1,009,664 bytes. The 7-Zip console and WinRAR executables were 1,332,224 and 3,096,360 bytes. BlooRAR CLI startup to `--help` completion had a median of 26.81 ms and 5.45 MiB peak working set across nine runs. Windows process CPU accounting was too coarse for a precise short-launch CPU estimate.

The native GUI executable was 2,449,920 bytes. In five launches, a visible responding main window appeared at a median of 266.84 ms. The first measured launch took 1092.14 ms. At the sample taken 350 ms after window detection, medians were 218.75 ms of CPU and 135.71 MiB peak working set. Every window closed with exit code zero. Windows window detection measures desktop readiness and excludes interaction latency or pixel-level render verification. [GUI startup samples](GUI-STARTUP-WINDOWS.json)

BlooRAR led in creation and verification on this mixed workload. 7-Zip led in extraction. The GUI working set is the primary resource issue exposed by the launch measurements. Repeat the comparison on larger and more varied collections before making product performance claims.
