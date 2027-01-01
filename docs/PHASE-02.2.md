# Phase 02.2 and 02.2A: interface finish, documentation and title bar accessibility

Phase 02.2 added the new application logo, a revised README, a retest of the existing ZIP workflows and an integrated title bar. **Phase 02.2A removed the integrated title bar** because it removed the window buttons from the accessibility tree. The archive engine, services and CLI sources are unchanged in both. No new formats, file associations, registry changes, releases or remote pushes.

The work started from commit `8a46576`. The 02.1 build is `dist/phase-02.1` (GUI SHA-256 `fbde0857…`, matching the [Phase 02.1 report](PHASE-02-MEMORY.md)).

## Deliverables

| Item | Path |
| --- | --- |
| Current GUI (02.2A) | `dist/phase-02.2a/BlooRAR.exe` (2,821,120 bytes, SHA-256 `0042b41f…`) |
| Current CLI | `dist/phase-02.2a/bloorar-cli.exe` (byte-identical to 02.1 and 02.2) |
| Checksums | `dist/phase-02.2a/SHA256SUMS.txt` |
| Screenshots | `docs/screenshots/phase-02.2a-light.webp`, `phase-02.2a-dark.webp` (PT-BR) |
| Superseded 02.2 build and screenshots | `dist/phase-02.2/`, `docs/screenshots/phase-02.2-*.webp` |
| Logo source and master | `assets/source/logov2.webp`, `assets/logo.webp` |
| Application icon | `assets/bloorar.ico`, `gui/icon_res.lib` |
| Memory samples (02.2) | `docs/PHASE-02.2-MEMORY-STARTUP.json`, `PHASE-02.2-MEMORY-ZIP.json` |

## Title bar

### What was wrong in 02.2

Measured by inspecting the accessibility trees with a UI Automation client and MSAA, without a screen reader, on Windows 11 build 26300 at 96 DPI.

| | 02.1 | 02.2 | 02.2A |
| --- | --- | --- | --- |
| UIA title bar element | Present | **Absent** | Present |
| UIA Minimize, Maximize, Close | Three buttons | **None** | Three buttons |
| UIA system menu element | Present | **Absent** | Present |
| MSAA state of the three buttons | `0x0`, real rectangles | **`0x10000`, empty rectangles** | `0x0`, real rectangles |
| UIA element at the centre of each button | That button | **An unnamed pane** | That button |

An earlier version of this report called the MSAA state `STATE_SYSTEM_INVISIBLE`. `0x10000` is `STATE_SYSTEM_OFFSCREEN`, and the UIA effect was worse than described: no elements at all.

**Cause:** the unified mode of `pkg/ui` answers `WM_NCCALCSIZE` with 0, so the application area covers the caption. Windows builds the title bar elements from the non-client area, and the `pkg/ui` accessibility provider describes only application content.

### Alternatives

The first three were tried on a small throwaway Win32 window.

| Option | Result |
| --- | --- |
| Remove only the top of the frame | The UIA title bar exists but is off screen with empty rectangles |
| Extend the DWM frame by 32 px under the application area | MSAA rectangles are correct; still no UIA title bar |
| Answer `WM_GETTITLEBARINFOEX` | Ignored by MSAA and UIA |
| `pkg/ui` custom-buttons flag (the application draws the buttons) | Not built. The host does not report hover or pressed state to the application, and there is still no title bar element. |
| Add title bar elements to the `pkg/ui` provider | The proper fix. It changes a locked dependency, so it was not made. |
| **Native title bar tinted with `DWMWA_CAPTION_COLOR` (chosen)** | Same accessibility tree as 02.1 |

### Solution

- The window is the 02.1 one again: native caption, client 1080x700, minimum 720x480. The title bar shows the new icon and the window title, with the archive name when one is open.
- The only addition to 02.1 is the color: the caption takes the window color of the current theme. Text, buttons and hover effects are left to Windows.
- The color is applied on every event-loop turn, because the host resets it when Windows settings change.
- With a high-contrast theme, the application restores the default caption color.
- One new binding, `DwmSetWindowAttribute` (`dwmapi`). `blood_win_set_titlebar` is no longer used.
- Windows 10 does not support the attribute and should keep its default bar. Not tested.

**The integrated bar is deferred** until `pkg/ui` exposes the caption buttons to assistive technology. Restoring it then means `toolbar: .Unified {}` in the window spec, one brand row above the menu and a call to `blood_win_set_titlebar`.

## Logo

- The approved `logov2.webp` has wide transparent margins (art of 731x781 in a 1312x1199 image). The repository copy is cropped to the art on a square canvas, without resampling. The original outside the repository was not touched.
- The application icon has no margin, so it fills the icon frame: at 256 px the art is 240x256, against 221x236 with the previous margins.
- Sizes 16, 20, 24, 32, 48 and 256 were checked on the light and dark surface colors. The "B" reads at every size, and no separate small-size drawing was needed. At 16 px on dark the maroon faces are faint and the bright edges carry the shape.
- The logo is used in the executable icon, title row, breadcrumbs, welcome screen, About dialog and README.
- `assets/source/logo.png` is kept as history. The icon for associated files is unchanged and still unregistered.
- `assets/make_assets.py` now reads `logov2.webp`. The build does not depend on any folder outside the repository.

## Validation of 02.2A

Windows 11 Pro x64 build 26300, one 2560x1440 display at 96 DPI, Windows apps theme dark. The real window was driven with scripted input, and screenshots, pixels and accessibility trees were read back. The driver scripts were session scratch files and are not part of the repository.

