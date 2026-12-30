# BlooRAR roadmap

Work beyond Phase 00 requires owner approval. Windows, Linux, and macOS, a Blood-only application, native `pkg/ui`, EN-US and PT-BR, and Light, Dark, and Auto themes are requirements across phases.

| Phase | Scope | Exit criteria |
| --- | --- | --- |
| 00 Foundation and proof of concept | Pinned build, native Windows prototype, ZIP and format investigation | Local Windows x64 executables, checks, benchmark evidence, and a decision on Phase 01 |
| 01 ZIP and platform hardening | Handle-relative output, reparse-point policy and race coverage, per-volume resource budgets, stronger local header and descriptor checks, cancellation and filesystem matrix. Build native Windows, Linux and macOS targets. | Independent ZIP/ZIP64 interoperability and corruption corpus, realistic CPU and memory bounds, verified collision handling, cancellable jobs, documented platform gaps |
| [01B Windows x64 stability](PHASE-01B.md) | Investigate cleanup under contention, add native selectors, test exclusive ZIP publication and measure GUI memory | Windows fixtures, explicit filesystem and reparse coverage, UI capability inventory and a recommendation for Phase 02 |
| [02 Core desktop workflows](PHASE-02.md) (Windows interface delivered; rest open) | Archive browser with virtualized rows, keyboard and screen-reader flows, native selectors where supported, multi-file creation, selection, extraction status and conflict choices, settings persistence | EN-US and PT-BR parity, accessibility review, theme and high-contrast checks, each primary task exercised on all target platforms |
| 03 First-party format expansion | TAR/PAX, GZIP and Zstandard first. Evaluate XZ and LZ4 wrappers and their streaming limitations | Per-format limits, external interoperability corpus, explicit policy for links and metadata, benchmark results at comparable profiles |
| 04 Compatibility research | Unencrypted 7z and RAR/RAR5 read feasibility, initially restricted format subsets. Investigate directory metadata, solid blocks, resource ceilings, and licensing. | Separate approval per format and scope. Block writing formats with unresolved technical or licensing premises. Require an approved audited implementation for any encryption feature. |
| 05 Packaging and release candidate | Repeatable x64 and ARM64 builds as supported, signed installers and platform integration, upgrade behavior, dependency notices and maintenance process | CI, release reproducibility evidence, threat review, compatibility sign-off, and owner approval before distribution |

## Release quality

Use fixture-based tests at format and service boundaries. Exercise real platform filesystems and validate bytes with independent readers. Track binary size, startup, throughput, CPU time, peak working set, and compressed size using versioned workloads and explicit compression profiles.
