/* Private Windows staging for CF_HDROP. Open descendants relative to checked handles and
   never traverse a reparse point. The lease distinguishes abandoned preparation from a
   process killed while Explorer may still be using the paths. */
#include <windows.h>
#include <winternl.h>
#include <aclapi.h>
#include <sddl.h>
#include <objbase.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <wchar.h>

#define ROOT_NAME L"BlooRAR-drag-v2"
#define LEASE_NAME L"BlooRAR.stage"
#define PAYLOAD L"items"
#define DIR_ACCESS (FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES | SYNCHRONIZE)
#define SHARE (FILE_SHARE_READ | FILE_SHARE_WRITE)
#define STAGE_DEPTH_LIMIT 256
#define STATUS_OBJECT_NAME_NOT_FOUND ((NTSTATUS)0xc0000034)

typedef struct {
    HANDLE root;
    HANDLE lease;
    wchar_t id[33];
    BY_HANDLE_FILE_INFORMATION identity;
} StageLease;

static NTSTATUS child(HANDLE parent, const wchar_t *name, size_t count, ACCESS_MASK access,
                      ULONG share, ULONG disposition, ULONG flags, void *security, HANDLE *out) {
    if (!count || count > 255 || (count == 1 && name[0] == L'.') ||
        (count == 2 && name[0] == L'.' && name[1] == L'.')) return (NTSTATUS)0xc0000033;
    for (size_t i = 0; i < count; i++)
        if (!name[i] || name[i] == L'\\' || name[i] == L'/' || name[i] == L':')
            return (NTSTATUS)0xc0000033;
    USHORT bytes = (USHORT)(count * sizeof(wchar_t));
    UNICODE_STRING part = { bytes, bytes, (wchar_t *)name };
    OBJECT_ATTRIBUTES oa = { sizeof oa, parent, &part, 0x1040, security, NULL };
    IO_STATUS_BLOCK io;
    return NtCreateFile(out, access | SYNCHRONIZE, &oa, &io, NULL, FILE_ATTRIBUTE_NORMAL,
                        share, disposition, flags | FILE_OPEN_REPARSE_POINT | FILE_SYNCHRONOUS_IO_NONALERT,
                        NULL, 0);
}

static bool attributes(HANDLE h, DWORD *attrs) {
    FILE_ATTRIBUTE_TAG_INFO info;
    if (!GetFileInformationByHandleEx(h, FileAttributeTagInfo, &info, sizeof info)) return false;
    *attrs = info.FileAttributes;
    return true;
}

static bool plain_directory(HANDLE h) {
    DWORD attrs;
    return attributes(h, &attrs) &&
        (attrs & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT)) == FILE_ATTRIBUTE_DIRECTORY;
}

static bool plain_lease(HANDLE h) {
    BY_HANDLE_FILE_INFORMATION info;
    return GetFileInformationByHandle(h, &info) && info.nNumberOfLinks == 1 &&
        !(info.dwFileAttributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT));
}

static bool same_file(HANDLE h, const BY_HANDLE_FILE_INFORMATION *expected) {
    BY_HANDLE_FILE_INFORMATION actual;
    return GetFileInformationByHandle(h, &actual) &&
        actual.dwVolumeSerialNumber == expected->dwVolumeSerialNumber &&
        actual.nFileIndexHigh == expected->nFileIndexHigh && actual.nFileIndexLow == expected->nFileIndexLow;
}

static bool same_private_acl(HANDLE root, PSID owner, PSECURITY_DESCRIPTOR expected) {
    PSID actual_owner;
    PACL actual, required;
    PSECURITY_DESCRIPTOR sd = NULL;
    BOOL present, ignored;
    SECURITY_DESCRIPTOR_CONTROL control;
    DWORD revision;
    bool ok = GetSecurityInfo(root, SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
                              &actual_owner, NULL, &actual, NULL, &sd) == ERROR_SUCCESS &&
        actual_owner && EqualSid(owner, actual_owner) && actual &&
        GetSecurityDescriptorControl(sd, &control, &revision) && (control & SE_DACL_PROTECTED) &&
        GetSecurityDescriptorDacl(expected, &present, &required, &ignored) && present &&
        actual->AceCount == required->AceCount;
    for (DWORD i = 0; ok && i < required->AceCount; i++) {
        ACE_HEADER *a, *b;
        ok = GetAce(actual, i, (void **)&a) && GetAce(required, i, (void **)&b) &&
            a->AceSize == b->AceSize && memcmp(a, b, a->AceSize) == 0;
    }
    LocalFree(sd);
    return ok;
}