| Check | Result |
| --- | --- |
| `blood --frozen check --offline` | Pass |
| `blood --frozen lint` | The same three earlier advisories |
| `blood --frozen test --offline`, no verdict cache | 8 executed, 8 passed. No test was added: the change is window chrome, checked on the real window. |
| `package.lock` | Unchanged |
| UIA Invoke on Maximize, Restore, Minimize and Close | Pass. The button is renamed to Restore while maximized. |
| Drag, double-click maximize and restore | Pass |
| Resize right, bottom and corner; minimum size | Pass, stops at 720x480 |
| System menu from icon, right-click and Alt+Space; Alt+F4 | Pass |
| Snap Layouts flyout; Win+Left and Win+Up | Pass |
| Caption color against the menu bar pixel: follow-Windows (dark), light, dark | Identical |
| Color after a `WM_SETTINGCHANGE` message sent to the window | Kept |
| Inactive window | Title and buttons dim |
| Tab order | Arquivo, Exibir, Ajuda, four toolbar buttons, breadcrumb, search; same as before |
| Create, open, verify and extract a folder with Japanese and accented names | Pass, extracted tree identical, no temporary files |
| Extract over existing files | Refused |

## Retests made on the 02.2 build

These cover application content, which 02.2A does not change. They were not repeated on 02.2A.

| Check | Result |
| --- | --- |
| `benchmarks/phase01_windows.py` on the CLI (same bytes as 02.2A) | Pass, including junction refusal, unsafe names, collisions, corruption and expansion limit. Two symlink cases skipped (`WinError 1314`). |
| Corrupt member | Verify reports it; extraction keeps the good file and reports partial output |
| Cancel extraction of 100,000 entries | Pass: 9,170 files remained, no temporary, message shown |
| Cancel creation from 40,000 files, with progress visible | Pass: no ZIP, no temporary |
| Native open, save, file, folder and destination pickers, accept and cancel | Pass |
| 100,000 entries: open, navigate, scroll, selection, search, sort | Pass. Title updated 95 ms after Enter (one run). |
| Light, dark and follow-Windows; EN-US and PT-BR; About; dialogs at the minimum size | Pass |

## Pending

### Screen reader: not performed

**The Narrator test was not performed, by the owner's decision.** An earlier automated attempt produced no valid result and is not counted. Nothing in this report is a screen reader validation: the accessibility results come from inspecting the UI Automation and MSAA trees, invoking the buttons through UI Automation and checking keyboard focus. [AGENTS.md](../AGENTS.md) now excludes Narrator tests from future phases.

### Other

| Item | Reason |
| --- | --- |
| 125%, 150% and 200% scaling | Needs a change to the Windows display settings, which was not made |
| High-contrast themes, live Windows theme change | Not run. Follow-Windows still reads the appearance at startup only. |
| Windows 10 | No machine |
| Several monitors, Win+Down, touch | Not run |
| Memory and startup of 02.2A | Not measured |
| Filesystems other than local NTFS, symlink fixtures | Unchanged from earlier phases |

## Memory and startup (02.2 build)

These samples are from the 02.2 build, with the integrated title bar. **02.2A was not measured again.** Its window has the 02.1 size, and it adds five registry reads and one DWM call per event-loop turn.

Method of Phase 02.1 (`benchmarks/phase02_memory.py`), release builds with `BLOOD_CPU=generic`, both builds alternated in one session. The script gained a 32 px offset for its menu clicks. The 02.2 window has 32 px more client height, which is about 4.6% more pixels to render. Median (range), MiB.

Empty window, 3 s idle, five launches:

| Measure | 02.1 | 02.2 |
| --- | --- | --- |
| Private commit | 183.5 (181.7–184.4) | 183.7 (183.4–184.7) |
| Working set | 139.0 (138.6–139.1) | 139.7 (139.3–139.7) |
| Private working set | 98.6 (98.3–98.7) | 98.7 (98.4–98.7) |
| Threads | 21 | 21 |

100,000-entry ZIP, then replaced by a one-entry ZIP, private commit:

| Point | 02.1 | 02.2 |
| --- | --- | --- |
| Empty window | 183.9 | 183.6 |
| First open | 198.7 | 198.0 |
| First replacement | 187.6 | 187.0 |
| Second open | 199.9 | 199.6 |
| Open and maximized | 216.9 | 216.4 |

- No memory regression. The Phase 02.1 correction (default node capacity) is unchanged. The working set grew by about 0.7 MiB.
- **Startup time is not conclusive.** Over 20 launches each, the first frame was visible after a median of 512 ms in 02.1 (476–839) and 526 ms in 02.2 (450–603). A first set of five launches showed 542 and 619 ms. Both builds were slower than the 406 ms recorded in Phase 02.1, so the sessions are not comparable.
- These 100,000-entry figures are not comparable with the 155 MiB working set in the Phase 02 report, which predates the capacity correction.

## Other observations

- The transient uppercase `.tmp` alias from Phase 01B appeared once in the contention run and vanished. **It remains unexplained.**
- Operating system error text stays in English inside Portuguese messages, for example "(File exists)". This predates this phase.
- This stage does not show that BlooRAR is ready for arbitrary archives or filesystems.

## Recommendation

1. **Before new features:** do a 125–200% scaling pass by hand. The missing title bar elements in `pkg/ui` can be reported to the Blood project.
2. **Next phase:** extract selected entries, with multiple selection in the existing list. It completes the main daily workflow without a new format or new untrusted parsers.
3. **After that:** several sources in New ZIP and saved theme and language. New formats (Phase 03 of the roadmap) should wait for these.

Neither multiple selection nor Phase 03 was started.
