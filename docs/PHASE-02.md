# Phase 02: native Windows interface

Scope of this stage: the design and usability of the Windows x64 GUI, keeping the ZIP features that already worked. The archive engine and the CLI commands are unchanged. No new formats, file associations, registry changes, releases or remote pushes.

## Deliverables

| Item | Path |
| --- | --- |
| GUI | `dist/phase-02/BlooRAR.exe` |
| CLI | `dist/phase-02/bloorar-cli.exe` |
| Checksums | `dist/phase-02/SHA256SUMS.txt` |
| Screenshots | `docs/screenshots/phase-02-dark.webp`, `phase-02-light.webp`, `phase-02-light-en.webp` |
| Application icon (in the GUI executable) | `assets/bloorar.ico` |
| Icon for associated files (prepared, not registered) | `assets/bloorar-archive.ico` |
| WebP masters | `assets/logo.webp`, `assets/extensao.webp`, `assets/icons/*.webp` |
| Startup and memory samples | `docs/PHASE-02-STARTUP-WINDOWS.json` |

![Dark theme](screenshots/phase-02-dark.webp)

![Light theme](screenshots/phase-02-light.webp)

## Visual and functional changes

- One window with a menu bar (File, View, Help), an action bar (New ZIP, Open, Extract, Verify), back/forward/up buttons with breadcrumbs and archive search, a file table, a collapsible details panel and a status bar.
- The table shows name, size, packed size, type and modification time. Folders sort first. Every column sorts in both directions.
- Search covers the whole archive and shows the parent folder of each match.
- The list is virtualized: only visible rows are built, with its own scrollbar, wheel scrolling and keyboard selection.
- Dialogs for opening by typed path, creating, extracting and About. A progress dialog with Cancel. A result banner for success, failure, partial extraction and picker errors.
- States: welcome, empty archive, opening, operation running, error and success.
- Light, Dark and follow-Windows themes; EN-US and PT-BR, with Portuguese detected from the Windows UI language.
- Keyboard shortcuts (Ctrl+O, L, N, E, T, F, arrows, Page Up/Down, Home, End, Enter, Backspace, Alt+Left/Right, Esc) and a visible focus outline.
- Application icon from `logo.png`; no console window.

## Comparison with the approved concept

The layout follows `tela.png`: menu, action bar, path bar, central table, details on the right, status bar, wine-red selection. Deliberate differences:

| Concept | Built | Reason |
| --- | --- | --- |
| Sidebar with Home, Favorites, Downloads | Omitted | The app has no filesystem browser; the entries would have been decoration. |
| "Visualizar" (View) and "Excluir" (Delete) buttons | Omitted; named in About as unavailable | The engine cannot do either. Icons are prepared. |
| "Adicionar" (Add) button | "New ZIP" | The engine creates a new archive and cannot add to an existing one. |
| "Buscar" (Search) button | Omitted | The search field is always visible. |
| "Editar" (Edit) and "Ferramentas" (Tools) menus | Omitted | Nothing to put in them yet. |
| Droplet logo, custom title bar | Approved logo, native title bar | The droplet is not the approved logo; a native title bar keeps Windows behavior. |
| "Downloads › Projeto.zip" path | Archive name and inner folders; parent folder in details | The breadcrumbs navigate inside the archive only. |
| Created date, large file art in details | Omitted | The listing has no creation time; the panel stays compact. |
| Filled yellow folders, shell type names, row lines | Outline glyphs, "Folder" / "TOML file", no row lines | `pkg/ui` glyph set on Windows; names are derived from the extension. |

Palette: warm off-white and graphite surfaces with a crimson accent. Text pairs measure 6.2:1 or higher in both themes (computed from the palette values). Input outlines were darkened to pass 3:1. Separators and button borders are intentionally faint.

## Available and not available

Available: open and list a ZIP, create a ZIP from one file or one folder, verify, extract everything to a folder, progress, cancel, native open/save/folder pickers and typed paths.

Not available: view or delete entries, add to an existing ZIP, extract selected entries, several sources at once, conflict choices, saved settings, drag and drop, file associations, encrypted ZIP, RAR, 7z.

Limits:

- Extraction needs a local NTFS drive. Creation is tested on NTFS only. Existing files are never replaced. Files already extracted stay after a failure or cancellation, and the banner says so.
- Listing is bounded by the engine at 1,000,000 entries. The GUI was tested with 100,000.
- Folder nesting shown in the browser is bounded at 64 levels.
- The details panel hides below 900 px of width; some columns hide in narrower windows. Minimum window: 720 x 480.
- Follow-Windows reads the Windows appearance at startup only.
- The folder picker is the classic Windows tree dialog; type a path in the BlooRAR field to skip it.
- The default extraction folder is the archive path without `.zip`. When that folder is also the source folder, the content is nested inside it.

## Validation

