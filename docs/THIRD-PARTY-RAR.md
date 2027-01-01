# RAR decoder: origin and notice

BlooRAR's RAR reader is written in Blood. These files are a port of [rardecode](https://github.com/nwaples/rardecode), a Go library by Nicholas Waples, at commit `1c0f79fd12fa162df58989d206f8f9cb5f4923a4`:

| BlooRAR file | Derived from |
| --- | --- |
| `engine/rar.blood` | `archive15.go`, `archive50.go` (header layouts, split flags, part numbers) |
| `engine/rar_volume.blood`, `services/rar.blood` | Written for BlooRAR after reading `volume.go` and `reader.go`. Listed here so that the notice also covers them |
| `engine/rar_bits.blood` | `bit_reader.go`, `huffman.go` |
| `engine/rar_unpack.blood` | `decode29.go`, `decode29_lz.go`, `decode50.go`, `decode_reader.go` |
| `engine/rar_ppm.blood` | `ppm_model.go`, `decode29_ppm.go` |
| `engine/rar_filter.blood` | `filters.go` |

The port changes the language, the memory layout, the limits and the error handling. It leaves out rardecode's encryption, the virtual machine for custom filters, and the RAR 1.5, 2.x and 7 algorithms. The author of rardecode does not endorse BlooRAR.

Support for RAR passwords (Phase 04C) was written for BlooRAR and does not come from rardecode. Windows supplies its cryptography.

No code or text from RARLAB's UnRAR, 7-Zip, libarchive or any other reader was copied. `engine/blake2sp.blood` follows the public BLAKE2 specification (RFC 7693 and the BLAKE2 paper).

The BSD-2-Clause license below applies to the derived files, in addition to BlooRAR's MIT License. **Anyone who distributes BlooRAR as source or as an executable must include this notice.** The same text is in `dist/RARDECODE-LICENSE.txt`, to ship next to the executables.

RAR and WinRAR are trademarks of their owners. BlooRAR is not affiliated with RARLAB or win.rar GmbH.

## Review of the origin

Checked during Phase 04B, before any distribution:

- The license text below and `dist/RARDECODE-LICENSE.txt` match the `LICENSE` file at the pinned commit.
- The Go files used here carry no copyright or license headers of their own, and none names another project as its source. The repository license is the only statement.
- GitHub lists four contributors: the author and three people with one commit each. The project has no separate contributor agreement. This review did not trace each contributed line.
- No legal advice was taken. **Before the first public release, the owner should confirm that the notice ships with every download**, including installers and source archives.

## License

```text
Copyright (c) 2015, Nicholas Waples
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

* Redistributions of source code must retain the above copyright notice, this
  list of conditions and the following disclaimer.

* Redistributions in binary form must reproduce the above copyright notice,
  this list of conditions and the following disclaimer in the documentation
  and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```
