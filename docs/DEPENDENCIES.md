# Dependencies and licenses

| Component | Role and license |
| --- | --- |
| BlooRAR | MIT. See the root `LICENSE`. |
| Blood v0.0.28 | MIT compiler, runtime, standard library, and official skill. The release carries upstream component notices, including Unicode License V3 and notices for material used by DEFLATE. |
| First-party Blood packages | `ui` and `ui.app` with their locked rendering and input packages. `zip`, `tar`, `xz`, and `lz4` enter the workspace as test-only packages. The lock records identities, source commit and content hashes. |
| Native UI hosts | The upstream `pkg/ui` manifest selects platform bindings. Windows uses Win32, Direct3D 12, DirectWrite, and OS accessibility and input services. The GUI also declares Blood FFI bindings for the Windows appearance query exported by the pinned UI host, the native file and folder pickers, and the UI language. |
| Native Windows extraction | `services/win_output.blood` calls the Windows `kernel32` and `ntdll` system libraries through Blood's FFI, using the Windows x64 ABI. The operating system supplies the libraries. No application shim or separate archive engine is bundled. |
| LLVM 21.1.8 | Build tool, Apache-2.0 with LLVM exceptions. See the [LLVM license](https://llvm.org/LICENSE.txt). |
| Windows SDK and MSVC build tools | Host build dependencies subject to Microsoft terms. The Windows platform libraries are supplied by the OS. |
| 7-Zip Extra 26.07 | Benchmark-only standalone `7za.exe`. See the [7-Zip license](https://www.7-zip.org/license.txt) and the extra distribution's notices. |
| WinRAR 7.30 x64 | Benchmark-only proprietary trial under the [WinRAR terms](https://www.win-rar.com/winrarlicense.html?L=0). No vendor files enter the BlooRAR bundle. |
| Pillow | Asset preparation only, used by `assets/make_assets.py`. Not needed to build. |
| CPython 3.11+ | Optional standard-library benchmark driver and independent ZIP CRC check. The application does not use Python. |

The local `dist` directory includes the [Blood license](https://github.com/anomalyco/blood/blob/v0.0.28/LICENSE), official third-party notices and Unicode license alongside the executables. This PoC has no archive encryption, TLS, or embedded third-party archiver.
