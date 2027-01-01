<p align="center">
  <img src="assets/logo.webp" width="128" alt="BlooRAR logo">
</p>

<h1 align="center">BlooRAR</h1>

<p align="center">An experimental native ZIP and RAR manager for Windows, written in <a href="https://blood-lang.org/">Blood</a>.</p>

BlooRAR creates ZIP archives, and lists, verifies and extracts ZIP and RAR archives, through a desktop interface and a command-line tool. It runs almost entirely on Blood: about 94% of the application's source lines, tests included, are Blood, and the interface uses Blood's own `pkg/ui` toolkit. The rest is two Windows C files for OLE drag and drop and private temporary storage.

**The first stable release of BlooRAR is coming soon.**

> **Experimental software.** Until that release, BlooRAR is at version 0.0.1 with nothing published to download. Blood is pre-alpha and may change without backward compatibility. Keep copies of your files and do not rely on BlooRAR for important data. It opens password-protected RAR archives, but not ZIP files with a password. It cannot open split ZIP files, and it does not create RAR files.

## Screenshots

![A ZIP archive with three items selected, in Brazilian Portuguese with the light theme](docs/screenshots/readme-browse-light-pt.webp)

![A RAR archive open in English with the dark theme, showing folder details](docs/screenshots/readme-rar-dark-en.webp)

![The New ZIP dialog with two folders and one file as sources](docs/screenshots/readme-new-zip-light-en.webp)

<p align="center">
  <img src="docs/screenshots/readme-progress-dark-pt.webp" width="536" alt="The operation window creating a ZIP in Brazilian Portuguese with the dark theme, with progress, speed and time left">
</p>

## Recent progress

- **RAR reading in Blood.** RAR 3, 4 and 5, including solid archives, archives split into several files and password-protected archives on Windows.
- **Selective extraction.** Pick files and folders in the GUI or name them in the CLI.
- **Operation window.** Progress, speed, time left and safe cancellation.
- **ZIP creation from several sources.** Combine files and folders in one archive.
- **Drag and drop.** Into BlooRAR from Windows Explorer, and out to an Explorer folder.

## What works

- Create one ZIP from multiple files and folders in the GUI or CLI.
- List ZIP and RAR archives, including ZIP64, with sorting, search and folder navigation in the GUI.
- Open a RAR archive split into several files, from any of its parts.
- Verify the integrity of every entry.
- Extract a whole archive, or only the files and folders you select, without replacing existing files.
- Follow creation, extraction and verification in a compact operation window. Cancel a running job or return to the archive browser from that window.
- Drag files and folders from Windows Explorer into BlooRAR, and archive items out to an Explorer folder.
- Use the interface in English or Brazilian Portuguese, with light, dark or follow-Windows themes.
- Use the native Windows title bar, tinted to match the theme on Windows 11.

| Format | Create | List | Verify | Extract |
| --- | --- | --- | --- | --- |
| ZIP and ZIP64 (Stored, DEFLATE) | Yes | Yes | Yes | Yes |
| RAR 5 | No | Yes | Yes | Yes |
| RAR 3 and 4 | No | Yes | Yes | Yes |

RAR support covers solid archives, archives split into several files, every compression level and the common filters. The [Phase 04B report](docs/PHASE-04B.md) has the full matrix. Password-protected RAR 4 and RAR 5 archives, including hidden names, open on Windows. RAR 4 passwords are limited to 28 UTF-16 code units. See the [Phase 04C report](docs/PHASE-04C.md) and [follow-up review](docs/PHASE-04C-R.md).

## What is not supported

- 7z, TAR and every format other than ZIP and RAR.
- Creating or changing RAR files.
- ZIP archives with a password, RAR 4 passwords longer than 28 characters (emoji count as two), and split ZIP files.
- RAR sets with a part missing, or with names other than `.partN.rar` or `.rar`, `.r00`, `.r01`.
- RAR files made by RAR 2.x or older, the RAR 7 algorithm, self-extracting archives, and RAR dictionaries that need more than 256 MiB.
- ZIP compression methods other than Stored and DEFLATE.
- Viewing or deleting entries, or adding to an existing ZIP.
- Dragging out to anything other than a folder in Windows Explorer.
- File associations, Explorer context menu entries and saved settings.

