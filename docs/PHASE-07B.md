# Phase 07B — Drag and drop stabilization

Phase 07B provides local Windows x64 [GUI and CLI builds](../dist/phase-07b), with a [SHA-256 manifest](../dist/phase-07b/SHA256SUMS.txt). The builds use Blood 0.0.28 (compiler 905363dd, store vintage b6a0044a), LLVM 21.1.8 and BLOOD_CPU=generic. This phase made no Explorer context-menu, file association or registry changes.

## Single logical processor

The GUI put a long-lived archive worker on the Blood task pool and then entered the native UI host on the pool's producer thread. The root thread could keep the pool's only runnable token while waiting in native code. The archive worker then had no runnable token to receive a job, or to process a subsequent job if it had already run. The preparation task and the native OLE wait introduced the same dependency during drag-out. The pinned runtime's PoolTasks contract explains token retention from a fork to a join and the token handoff for known blocking operations. Neither the UI host's native wait nor DoDragDrop is one of those scheduler-aware operations.

The GUI now uses dedicated OS threads through the pinned Blood standard library for the long-lived archive worker and the drag preparation coordinator. The window retains its existing thread and OLE apartment. Creation and extraction can still parallelize work on the same archive service task pool. Channels, progress and cancellation still use the original service workflow. The worker is joined on shutdown. The change requires no affinity change in the application and no compiler or package pin change.

Tests used Windows 11 Pro x64, build 26300, on a 20-logical-processor machine. The launcher used CreateProcessW with CREATE_SUSPENDED, set the process affinity mask with SetProcessAffinityMask, checked its return value, then called ResumeThread. Mask 0x1 allowed logical CPU 0, and mask 0x3 allowed CPUs 0 and 1. Affinity applied to the BlooRAR test process and its threads. Explorer and Windows kept the host configuration. The simulation exercises the process-affinity scheduling case. It leaves boot-time CPU enumeration, processor topology, global scheduling pressure, VM timing and the behavior of a machine that physically exposes one processor unverified.

The existing Phase 06 and Phase 07 builds timed out opening and listing the test ZIP at mask 0x1. They opened, listed and verified it at mask 0x3. On Phase 07B, both masks passed GUI ZIP opening and listing, verification of seven entries, normal extraction compared by SHA-256, and cancellation during extraction of a single large ZIP member. Cancellation reported zero published files. An empty destination subdirectory remained, consistent with the regular extraction contract. Drag-out on the one-CPU mask also passed the ZIP selection, protected RAR5 folder and 640 MiB copy cases.

## Explorer copy and conflicts

DoDragDrop runs from the window thread. Explorer handles the drop synchronously and can hold the call while copying or while waiting for a decision on a conflict. The isolated desktop test posted a close request to BlooRAR during an Explorer conflict. The window and staging remained present with the conflict open. BlooRAR closed and cleaned up after the Explorer dialog left the operation. Windows' hung-window flag did not reliably identify this wait.

The current drag remains synchronous. The following native options were evaluated from their contracts:

