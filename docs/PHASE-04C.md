# Phase 04C: password-protected RAR

Status: **implemented on Windows x64, awaiting the owner's review.** Nothing was committed, pushed or published.

BlooRAR now lists, verifies and extracts password-protected RAR archives, including those that hide their file names, in the GUI and the CLI. RAR 5 accepts every password RAR itself can use. **RAR 4 accepts passwords of up to 28 UTF-16 units**, and longer ones are refused with a message that says why. ZIP archives with a password are still refused. The [evaluation](PHASE-04C-EVALUATION.md) explains the choice of cryptographic provider.

BlooRAR opens an archive with the password you give it. It has no function to guess, recover or test passwords in bulk.

The phase has two builds. `dist/phase-04c` has RAR 5 only. `dist/phase-04c-rar4` adds RAR 4 and is the one to use. This report describes the second.

## Support matrix

| Case | RAR 5 | RAR 4 (written by RAR 3 to 6) | ZIP |
| --- | --- | --- | --- |
| Password on the contents, names visible | Yes | Yes | Refused |
| Hidden file names (`-hp`) | Yes | Yes | Not applicable |
| Longest password, in UTF-16 units | 127, all that RAR uses | 28. Longer ones are refused | Not applicable |
| Extract everything, or a selection | Yes | Yes | Refused |
| Solid archives | Yes | Yes | Not applicable |
| Sets of several files | Yes | Yes | Refused |
| Stored and all compression levels | Yes | Yes, including the text model | Refused |
| Unicode passwords and names | Yes | Yes | Refused |
| Tells a wrong password from damage | Yes, before decoding | No, the format stores nothing for it | Not applicable |
| Several passwords in one archive | One per operation. The other entries are named as using another password | One per operation. The other entries are reported as wrong password or damage | Refused |
| Encryption of RAR 2.x and older | Not applicable | Refused | Not applicable |
| Create a protected archive | No | No | No |

"Yes" means tested on Windows x64: RAR 5 with archives from RAR 6.24 and 7.30, RAR 4 with archives from RAR 6.24 only. Archives written by RAR 3, 4 and 5 were not available for testing. Linux and macOS are not supported. AWS-LC and CommonCrypto remain candidates only, and nothing of either was added.

## How it works

- **Engine.** `engine/rar.blood` reads the encryption records and bounds them. It has no capabilities and contains no cryptographic algorithm.
- **Provider.** `services/rar_crypt.blood` calls Windows CNG (`bcrypt.dll`) for AES-CBC, PBKDF2-HMAC-SHA256, HMAC-SHA256, SHA-256 and SHA-1. RAR 5 uses AES-256. RAR 4 uses AES-128 and turns the password into a key by hashing it 262,144 times with SHA-1. BlooRAR arranges the bytes that go into the hash, as the format prescribes, and CNG does the hashing. Blood's own `std.crypto` is documented as unaudited and is not used.
- **Password check first.** Keys are derived before anything is decoded. For extraction this is also before the destination folder is created. With RAR 5, and with hidden names in RAR 4, a wrong password creates no file or folder. With visible names in RAR 4 only the contents can tell, so the destination folder is created, and only files that are empty in the archive can appear in it.
- **Everything else is unchanged.** Destination containment, refusal to overwrite, size limits, bounded decoding and exclusive publication are the same code as before. Existing limits were not raised.

Two facts about RAR 5 were settled by test. In a set, only the last header of a file carries a checksum keyed with the password. The headers before it carry plain checksums of the encrypted bytes, so a damaged part is still named. One encrypted stream runs through all parts and can be cut in the middle of an AES block.

### Cryptographic provider

| Item | Value |
| --- | --- |
| Provider | Windows CNG through algorithm pseudo-handles, which need Windows 10 or later |
| Tested on | Windows 11 Pro build 26300, `bcrypt.dll` 10.0.26100.9949, `bcryptprimitives.dll` 10.0.26100.10248 |
| Not tested | Windows 10, Windows Server, other builds, ARM64 |

**No certification is claimed.** Neither BlooRAR nor this integration is FIPS certified or independently audited. The evaluation lists Microsoft's own certificates, and none was found for the tested build.

CNG updates the IV buffer between calls, which BlooRAR relies on and Microsoft does not document. A permanent test checks it against a NIST vector, cut into pieces of six different sizes.

