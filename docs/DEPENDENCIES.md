# Dependencies and licenses

| Component | Role and license |
| --- | --- |
| BlooRAR | MIT. See the root `LICENSE`. |
| Blood v0.0.28 | MIT compiler, runtime, standard library, and official skill. The release carries upstream component notices, including Unicode License V3 and notices for material used by DEFLATE. |
| rardecode, commit `1c0f79f` | BSD-2-Clause. The RAR decoder in `engine/rar*.blood` is a Blood port of this Go library. No Go code is built or linked. The notice must ship with the source and with the executables: see [THIRD-PARTY-RAR.md](THIRD-PARTY-RAR.md) and `dist/RARDECODE-LICENSE.txt`. |
| First-party Blood packages | `ui` and `ui.app` with their locked rendering and input packages. `zip`, `tar`, `xz`, and `lz4` enter the workspace as test-only packages. The lock records identities, source commit and content hashes. |
| Native UI hosts | The upstream `pkg/ui` manifest selects platform bindings. Windows uses Win32, Direct3D 12, DirectWrite, and OS accessibility and input services. The GUI also declares Blood FFI bindings for the Windows appearance and window handle queries exported by the pinned UI host, `DwmSetWindowAttribute` for the title bar color, the native file and folder pickers, and the UI language. |
| Native Windows extraction | `services/win_output.blood` calls the Windows `kernel32` and `ntdll` system libraries through Blood's FFI, using the Windows x64 ABI. The operating system supplies the libraries. No application shim or separate archive engine is bundled. |
| Windows drag and drop | `gui/win_drag.c` is a first-party C file under the BlooRAR MIT license, written for Phase 07 with no outside code. It holds the three COM objects that Windows calls (`IDropTarget`, `IDataObject` and `IDropSource`), which Blood 0.0.28 can call but not implement directly. All decisions about files stay in Blood. The build compiles it with the clang that Blood already needs, and it links only system libraries. It is Windows only and has no effect on other targets. See the [Phase 07 report](PHASE-07.md). |
| Windows drag staging | `services/win_stage.c` is first-party MIT-licensed code for Phase 07B. It uses the existing clang build and Windows system libraries for NTFS access control, per-operation leases and handle-relative cleanup. It is maintained with BlooRAR and uses no vendor executable. See the [Phase 07B report](PHASE-07B.md). |
| Windows CNG | `services/rar_crypt.blood` calls the system library `bcrypt.dll` for the AES, PBKDF2, HMAC, SHA-256 and SHA-1 that password-protected RAR archives need. Windows supplies and updates it. Nothing is bundled and no certification is claimed. See the [Phase 04C report](PHASE-04C.md). |
| LLVM 21.1.8 | Build tool, Apache-2.0 with LLVM exceptions. See the [LLVM license](https://llvm.org/LICENSE.txt). |
| Windows SDK and MSVC build tools | Host build dependencies subject to Microsoft terms. The Windows platform libraries are supplied by the OS. |
| 7-Zip Extra 26.07 | Benchmark-only standalone `7za.exe`. See the [7-Zip license](https://www.7-zip.org/license.txt) and the extra distribution's notices. |
| WinRAR 7.30 x64 | Benchmark-only proprietary trial under the [WinRAR terms](https://www.win-rar.com/winrarlicense.html?L=0). No vendor files enter the BlooRAR bundle. |
| RAR and UnRAR 6.24, 7.22 and 7.30 | Test-only tools from RARLAB, under their own license: RAR is a trial, UnRAR is freeware. They create the RAR test archives and provide an independent comparison. RAR 6.24 can still write the RAR 4 format. No vendor file enters the repository or the bundle. |
| RustyRAR 0.3.19 | Benchmark-only application, MIT, already installed on the test machine. It reads RAR through the UnRAR library, which has its own license. No file enters the repository or the bundle. |
| Pillow | Asset preparation only, used by `assets/make_assets.py`. Not needed to build. |
| CPython 3.11+ | Optional standard-library benchmark driver and independent ZIP CRC check. The application does not use Python. |

The local `dist` directory includes the [Blood license](https://github.com/anomalyco/blood/blob/v0.0.28/LICENSE), official third-party notices and Unicode license alongside the executables. It reads password-protected RAR archives through Windows and writes no encrypted archives. It has no TLS or embedded third-party archiver.
