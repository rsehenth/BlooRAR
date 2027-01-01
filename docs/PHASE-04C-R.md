# Phase 04C-R: partial integration review

This review is incomplete. Recommendation: **NO-GO for expanded testing** until the items below are resolved and the requested flows are independently rerun. The existing Phase 04C build and previous reports were not changed.

- `blood --version`: 0.0.28 (#905363dd, store vintage #b6a0044a); Windows reports build 26300.
- `blood --frozen check --offline`: passed. `blood --frozen test --offline`: 24 passed, including 5 cached. `blood --frozen lint`: exited with warnings in `engine/rar_tests.blood` (`conditional_assert`, `empty_catch_swallow`, `silent_catch`), plus advice. `--offline` is not accepted by the lint subcommand.
- Microsoft documents that [`BCryptDecrypt` modifies the IV buffer](https://learn.microsoft.com/en-us/windows/win32/api/bcrypt/nf-bcrypt-bcryptdecrypt), but that page does not specify the resulting CBC continuation value. The existing chunked vector test does not establish behavior across Windows versions. An explicit continuation IV derived from the last input ciphertext block warrants evaluation and regression testing; it has not been implemented or validated in this review.
- `benchmarks/phase04_rar.py` waits up to two seconds whenever any name begins `.bloorar-`. It does not restrict that wait to an observed delete alias or record the name and timing. A real unexpected file that disappears during the wait can evade the final snapshot. Correct this and validate persistent and unexpected-file failures before relying on that test. The separate `phase01_windows.py` test restricts its short wait to aliases of observed temporary names and records snapshots; its behavior is not equivalent to the broad wait above.
- The earlier standalone reproduction demonstrates the symptom outside BlooRAR, not the precise component or cause. The Phase 04C report's statement that the cause is outside BlooRAR is stronger than this evidence supports.
- Password and key lifetime, remaining secret copies, compatibility fixtures and creator versions, cancellation and partial-failure paths, and ZIP/RAR retests have not been fully reviewed or rerun here. In particular, compatibility with archives created by older RAR versions remains unverified in this review.

No source code or build was modified in this partial review. The repository already had extensive tracked and untracked changes at its start; consult `git status --short` for the preserved worktree. No commit, push, release or screen-reader test was performed.

## Follow-up review

The partial review above records the original findings. This section covers the code changes and validation of the new build.

### CNG integration

The input IV for the first call in a stream comes from the archive or the RAR 4 derivation. For every subsequent call, BlooRAR supplies the last full ciphertext block processed by the previous successful call. The input and output buffers are separate, so the ciphertext stays available after decryption. Partial ciphertext blocks remain buffered across input reads and volumes. A restart uses the new header IV and discards pending ciphertext. A successful CNG call that reports an unexpected output length now fails closed.

Microsoft documents the input IV, its mutation and the returned output length, but leaves the resulting IV bytes unspecified. BlooRAR now overwrites those bytes before it needs another IV. The continuation rule follows the CBC decryption definition in section 6.2 of SP 800-38A. The CNG allocation and destruction contract for the key object is documented separately. [BCryptDecrypt](https://learn.microsoft.com/en-us/windows/win32/api/bcrypt/nf-bcrypt-bcryptdecrypt), [NIST SP 800-38A](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-38a.pdf), [BCryptGenerateSymmetricKey](https://learn.microsoft.com/en-us/windows/win32/api/bcrypt/nf-bcrypt-bcryptgeneratesymmetrickey).

Before changing the Blood implementation, a standalone Windows CNG probe passed NIST F.2.2 (AES-128) and F.2.6 (AES-256) with input pieces of 1, 15, 16, 17, 31, 33 and 64 bytes. The probe deliberately discarded the mutated IV after every call. The Blood regression then checked the AES-256 plaintext and explicit continuation block using six piece sizes. Both checks ran on Windows 11 Pro x64 build 26300, with `bcrypt.dll` 10.0.26100.9949 and `bcryptprimitives.dll` 10.0.26100.10248. Compatibility on Windows 10, Windows Server, ARM64 and other Windows builds remains unverified here.

### Password and key lifetime

- CLI accepts a no-echo prompt or standard input. The input reader uses a preallocated buffer, removes framing and clears that buffer when it returns. The operation owns the resulting bytes and clears them on exit. There is no password argument, environment variable or password in the application's diagnostics.
- GUI uses a native masked edit field. It overwrites the control text and clears its undo buffer on confirmation or cancellation. It clears the native transfer allocation and moves UTF-8 bytes to the worker. The worker borrows them for one job and clears them after success or a handled error, including cancellation. A subsequent operation can require a new prompt.
- Services borrow the password and use a temporary UTF-16 buffer for RAR 4. They clear the derivation block, digest and password check buffer after use. Cached key bytes belong to the listing or extraction job. This revision also clears partially derived RAR 4 and RAR 5 key buffers on error, wipes the per-stream IV at close, and destroys nonzero CNG key handles.
- Cleanup applies to application buffers that it still controls. The Win32 edit control, input queues, runtime and CNG can retain internal or transient copies. The review did not verify erasure of provider memory, registers, stack spills, dumps, paging or memory after a forced process termination. Extraction can write plaintext to a temporary file. Removing the file does not erase storage blocks.
- RAR 4 rejects passwords above 28 UTF-16 units without truncation. RAR 5 retains the maximum cost exponent of 20 and the cumulative listing and job allowances of 16,777,216 and 67,108,864 cost units respectively. The application sees only the known synthetic fixture passwords via standard input or the GUI. The vendor fixture generator's switches contain only synthetic fixture passwords.

### Temporary-name test

The variants suite records a temporary during an extraction only when its basename matches that child process's PID, ticks and sequence. Any tolerated alias must match that observed file in the same directory, with the exact uppercase name followed by `.tmp`. It must be a zero-byte regular file or an entry that disappears before inspection. The post-exit wait is bounded to two seconds, and each retry checks the entire snapshot. UTC timestamp, path and outcome are emitted for observed aliases and failures. Unexpected entries observed during extraction or cleanup fail immediately, even if the entry disappears after it was seen. An uncorrelated alias also fails. Other callers of `tree` use a single strict snapshot, so the tolerance remains scoped to the tracked extraction.

The four targeted regressions cover an exact alias that vanishes, a persistent exact alias, an alias with data or a directory in its place, and short-lived unexpected entries including a different alias, the original temporary name and an ordinary filename. Polling can miss entries that appear and disappear entirely between snapshots. The standalone reproduction documented in Phase 04C establishes that this symptom can occur without BlooRAR. The component responsible for the rename remains unknown.

### Build and workspace

The release-mode local build is in [dist/phase-04cr](../dist/phase-04cr), with two executables, license notices and a [checksum manifest](../dist/phase-04cr/SHA256SUMS.txt). All seven listed checksums were verified. SHA-256 comparison found no changes to the 60 files present in `dist` before the review.

The starting worktree at `8a46576` had 25 modified tracked files and 60 untracked entries. The previous work includes the archive and volume implementations, CLI and GUI password input, selection, assets, documentation, and the Phase 04C tests and benchmarks. In particular, `services/rar_crypt.blood`, `services/crypt_tests.blood`, `benchmarks/phase04_rar.py` and the partial report already existed as untracked files. This follow-up edits those four files, adds `benchmarks/test_phase04_cleanup.py`, and adds the new build directory. The starting status is recorded locally in `%TEMP%\bloorar-04cr-git-before.txt`. The compiler pin and package lock are unchanged.

### Verification

The checks used Blood 0.0.28 (`905363dd`, store `b6a0044a`). The Rar.exe programs used for fixture generation had valid Authenticode signatures from win.rar GmbH.

| Check | Result |
| --- | --- |
| `blood --frozen check --offline` | Exit 0. |
| `BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --offline` | Exit 0. 24 executed, 24 passed, 0 skipped and 0 refused. |
| `blood --frozen lint` | Exit **1**. Three existing warnings remain, listed below. |
| Cleanup regression | Four executed and passed. A parallel logging check parsed 600 complete JSON records. Four plain RAR variants passed from the final benchmark and produced 66 parseable diagnostics for active temporary names. No natural delete alias appeared in the RAR variants runs. The settle, unexpected-entry and persistence paths were exercised by the targeted fixtures. |
| Plain RAR | RAR 6.24 created 36 variants and the sources for 420 damage cases. Variants, rules and damage suites passed. The variant and rules suite also passed after switching to a strict directory scan. |
| Plain multipart RAR | RAR 6.24 and 7.30 created 23 sets of 10 to 44 parts. Set faults and 240 damaged sets passed. A changed RAR volume and a changed ZIP during extraction were refused and the published files matched their sources. |
| ZIP | `phase01_windows.py` exited 0. Selection, round trip, Unicode, long paths, contention, descriptor-based ZIP and ZIP64, truncation and partial output checks passed. Two filesystem symlink checks were skipped with WinError 1314. The optional real entry above 4 GiB was not run. |
| GUI cancellation | Ran on a private desktop with input sent only to BlooRAR. Cancelled the password dialog and cancelled an active hidden-name extraction after a member was published. RAR 6.24 created the eight-member RAR 4 fixture, and RAR 7.30 created the twelve-member RAR 5 fixture. Each left exactly one complete member, verified by SHA-256, and no temporary output. |
| Protected RAR 5 | RAR 6.24 and 7.30 created 52 archives and sets. The suite passed listing, verification, full and selected extraction, SHA-256 comparison, visible and hidden names, wrong and missing passwords, solid archives, missing and damaged volumes, and partial output when members use different passwords. It passed 22 Unicode and input framing fixtures, 12 crafted cases and 240 damaged archives. The cumulative cost case with 200 salts was refused in 12.9 s. |
| Protected RAR 4 | RAR 6.24 created 18 archives and sets. The same extraction, selection, multipart, solid, password and partial-output checks passed. Across visible and hidden names, 20 passwords opened and all 12 above 28 UTF-16 units were refused. Truncating those passwords to 28 units also failed. The 1,100-salt case was refused in 15.6 s, and all 240 damaged archives were refused or reported. The complete protected suite exited 0. |

Remaining lint warnings, all in `engine/rar_tests.blood`:

- Line 50, column 61, `silent_catch`. The fixture decoder's catch-all drops the failure.
- Line 111, column 1, `conditional_assert`. The damage test can finish without taking an assertion branch.
- Line 119, column 63, `empty_catch_swallow`. The damage test can replace a failure with an empty string.

Raw local runs are in `%TEMP%\bloorar-04cr-*.log`, including the protected, plain RAR, volumes, ZIP and private-desktop cancellation runs. The first cancellation attempt stopped before a member was published. The recorded passing rerun waited for one complete member and an active temporary before sending Escape.

### Recommendation

**GO for expanded local testing on Windows x64.** The documented CBC continuation works with the published vectors and generated archives. The two cleanup failure modes have explicit regressions. Protected and unprotected archive flows passed on the new build, including partial output and cancellation.

Before considering release, extend testing to other supported Windows builds, obtain representative archives created by older RAR versions, and resolve or explicitly triage the remaining lint warnings. RAR 4 output from RAR 6.24 establishes compatibility with that producer. Compatibility with protected archives created by RAR 3.x, 4.x and 5.x remains unverified. The cleanup allowance remains limited to observed aliases, and the source of that Windows symptom remains unknown.
