# Phase 07C — Drag and drop validation

Phase 07C tested the scenarios left open by [Phase 07B](PHASE-07B.md) against the real Windows Explorer. Copying, conflicts, forced exits and cleanup behaved as designed. The only defects found were in messages about temporary files, and they are corrected. Dropping on the visible Windows desktop still needs a [manual test](#manual-tests-pending).

Local Windows x64 builds are in [`dist/phase-07c`](../dist/phase-07c) with a [SHA-256 manifest](../dist/phase-07c/SHA256SUMS.txt). They use Blood 0.0.28, LLVM 21.1.8 and `BLOOD_CPU=generic`. The CLI is byte-identical to the Phase 07B one.

## Environment

- Windows 11 Pro x64, build 26300, 20 logical processors, one display at 100% scaling, fixed NTFS drives.
- Real `explorer.exe` windows on private Win32 desktops, driven by window messages and UI Automation. Nothing was clicked or typed on the owner's desktop. Narrator was not used.
- Synthetic files only. Every case had its own `%TEMP%` and destination folder. The owner's real `%TEMP%\BlooRAR-drag-v2` was not created.
- RAR 6.24 from rarlab.com, with valid win.rar GmbH signatures on the installer and `Rar.exe`. It was unpacked outside the repository and not installed.
- No USB drive, virtual machine, volume or device was used.

## Corrected

| Defect | Evidence | Correction |
| --- | --- | --- |
| The warning at the next start said only that temporary files may remain. It did not say they are unencrypted, what to do, or that deletion does not wipe them. The Phase 07B report said this warning communicated the risk. | Text read from the running Phase 07B build after a forced exit | The warning now says all three, in both languages |
| The password prompt for a drag did not say that deletion does not wipe the decrypted files | Text and capture of the Phase 07B prompt | Added to the prompt |
| When BlooRAR could not remove its own copies, the message called them "temporary files" | A staged file held open by another program | It now calls them unencrypted copies |
| The README said that one logical processor is not enough and that the next start always removes leftovers | Contradicted by Phase 07B and by the tests below | Text corrected |

The new messages fit the smallest window size (720 × 516) in EN-US and PT-BR, checked in captures. Only `gui/win_drag.blood` and `gui/win_password.blood` changed in code.

## Results

All results below are from the Phase 07C build unless noted. "Equal" means equal to the original files by SHA-256.

### Destinations and conflicts

| Scenario | Result |
| --- | --- |
| Test folder | Delivered files equal, including Unicode names, nested folders and an empty folder |
| Existing name, skip | Existing file kept, other file copied |
| Existing name, replace, in a disposable folder | File replaced, equal |
| Existing file locked by another program, replace | Explorer reported the file in use. After skipping it, the locked file was intact and the other file was copied |
| Destination without write permission | Explorer reported denied access. Nothing was written |
| Cancelled in Explorer during a copy of 2,500 files | Partial copy (1,069 files), none of them damaged. Staging removed |
| Damaged archive | Nothing delivered |
| Drop on a subfolder, and on a program inside a folder (Phase 07B build) | Copied into the subfolder. The program was refused with an explanation |
| Windows desktop | Partly tested: hovering over the desktop of a private Explorer session showed an accepting pointer, and Escape wrote nothing. The drop was not made, because that desktop maps to the owner's real Desktop folder |

### Temporary files and forced exit

| Scenario | Result |
| --- | --- |
| Cancel during preparation | Nothing delivered, staging removed |
| Kill during preparation | Nothing delivered. The next start removed the leftovers |
| Kill while Explorer was copying 2,500 files | Explorer finished alone, all files equal. The next start kept the staged copies and warned |
| Kill with a conflict open, then replace or skip | A second BlooRAR started meanwhile and kept the staged copies. Explorer followed the answer correctly |
| Owner deletes the staging folder afterwards | No warning at the next start |
| Another program holds a staged file | BlooRAR did not force it, warned, and removed it at the next start once free |
| Cancelled password prompt | Nothing delivered or staged |

The shipped `services/win_stage.c` was also tested directly with folders it does not own. In each case it changed nothing outside its own stage:

- the staging name is a junction to another folder that imitates a stage;
- the staging name is an ordinary folder not created by BlooRAR;
- `%TEMP%` itself is a junction;
- an abandoned stage contains junctions, at the top and in a subfolder;
- a Phase 07 `BlooRAR-drag` folder is next to it.

Copies handed to Explorer are still never removed automatically after a forced exit. BlooRAR cannot prove that a copy has ended.

### Compatibility

The pending RAR 6.24 matrix ran on the CLI. All three suites ended with exit code 0 and no failures.

| Suite | Coverage |
| --- | --- |
| `phase04_rar.py` | 36 archive variants, 420 damaged archives |
| `phase04b_volumes.py` | Split sets, archives changed while in use, 240 damaged sets |
| `phase04c_password.py` | RAR 4 and RAR 5 passwords, 240 damaged archives |

Twelve more archives written by RAR 6.24 were dragged out through the GUI. Every delivered tree (6 files, 4 folders) was equal to the original.

| Format | Variants |
| --- | --- |
| RAR 4 | Plain, solid, stored, password, hidden names, `.partN.rar` set, `.r00` set, set with hidden names |
| RAR 5 | Plain, set, set with password, set with hidden names |

### Responsiveness and messages

- **The window still waits while Explorer copies.** With a conflict open, clicks and keys had no effect. They were queued and acted on after the copy, which can change the selection. A close request also waited. The window does answer messages sent directly by other programs, so Windows may not mark it as hung. That does not make it usable, and the limitation remains.
- **Handed over is distinct from copied.** The title says the items were checked and handed to Explorer, and the text says Explorer does not confirm each item and asks the person to check for a partial copy. BlooRAR shows this same message, with a check mark, after a full copy, a cancelled one and a denied one, because it does not know the outcome.
- Messages for damaged archives, refused targets and leftover files were read in the interface. The changed ones were read in both languages.

### Drag in and New ZIP

An archive dropped from Explorer opened. An unsupported file kept the open archive, and a folder was explained. New ZIP accepted files and a folder, refused duplicate, overlapping and equal names, and created a ZIP that Python verified.

## Checks

| Command | Exit | Result |
| --- | --- | --- |
| `blood --frozen check --offline` | 0 | |
| `blood --frozen lint` | 0 | Advice only |
| `blood --frozen test --offline`, verdict cache off | 0 | 28 passed, 0 skipped |
| GUI and CLI release builds | 0 | |
| `phase01_windows.py` | 0 | Directory and file symbolic link cases skipped, WinError 1314 |
| `phase06_create.py` | 0 | File symbolic link case skipped, WinError 1314 |

No regression test was added, because only message text changed. `phase01_windows.py` first ended with 1 because it was started from Git Bash, whose `tar` it does not support. The result above is from PowerShell, as the README asks.

**Test runs that failed first.** Some GUI cases failed and then passed when repeated: the copy of 2,500 files, a plain RAR 4 drag, a hidden-names RAR 4 drag, a hidden-names RAR 5 set and one conflict case. One had a leftover Ctrl key state from the test script. Several others happened while two batches ran at once. An intentional overlap of ten cases broke even opening archives, which points to test overload. All of them passed in a final single batch, but the cause of each earlier failure was not proven. Where the script got far enough to record it, nothing had been delivered and no staging remained.

## Not tested

- **Drop on the visible Windows desktop:** pending, see below.
- **Scaling above 100%:** it needs a change to the owner's display settings. A simulated change message had no effect on the window, so it proves nothing.
- **A real single-processor computer.** The Phase 07B affinity evidence was kept and not extended. It does not cover every hardware case.
- **A full destination volume,** other file systems and network folders.

## Manual tests pending

**Drop on the desktop**, about two minutes:

1. Create a text file with a unique name, such as `bloorar-07c-test.txt`, and add it to a ZIP.
2. Open the ZIP in `dist/phase-07c/BlooRAR.exe` and drag the file to an empty area of the desktop.
3. Expected: the file appears on the desktop, BlooRAR says it was checked and handed to Explorer, and `%TEMP%\BlooRAR-drag-v2` has no subfolders.
4. Drag it again and choose to skip. The file on the desktop must not change. Delete it afterwards.

If the display is ever used above 100%, repeating steps 2 and 3 covers that case too.

## The legacy `%TEMP%\BlooRAR-drag` folder

Phase 07 builds created this folder without proof of ownership, so BlooRAR never touches it. On this computer it exists and is empty. It was left in place. To inspect it:

1. Close BlooRAR and wait for any Explorer copy to end.
2. Run in PowerShell:

   ```powershell
   Get-Item "$env:TEMP\BlooRAR-drag" -Force | Format-List FullName, LinkType, Target, LastWriteTime
   Get-ChildItem "$env:TEMP\BlooRAR-drag" -Recurse -Force | Format-Table Mode, Length, LastWriteTime, FullName
   ```

3. If `LinkType` is not empty, the folder is a link to another place. Do not delete its contents.
4. If you recognize everything as leftovers of your own drags, or it is empty, delete it in Explorer. If Windows says a file is in use, stop and try again later.

Files there may be unencrypted copies from protected archives. The folder has the permissions of `%TEMP%`, which on this computer include full access for Everyone. Ordinary deletion does not wipe the data.

## Recommendation for the Explorer menu

**Start a small proof of concept, once the owner approves it and the desktop test passes.** The menu would use the existing `--operation` entry point, not the drag code, and the forced-exit and conflict behavior that Phase 07B wanted reviewed is now covered.

Suggested limits:

- **Open with BlooRAR** and **Extract here**, for one archive at a time.
- Per-user entries under `HKCU\Software\Classes`, with no code loaded into Explorer and no administrator rights.
- An explicit install and remove action that lists each key, with a test that removal leaves nothing behind.
- **Add to ZIP** left out, since classic entries start one process per selected file.
- The first-level Windows 11 menu left for packaging, because it needs a signed package identity.

Phase 07B also asked for a test on a one-processor virtual machine. The owner excluded virtual machines, so that remains an accepted unknown.

An asynchronous copy would keep the window usable, but it changes the lifetime of the window, the data object and the staged files. It is a separate proposal and is not needed for the menu.

## Workspace changes

Work started on `main` at `8a46576` with 118 entries in `git status`, all uncommitted work from earlier phases.

| Change | Files |
| --- | --- |
| New in this phase | `docs/PHASE-07C.md`, `dist/phase-07c` (ignored by Git) |
| Changed here, already modified or untracked before | `gui/win_drag.blood`, `gui/win_password.blood`, `README.md`, `docs/ROADMAP.md` |
| Existing before and unchanged | The other 114 entries |

All 100 earlier files in `dist` keep their SHA-256. `workspace.blood` and `package.lock` did not change. Nothing was committed, pushed or released. Scripts, logs and captures are in `%TEMP%\bloorar-phase07c`, and RAR 6.24 is in `%TEMP%\bloorar-rar624`.