static HANDLE open_temp(const wchar_t *path) {
    const wchar_t drive[] = { path[0], L':', L'\\', 0 };
    wchar_t volume[64];
    UINT kind = GetDriveTypeW(drive);
    if ((kind != DRIVE_FIXED && kind != DRIVE_REMOVABLE) ||
        !GetVolumeNameForVolumeMountPointW(drive, volume, ARRAYSIZE(volume))) return NULL;
    HANDLE parent = CreateFileW(volume, FILE_TRAVERSE | FILE_READ_ATTRIBUTES, SHARE, NULL, OPEN_EXISTING,
                               FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS, NULL);
    if (parent == INVALID_HANDLE_VALUE) return NULL;
    for (const wchar_t *part = path + 3; *part;) {
        const wchar_t *next = wcschr(part, L'\\');
        size_t n = next ? (size_t)(next - part) : wcslen(part);
        HANDLE h = NULL;
        NTSTATUS status = child(parent, part, n, FILE_TRAVERSE | FILE_READ_ATTRIBUTES, SHARE,
                                FILE_OPEN, FILE_DIRECTORY_FILE, NULL, &h);
        CloseHandle(parent);
        if (status < 0) return NULL;
        if (!plain_directory(h)) { CloseHandle(h); return NULL; }
        parent = h;
        if (!next) break;
        part = next + 1;
    }
    return parent;
}

static HANDLE private_root(const wchar_t *temp, wchar_t *full, bool create) {
    DWORD n = GetFullPathNameW(temp, MAX_PATH, full, NULL);
    if (!n || n >= MAX_PATH - 64 || full[1] != L':' || full[2] != L'\\' ||
        temp[0] != full[0] || temp[1] != L':' || (temp[2] != L'\\' && temp[2] != L'/'))
        return NULL;
    while (n > 3 && full[n - 1] == L'\\') full[--n] = 0;
    HANDLE parent = open_temp(full);
    if (!parent) return NULL;
    HANDLE root = NULL, token = NULL;
    PSECURITY_DESCRIPTOR sd = NULL;
    wchar_t *sid = NULL;
    /* TOKEN_USER plus the largest possible SID, with native alignment. */
    union { TOKEN_USER user; BYTE bytes[sizeof(TOKEN_USER) + SECURITY_MAX_SID_SIZE]; } buf;
    DWORD size;
    wchar_t fs[12], sddl[256];
    if (!plain_directory(parent) ||
        !GetVolumeInformationByHandleW(parent, NULL, 0, NULL, NULL, NULL, fs, ARRAYSIZE(fs)) ||
        _wcsicmp(fs, L"NTFS") != 0 ||
        !OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &token) ||
        !GetTokenInformation(token, TokenUser, &buf, sizeof buf, &size) ||
        !ConvertSidToStringSidW(buf.user.User.Sid, &sid)) goto done;
    if (swprintf_s(sddl, ARRAYSIZE(sddl), L"O:%lsD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;%ls)", sid, sid) < 0 ||
        !ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, SDDL_REVISION_1, &sd, NULL)) goto done;
    if (child(parent, ROOT_NAME, ARRAYSIZE(ROOT_NAME) - 1, DIR_ACCESS | READ_CONTROL, SHARE,
              create ? FILE_OPEN_IF : FILE_OPEN, FILE_DIRECTORY_FILE, create ? sd : NULL, &root) < 0)
        root = NULL;
    if (root && (!plain_directory(root) || !same_private_acl(root, buf.user.User.Sid, sd))) {
        CloseHandle(root);
        root = NULL;
    }
    if (root) {
        if (full[n - 1] != L'\\') full[n++] = L'\\';
        wcscpy_s(full + n, MAX_PATH - n, ROOT_NAME);
    }
