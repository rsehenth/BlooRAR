# Phase 07: Drag and drop

BlooRAR accepts files dragged from Windows Explorer and lets selected archive items be dragged to an Explorer folder, on Windows x64. Both directions were tested with the real Windows Explorer. This phase adds no Explorer menu entry, file association or registry change.

## What it does

### Into BlooRAR

| Dropped on | Items | Result |
| --- | --- | --- |
| Main window | One ZIP or RAR | Opened. The format comes from the contents, so a RAR without an extension opens. A password is asked for when the names are hidden. |
| Main window | One other file | Refused with a message. An archive that was open stays open. |
| Main window | Several files, or a folder | Nothing opens. The message points to New ZIP. |
| New ZIP | Files and folders | Added to the sources, which can still be reviewed and removed. Nothing is created until **Create ZIP** is chosen. |
| Either | Items with no file behind them, such as the contents of a ZIP open in Explorer | Refused with a message. |
| Either, during a job or with another dialog or menu open | Anything | Not accepted. |

New ZIP applies the Phase 06 rules to each dropped path. It refuses duplicates, overlapping folders, names that would collide in the ZIP, links, junctions and missing files. The dialog names every refused item and gives the reason for the first. `services.admit` and `services.create` use the same function to check a source, and `create` still checks everything again when the job starts.

### Out of BlooRAR

1. The person selects items and drags one of the selected rows. Pressing a row that is already selected keeps the whole selection.
2. While the pointer moves, Explorer knows that files are coming, but asking for their paths fails.
3. When the button is released over a folder, BlooRAR extracts the selection to a private temporary folder with the same job as **Extract**. After 400 ms, a small dialog shows the percentage and a Cancel button. A protected RAR asks for its password in the existing masked dialog.
4. If every item was extracted and checked, the drop goes through and Explorer copies the files. If anything failed, or the person cancelled, the drop is cancelled and Explorer receives nothing.
5. The temporary folder is removed when Explorer finishes.

Each selected item lands at the destination under its own name, and a folder keeps its contents. Two selected items with the same name are refused, which can happen in search results. Name conflicts at the destination are handled by Explorer, which asks before replacing anything.

## Architecture

| File | Role |
| --- | --- |
| `gui/win_drag.c` | The three COM objects Windows calls: `IDropTarget`, `IDataObject` and `IDropSource`. First-party, MIT, no outside code. |
| `gui/win_drag.blood` | Decides what to do with a drop, prepares a drag, and holds every message in both languages |
| `services/stage.blood` | Temporary folder of one drag, and removal of those left by a crash |
| `services/create.blood` | `admit`, which applies the creation rules to dropped paths |
| `gui/main.blood`, `gui/view.blood` | Press, pull and release on the list, notices, and the New ZIP dialog |

`pkg/ui` 0.0.28 reserves a file-drop capability but does not implement it, and Blood can call COM interfaces but not implement them directly. A small C file was the smallest option that avoided a new framework or a change to the pinned package. The build compiles it with the clang Blood already needs. See [DEPENDENCIES.md](DEPENDENCIES.md).

### Transfer formats

| Direction | Format | Use |
| --- | --- | --- |
| In | `CF_HDROP` | Paths of existing files. The size and offsets of the block are checked before it is read. |
| In | `Shell IDList Array` alone | Recognized only to explain the refusal |
| Out | `CF_HDROP` | Paths in the temporary folder, readable only after everything is ready |
| Out | `Preferred DropEffect` | Always copy. A move is never offered. |
| Out | `DropDescription` | Written by Explorer. BlooRAR reads it to learn what the target would do. |

- **Virtual files** (`CFSTR_FILECONTENTS`) would avoid the temporary copy, but the target would start writing before the last checksum is verified. That breaks the rule that success is reported only when the operation is complete.
- **`IDataObjectAsyncCapability`** is not offered. In the prototype, Explorer never reported the end of an asynchronous copy, so BlooRAR could not tell when to remove the temporary files. Explorer therefore copies synchronously.

### Accepted destinations

A drop must pass two checks: the window under the pointer belongs to `explorer.exe` in the Windows folder, and Explorer describes the action as a copy into a named folder. A program, batch file or shortcut to a program shows "Open with" instead and is refused, because it would run with files that are about to be removed. Other applications are refused for the same reason. The message suggests **Extract**.

### Temporary files

- They are under `%TEMP%\BlooRAR-drag\<process>-<ticks>`. The name contains no archive name and no password.
- A lock file beside each folder is held while it is in use. Windows releases it if the process ends. The next start removes unlocked folders, leaves those in use alone, and does not follow junctions inside them.
- Passwords stay in memory, handled as in [Phase 04C](PHASE-04C.md). They never appear in arguments, logs or file names.

## Builds

The Windows x64 release builds and notices are in `dist/phase-07`, with a SHA-256 manifest. They use Blood 0.0.28 (`905363dd`, store vintage `b6a0044a`), LLVM 21.1.8 and `BLOOD_CPU=generic`. The GUI is 3,180,032 bytes, 83,456 more than in Phase 06. The CLI has no new function. Its only visible change is clearer text for a file that is not a compatible archive.