Checked on Windows 11 Pro x64 build 26300 at 96 DPI, driving the real window with scripted keyboard and mouse input and reading screenshots.

| Check | Result |
| --- | --- |
| `blood --frozen check --offline` | Pass |
| `blood --frozen test --offline` | 8 passed (3 new tests for the browser model) |
| `blood --frozen lint` | No GUI findings; three advisories in `cli`, `engine` and `services` predate this stage |
| `package.lock` | SHA-256 matches the value in the Phase 01B report |
| Open and close, Alt+F4 and File > Exit, console | Pass; GUI subsystem, no child process |
| Create from a folder with a Unicode path, open it from the banner, verify, extract | Pass |
| Extract again over existing files | Refused with a file-exists error |
| Corrupt member (partial extraction) | Good file kept, banner reports the corrupt entry |
| Cancel during a 100,000-file extraction | Stopped; 8,563 files remained and the banner said extracted files stay |
| Native open, save, file, folder and destination pickers, including cancel | Pass |
| Empty archive, About, menus, PT-BR and EN-US, light and dark | Pass |
| Minimum window size, column hiding | Pass |
| Keyboard navigation, focus outline, search, sort, scrollbar drag, wheel | Pass |
| 100,000 entries | Title updated 95–107 ms after Enter (3 runs); about 155 MiB working set, 237 MiB private commit |
| Icons at 16–64 px on light and dark | Readable. At 16 px on dark the outline is weak and the red band carries the shape. |

Not tested, to be done by hand:

- **DPI scaling.** In Windows Settings > System > Display set 125%, 150% and 200%, restart BlooRAR, and check the action bar, table, dialogs and title-bar icon.
- **Screen reader.** Start Narrator (Ctrl+Win+Enter) and tab through the action bar, the table and the dialogs. Accessibility of the virtualized list is unverified.
- **High-contrast themes**, a live Windows theme change while running, several monitors, and keyboard layouts other than the current one.

## Startup and memory

Method: `benchmarks/phase01_startup.py`, five fresh launches per variant in alternating order, ending at a visible responding window; median per counter. Both variants were measured in the same run, on release builds with `BLOOD_CPU=generic`. MiB.

| Measure | Phase 01B | Phase 02 |
| --- | --- | --- |
| GUI executable, bytes | 2,468,352 | 2,791,424 |
| CLI executable, bytes | 1,028,096 | 1,028,096 |
| Window visible, ms (range) | 360 (320–407) | 407 (345–434) |
| Working set / private commit, visible | 95.6 / 119.0 | 96.9 / 126.3 |
| Working set / private commit, +350 ms | 136.1 / 180.5 | 139.7 / 222.4 |
| CLI `--help` wall ms / peak | 36 / 5.5 | 35 / 5.5 |

- **Startup time** is not conclusive: across four runs on the same day the difference between medians ranged from about -9 ms to +46 ms.
- **Working set** grew by about 3.6 MiB.
- **Private commit at +350 ms grew by about 42 MiB** in every run. A build that skips the image uploads measured the same commit (220.3 against 220.5 MiB), so the images are not the cause. The cause is not isolated.

## Implementation notes

- All application code is Blood on `pkg/ui`. New OS bindings: `GetSaveFileNameW` and `GetUserDefaultUILanguage`.
- `pkg/ui` at this pin has no native menu, text ellipsis or image decoder on Windows. Menus are drawn overlays, long names are cut by measured width, and images are embedded as pre-scaled RGBA in the generated `gui/assets.blood`.
- The icon resource links as `gui/icon_res.lib`, which is a renamed `.res` file; the linker recognizes it by content.
- Assets are regenerated with Python and Pillow (asset preparation only, not part of the application):

```powershell
python assets/make_assets.py <folder with logo.png, extensao.png and BlooRAR-Assets>
```

After changing an icon, rebuild the resource and copy it:

```powershell
rc /nologo /fo assets/app.res assets/app.rc
```

```powershell
Copy-Item assets/app.res gui/icon_res.lib
```

## Pending items inherited from Phase 01B

- **The intermittent temporary file is not resolved.** Phase 01B reproduced a transient uppercase `.tmp` alias under contention and could not identify which filesystem or filter component produced it. This stage did not investigate it.
- File and directory symlink fixtures were skipped (`ERROR_PRIVILEGE_NOT_HELD`).
- Reparse-point behavior beyond the tested junctions, and filesystems other than NTFS, are unverified.
- GPU driver memory is not attributed per component.

## Recommendation

**Do a short closing round on this interface before starting new formats.** It has three parts, all needing the owner or a second machine: DPI and Narrator passes, the release decision on the unattributed 42 MiB of commit, and a review of the temporary-file item on a clean machine or with filter drivers listed (`fltmc filters`). After that, the most useful next feature is extracting selected entries, which the browser already has the selection for; Phase 03 formats should follow.