## Giving the password

### Windows interface

A standard Win32 dialog asks when a job needs a password.

- The field masks the text. Focus starts in it, Tab moves through OK and Cancel, Enter confirms and Esc cancels.
- After a wrong password the dialog says so and asks again. For RAR 4 it can only say that the password is wrong or the archive is damaged, and with visible names the result of the job says it instead of the dialog. Cancelling leaves the archive and the destination untouched.
- The password serves one operation. An archive with hidden names therefore asks when it is opened and again when it is verified or extracted.

![Password dialog after a wrong password](screenshots/phase-04c-password-again-en.webp)

### Command line

| Form | Behavior |
| --- | --- |
| Nothing | Asks without echo when a password is needed and standard input is a console. Otherwise fails with "This archive needs a password" |
| `--password-stdin` | Reads the first line of standard input as the password. The option comes before the command |

There is no password argument and no environment variable, because other programs can read both.

### Care with scripts and redirection

- **Do not write the password in the command.** `echo secret | bloorar-cli ...` can leave it in the shell history and in logs.
- **A password file is as secret as the password.** Restrict who can read it, keep it out of backups and repositories, and delete it when done. Deleting does not guarantee that the disk forgets it.
- **Windows PowerShell 5.1 turns accented letters into `?` when it pipes text.** The result is "Wrong password". Run `$OutputEncoding = [Text.UTF8Encoding]::new($false)` first. PowerShell 7 and `cmd` with a UTF-8 file worked without changes.
- **Only the first line is used.** Its line ending and a UTF-8 byte order mark are removed. Spaces are kept.
- BlooRAR does not print or log the password. The listing of an archive with hidden names is itself sensitive: redirecting it to a file reveals the names.

```powershell
Get-Content -TotalCount 1 .\password.txt | .\bloorar-cli.exe --password-stdin verify archive.rar
```

## The password in memory

The password is held as bytes, never as text that could reach a message. It is lent to the job, never copied into a file, and overwritten when the job ends. Derived keys are overwritten too.

A search of the GUI process memory found no copy of the test password in UTF-8 or UTF-16, either while it was typed or after the job. The same search found the archive's name, which shows that it works. This is one measurement on one machine, not a proof.

These limits are real and BlooRAR cannot remove them:

- **While the job runs the password and keys are in memory.** An administrator, a debugger or malware running as you can read them.
- **Windows can write memory to disk** in the page file, a hibernation file or a crash dump. BlooRAR does not lock its memory against that.
- **Copies outside BlooRAR are out of reach:** the keyboard, clipboard, input method, console, pipe, shell, and whatever `bcrypt.dll` and the password field keep internally.
- If BlooRAR is killed or crashes, its overwriting does not run.

## Limits against malicious archives

| Limit | Value | What happens |
| --- | --- | --- |
| Repetitions for one key | 2^20. RAR writes 2^15 | Refused before any derivation |
| Work of one RAR 4 key | Counted as 2^16 repetitions, about the 7 ms it takes | See the next rows |
| Repetitions for one job | 2^26 over all keys, counting all three derivations of a RAR 5 key | Refused when reached |
| Repetitions while listing | 2^24, because listing cannot be cancelled | Refused when reached |
| Different salts in one job | About 1,024, because every key counts as at least 2^16 repetitions | Refused when reached |
| Password | 127 UTF-16 units, or 28 for RAR 4 | Refused, never cut |

All use a clear message in both languages. In the GUI, a verification or extraction can be cancelled between derivations. The worst archive tested, with 200 salts of the highest accepted cost, was refused after about 13 seconds on an i7-12700KF. A RAR 4 archive with 1,100 different salts was refused after 7.4 seconds.

These limits do not get in the way of ordinary sets: RAR 6.24 and 7.30 write one salt for the whole set, in both formats.

RAR itself accepts up to 2^24 repetitions. An archive made to use more than 2^20 is legitimate but will not open here.

## What the checks prove

A matching checksum shows that the contents are what the archive describes. **It does not authenticate who made the archive**, or prove that nobody replaced it. AES-CBC in RAR 5 has no authentication of its own.

RAR 5 normally stores a value that tells a wrong password at once. If an archive lacks it, or it is damaged, BlooRAR says "The password is wrong or the archive is damaged; it stores nothing to tell which". RAR 4 never stores such a value, so it always gets this message.