| Option | Applicability |
| --- | --- |
| IDataObjectAsyncCapability | The Shell can negotiate a background transfer, with StartOperation and EndOperation controlling the data object's active lifetime. It is optional and needs a synchronous fallback. The lease, COM object and message pump would have to outlive the main window while the operation is active. A completion callback would still need to be checked for the granularity of its result. This phase did not implement or validate that lifecycle. [Microsoft asynchronous Shell transfer documentation](https://learn.microsoft.com/en-us/windows/win32/shell/datascenarios#dragging-and-dropping-shell-objects-asynchronously) |
| Separate OLE STA for DoDragDrop | An STA with its own message pump could isolate Explorer's wait. It would need a reliable handoff of pointer capture, drag initiation, the preparation dialog and the owner window lifetime. Moving the blocking call alone would leave those responsibilities unresolved. [Microsoft DoDragDrop documentation](https://learn.microsoft.com/en-us/windows/win32/api/ole2/nf-ole2-dodragdrop) |
| IFileOperation and progress sink | A BlooRAR-initiated copy to an explicitly selected destination could report item results through the sink. The existing Explorer drag target owns the destination and the copy, so this API would require a different action in the application. [Microsoft IFileOperationProgressSink documentation](https://learn.microsoft.com/en-us/windows/win32/api/shobjidl_core/nn-shobjidl_core-ifileoperationprogresssink) |

The selection panel, password prompt for drag-out and handoff notice explain that Explorer can offer replacement and regular Extract refuses it. Explorer retains its conflict dialogs and decisions. BlooRAR records delivery only after successfully returning CF_HDROP with the verified paths. If preparation completes and no paths are delivered, the UI reports the prepared state and absence of delivery. After delivery, the UI asks the user to check for a partial copy or skipped items. BlooRAR receives no per-item copy confirmation on this path. In the denied-destination test it handed the path to Explorer and Explorer wrote nothing.

## Temporary storage and privacy

Drag-out writes plaintext to disk, including decrypted contents of password-protected archives. The bilingual drag password prompt explains this before extracting with the password and allows cancellation. The same operation can use disk space for both the staged data and the destination copy. Ordinary deletion does not securely erase the contents.

The staging root is %TEMP%\BlooRAR-drag-v2. It requires a local NTFS path that the native code can walk without traversing reparse points. The directory is created with a protected DACL for the process user and SYSTEM. Existing roots are accepted only after checking the owner and protected DACL. The root's permissions inherit to staging files and directories. This secures the directory against other ordinary accounts. It cannot isolate the files from software running as the same user, privileged processes, disk access or backups.

Each operation has an exclusively created GUID directory and a held lease file. Windows releases the lease when the process exits. Cleanup only enters the known payload directory after checking the lease. It opens children relative to directory handles, never enters a reparse point, and deletes a link itself when Windows allows it. The next startup can recover a preparation abandoned by a process that has exited and can retry eligible cleanup failures. A launch while Windows is still terminating the previous process can observe an active lease and leave it for a later launch. Unrecognized directories, roots with unexpected permissions and Phase 07's legacy %TEMP%\BlooRAR-drag tree are left alone. Their ownership cannot be established by the new lease scheme.

Before granting CF_HDROP access, BlooRAR durably marks a possible handoff. After DoDragDrop returns, normal cleanup can proceed. A process killed around handoff can leave the marked stage on disk. A new process retains it and shows a temporary-files warning, since it cannot tell when Explorer stopped using those paths. Once Explorer has finished, the user can remove the retained stage with ordinary file deletion. The protected password warning and the startup warning communicate this residual plaintext risk. [Microsoft NtCreateFile documentation](https://learn.microsoft.com/en-us/windows/win32/api/winternl/nf-winternl-ntcreatefile)

## Validation

The Explorer tests used real explorer.exe folder windows on private Win32 desktops in the same window station. The harness used UI Automation for inspection and window messages for input. It used test-owned directories and touched no windows on the owner's desktop. Source files, test destinations and hash evidence came from local fixtures. Shell paths and display behavior specific to the interactive desktop remain outside this test.

| Scenario | Result |
| --- | --- |
| ZIP drag-out | Multiple selection, nested folders and Unicode names matched the originals by SHA-256. |
| RAR5 drag-out | Plain, encrypted-file and encrypted-header fixtures matched original files by SHA-256. The encrypted-file case was tested with the one-CPU mask. Cancelling the password prompt delivered nothing and removed staging. |
| RAR4 drag-out | Existing password-protected fixture. The 100,000,000-byte 00.bin matched the original SHA-256 3ae0d1d8a91d384a9acc961d6facd282685ad270500abe8cab7fe23db5bbd681. This resolves the Phase 07 missing comparison for that item. |
| Large transfer | Explorer copied a 640 MiB ZIP member under the one-CPU mask. Destination SHA-256 matched the source and staging was removed. A separate larger ZIP allowed cancellation during preparation before Explorer received data. |
| Corruption and denied destination | Corrupt ZIP selection delivered nothing and staging was removed. Explorer reported access denied on a test folder with a temporary deny ACE, wrote nothing, and staging was removed after the dialog was dismissed. The test removed its deny ACE. |
| Conflicts, cancellation and close | Explorer offered skip and replace in separate runs. The resulting bytes matched each decision, the non-conflicting file matched its original, and staging remained while the dialog was open. Cancelling in Explorer preserved the existing file and released staging. A posted BlooRAR close request waited until the Explorer conflict closed. |
| Forced exit | Killing BlooRAR during preparation left staged data and no destination file. After the test process handle signaled exit, the next launch reclaimed the stage. Killing BlooRAR with an Explorer conflict open retained the possible handoff on the next launch and showed the temporary-data warning. |
| Native staging | A separate native harness checked user/SYSTEM ACL inheritance with icacls, a live lease, ordinary cleanup, reclamation of abandoned preparation, retained handoff, an unrelated directory, and a junction whose target and marker bytes survived cleanup. |
| Drag-in and New ZIP | Explorer opened a dropped ZIP in the GUI. New ZIP admitted a dropped folder and two files, including a Unicode name, then created a ZIP independently verified for payload bytes, CRCs and an empty folder. Duplicate, overlapping and conflicting source names were refused. |

| Command | Exit and result |
| --- | --- |
| `blood pkg fetch` | 0, 15 verified dependencies |
| `blood --frozen check --offline` | 0 |
| `blood --frozen lint` | 0, existing advice only |
| `BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --offline` | 0, 28 executed and passed |
| Release GUI and CLI builds with `--frozen --offline` | 0 for each final build. One attempt to link over the GUI while the test executable was in use failed with errno 13. |
| Clang `-Wall -Wextra` on both native drag files | 0 for each, no compiler warnings |
| Independent staging harness | 0 |
| `benchmarks/phase01_windows.py` and `benchmarks/phase06_create.py` against the Phase 07B CLI | 0 for each |

The RAR 6.24 generation matrix, additional RAR4 variants and RAR4 split-volume generation remain pending. An existing RAR4 fixture and a local RAR 7.30 tool were available. No RAR 6.24 executable was available for the matrix. Windows' interactive desktop as a drop surface, a removable drive, display scaling above 100%, and a full destination volume were not tested. The available volumes were fixed NTFS drives. A controlled full-volume run would require an isolated, capacity-limited volume. Privileged filesystem symlink creation cases in the independent ZIP suites were skipped with WinError 1314. Junction cases ran.

## Change record and decision

The starting HEAD was 8a465765ed3152193f887742fb40413854f79484. There were 116 dirty status entries from earlier work, including the Phase 07 drag code, reports and screenshots. The status snapshot and prior build hash inventory were saved before edits. This phase changed the GUI worker and drag flow, the drag result and password guidance, and the staging service and regression test. It added services/win_stage.c and this report. README, the roadmap and dependency notes were updated within the existing edits. The compiler pin and package lock have no diff. All 92 earlier dist files matched the starting hash inventory.

The working evidence directory is `%TEMP%\bloorar-phase07b-22b551e043cd4657a48b69447c42fa95`. It contains the isolated desktop harnesses, results and verified command logs. Baseline status and dist hash inventories are in `%TEMP%\bloorar-07b-baseline-status.txt` and `%TEMP%\bloorar-07b-baseline-dist.csv`.

Defer Explorer context-menu integration. Operation-only startup works under the tested affinity masks. Before integrating with the shell, verify a true one-vCPU Windows guest and review the remaining destination scenarios and the user-visible close and plaintext retention behavior. Any asynchronous drag implementation needs its own Explorer lifecycle and cancellation tests.