done:
    LocalFree(sd);
    LocalFree(sid);
    if (token) CloseHandle(token);
    CloseHandle(parent);
    return root;
}

static bool delete_handle(HANDLE h) {
    FILE_DISPOSITION_INFO disposition = { TRUE };
    return SetFileInformationByHandle(h, FileDispositionInfo, &disposition, sizeof disposition);
}

static bool is_dots(const wchar_t *s, size_t n) {
    return s[0] == L'.' && (n == 1 || (n == 2 && s[1] == L'.'));
}

typedef bool (*Visit)(HANDLE dir, const wchar_t *name, size_t n, unsigned depth);

static bool visit_children(HANDLE dir, unsigned depth, Visit visit) {
    const DWORD capacity = 8192;
    FILE_ID_BOTH_DIR_INFO *entries = malloc(capacity);
    if (!entries) return false;
    FILE_INFO_BY_HANDLE_CLASS mode = FileIdBothDirectoryRestartInfo;
    bool ok = true;
    for (;;) {
        if (!GetFileInformationByHandleEx(dir, mode, entries, capacity)) {
            ok = GetLastError() == ERROR_NO_MORE_FILES && ok;
            free(entries);
            return ok;
        }
        mode = FileIdBothDirectoryInfo;
        for (FILE_ID_BOTH_DIR_INFO *e = entries;;) {
            size_t n = e->FileNameLength / sizeof(wchar_t);
            if (n && !is_dots(e->FileName, n) && !visit(dir, e->FileName, n, depth)) ok = false;
            if (!e->NextEntryOffset) break;
            e = (FILE_ID_BOTH_DIR_INFO *)((BYTE *)e + e->NextEntryOffset);
        }
    }
}

static bool remove_item(HANDLE dir, const wchar_t *name, size_t n, unsigned depth) {
    HANDLE h;
    NTSTATUS status = child(dir, name, n, DIR_ACCESS | DELETE, FILE_SHARE_READ, FILE_OPEN, 0, NULL, &h);
    if (status < 0) return status == STATUS_OBJECT_NAME_NOT_FOUND;
    DWORD attrs;
    bool ok = attributes(h, &attrs);
    if (ok && (attrs & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT)) == FILE_ATTRIBUTE_DIRECTORY)
        ok = depth < STAGE_DEPTH_LIMIT && visit_children(h, depth + 1, remove_item);
    /* A link itself may be removed. Its target is never opened. */
    if (ok) ok = delete_handle(h);
    CloseHandle(h);
    return ok;
}

static bool set_tag(HANDLE lease, char tag) {
    LARGE_INTEGER start = { 0 };
    DWORD wrote;
    return SetFilePointerEx(lease, start, NULL, FILE_BEGIN) &&
        WriteFile(lease, &tag, 1, &wrote, NULL) && wrote == 1 && FlushFileBuffers(lease);
}

static bool retire(HANDLE dir, HANDLE lease) {
    bool ok = false;
    if (remove_item(dir, PAYLOAD, ARRAYSIZE(PAYLOAD) - 1, 0)) {
        ok = delete_handle(lease);
        CloseHandle(lease);
        return ok && delete_handle(dir);
    }
    CloseHandle(lease);
    return ok;
}

