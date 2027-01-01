// OLE drag and drop for the BlooRAR windows. Only the COM objects live here: they need stable
// addresses, tables of functions and reference counts, which Blood's FFI does not offer. What to open,
// add or extract is decided in Blood (win_drag.blood).
//
// Everything runs on the window thread, except bloorar_drag_phase, _share and _answer, which the
// task that prepares the files calls.
#define COBJMACROS
#include <windows.h>
#include <ole2.h>
#include <shellapi.h>
#include <shlobj.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>

// The UI host exports this: it ends the wait of the runner so that Blood sees what arrived.
void blood_win_wake_ui(void);

static CLIPFORMAT format_of(const wchar_t *name) { return (CLIPFORMAT)RegisterClipboardFormatW(name); }

enum { PHASE_IDLE, PHASE_OVER_TARGET, PHASE_RELEASED, PHASE_READY };
enum { END_CANCELLED, END_HANDED, END_REFUSED, END_NOT_PREPARED, END_FAILED };

static struct {
    volatile LONG phase;
    volatile LONG cancelled;   // the person gave up while the files were being prepared
    volatile LONG share;       // progress in percent, or -1 to hide the dialog
    volatile LONG ok;
    HANDLE answered;
    HWND owner;
    const DLGTEMPLATE *dialog;
    const wchar_t *label;
    DWORD effect;
    bool folder;               // Explorer says a drop here copies into a folder
    bool delivered;            // CF_HDROP was successfully returned after preparation
    int end;
} drag;

// ---- Dropping on BlooRAR ------------------------------------------------------------------------

static struct {
    bool accept;
    bool files;
    uint32_t kind;             // what bloorar_drop_next reports, 0 for nothing
    wchar_t *paths;            // each one ends in a zero
    uint64_t units;
    HWND window;
} drop;

enum { DROP_FILES = 1, DROP_NOT_FILES, DROP_UNREADABLE };

static void drop_arrived(uint32_t kind) {
    drop.kind = kind;
    blood_win_wake_ui();
}

// The list comes from another process, so its size and its terminators are checked here.
static bool read_paths(HGLOBAL memory) {
    SIZE_T size = GlobalSize(memory);
    const DROPFILES *list = GlobalLock(memory);
    if (!list) return false;
    bool good = false;
    if (size > sizeof *list && list->fWide && list->pFiles >= sizeof *list && list->pFiles < size && list->pFiles % 2 == 0) {
        const wchar_t *text = (const wchar_t *)((const char *)list + list->pFiles);
        SIZE_T room = (size - list->pFiles) / 2, n = 0;
        while (n < room && text[n]) {
            while (n < room && text[n]) n++;
            n++;
        }
        if (n > 0 && n < room && (drop.paths = malloc(n * 2))) {
            memcpy(drop.paths, text, n * 2);
            drop.units = n;
            good = true;
        }
    }
    GlobalUnlock(memory);
    return good;
}

static DWORD drop_effect(DWORD offered) {
    bool open = drop.accept && drop.files && !drop.kind && drag.phase == PHASE_IDLE && IsWindowEnabled(drop.window);
    return open ? offered & DROPEFFECT_COPY : DROPEFFECT_NONE;
}

static HRESULT STDMETHODCALLTYPE target_query(IDropTarget *self, REFIID id, void **out) {
    bool known = IsEqualIID(id, &IID_IUnknown) || IsEqualIID(id, &IID_IDropTarget);
    *out = known ? self : NULL;
    return known ? S_OK : E_NOINTERFACE;
}
// The target lives as long as the process.
static ULONG STDMETHODCALLTYPE target_count(IDropTarget *self) { (void)self; return 1; }