## RAR 4 and the 28-character limit

The limit proposed in the evaluation was investigated with RAR 6.24 and Windows CNG, outside BlooRAR, before anything was implemented.

**Cause.** RAR 4 derives its key by feeding the password and an 8-byte salt to SHA-1 262,144 times. The old RAR code changes that buffer while hashing it, once it is longer than one 64-byte SHA-1 block. A plain SHA-1, such as CNG's, does not do this and produces another key.

**Unit.** The password is encoded in UTF-16, two bytes per unit. 28 units plus the salt make exactly 64 bytes. The limit is therefore 28 **UTF-16 code units**, not characters.

| Password | Characters | UTF-16 units | Bytes hashed | Plain SHA-1 opens it | With the old behavior imitated |
| --- | ---: | ---: | ---: | --- | --- |
| Plain letters | 28 | 28 | 64 | Yes | Yes |
| Plain letters | 29 | 29 | 66 | **No** | Yes |
| Accented letters | 28 | 28 | 64 | Yes | Yes |
| Accented letters | 29 | 29 | 66 | **No** | Yes |
| Emoji | 14 | 28 | 64 | Yes | Yes |
| Emoji | 15 | 30 | 68 | **No** | Yes |
| Plain letters | 60 | 60 | 128 | **No** | Yes |

**Impact on Unicode.** Accented letters count as one unit when they are a single character, and as two when the accent is separate. Emoji and other characters outside the basic plane count as two.

**What was implemented.** Up to 28 units with CNG alone. A longer password is refused before any derivation, in both languages, and the GUI does not ask again, because another try with the same password cannot work.

**Why not more.** It is a limit of a standard SHA-1, not of the format. Longer passwords would need the old buffer change to be imitated, with part of SHA-1's internal word expansion written in BlooRAR. That is cryptographic code of our own, which the project rules out without your decision.

RAR 6.24 and 7.30 use at most 127 UTF-16 units of any password and silently ignore the rest. BlooRAR refuses a longer one and tells you to type the first 127.

## Tests

All were run on the final executables in `dist/phase-04c-rar4`.

| Test | Result |
| --- | --- |
| Blood tests | 24 of 24. Four are new: published vectors for CNG, right, wrong, missing and costly passwords, the shared cost allowance, and RAR 4 keys checked against a value computed apart from BlooRAR |
| RAR 5 archives and sets from RAR 6.24 and 7.30: 9 variants and 4 kinds of set, names visible and hidden | 52 of 52. Each was listed, verified, extracted in full and by selection, compared by SHA-256, and tried with wrong and missing passwords. Sets were also tried with a missing and a damaged part |
| RAR 4 archives and sets from RAR 6.24: 6 variants and 3 kinds of set, names visible and hidden | 18 of 18, with the same checks |
| RAR 5 passwords: spaces, accents, combining accents, emoji, Japanese, 127 units, four input forms | 22 of 22, plus mixed, too long, empty and invalid input |
| RAR 4 passwords: the same kinds, 27 and 28 units, names visible and hidden | 20 of 20 opened. 12 of 12 longer ones were refused, and cutting them to 28 units did not open the archive either |
| Hostile records: cost, version, salt, IV, check value, contents | RAR 5: 12 of 12. RAR 4: 5 of 5. No wrong file was published |
| Randomly changed or cut protected archives | 240 of RAR 5 and 240 of RAR 4, all refused or reported, no wrong contents published |
| Console prompt: code pages 850 and 65001, with plain, accented and emoji passwords | 6 of 6, nothing echoed. Wrong password, Backspace, Ctrl+C and empty input were checked on an earlier build of this phase, whose prompt code is the same |
| GUI dialog: keyboard, wrong password, cancel, too long, list, verify, full and selective extraction, both languages, both formats | All passed, driven on a separate Windows desktop with messages sent only to BlooRAR |
| GUI: cancel during a 1.2 GB extraction | Stopped at once. One complete file left, no temporary file |
| Accessibility | UI Automation gives the field its name, marks it as a password and does not give its text. This was read through the native API. The same reading from PowerShell 7 showed only generic panes, so that check was replaced. No screen reader validation is claimed |
| Earlier suites: ZIP, RAR variants, rules, damage, sets, set faults, damaged sets | All passed. Protected archives in them are now expected to answer "needs a password" |

