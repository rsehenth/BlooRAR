# BlooRAR

An experimental native archive manager built with [Blood](https://blood-lang.org/).

BlooRAR creates, lists, verifies and extracts ZIP archives through a desktop interface and a command-line tool. The application code is written in Blood, and the interface uses Blood's own `pkg/ui` toolkit.

> **Experimental software.** BlooRAR is at version 0.0.1 with no published release. Blood is pre-alpha and may change without backward compatibility. Keep copies of your files and do not rely on BlooRAR for important data.

![BlooRAR in English with the light theme](docs/screenshots/phase-02-light-en.webp)

![BlooRAR in Brazilian Portuguese with the dark theme](docs/screenshots/phase-02-dark.webp)

## What works

- Create a ZIP. The GUI takes one file or one folder at a time, and the CLI accepts several inputs.
- List archives, including ZIP64, with sorting, search and folder navigation in the GUI.
- Verify the integrity of every entry.
- Extract a whole archive without replacing existing files.
- Follow progress and cancel a running job in the GUI.
- Use the interface in English or Brazilian Portuguese, with light, dark or follow-Windows themes.

## What is not supported

- RAR, 7z, TAR and every format other than ZIP.
- Encrypted, password-protected or split archives.
- ZIP compression methods other than Stored and DEFLATE.
- Viewing or deleting entries, adding to an existing ZIP, or extracting only selected entries.
- Drag and drop, file associations and saved settings.

The [roadmap](docs/ROADMAP.md) lists planned work. Nothing on it is a commitment.

## Platforms

| Platform | Status |
| --- | --- |
| Windows x64 | Built and tested on one Windows 11 Pro machine |
| Linux, macOS | Planned. No working build yet. |

## Build on Windows

You need:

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

## Test

```powershell
blood --frozen check --offline
blood --frozen lint
blood --frozen test --offline
python benchmarks/phase01_windows.py dist/local/bloorar-cli.exe
```

The last command runs the CLI against real files: independent ZIP checks, corrupt archives, unsafe names, junctions and naming conflicts. It needs Python 3.11 or later and a local NTFS drive. Symbolic link cases are skipped when Windows does not allow creating links.

## Use the CLI

```powershell
.\dist\local\bloorar-cli.exe create notes.zip .\notes
.\dist\local\bloorar-cli.exe list notes.zip
.\dist\local\bloorar-cli.exe verify notes.zip
.\dist\local\bloorar-cli.exe extract notes.zip .\extracted
```

`create --store` skips compression. Put `--pt-br` before the command for Portuguese messages.

## Known limitations

- **Extraction needs a local NTFS drive.** Network paths and other file systems are refused.
- **ZIP creation has been tested only on NTFS.** FAT32, exFAT and network drives are untested.
- **Extraction can be partial.** Files already extracted stay in place after an error or cancellation. A forced shutdown can leave temporary files.
- **Links and special data are not restored.** Symbolic links are refused. Permissions and alternate data streams are not extracted.
- **Archive size is bounded.** The defaults are 1,000,000 entries, 64 GiB of extracted data, and a 200:1 expansion ratio beyond 256 MiB.
- **Untested areas.** Display scaling above 100%, screen readers and high-contrast themes have not been checked.

Extract untrusted archives only to a folder you control. The [Phase 01B report](docs/PHASE-01B.md) describes the tested protections and their limits.

## Repository

| Path | Contents |
| --- | --- |
| `engine` | ZIP structures, name rules and DEFLATE stream assembly, without file system access |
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

Reports: [Phase 00](docs/PHASE-00.md), [Phase 01](docs/PHASE-01.md), [Phase 01B](docs/PHASE-01B.md), [Phase 02](docs/PHASE-02.md), [Phase 02.1 memory](docs/PHASE-02-MEMORY.md). They mention binaries under `dist/phase-*`, which are not in the repository.

## License and credits

BlooRAR is available under the [MIT License](LICENSE).

It builds on [Blood](https://github.com/anomalyco/blood) and its first-party packages, also under the MIT License. See the [dependency notes](docs/DEPENDENCIES.md), the [Blood license](dist/BLOOD-LICENSE.txt), the [third-party notices](dist/THIRD-PARTY-NOTICES.md) and the [Unicode license](dist/UNICODE-LICENSE.txt).