## Captures

BlooRAR windows captured with `PrintWindow` on a private desktop.

- [Items handed to Explorer, light, EN-US](screenshots/phase-07-drag-out-light-en.webp)
- [Items handed to Explorer, dark, PT-BR, smallest window](screenshots/phase-07-drag-out-dark-minimum.webp)
- [Progress while preparing a drop](screenshots/phase-07-drag-out-progress.webp)
- [Refused sources in New ZIP, light, EN-US](screenshots/phase-07-new-zip-light-en.webp)
- [Refused sources in New ZIP, dark, PT-BR, smallest window](screenshots/phase-07-new-zip-dark-minimum.webp)

## Verification

The machine runs Windows 11 Pro x64 build 26300 with local NTFS and 100% scaling. Windows Sandbox and Hyper-V are turned off on it, so the tests ran on private Windows desktops, each with its own real `explorer.exe` windows. The owner's desktop, mouse and keyboard were not used for these scenarios. Mouse input was sent as window messages, but the OLE drag, Explorer's answers, its dialogs and its copies were real.

One command mistakenly started a test build of the GUI on the interactive desktop. That process was ended, and nothing was done with the window.

### Checks

| Check | Result |
| --- | --- |
| `blood --frozen check --offline` | Exit 0 |
| `blood --frozen lint` | Exit 0, no warnings. Advice remains. |
| `BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --offline` | 28 executed, 28 passed. Four are new. |
| `clang -Wall -Wextra` on `win_drag.c` | No warnings |
| `phase01_windows.py`, `phase06_create.py` on the new CLI | Exit 0. The cases that create symbolic links were skipped (WinError 1314). |
| `phase04c_password.py` with RAR 7.30: matrix, passwords, hostile and damaged parts | Exit 0 with both the Phase 06 and Phase 07 CLI |
| `phase04_rar.py --part variants` with RAR 7.30 | 18 RAR 5 variants pass. 18 RAR 4 variants could not be created, because RAR 7.30 no longer writes that format. Same result with the Phase 06 CLI. |
| `phase04_rar.py` rules and damaged parts, `phase04b_volumes.py`, RAR 4 password parts | **Not verified.** They create RAR 4 archives and need RAR 6.24, which was not available, so they stopped early or were not started. The RAR code did not change in this phase. |

### Drag out, real Explorer

| Case | Result |
| --- | --- |
| ZIP: one file; several files and a folder | SHA-256 equal to the originals |
| RAR 5: a folder with Unicode names; everything, including an empty folder | SHA-256 equal |
| RAR 5 with a password; RAR 5 with hidden names | Password asked for on release, SHA-256 equal |
| RAR 4 with hidden names | One file of 100,000,000 bytes delivered. Its hash was not compared with an original. |
| Wrong password, then the right one | Asked again, then delivered |
| Password dialog cancelled | Nothing delivered |
| 640 MB file in a ZIP | Progress shown, window responsive while preparing, nothing at the destination until ready, SHA-256 equal |
| Cancel while preparing, ZIP and RAR | Nothing delivered |
| Damaged entry | Nothing delivered, entry named in the message |
| Archive replaced after it was opened | Nothing delivered, message explains |
| Escape during the drag | Nothing extracted, list still works |
| Dropped on a program in Explorer, or on another application | Refused |
| Dropped on a subfolder icon | Copied into that subfolder |
| Name conflict: skip, and replace | Explorer asked. The old file stayed, or was replaced, as chosen. |
| Two selected items with the same name | Refused before the drag starts |
| Destination without write permission | Nothing written. BlooRAR says that Explorer did not finish. |
| Destination deleted while preparing | Explorer created the folder again and copied the files |
| Destination path over 260 characters | Explorer explained the problem. Folders up to the limit were created and the file was not. |
| Temporary path over 260 characters | Delivered |
| BlooRAR ended by force while preparing | Nothing delivered. The next start removed the leftovers. The target of a junction planted inside them was kept. |
| BlooRAR closed while preparing | The drop finished with an equal SHA-256, then the window closed |

The temporary folder was gone at the end of every case, except the forced end, where the next start removed it.

### Drag in, real Explorer

| Case | Result |
| --- | --- |
| ZIP, RAR, RAR without an extension, RAR with hidden names | Opened |
| Text file, folder, two archives at once | Not opened, message shown, open archive kept |
| Items of a ZIP open in Explorer, on the main window and on New ZIP | Refused with a message |
| Drop during a verification | Not accepted, then or later |
| New ZIP: two files and a folder, Unicode names | Added. One was removed and dropped again. The ZIP, read by Python, matched the sources by SHA-256. |
| New ZIP: duplicate, file inside a chosen folder, equal name from another folder, junction | Each refused by name, the valid items kept |
| New ZIP: 400 files at once | Listed within 0.2 s |

### Interface