Verifying 1.2 GB of stored RAR 5 data took 0.73 s with a password and 0.38 s without (median of 5, files already in the system cache, first build of this phase).

Memory and list speed were compared with the Phase 04B build. Private commit in MiB, median (range):

| Point | 04B | 04C with RAR 4 |
| --- | --- | --- |
| Empty window | 183.3 (181.8–184.3) | 184.1 (183.4–184.2) |
| ZIP with 100,000 entries open | 198.1 (196.6–199.0) | 198.7 (198.2–199.0) |
| Open and maximized | 216.1 (214.6–217.1) | 216.8 (216.3–217.1) |

Three launches each. The medians differ by less than 1 MiB, inside the ranges. Moving, searching and sorting in that list had medians of 1 to 14 ms in both builds, with overlapping ranges.

### The renamed temporary file

The RAR variants suite failed four times in this phase right after a refused extraction. In three of them the test could not read a file called `.BLOORAR-…TMP.tmp`, a name BlooRAR never makes: its own are `.bloorar-….tmp`.

**The cause is outside BlooRAR.** A small C program that only creates such a file, marks it for deletion and closes it gets the same renamed file. In 24,000 deletions, about 2% stayed listed under that name, for at most 1.7 ms. The newer POSIX way of deleting did not help, so BlooRAR's code was left alone. Which component renames the file is not known. Kaspersky and Microsoft Defender were both running.

The fourth failure showed one difference in the folder and no name. It happened at the same step and fits the same cause, but this was not confirmed.

The test now waits up to two seconds for such a file to go away. One that stays is still reported as a leftover. After that the suite passed four times out of four.

## Limitations

- Only on Windows x64, and tested on only one computer.
- RAR 4 passwords longer than 28 UTF-16 units are refused, and RAR 4 was tested only with RAR 6.24.
- With RAR 4 and visible names, a wrong password is noticed only as each file fails. Stored files are read to the end first.
- One password per operation. If a protected and an unprotected entry are verified together without a password, the whole job waits for one. Extracting only the unprotected entries does not ask.
- A long key derivation while opening an archive cannot be cancelled. The listing limit keeps it to a few seconds.
- The dialog uses the plain Windows look and does not follow the dark theme.
- Protected self-extracting archives and RAR 7 compression stay unsupported, as before.
- No independent security review was made.

## Third-party tools

RAR 6.24 came from `https://www.rarlab.com/rar/winrar-x64-624.exe`: 3,589,048 bytes, SHA-256 `794481dbbc9009a2565726fb5b4a4ab2fe216ff9edbb08951548ee765de9b4a6`. The installer, `Rar.exe` and `UnRAR.exe` all have a valid Authenticode signature by win.rar GmbH. They were unpacked in a temporary folder, not installed. RAR 7.30 had been checked the same way. No third-party executable is in the repository or in `dist`.

The implementation follows the published RAR 5 format and observation of real archives. 7-Zip's source was consulted to understand formats, and none of its code was copied.

## Changes

- New: `services/rar_crypt.blood`, `services/crypt_tests.blood`, `cli/password.blood`, `gui/win_password.blood`, `benchmarks/phase04c_password.py`, this report and three screenshots.
- Changed: the RAR reader and problem list in `engine`, listing, verification and extraction in `services`, the CLI and GUI entry points, the messages in `i18n`, three package manifests, two earlier test scripts, and the documentation.
- `package.lock` and the compiler pin did not change. No package was added.

## Reproducing

```powershell
blood --frozen test --offline
python benchmarks/phase04c_password.py dist/phase-04c-rar4/bloorar-cli.exe C:\path\to\Rar-6.24.exe C:\path\to\Rar-7.30.exe
```

## Decisions pending

1. **RAR 4 passwords longer than 28 units.** Keep refusing them, or imitate the old behavior with cryptographic code of our own. Recommendation: keep refusing.
2. **Cost limit of 2^20.** Keep it, or allow archives that ask for more after a warning. Recommendation: keep it until a real archive needs more.
3. **One password per operation.** Keep it, or remember the password while the archive stays open. Remembering is more convenient but keeps the secret in memory for longer. Recommendation: keep it.

## Recommendation

Try this build on some of your own protected archives, above all RAR 4 ones made by older versions. After that, release preparation (signing, an installer and tests on other computers) would do the most for confidence.