static bool sweep_one(HANDLE root, const wchar_t *name, size_t n, unsigned unused) {
    (void)unused;
    if (n != 32) return true;
    for (size_t i = 0; i < n; i++)
        if (!wcschr(L"0123456789abcdef", name[i])) return true;
    HANDLE dir, lease = NULL;
    if (child(root, name, n, DIR_ACCESS, SHARE | FILE_SHARE_DELETE, FILE_OPEN,
              FILE_DIRECTORY_FILE, NULL, &dir) < 0) return true;
    bool ok = true;
    if (plain_directory(dir) &&
        child(dir, LEASE_NAME, ARRAYSIZE(LEASE_NAME) - 1, FILE_READ_DATA | FILE_READ_ATTRIBUTES | DELETE,
              0, FILE_OPEN, FILE_NON_DIRECTORY_FILE, NULL, &lease) >= 0) {
        char tag[2];
        DWORD read;
        if (plain_lease(lease) && ReadFile(lease, tag, sizeof tag, &read, NULL) && read == 1) {
            if (tag[0] == 'H') ok = false;
            if (tag[0] == 'P') {
                BY_HANDLE_FILE_INFORMATION identity;
                HANDLE owned = NULL;
                ok = false;
                if (GetFileInformationByHandle(dir, &identity) &&
                    child(root, name, n, DIR_ACCESS | DELETE, FILE_SHARE_READ, FILE_OPEN,
                          FILE_DIRECTORY_FILE, NULL, &owned) >= 0 &&
                    plain_directory(owned) && same_file(owned, &identity)) {
                    CloseHandle(dir);
                    ok = retire(owned, lease);
                    CloseHandle(owned);
                    return ok;
                }
                if (owned) CloseHandle(owned);
            }
        }
        CloseHandle(lease);
    }
    CloseHandle(dir);
    return ok;
}

uint32_t bloorar_stage_sweep(const wchar_t *temp) {
    wchar_t path[MAX_PATH];
    HANDLE root = private_root(temp, path, false);
    if (!root) return 0;
    bool ok = visit_children(root, 0, sweep_one);
    CloseHandle(root);
    return !ok;
}

uint64_t bloorar_stage_open(const wchar_t *temp, wchar_t *out, uint64_t capacity) {
    if (capacity < MAX_PATH) return 0;
    GUID guid;
    StageLease *s = calloc(1, sizeof *s);
    if (!s) return 0;
    s->root = private_root(temp, out, true);
    if (!s->root || CoCreateGuid(&guid) != S_OK) goto failed;
    const BYTE *bytes = (const BYTE *)&guid;
    const wchar_t hex[] = L"0123456789abcdef";
    for (size_t i = 0; i < sizeof guid; i++) {
        s->id[2 * i] = hex[bytes[i] >> 4];
        s->id[2 * i + 1] = hex[bytes[i] & 15];
    }
    HANDLE dir;
    if (child(s->root, s->id, 32, DIR_ACCESS | DELETE, SHARE, FILE_CREATE, FILE_DIRECTORY_FILE, NULL, &dir) < 0)
        goto failed;
    bool ready = GetFileInformationByHandle(dir, &s->identity) &&
        child(dir, LEASE_NAME, ARRAYSIZE(LEASE_NAME) - 1,
                       FILE_READ_DATA | FILE_WRITE_DATA | FILE_READ_ATTRIBUTES | DELETE,
                       0, FILE_CREATE, FILE_NON_DIRECTORY_FILE, NULL, &s->lease) >= 0 &&
        set_tag(s->lease, 'P');
    if (!ready && s->lease) {
        delete_handle(s->lease);
        CloseHandle(s->lease);
    }
    if (!ready) delete_handle(dir);
    CloseHandle(dir);
    if (!ready) goto failed;
    size_t n = wcslen(out);
    swprintf_s(out + n, MAX_PATH - n, L"\\%ls\\" PAYLOAD, s->id);
    return (uint64_t)(uintptr_t)s;
failed:
    if (s->root) CloseHandle(s->root);
    free(s);
    return 0;
}

uint32_t bloorar_stage_handoff(uint64_t lease) {
    StageLease *s = (StageLease *)(uintptr_t)lease;
    return set_tag(s->lease, 'H');
}

uint32_t bloorar_stage_close(uint64_t lease) {
    StageLease *s = (StageLease *)(uintptr_t)lease;
    bool clean = false;
    HANDLE dir;
    if (set_tag(s->lease, 'P') &&
        child(s->root, s->id, 32, DIR_ACCESS | DELETE, FILE_SHARE_READ, FILE_OPEN,
              FILE_DIRECTORY_FILE, NULL, &dir) >= 0) {
        if (plain_directory(dir) && same_file(dir, &s->identity)) {
            clean = retire(dir, s->lease);
            s->lease = NULL;
        }
        CloseHandle(dir);
    }
    if (s->lease) CloseHandle(s->lease);
    CloseHandle(s->root);
    free(s);
    return clean;
}