static HRESULT STDMETHODCALLTYPE target_enter(IDropTarget *self, IDataObject *data, DWORD keys, POINTL at, DWORD *effect) {
    (void)self; (void)keys; (void)at;
    FORMATETC files = { CF_HDROP, NULL, DVASPECT_CONTENT, -1, TYMED_HGLOBAL };
    FORMATETC items = { format_of(CFSTR_FILEDESCRIPTORW), NULL, DVASPECT_CONTENT, -1, TYMED_HGLOBAL };
    drop.files = IDataObject_QueryGetData(data, &files) == S_OK;
    // Items of a mail program or of a ZIP open in Explorer: they have contents, but no path.
    if (!drop.files && drop.accept && !drop.kind && IDataObject_QueryGetData(data, &items) == S_OK) drop_arrived(DROP_NOT_FILES);
    *effect = drop_effect(*effect);
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE target_over(IDropTarget *self, DWORD keys, POINTL at, DWORD *effect) {
    (void)self; (void)keys; (void)at;
    *effect = drop_effect(*effect);
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE target_leave(IDropTarget *self) { (void)self; return S_OK; }
static HRESULT STDMETHODCALLTYPE target_drop(IDropTarget *self, IDataObject *data, DWORD keys, POINTL at, DWORD *effect) {
    (void)self; (void)keys; (void)at;
    *effect = drop_effect(*effect);
    if (*effect == DROPEFFECT_NONE) return S_OK;
    FORMATETC files = { CF_HDROP, NULL, DVASPECT_CONTENT, -1, TYMED_HGLOBAL };
    STGMEDIUM medium;
    bool good = false;
    if (IDataObject_GetData(data, &files, &medium) == S_OK) {
        good = medium.tymed == TYMED_HGLOBAL && read_paths(medium.hGlobal);
        ReleaseStgMedium(&medium);
    }
    if (!good) *effect = DROPEFFECT_NONE;
    drop_arrived(good ? DROP_FILES : DROP_UNREADABLE);
    return S_OK;
}
static IDropTargetVtbl target_table = { target_query, target_count, target_count, target_enter, target_over, target_leave, target_drop };
static IDropTarget target = { &target_table };

// Called for each main window. Windows forgets the registration when the window is destroyed.
uint32_t bloorar_drop_open(uint64_t window) {
    static bool ready;
    if (!ready) {
        HRESULT hr = OleInitialize(NULL);
        if (FAILED(hr)) return (uint32_t)hr;
        ready = true;
    }
    drop.window = (HWND)(uintptr_t)window;
    return (uint32_t)RegisterDragDrop(drop.window, &target);
}
void bloorar_drop_accept(uint32_t on) { drop.accept = on != 0; }

// What arrived since the last call. The paths of DROP_FILES wait for bloorar_drop_take.
uint32_t bloorar_drop_next(void) {
    uint32_t kind = drop.kind;
    if (kind != DROP_FILES) drop.kind = 0;
    return kind;
}
uint64_t bloorar_drop_units(void) { return drop.units; }
void bloorar_drop_take(uint16_t *out, uint64_t units) {
    if (units == drop.units) memcpy(out, drop.paths, units * 2);
    free(drop.paths);
    drop.paths = NULL;
    drop.units = 0;
    drop.kind = 0;
}

// ---- Dragging out of BlooRAR --------------------------------------------------------------------

typedef struct {
    IDataObject data;
    LONG count;
    size_t bytes;
    wchar_t paths[];
} Parcel;

static Parcel *current;        // the parcel of the drag under way

static HGLOBAL block(const void *bytes, size_t size, size_t before) {
    HGLOBAL memory = GlobalAlloc(GHND, before + size);
    char *at = memory ? GlobalLock(memory) : NULL;
    if (!at) { if (memory) GlobalFree(memory); return NULL; }
    memcpy(at + before, bytes, size);
    if (before) *(DROPFILES *)at = (DROPFILES){ .pFiles = sizeof(DROPFILES), .fWide = TRUE };
    GlobalUnlock(memory);
    return memory;
}

static HRESULT STDMETHODCALLTYPE parcel_query(IDataObject *self, REFIID id, void **out) {
    bool known = IsEqualIID(id, &IID_IUnknown) || IsEqualIID(id, &IID_IDataObject);
    *out = known ? self : NULL;
    if (known) IDataObject_AddRef(self);
    return known ? S_OK : E_NOINTERFACE;
}
static ULONG STDMETHODCALLTYPE parcel_add(IDataObject *self) { return (ULONG)InterlockedIncrement(&((Parcel *)self)->count); }
static ULONG STDMETHODCALLTYPE parcel_release(IDataObject *self) {
    LONG left = InterlockedDecrement(&((Parcel *)self)->count);
    if (left == 0) free(self);
    return (ULONG)left;
}
static HRESULT STDMETHODCALLTYPE parcel_has(IDataObject *self, FORMATETC *f) {
    (void)self;
    if (f->cfFormat != CF_HDROP && f->cfFormat != format_of(CFSTR_PREFERREDDROPEFFECT)) return DV_E_FORMATETC;
    return f->tymed & TYMED_HGLOBAL ? S_OK : DV_E_TYMED;
}
static HRESULT STDMETHODCALLTYPE parcel_get(IDataObject *self, FORMATETC *f, STGMEDIUM *out) {
    HRESULT hr = parcel_has(self, f);
    if (hr != S_OK) return hr;
    Parcel *p = (Parcel *)self;
    HGLOBAL memory;
    if (f->cfFormat == CF_HDROP) {
        // Explorer asks while the pointer is still moving. Until the files are complete and
        // checked there is nothing to give, and afterwards they are gone.
        if (p != current || drag.phase != PHASE_READY) return E_FAIL;
        memory = block(p->paths, p->bytes, sizeof(DROPFILES));
    } else {
        DWORD copy = DROPEFFECT_COPY;
        memory = block(&copy, sizeof copy, 0);
    }
    if (!memory) return E_OUTOFMEMORY;
    *out = (STGMEDIUM){ .tymed = TYMED_HGLOBAL, .hGlobal = memory };
    if (f->cfFormat == CF_HDROP) drag.delivered = true;
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE parcel_get_here(IDataObject *self, FORMATETC *f, STGMEDIUM *m) { (void)self; (void)f; (void)m; return E_NOTIMPL; }
static HRESULT STDMETHODCALLTYPE parcel_same(IDataObject *self, FORMATETC *in, FORMATETC *out) {
    (void)self; (void)in;
    out->ptd = NULL;
    return DATA_S_SAMEFORMATETC;
}
// Explorer describes what a drop would do. A folder reads "Copy to %1" with its name. A program or
// a shortcut to one reads "Open with" and has no name: it would get paths that are about to vanish.
static HRESULT STDMETHODCALLTYPE parcel_set(IDataObject *self, FORMATETC *f, STGMEDIUM *m, BOOL release) {
    if (f->cfFormat != format_of(CFSTR_DROPDESCRIPTION)) return E_NOTIMPL;
    if (m->tymed != TYMED_HGLOBAL || GlobalSize(m->hGlobal) < sizeof(DROPDESCRIPTION)) return DV_E_TYMED;
    const DROPDESCRIPTION *told = GlobalLock(m->hGlobal);
    if (!told) return E_OUTOFMEMORY;
    if ((Parcel *)self == current) {
        DROPDESCRIPTION d = *told;
        d.szMessage[ARRAYSIZE(d.szMessage) - 1] = 0;
        drag.folder = d.type == DROPIMAGE_COPY && wcsstr(d.szMessage, L"%1") && d.szInsert[0];
    }
    GlobalUnlock(m->hGlobal);
    if (release) ReleaseStgMedium(m);
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE parcel_list(IDataObject *self, DWORD way, IEnumFORMATETC **out) {
    (void)self;
    FORMATETC f[] = { { CF_HDROP, NULL, DVASPECT_CONTENT, -1, TYMED_HGLOBAL },
        { format_of(CFSTR_PREFERREDDROPEFFECT), NULL, DVASPECT_CONTENT, -1, TYMED_HGLOBAL } };
    return way == DATADIR_GET ? SHCreateStdEnumFmtEtc(ARRAYSIZE(f), f, out) : E_NOTIMPL;
}
static HRESULT STDMETHODCALLTYPE parcel_advise(IDataObject *self, FORMATETC *f, DWORD a, IAdviseSink *s, DWORD *c) { (void)self; (void)f; (void)a; (void)s; (void)c; return OLE_E_ADVISENOTSUPPORTED; }
static HRESULT STDMETHODCALLTYPE parcel_unadvise(IDataObject *self, DWORD c) { (void)self; (void)c; return OLE_E_ADVISENOTSUPPORTED; }
static HRESULT STDMETHODCALLTYPE parcel_advises(IDataObject *self, IEnumSTATDATA **out) { (void)self; (void)out; return OLE_E_ADVISENOTSUPPORTED; }
// No IDataObjectAsyncCapability on purpose: without it the target must be done with the files when
// its Drop returns, and only then does BlooRAR remove them.
static IDataObjectVtbl parcel_table = { parcel_query, parcel_add, parcel_release, parcel_get, parcel_get_here, parcel_has,
    parcel_same, parcel_set, parcel_list, parcel_advise, parcel_unadvise, parcel_advises };

// Whether the window under the pointer belongs to Windows Explorer.
static bool over_explorer(void) {
    static DWORD last;
    static bool answer;
    POINT at = { 0 };
    DWORD pid = 0;
    GetCursorPos(&at);
    GetWindowThreadProcessId(WindowFromPoint(at), &pid);
    if (pid == last) return answer;
    wchar_t name[MAX_PATH], shell[MAX_PATH + 16];
    DWORD size = ARRAYSIZE(name);
    HANDLE process = pid ? OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid) : NULL;
    bool known = process && QueryFullProcessImageNameW(process, 0, name, &size);
    if (process) CloseHandle(process);
    UINT n = GetWindowsDirectoryW(shell, MAX_PATH);
    if (!known || !n || n >= MAX_PATH) return false;
    lstrcatW(shell, L"\\explorer.exe");
    last = pid;
    answer = CompareStringOrdinal(name, -1, shell, -1, TRUE) == CSTR_EQUAL;
    return answer;
}

static INT_PTR CALLBACK progress_proc(HWND dialog, UINT message, WPARAM a, LPARAM b) {
    (void)b;
    if (message == WM_INITDIALOG) {
        SetTimer(dialog, 1, 100, NULL);
        SendMessageW(dialog, WM_TIMER, 1, 0);
        return TRUE;
    }
    if (message == WM_TIMER) {
        if (WaitForSingleObject(drag.answered, 0) == WAIT_OBJECT_0) { EndDialog(dialog, 1); return TRUE; }
        LONG share = drag.share;
        if (IsWindowVisible(dialog) != (share >= 0)) ShowWindow(dialog, share >= 0 ? SW_SHOW : SW_HIDE);
        wchar_t text[256];
        wsprintfW(text, L"%.200s  %d%%", drag.label, share < 0 ? 0 : (int)share);
        SetDlgItemTextW(dialog, 101, text);
        return TRUE;
    }
    // The dialog stays until the job has stopped and cleaned up after itself.
    if (message == WM_COMMAND && LOWORD(a) == IDCANCEL) {
        InterlockedExchange(&drag.cancelled, 1);
        EnableWindow(GetDlgItem(dialog, IDCANCEL), FALSE);
        return TRUE;
    }
    return FALSE;
}

// The button is up over a folder, and the target does not know yet. Has the files prepared first.
static bool prepare(void) {
    InterlockedExchange(&drag.phase, PHASE_RELEASED);
    // A quick job needs no dialog.
    if (WaitForSingleObject(drag.answered, 400) != WAIT_OBJECT_0 &&
        DialogBoxIndirectParamW(GetModuleHandleW(NULL), drag.dialog, drag.owner, progress_proc, 0) <= 0) {
        InterlockedExchange(&drag.cancelled, 1);
        WaitForSingleObject(drag.answered, INFINITE);
    }
    return drag.ok != 0 && drag.cancelled == 0;
}

static HRESULT STDMETHODCALLTYPE source_query(IDropSource *self, REFIID id, void **out) {
    bool known = IsEqualIID(id, &IID_IUnknown) || IsEqualIID(id, &IID_IDropSource);
    *out = known ? self : NULL;
    return known ? S_OK : E_NOINTERFACE;
}
static ULONG STDMETHODCALLTYPE source_count(IDropSource *self) { (void)self; return 1; }
static HRESULT STDMETHODCALLTYPE source_continue(IDropSource *self, BOOL escape, DWORD keys) {
    (void)self;
    if (escape || keys & MK_RBUTTON) return DRAGDROP_S_CANCEL;
    if (keys & MK_LBUTTON) return S_OK;
    if (!(drag.effect & DROPEFFECT_COPY)) return DRAGDROP_S_CANCEL;
    if (!drag.folder || !over_explorer()) { drag.end = END_REFUSED; return DRAGDROP_S_CANCEL; }
    if (!prepare()) { drag.end = END_NOT_PREPARED; return DRAGDROP_S_CANCEL; }
    InterlockedExchange(&drag.phase, PHASE_READY);
    return DRAGDROP_S_DROP;
}
static HRESULT STDMETHODCALLTYPE source_feedback(IDropSource *self, DWORD effect) {
    (void)self;
    drag.effect = effect;
    if (!(effect & DROPEFFECT_COPY) || (drag.folder && over_explorer())) return DRAGDROP_S_USEDEFAULTCURSORS;
    SetCursor(LoadCursorW(NULL, IDC_NO));
    return S_OK;
}
static IDropSourceVtbl source_table = { source_query, source_count, source_count, source_continue, source_feedback };
static IDropSource source = { &source_table };

// Before starting the task that waits for the release, so that it does not take a drag that has not
// begun for one that is over.
void bloorar_drag_begin(void) { InterlockedExchange(&drag.phase, PHASE_OVER_TARGET); }

// Runs one drag until the target is done. `paths` ends each path in a zero and names files that
// exist only after bloorar_drag_answer(1). `dialog` is a DLGTEMPLATE whose item 101 shows the progress.
uint32_t bloorar_drag_run(uint64_t window, const uint16_t *paths, uint64_t units, const uint16_t *dialog, uint64_t dialog_units, const uint16_t *label) {
    size_t bytes = (size_t)(units + 1) * 2;
    Parcel *p = calloc(1, sizeof *p + bytes);
    DLGTEMPLATE *copy = malloc((size_t)dialog_units * 2);
    HANDLE answered = CreateEventW(NULL, TRUE, FALSE, NULL);
    uint32_t end = END_FAILED;
    if (p) {
        p->data.lpVtbl = &parcel_table;
        p->count = 1;
    }
    if (p && copy && answered) {
        p->bytes = bytes;
        memcpy(p->paths, paths, (size_t)units * 2);
        memcpy(copy, dialog, (size_t)dialog_units * 2);
        current = p;
        drag.cancelled = drag.share = drag.ok = 0;
        drag.answered = answered;
        drag.owner = (HWND)(uintptr_t)window;
        drag.dialog = copy;
        drag.label = label;
        drag.effect = 0;
        drag.folder = false;
        drag.delivered = false;
        drag.end = END_CANCELLED;
        DWORD effect = 0;
        HRESULT hr = DoDragDrop(&p->data, &source, DROPEFFECT_COPY, &effect);
        end = drag.delivered ? END_HANDED
            : hr == DRAGDROP_S_CANCEL ? (uint32_t)drag.end : END_FAILED;
        current = NULL;
        // The drag took the button release that the UI host is still waiting for.
        PostMessageW(drag.owner, WM_LBUTTONUP, 0, MAKELPARAM(-1, -1));
    }
    InterlockedExchange(&drag.phase, PHASE_IDLE);
    if (p) IDataObject_Release(&p->data);
    free(copy);
    if (answered) CloseHandle(answered);
    return end;
}

uint32_t bloorar_drag_phase(void) { return (uint32_t)drag.phase; }
void bloorar_drag_pause(void) { Sleep(15); }

// Shows the progress and says whether the person cancelled.
uint32_t bloorar_drag_share(int32_t percent) {
    InterlockedExchange(&drag.share, percent);
    return (uint32_t)drag.cancelled;
}

void bloorar_drag_answer(uint32_t ok) {
    InterlockedExchange(&drag.ok, (LONG)ok);
    SetEvent(drag.answered);
}