The [roadmap](docs/ROADMAP.md) lists planned work. Nothing on it is a commitment.

## Platforms

**Tested:** Windows 11 Pro x64 (build 26300), one machine, one display at 100% scaling.

**Planned, with no working build yet:** Linux and macOS.

## Requirements

To run: Windows x64. Extraction also needs a local NTFS drive.

To build:

- [Blood 0.0.28](https://github.com/anomalyco/blood/releases/tag/v0.0.28), the version pinned in `workspace.blood`. Check the download against the release checksums.
- [LLVM 21.1.8](https://github.com/llvm/llvm-project/releases/tag/llvmorg-21.1.8), the version used for testing.
- MSVC C++ build tools and the Windows SDK.

Exact versions and checksums are in the [Phase 00 report](docs/PHASE-00.md).

Run these commands in PowerShell from the repository root:

```powershell
$env:BLOOD_CC = 'C:\Program Files\LLVM\bin\clang.exe'  # your clang path; not needed if clang is on PATH
$env:BLOOD_CPU = 'generic'
New-Item -ItemType Directory -Force dist/local | Out-Null
blood pkg fetch
blood --frozen build bloorar.gui.main --release --offline -o dist/local/BlooRAR.exe
blood --frozen build bloorar.cli.main --release --offline -o dist/local/bloorar-cli.exe
```

Only `blood pkg fetch` needs the network. Icons and images are already in the repository.

## Run

```powershell
.\dist\local\BlooRAR.exe
```

The interface starts in Portuguese when Windows is in Portuguese, and in English otherwise. Change the language and theme in the View menu.

Creation, extraction and verification open a second window. The title bar Close button and Escape ask whether to cancel while work is active. Choose **Keep working** to continue, or **Cancel operation** to stop safely and see the result. After completion, **Close** dismisses the window. **Open BlooRAR** or **Return to BlooRAR** opens or focuses the archive browser.

To try an operation with the archive browser initially closed, use the development entry point. Passwords are entered in the masked Windows dialog.

```powershell
.\dist\local\BlooRAR.exe --operation --light --en-us verify .\notes.zip
.\dist\local\BlooRAR.exe --operation --dark --pt-br extract .\notes.zip .\extracted notes/todo.txt
.\dist\local\BlooRAR.exe --operation create .\notes.zip .\notes .\todo.txt
```

## Test

```powershell
blood --frozen check --offline
blood --frozen lint
blood --frozen test --offline
python benchmarks/phase01_windows.py dist/local/bloorar-cli.exe
python benchmarks/phase06_create.py dist/local/bloorar-cli.exe
python benchmarks/phase04_rar.py dist/local/bloorar-cli.exe C:\path\to\Rar.exe
python benchmarks/phase04b_volumes.py dist/local/bloorar-cli.exe C:\path\to\Rar.exe
python benchmarks/phase04c_password.py dist/local/bloorar-cli.exe C:\path\to\Rar.exe
```

The Python commands run the CLI against real files, covering independent ZIP and RAR checks, corrupt archives, passwords, unsafe names, junctions and naming conflicts. The RAR commands need RAR 6.24, which is not part of this repository. The last two accept more RAR versions after it. Run `phase01_windows.py` from PowerShell to use Windows `tar`. All need Python 3.11 or later and a local NTFS drive. Symbolic link cases are skipped when Windows does not allow creating links.

## Use the CLI

```powershell
.\dist\local\bloorar-cli.exe create notes.zip .\notes .\todo.txt
.\dist\local\bloorar-cli.exe list notes.zip
.\dist\local\bloorar-cli.exe verify notes.zip
.\dist\local\bloorar-cli.exe extract notes.zip .\extracted
.\dist\local\bloorar-cli.exe extract notes.zip .\some notes/todo.txt notes/images
```

`extract` takes everything unless you name entries after the destination. A folder includes its contents, and names must match the `list` output, including upper and lower case. `create --store` skips compression. Put `--pt-br` before the command for Portuguese messages.

For a RAR archive with a password, BlooRAR asks for it without showing it. In a script, put `--password-stdin` before the command and send the password as the first line of standard input. It is never accepted as an argument. Read the [care with scripts](docs/PHASE-04C.md#care-with-scripts-and-redirection) first: Windows PowerShell 5.1 damages accented letters by default.

## Create a ZIP in the GUI

Open **New ZIP** (Ctrl+N). Use **Add files** for a Windows multi-selection, or **Add folder** once for each folder. To add a path by hand, type it in the source field and press Enter. The list shows the sources that will be included. Use **Remove** to take an item out, choose the destination, and select **Create ZIP**.

Each source keeps its name at the ZIP root. Folders keep their hierarchy, including empty folders. If two sources overlap or would give entries the same case-insensitive name, remove an item or rename a source and try again. Use a destination outside the selected folders. Creation refuses reparse points and existing destinations. The same rules apply to CLI creation. See [Phase 06](docs/PHASE-06.md).

## Select and extract in the GUI

| Action | Mouse | Keyboard |
| --- | --- | --- |
| Select one item | Click | Arrows, Page Up/Down, Home, End |
| Add or remove an item | Ctrl+click | Ctrl+arrows to move, Ctrl+Space to change |
| Select a range | Shift+click | Shift with the keys above |
| Select all, clear | Edit menu | Ctrl+A, Esc |
| Extract the selection | Extract, or File menu | Ctrl+Shift+E |
| Extract everything | File menu | Ctrl+E |

The selection only holds items in the current list. Sorting and scrolling keep it. Opening another folder or changing the search clears it. Before anything is written, the Extract dialog shows how many items, files and bytes will be extracted.

## Drag and drop

**Into BlooRAR.** Drop one ZIP or RAR on the main window to open it. BlooRAR looks at the contents, not the extension. Dropping several files, a folder or an unsupported file changes nothing and shows why. With **New ZIP** open, drop any number of files and folders to add them as sources. Each one goes through the rules above, and the dialog names those it left out. Nothing is created until you select **Create ZIP**.

**Out of BlooRAR.** Select items and drag them to a folder window in Windows Explorer. BlooRAR hands them to Explorer after preparation and verification succeed. Explorer can offer to replace existing files. **Extract** refuses replacements. Check the destination for partial copies and skipped items, since Explorer does not report the result for each item. The BlooRAR window waits while Explorer handles the drop, including while a conflict dialog is open.

Dragging from a protected archive writes decrypted files under `%TEMP%\BlooRAR-drag-v2`. BlooRAR restricts that folder to the current user and SYSTEM. A crash or forced exit around handoff can leave those files on disk because Explorer may still be using them. BlooRAR then warns at each start until you delete that folder, which is safe once Explorer has stopped copying. Cleanup uses ordinary deletion, which does not wipe the data from the disk. See the [Phase 07B](docs/PHASE-07B.md) and [Phase 07C](docs/PHASE-07C.md) reports.

## Known limitations

- **Extraction needs a local NTFS drive.** Network paths and other file systems are refused.
- **ZIP creation has been tested only on NTFS.** FAT32, exFAT and network drives are untested.
- **Extraction can be partial.** Files already extracted stay in place after an error or cancellation. A forced shutdown can leave temporary files.
- **Extracting a selection checks only what it extracts.** Conflicting names anywhere in the archive still stop it, but damage in items left out goes unnoticed. Use Verify to check the whole archive.
- **Links and special data are not restored.** Symbolic links are refused. Permissions and alternate data streams are not extracted.
- **RAR support is new.** The decoder has been tested mostly with archives written by RAR 6.24, 7.22 and 7.30. Extracting many small files from solid or RAR 4 archives is slower than with UnRAR.
- **An archive that changes after it was opened is refused.** Open it again to use the new contents. The [Phase 04B report](docs/PHASE-04B.md) lists the cases this check cannot see.
- **Dragging out copies twice.** The files go to `%TEMP%` first and need that much free space, including the decrypted contents of protected archives. They are removed when Explorer finishes. After a crash during preparation, the next start removes them. After a crash once Explorer has the files, they stay until you delete them. The window ignores clicks and keys while Explorer copies, and acts on them afterwards.
- **One processor.** BlooRAR works when Windows limits it to one logical processor. A computer that really has only one has not been tested.
- **Archive size is bounded.** The defaults are 1,000,000 entries, 64 GiB of extracted data, and a 200:1 expansion ratio beyond 256 MiB.
- **Screen readers.** The title bar buttons are native Windows controls and appear in the accessibility tree. List rows say "selected" in their accessible name. None of this has been validated with a screen reader.
- **Untested areas.** Display scaling above 100%, several monitors, Windows 10 and high-contrast themes have not been checked.

Extract untrusted archives only to a folder you control. The [Phase 01B report](docs/PHASE-01B.md) describes the tested protections and their limits.

## Repository

| Path | Contents |
| --- | --- |
| `engine` | ZIP and RAR structures, name rules, DEFLATE stream assembly and the RAR decoder, without file system access |
| `services` | File access, archive jobs, output publication and cancellation |
| `gui`, `cli` | The two applications |
| `i18n` | English and Brazilian Portuguese messages |
| `research` | Small tests of Blood's other codec packages |
| `assets` | Icons, source art and the script that generates them |
| `benchmarks` | Windows test and measurement scripts |
| `docs` | Roadmap, technical reports and raw measurements |
| `.claude/skills/blood` | Copy of the official Blood 0.0.28 skill for coding agents |

To regenerate the icons and embedded images, install Pillow and run:

```powershell
python assets/make_assets.py assets/source
```

Reports: [Phase 00](docs/PHASE-00.md), [Phase 01](docs/PHASE-01.md), [Phase 01B](docs/PHASE-01B.md), [Phase 02](docs/PHASE-02.md), [Phase 02.1 memory](docs/PHASE-02-MEMORY.md), [Phase 02.2 and 02.2A](docs/PHASE-02.2.md), [Phase 03](docs/PHASE-03.md), [Phase 04](docs/PHASE-04.md), [Phase 04B](docs/PHASE-04B.md), [Phase 04C evaluation](docs/PHASE-04C-EVALUATION.md), [Phase 04C](docs/PHASE-04C.md), [Phase 04C-R](docs/PHASE-04C-R.md), [Phase 05](docs/PHASE-05.md), [Phase 06](docs/PHASE-06.md), [Phase 07](docs/PHASE-07.md), [Phase 07B](docs/PHASE-07B.md), [Phase 07C](docs/PHASE-07C.md). They mention binaries under `dist/phase-*`, which are not in the repository.

## Links

- [Roadmap](docs/ROADMAP.md)
- [Source repository](https://github.com/rsehenth/BlooRAR)
- [Blood language](https://blood-lang.org/) and [compiler repository](https://github.com/anomalyco/blood)

## License and credits

BlooRAR is available under the [MIT License](LICENSE).

The RAR decoder is a Blood port of [rardecode](https://github.com/nwaples/rardecode) by Nicholas Waples, under the BSD-2-Clause license. See its [origin and notice](docs/THIRD-PARTY-RAR.md). BlooRAR is not affiliated with RARLAB or WinRAR.

It builds on [Blood](https://github.com/anomalyco/blood) and its first-party packages, also under the MIT License. See the [dependency notes](docs/DEPENDENCIES.md), the [Blood license](dist/BLOOD-LICENSE.txt), the [third-party notices](dist/THIRD-PARTY-NOTICES.md) and the [Unicode license](dist/UNICODE-LICENSE.txt).
