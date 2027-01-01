# Phase 04C: evaluation of password-protected RAR

Status: **approved with conditions, and implemented on Windows.** The result is in the [Phase 04C report](PHASE-04C.md), which corrects this proposal where they differ. The text below is the proposal as delivered. At that time no decryption was implemented and password support was blocked. No application source, manifest or lock file was changed. Nothing was committed, pushed or published.

## Summary

- **Recommendation for Windows:** use Windows' own cryptography library, CNG (`bcrypt.dll`), behind a small interface. It has every primitive RAR 4 and RAR 5 need, adds no file to the download and no license to track.
- **Linux and macOS:** the same interface with AWS-LC on Linux and Apple's CommonCrypto on macOS. This is provisional, because BlooRAR has no working build there yet.
- **Order:** RAR 5 first, then RAR 4. RAR 5 can tell a wrong password from damage. RAR 4 cannot.
- **Main gaps:** `pkg/ui` has no password field, the RAR 4 writer needed for tests is no longer on this machine, and Windows' FIPS certificate does not name the Windows build used here.
- Six decisions are needed from the owner. They are at the end.

## What was checked, and how

| Label | Meaning |
| --- | --- |
| **Measured** | Run on this machine (Windows 11 build 26300, i7-12700KF) with throwaway programs outside the repository |
| **Documented** | Read in the source linked next to it |
| **Not verified** | Expected, but neither run nor documented. Listed as a test |

The throwaway programs used public test vectors and invented data. They also created encrypted archives with RAR 7.30 and read only the records that RAR leaves in clear text. **None of them decrypted an archive.**

## 1. What RAR requires

| | RAR 5 | RAR 3/4 |
| --- | --- | --- |
| Cipher | AES-256, CBC mode | AES-128, CBC mode |
| Key derivation | PBKDF2 with HMAC-SHA-256, 2^n iterations, 16-byte salt | 262,144 rounds of SHA-1 over password, 8-byte salt and counter. The IV comes from 16 intermediate digests |
| Password encoding | UTF-8 | UTF-16LE |
| Password check | Optional 8-byte value with a 4-byte checksum of its own | **None** |
| Checksums | Can be keyed ("tweaked") with HMAC-SHA-256, so that they do not reveal the contents | Plain CRC-32 of the contents |
| Hidden names | One encryption header per file, then a 16-byte IV before each header | An 8-byte salt before each header |
| Primitives needed | AES-256-CBC, PBKDF2-HMAC-SHA-256, HMAC-SHA-256, SHA-256 | AES-128-CBC, SHA-1 with a state that can be copied midway |