Notices were checked in EN-US light and PT-BR dark at the initial and smallest window sizes. The smallest window height went from 480 to 516 points so that New ZIP fits with three sources, page buttons and a refusal. Click, Ctrl+click, Shift+click, arrow keys and double-click still work. The Phase 05 operation window opened, showed progress and cancelled as before. Texts were read through UI Automation. No screen reader was used, and no screen reader support is claimed.

Startup, median of 7 on a private desktop: 409 ms in Phase 06 and 428 ms here, with 139.4 and 140.8 MiB of working set.

The core cases were run again on the delivered GUI build. A few scenarios first failed because of test script timing and passed when repeated: scripts typing before the window was ready, reading a file while Explorer was still writing it, or a verification that ended before the drop.

### Not tested

- Real mouse and keyboard on the interactive desktop, including which window has the focus after a drop.
- Dropping on the Windows desktop, on the navigation pane, on network, FAT32, exFAT or removable destinations, and on cloud folders.
- A disk that fills up during preparation or copy, a dropped file that disappears before it is read, and dragging one volume of a multipart set.
- Several monitors, scaling above 100%, high contrast, touch and Windows 10.
- File managers other than Explorer. Dragging out to them is refused by design.

### Manual test on the interactive desktop

1. Open `dist/phase-07/BlooRAR.exe` and an Explorer window with a test folder.
2. Drag a ZIP to BlooRAR. It should open and BlooRAR should come to the front.
3. Select two items, drag them to the test folder and release. The files should appear and BlooRAR should say they were handed over.
4. Repeat step 3 to see Explorer ask about the existing files. Choose **Skip**.
5. Repeat step 3 on the Windows desktop and on a USB drive.
6. Press Ctrl+N and drag files and a folder onto the dialog. Drag one of them again to see the refusal.

## Limitations

- **Explorer does not report skipped files.** It answers "copied" even when the person skips everything, so BlooRAR says the files were checked and handed over, not that they are at the destination.
- **The window does not respond while Explorer copies**, including while Explorer waits for an answer about a conflict.
- **Double the space and writing.** The selection is written to `%TEMP%`, then copied by Explorer.
- **Decrypted contents reach the disk.** Files from a protected archive stay in `%TEMP%` until the copy ends, or until the next start after a crash. They are deleted, not wiped.
- **All or nothing applies to preparation.** Once Explorer starts, it can stop halfway like any other copy.
- **Long destination paths** follow Explorer's 260 character limit. **Extract** does not have it.
- **BlooRAR run as administrator** does not receive drops from a normal Explorer. Windows blocks them.
- **No Mark of the Web.** As with **Extract**, files do not inherit the mark of a downloaded archive.
- **The pointer shows no picture of the dragged items**, only Windows' standard cursors and Explorer's text.
- **One logical processor.** With a single processor, archives do not open. Phase 06 has the same problem. Two are enough.

## Risks

- The target check relies on how Explorer fills in `DropDescription`. If a Windows update changes that, valid drops would be refused. They would not be sent to the wrong place.
- The C file handles data from other programs. It is short and checks sizes, but it lacks Blood's memory safety and deserves review whenever it changes.
- Synchronous copying ties the BlooRAR window to Explorer. If Explorer hangs, BlooRAR waits with it.

## Recommendation for the Explorer menu

As a separate phase, after the manual test above:

1. Start with per-user entries under `HKCU\Software\Classes`: **Open with BlooRAR**, **Extract here** and **Add to ZIP**. They need no administrator rights and no code loaded into Explorer, and they call the existing `--operation` entry point. On Windows 11 they appear under **Show more options**.
2. Make installing and removing them an explicit action in BlooRAR that lists each registry key, with a test that removal leaves nothing behind.
3. Decide how several selected files reach one BlooRAR process. Classic entries start one process per file, which would break **Add to ZIP**. `admit` can already check the resulting list.
4. Leave the first-level Windows 11 menu for the packaging phase. It needs an `IExplorerCommand` component and a signed package identity.

Fix the single-processor limitation first, since a menu entry starts jobs without the main window.

## Workspace changes

Work started on `main` at `8a46576` with 105 entries in `git status`, all uncommitted work from earlier phases. None was reverted or removed. All 84 existing files in `dist` keep their SHA-256.

| Change | Files |
| --- | --- |
| New in this phase | `gui/win_drag.c`, `gui/win_drag.blood`, `gui/drag_tests.blood`, `services/stage.blood`, `services/stage_tests.blood`, `docs/PHASE-07.md`, five `docs/screenshots/phase-07-*` captures, `dist/phase-07` (ignored by Git) |
| Changed here, already modified or untracked before | `gui/main.blood`, `gui/view.blood`, `gui/package.blood`, `gui/select_tests.blood`, `gui/win_password.blood`, `services/create.blood`, `i18n/text.blood`, `README.md`, `docs/ROADMAP.md`, `docs/DEPENDENCIES.md` |
| Existing before and unchanged | The other 95 entries, including `AGENTS.md`, `assets`, `benchmarks`, `cli`, `engine` and the earlier reports and captures |

`workspace.blood` and `package.lock` did not change. Nothing was committed, pushed or released. The test scripts drive private desktops and stay outside the repository.