Sources: the [RAR 5 format note](https://www.rarlab.com/technote.htm) describes the records, but not the CBC mode, the hash inside PBKDF2, the keyed checksum or any RAR 4 detail. Those come from rardecode at the commit BlooRAR already uses ([archive50.go](https://github.com/nwaples/rardecode/blob/1c0f79f/archive50.go), [archive15.go](https://github.com/nwaples/rardecode/blob/1c0f79f/archive15.go), [reader.go](https://github.com/nwaples/rardecode/blob/1c0f79f/reader.go), BSD-2-Clause). 7-Zip was read only to compare behavior. Nothing should be copied from it or from UnRAR.

### Findings that affect the design

Measured with archives written by RAR 7.30:

- Each archive had one salt for all its files and a different IV per file. All used 2^15 iterations, the check value and keyed checksums. Two archives with the same password had different salts.
- In a set, a file that continues in the next part repeats the same salt and IV, and a part can end **in the middle of a 16-byte block**. The data is therefore one encrypted stream across parts.
- In a set with hidden names, all eight parts carried the same salt.
- One archive can hold files with **different passwords**. UnRAR 7.30 then reports a wrong password for the others.

Documented:

- **Long RAR 4 passwords.** With more than 28 UTF-16 units, the original RAR modifies the password buffer while hashing, and readers must imitate it ([7-Zip source](https://github.com/ip7z/7zip/blob/main/CPP/7zip/Crypto/RarAes.cpp)). rardecode has no such step, so it probably fails for these passwords. Imitating it means computing part of SHA-1's internal schedule in BlooRAR, which is close to writing our own cryptography.
- RAR truncates passwords to 127 characters (`Rar.txt` of RAR 7.30).
- 7-Zip and rardecode accept up to 2^24 PBKDF2 iterations. The format note sets no number.

## 2. Options

### Comparison

| Option | Covers RAR 5 / RAR 4 | Platforms | Integration with Blood | Maturity and security evidence | License and distribution | Size and build |
| --- | --- | --- | --- | --- | --- | --- |
| **Windows CNG** | Yes / Yes. **Measured** | Windows. The functions needed exist since Windows 7 | Direct FFI, like `services/win_output.blood`. **Measured**: a Blood program called it and matched the vectors | Part of Windows and serviced by Windows Update. FIPS 140-3 certificate [5410](https://csrc.nist.gov/projects/cryptographic-module-validation-program/certificate/5410), with a limit explained below | System library. Nothing to ship | About 22 KB in a test program. No new build tool |
| **Apple CommonCrypto** | Yes / Yes. Documented. SHA-1 is marked deprecated since macOS 10.15 but is still declared | macOS | Direct FFI | Part of macOS. Apple submits its corecrypto module to FIPS validation. The current certificate for each macOS version was not checked | System library. Nothing to ship | Expected to be similar. Not measured |
| **AWS-LC** | Expected: it is a full `libcrypto`. Not run | Windows, Linux, macOS, x64 and ARM64 | Anomaly publishes static builds with prefixed symbols, pinned by hash in Blood's `crypto.awslc` package. That package exposes neither CBC nor SHA-1, so BlooRAR would need its own small binding | Maintained by AWS. Active FIPS 140-3 certificates ([5146](https://csrc.nist.gov/projects/cryptographic-module-validation-program/certificate/5146), [5429](https://csrc.nist.gov/projects/cryptographic-module-validation-program/certificate/5429)), which **do not cover** Anomaly's build. [Some parts formally verified](https://github.com/aws/aws-lc#formal-verification). Publishes [security bulletins](https://aws.amazon.com/security/security-bulletins/2026-005-AWS/) | [Apache-2.0 or ISC, plus older OpenSSL-derived notices](https://github.com/aws/aws-lc/blob/main/LICENSE). MIT-compatible, notices must ship | Adds a prebuilt library. Size not measured. The Linux build needs glibc 2.35 and the macOS build 14.4 |
| **OpenSSL** | Expected / expected. Not run | All | Own binding. On Linux it can use the system copy | The most widely used. [Supported lines](https://openssl-library.org/policies/releasestrat/): 3.5 until April 2030 and 4.0 until May 2027. 3.0 ended in September 2026 | [Apache-2.0](https://github.com/openssl/openssl/blob/master/LICENSE.txt). MIT-compatible | System copy: none, but the version differs per distribution. Bundled: larger build |
| **Mbed TLS** | Expected / expected. Not run | All | Own binding, C sources could be compiled by Blood | Widely used in embedded systems | [Apache-2.0 or GPL-2.0-or-later](https://github.com/Mbed-TLS/mbedtls/blob/development/LICENSE) | Small. BlooRAR would own the build and the updates |
| **libgcrypt** | Expected / expected. Not run | Mainly Linux | Own binding | Mature, used by GnuPG | LGPL. Dynamic linking preferred | System copy on most Linux desktops |
| **RustCrypto** | Expected / expected. Not run | All | Adds a Rust toolchain and a C layer | The `aes` crate had [one NCC Group audit](https://github.com/RustCrypto/block-ciphers/blob/master/aes/README.md). The CBC crate carries a "hazmat" warning | MIT or Apache-2.0 | New toolchain |
| **Linux kernel AF_ALG** | Incomplete: no PBKDF2 | Linux | Sockets | [Being deprecated](https://phoronix.com/news/linux-af-alg-deprecation), with several 2026 vulnerabilities | Kernel interface | None. **Rejected** |
| **UnRAR library** | Yes / Yes | All | C++, replaces our decoder and output path | Reference reader | **Restrictive license**, not open source, already rejected in Phase 04 | **Rejected** |
| **Blood `std.crypto`, `crypto`** | No CBC | All | Native | **Documented as unaudited and not for production** | MIT | **Excluded by the project rule** |

### What the FIPS certificate does and does not say

[AGENTS.md](../AGENTS.md) asks for an "appropriate audited implementation". The available evidence is this:

- Certificate 5410 for Windows' user-mode library is active since August 31, 2026. [Microsoft lists it](https://learn.microsoft.com/en-us/windows/security/security-foundations/certification/validations/fips-140-windows11) for Windows 11 22H2, build 22621. The older certificate [4825](https://csrc.nist.gov/projects/cryptographic-module-validation-program/certificate/4825) is now historical.
- **No certificate was found for the build on this machine (26300).** Microsoft validates specific builds.
- FIPS validation tests the algorithms and the module. It is not a full source code audit, and it does not cover how BlooRAR calls the library.

I consider this appropriate, because the same library protects Windows itself and receives security updates without a new BlooRAR release. Accepting it as "audited" is the owner's decision.

### CNG measurements

| Check | Result |
| --- | --- |
| AES-128-CBC and AES-256-CBC, NIST SP 800-38A vectors, in place | Match |
| Decrypting in several calls with the same IV buffer | Works. Microsoft [documents](https://learn.microsoft.com/en-us/windows/win32/api/bcrypt/nf-bcrypt-bcryptdecrypt) only that the buffer changes, not that it can be chained, so this needs a permanent test |
| Input that is not a multiple of 16 bytes | Refused with an error |
| PBKDF2-HMAC-SHA-256, compared with Python's `hashlib` | Match |
| SHA-1 over 262,144 rounds, with the state copied 16 times, compared with `hashlib` | Match, 7.5 ms |
| AES-256-CBC speed, one thread, 256 KiB blocks | About 1.8 GB/s, so it should not limit extraction |
| One PBKDF2 call | 2^15 iterations: 5.9 ms. 2^20: 192 ms. 2^22: 768 ms |
| Blood program using CNG, release build | Both vectors match. 139,264 bytes, against 117,248 for an empty program |

## 3. Recommended solution

1. **Windows: CNG.** It is complete, already present, updated by the system, and uses the FFI approach that the project already has.
2. **macOS: CommonCrypto**, for the same reasons.
3. **Linux: AWS-LC**, from the static builds that Blood already pins by hash. Linux has no single system library. The system OpenSSL is the alternative: distributions update it, but its version and file name vary. The price of AWS-LC is that BlooRAR must ship a new version when it has a relevant vulnerability.

AWS-LC on all three systems would give one backend instead of three. It is not recommended for Windows, because it adds a library, notices and an update duty to replace something Windows already provides.

In every option the binding is new BlooRAR code and is not audited. It must stay small, check every status code and be covered by published vectors.

## 4. Architecture

```text
gui / cli       ask for the password, show the result
   |
services        Password, key cache, CryptLayer (CNG | CommonCrypto | AWS-LC)
   |            read -> decrypt -> existing decoder -> existing checksum -> existing output
engine          record parsing and RAR rules. No file, process or native access
```

- **`Crypt` service.** An interface with only what RAR needs: PBKDF2-HMAC-SHA-256, HMAC-SHA-256, SHA-256, resumable SHA-1 and AES-CBC decryption. One layer per system. There is no encryption operation, because BlooRAR does not create RAR files.
- **Engine.** It keeps `caps: []`. It reads the encryption records, says which bytes to decrypt, and applies the RAR rules around the primitives: check value, keyed checksum and the order of the RAR 4 hash input. It never implements AES, SHA or HMAC.
- **Services.** Decryption goes between reading the packed bytes and the decoder, in `RarState.read`. Everything after it stays the same.
- **Windows binding.** A new file next to `win_output.blood`, and `bcrypt` in the manifest. Every worker has its own key handle, destroyed at the end of the job.

Details that the implementation must respect:

| Detail | Reason |
| --- | --- |
| Carry up to 15 bytes from one part to the next | Parts can split a block |
| Cut the result to the declared size and accept at most 15 bytes of padding | Encrypted data is padded to 16 bytes. The current rule "stored size equals packed size" must allow only this |
| Check part checksums on the encrypted bytes | They cover what is stored in the part. With keyed checksums the key is also needed. **Not verified** |
| Derive the check value first, and the other keys only if it matches | A wrong password then costs one call instead of three |
| Cache keys by salt and iteration count during the job | One derivation per archive in the archives observed |
| Hidden names: size limits apply to the decrypted header | A forged header must not ask for more memory than today |

The estimated growth of the executables is a few tens of KB on Windows. It is an estimate until built.

### Impact by platform

| | Windows | Linux | macOS |
| --- | --- | --- | --- |
| Backend | CNG | AWS-LC | CommonCrypto |
| New file to ship | None | None if linked statically, plus notices | None |
| Security updates | Windows Update | New BlooRAR release | macOS update |
| Password prompt, CLI | Blood's `std.sys.Tty.prompt_no_echo` | Same | Same |
| Password prompt, GUI | Native Windows dialog | To be designed | To be designed |
| State today | Primitives measured | No build | No build |

## 5. User flow

### Asking

| Situation | Behavior |
| --- | --- |
| Hidden names | Ask when opening. Without the password nothing is listed |
| Visible names, protected contents | List normally and mark the protected items. Ask on Verify or Extract, and only if the chosen items need it |
| Solid archive | Ask also when an earlier protected entry must be decoded to reach the chosen one |
| Set | One password for the whole set, asked once. Missing parts are reported before asking, when the names are visible |

The dialog has the archive name, one masked field limited to 127 characters, OK and Cancel. An empty password is not accepted. The password is not saved, suggested or offered again.

### Wrong password

| Case | Message, EN-US | Message, PT-BR |
| --- | --- | --- |
| RAR 5 with check value | Wrong password. Nothing was extracted. | Senha incorreta. Nada foi extraído. |
| RAR 4, or RAR 5 without check value | The password is wrong or the archive is damaged. | A senha está incorreta ou o arquivo está danificado. |
| Some items use another password | These items use a different password: … | Estes itens usam outra senha: … |

- With RAR 5, the check happens **before** any temporary file is created.
- With RAR 4, the first protected entry acts as the check. If it fails, the job stops and asks again, instead of repeating the error for every file.
- Each attempt needs a password typed by the user. There is no list, no automatic retry and no recovery function.

### Cancelling

Cancel in the dialog ends the operation and changes nothing. Cancelling a running job works as today: finished files stay, the current temporary is removed, and the result is reported as partial. A single PBKDF2 call cannot be interrupted, so its size is limited (section 6).

### CLI

- The password is asked in the terminal without echo.
- There is no password argument or environment variable, because other programs can read both.
- Without a terminal the command fails with a clear message. `--password-stdin`, which reads one line from standard input, is proposed for scripts and for the test suite.

### The password in memory

**Proposed rule: the password lives for one operation.** It is requested, used to derive the keys and wiped. The keys are wiped when the job ends, fails or is cancelled. As a result, opening an archive with hidden names and then extracting it asks twice. The alternative is decision 4.

- The password is held in one `Bytes` buffer inside a linear type, so the compiler requires it to be released. `Bytes.zeroize` is documented to wipe the whole block. CNG keys are destroyed by their handle.
- It is never a normal `str`, is not part of `Problem`, `Job` or any printable type, and never reaches a message, title, setting or temporary file.
- BlooRAR writes no log today. This must stay true for passwords if logs are added.

**What cannot be promised:** copies made by the input method, the native edit control, the console or CNG itself, and memory written to the page file, hibernation file or a crash dump. An administrator or malware running as the user can also read it.

### The GUI password field

`pkg/ui`'s text field is not suitable. It draws the text in clear, stores it in normal strings and keeps up to 64 undo copies. No password support was found in its Windows accessibility code.

| Option | For | Against |
| --- | --- | --- |
| **Small native dialog with a Windows password box** (recommended) | Masked by Windows, no undo copies, and expected to appear as a password field to accessibility tools. Same approach as the native file dialogs | Does not follow the theme. Needs a window callback, which the project does not use yet |
| Windows credential dialog | Little code | Designed for a user name and password, which would confuse |
| New masked field in `pkg/ui` | Follows the theme and works on every system | Needs work upstream, including accessibility and wiping |

### Still unsupported

Each case gets its own message:

- RAR 1.5 and 2.x encryption, which is not AES. Already refused with the compression method.
- An unknown encryption version, or more iterations than the limit.
- RAR 4 passwords above 28 characters (decision 5).
- Protected ZIP archives, and creating any protected archive.

## 6. Keeping the current protections

| Protection | How it is kept |
| --- | --- |
| Containment in the destination | Decrypted names go through the same `safe_path` and conflict checks. No decryption code sees a path |
| No overwriting | Same exclusive temporary and same publication step |
| Resource limits | All current limits apply after decryption, plus the new ones below |
| Integrity | A file gets its name only after its size and checksum match. Keyed checksums are converted before comparing |
| Archive changed after listing | Same identity, size and time check for every part |
| Cancellation and partial results | Same points as today, plus one before each derivation |

**New limits, because the archive chooses how much work a password costs.** A header asking for 2^24 iterations would take about 9 s for its three derivations on this machine, by extrapolation, and thousands of such entries would block the program for hours.

- At most 2^20 iterations per derivation, 32 times what RAR 7.30 writes. That is 0.2 s per call here.
- At most 2^26 iterations per job, about 12 s here and enough for some 680 different salts at RAR's usual setting.
- The RAR 4 limit must be set after measuring how many salts RAR 6.24 writes, especially with hidden names.

**What the checksum does not prove.** A correct checksum means that the contents match what the archive declares. It does not prove who made the archive, nor that a file was not replaced by someone who knows the password. Neither format authenticates the encrypted headers, and CBC does not detect changes by itself. RAR 5's keyed checksum makes tampering harder without the password, but a CRC-32 has only 32 bits. The interface must not say "authentic" or "secure".

While a file is being extracted, its decrypted contents are in the temporary file. Removing it does not erase the disk blocks.

## 7. Risks

| Risk | Effect | Mitigation |
| --- | --- | --- |
| Error in the new binding | Wrong result or memory fault in native code | Small binding, lengths checked before each call, published vectors, damaged-archive tests |
| RAR 4 cannot confirm the password | Damage and wrong password look the same | Honest message. Never publish unchecked output |
| Hidden names in RAR 4 have only a 16-bit checksum per header | A wrong password passes one header by chance about once in 65,536 | Require the following headers to be valid too |
| Wrong RAR 4 password feeds random data to the decoder | Exercises the decoder with garbage | Already bounded and tested with damaged archives. Add this case |
| Non-ASCII passwords in the Windows console | A correct password could be refused | **Not verified.** Test before release |
| Same-looking Unicode passwords with different code points | Correct password refused | Do not normalize, as the archive does not say which form was used. Test and document |
| Details taken from one reader | Could be wrong for some archives | Compare with RAR 6.24 and 7.30 by SHA-256 |
| Distribution rules on cryptography | Some countries and stores have export or declaration rules | Not evaluated. No legal advice was taken. Check before the first release |

## 8. Test plan

**None of these tests has been run.** Every positive case compares the output with the originals by SHA-256.

| Area | Cases | RAR 5 | RAR 4 |
| --- | --- | --- | --- |
| Primitives | Published vectors for each `Crypt` operation, chained calls, invalid sizes | Ready | Ready |
| Correct password | List, verify, extract all, extract selection. Stored and compressed, CRC-32 and BLAKE2sp | Ready | Needs RAR 6.24 |
| Wrong password | Clear message, no file, no temporary left. Then the right one works | Ready | Needs RAR 6.24 |
| No or damaged check value | Falls back to "wrong or damaged" | Handmade | Not applicable |
| Hidden names | Nothing listed without the password. Same results with it | Ready | Needs RAR 6.24 |
| Solid | All, and one file near the end. Protected and unprotected entries mixed | Ready | Needs RAR 6.24 |
| Sets | Open from any part, blocks split between parts, missing, swapped and damaged part, hidden names | Ready | Needs RAR 6.24 |
| Two passwords in one archive | Matching items extracted, the others reported | Ready | Needs RAR 6.24 |
| Damage | Random changes in data, salt, IV, records and headers. Never reported as good | Ready | Needs RAR 6.24 |
| Cancelling | In the dialog, during derivation, inside a file, between files | Ready | Needs RAR 6.24 |
| Partial failure | One damaged file among good ones. Report and files must agree | Ready | Needs RAR 6.24 |
| Passwords | Spaces, accents, emoji, 28, 29, 127 and 128 characters. Typed in the GUI and in the console | Ready | Needs RAR 6.24 |
| Names and conflicts | Unicode names, `..`, reserved names, names differing only by case, existing files, all inside hidden headers | Partly handmade | Needs RAR 6.24 |
| Limits | Too many iterations, many salts, header above 2 MiB, expansion bomb | Handmade | Handmade |
| Password exposure | Search for the password, in UTF-8 and UTF-16, in the command line, standard output and error, temporary files, output folder and settings | Ready | Ready |
| Memory, best effort | Search a memory dump of a **test** process after the job. The result is reported, not used as a guarantee | Ready | Ready |
| Regression | All current ZIP and RAR suites | Ready | Partly needs RAR 6.24 |
| Interface | Dialog in EN-US and PT-BR, light and dark, keyboard, focus and accessibility tree, on a private desktop. **Narrator is not used** | After the dialog exists | Same |

The permanent Blood tests should be few: the vectors, one small RAR 5 and one small RAR 4 archive with right and wrong passwords, a block split between parts, and the iteration limit. The rest belongs in a `benchmarks/` script.

### Tools and environments

| Item | State |
| --- | --- |
| RAR and UnRAR 7.30 | Available from the signed installer of the earlier phases. Used here to create RAR 5 |
| **RAR 6.24** | **Not found on this machine.** Needed for every RAR 4 case. Requires a new download from rarlab.com, with the owner's permission |
| Archives by other programs and old RAR versions | Not available. The owner's own archives would help |
| Python 3.13 | Available, for scripts and as an independent check of the primitives |
| Linux | Only the Docker Desktop engine is present, with no BlooRAR build |
| macOS | Not available |
| Windows 10 and other Windows 11 builds | Not available |

## 9. Proposed steps, if approved

1. `Crypt` interface, CNG layer and vectors.
2. RAR 5: contents, solid archives, sets, hidden names and limits, in the CLI.
3. GUI dialog and messages.
4. RAR 4, after RAR 6.24 is available and its salts are measured.
5. Full test plan, report and documentation. Then stop for review.

Each step can be delivered alone. RAR 5 without RAR 4 is already useful, because RAR 7 no longer writes RAR 4.

## 10. Decisions for the owner

| # | Decision | Recommendation |
| --- | --- | --- |
| 1 | Accept Windows CNG as the "appropriate audited implementation", knowing that the certificate found names build 22621 and not this machine's | Accept |
| 2 | Accept AWS-LC for Linux and CommonCrypto for macOS as provisional choices, to be confirmed when those builds exist | Accept as provisional |
| 3 | GUI password field: a native Windows dialog, or wait for a masked field in `pkg/ui` | Native dialog |
| 4 | Password lifetime: one operation, or until the archive is closed | One operation. It asks more often but keeps the password for the shortest time |
| 5 | RAR 4 passwords above 28 characters: refuse with a message, or imitate RAR's behavior by computing part of SHA-1's schedule | Refuse at first |
| 6 | Allow downloading RAR 6.24 again for tests, and allow `--password-stdin` in the CLI | Allow both |

**Until these are decided, password support stays blocked as it is today.**
