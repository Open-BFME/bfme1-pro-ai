#define _WIN32_WINNT 0x0A00
#define COBJMACROS
#include <windows.h>
#include <shlobj.h>
#include <strsafe.h>

static const WCHAR *names[] = {
#include "files.h"
};
static const WCHAR *folders[] = {L"",         // parents first
#include "folders.h"
};
static HANDLE locks[ARRAYSIZE(names)], dirs[ARRAYSIZE(folders)];
static WCHAR root[MAX_PATH], path[MAX_PATH];
static unsigned created, made;

static BOOL ordinary_user(void) {
    HANDLE token;
    TOKEN_ELEVATION elevation;
    DWORD size;
    if (!OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &token)) return FALSE;
    BOOL ok = GetTokenInformation(token, TokenElevation, &elevation, sizeof elevation, &size);
    CloseHandle(token);
    return ok && !elevation.TokenIsElevated;
}

static BOOL stage(void) {
    GUID id;
    WCHAR local[MAX_PATH], guid[40];
    if (FAILED(SHGetFolderPathW(NULL, CSIDL_LOCAL_APPDATA, NULL, 0, local)) ||
        FAILED(CoCreateGuid(&id)) || !StringFromGUID2(&id, guid, ARRAYSIZE(guid))) return FALSE;
    if (local[1] != L':' || local[2] != L'\\') return FALSE;
    for (WCHAR *p = local + 3; ; ++p) {
        if (*p && *p != L'\\') continue;
        WCHAR separator = *p;
        *p = 0;
        DWORD attributes = GetFileAttributesW(local);
        *p = separator;
        if (attributes & FILE_ATTRIBUTE_REPARSE_POINT) return FALSE;
        if (!separator) break;
    }
    if (!SetEnvironmentVariableW(L"LOCALAPPDATA", local) ||
        FAILED(StringCchPrintfW(root, MAX_PATH, L"%ls\\ProAI-%ls", local, guid))) return FALSE;
    for (unsigned i = 0; i < ARRAYSIZE(folders); ++i) {
        if (FAILED(StringCchPrintfW(path, MAX_PATH, L"%ls%ls", root, folders[i])) ||
            !CreateDirectoryW(path, NULL)) return FALSE;
        ++made;
        // Keep the private directories in place until all child handles have closed.
        dirs[i] = CreateFileW(path, FILE_READ_ATTRIBUTES, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL,
                              OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT, NULL);
        if (dirs[i] == INVALID_HANDLE_VALUE || GetFileAttributesW(path) & FILE_ATTRIBUTE_REPARSE_POINT) return FALSE;
    }
    for (unsigned i = 0; i < ARRAYSIZE(names); ++i) {
        HRSRC res = FindResourceW(NULL, MAKEINTRESOURCEW(100 + i), RT_RCDATA);
        if (!res || FAILED(StringCchPrintfW(path, MAX_PATH, L"%ls\\%ls", root, names[i]))) return FALSE;
        const void *bytes = LockResource(LoadResource(NULL, res));
        DWORD size = SizeofResource(NULL, res), written;
        if (!bytes || !size) return FALSE;
        HANDLE out = CreateFileW(path, GENERIC_WRITE, 0, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
        if (out == INVALID_HANDLE_VALUE) return FALSE;
        ++created;
        BOOL ok = WriteFile(out, bytes, size, &written, NULL);
        CloseHandle(out);
        if (!ok || written != size) return FALSE;
        // Recheck bytes under a read-only lock held for the whole Python session.
        HANDLE file = locks[i] = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                                             FILE_FLAG_OPEN_REPARSE_POINT, NULL);
        if (file == INVALID_HANDLE_VALUE || GetFileSize(file, NULL) != size) return FALSE;
        HANDLE mapping = CreateFileMappingW(file, NULL, PAGE_READONLY, 0, 0, NULL);
        if (!mapping) return FALSE;
        void *view = MapViewOfFile(mapping, FILE_MAP_READ, 0, 0, 0);
        ok = view && !memcmp(view, bytes, size);
        if (view) UnmapViewOfFile(view);
        CloseHandle(mapping);
        if (!ok) return FALSE;
    }
    return TRUE;
}

static WCHAR shortcut[MAX_PATH];
static HANDLE link_lock;

// The link re-enters this helper, so a copied shortcut cannot bypass OFF or file checks.
static BOOL make_link(const WCHAR *helper) {
    IShellLinkW *link = NULL;
    IPersistFile *file = NULL;
    if (FAILED(StringCchPrintfW(shortcut, MAX_PATH, L"%ls\\template.lnk", root)) ||
        FAILED(CoInitializeEx(NULL, COINIT_APARTMENTTHREADED))) return FALSE;
    HRESULT hr = CoCreateInstance(&CLSID_ShellLink, NULL, CLSCTX_INPROC_SERVER,
                                  &IID_IShellLinkW, (void **)&link);
    if (SUCCEEDED(hr)) hr = IShellLinkW_SetPath(link, helper);
    if (SUCCEEDED(hr)) hr = IShellLinkW_SetArguments(link, L"--play-pro-ai");
    if (SUCCEEDED(hr)) hr = IShellLinkW_QueryInterface(link, &IID_IPersistFile, (void **)&file);
    if (SUCCEEDED(hr)) hr = IPersistFile_Save(file, shortcut, TRUE);
    if (file) IPersistFile_Release(file);
    if (link) IShellLinkW_Release(link);
    CoUninitialize();
    if (FAILED(hr)) {
        SetLastError(hr);
        return FALSE;
    }
    link_lock = CreateFileW(shortcut, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                            FILE_FLAG_OPEN_REPARSE_POINT, NULL);
    return link_lock != INVALID_HANDLE_VALUE;
}

static BOOL run(BOOL play) {
    WCHAR helper[MAX_PATH], command[MAX_PATH + 128];
    DWORD length = GetModuleFileNameW(NULL, helper, MAX_PATH);
    if (!length || length >= MAX_PATH || (!play && !make_link(helper))) return FALSE;
    if (FAILED(StringCchPrintfW(command, ARRAYSIZE(command),
            L"pythonw.exe -I -B -X utf8 windows_ui.py \"%ls\"%ls", helper, play ? L" --play-pro-ai" : L""))) return FALSE;
    STARTUPINFOW startup = { .cb = sizeof startup };
    PROCESS_INFORMATION process;
    if (FAILED(StringCchPrintfW(path, MAX_PATH, L"%ls\\pythonw.exe", root)) ||
        !CreateProcessW(path, command, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, root, &startup, &process)) return FALSE;
    CloseHandle(process.hThread);
    DWORD code;
    BOOL ok = WaitForSingleObject(process.hProcess, INFINITE) == WAIT_OBJECT_0 &&
              GetExitCodeProcess(process.hProcess, &code);
    CloseHandle(process.hProcess);
    if (!ok) return FALSE;
    if (code) SetLastError(code);
    return code == 0;
}

static BOOL cleanup(void) {
    BOOL ok = TRUE;
    if (link_lock) {
        if (link_lock != INVALID_HANDLE_VALUE) CloseHandle(link_lock);
        if (!DeleteFileW(shortcut)) ok = FALSE;
    }
    while (created) {
        unsigned i = --created;
        if (locks[i] && locks[i] != INVALID_HANDLE_VALUE) CloseHandle(locks[i]);
        StringCchPrintfW(path, MAX_PATH, L"%ls\\%ls", root, names[i]);
        if (!DeleteFileW(path)) ok = FALSE;
    }
    while (made) {
        unsigned i = --made;
        if (dirs[i] && dirs[i] != INVALID_HANDLE_VALUE) CloseHandle(dirs[i]);
        StringCchPrintfW(path, MAX_PATH, L"%ls%ls", root, folders[i]);
        if (!RemoveDirectoryW(path)) ok = FALSE;
    }
    return ok;
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE prev, PWSTR args, int show) {
    (void)instance; (void)prev; (void)show;
    const WCHAR *error = NULL;
    if (!SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32) || !SetDllDirectoryW(L""))
        error = L"Cannot secure the Windows DLL search path.";
    else if (!ordinary_user()) error = L"Run Pro AI as a normal user, not as administrator.";
    else if (*args && wcscmp(args, L"--play-pro-ai")) error = L"Unknown Pro AI Launcher option.";
    else if (!stage()) error = L"Cannot prepare the private runtime in Local AppData.";
    else if (!run(*args != 0)) error = L"Pro AI Launcher could not run. Check the download and try again.";
    DWORD code = GetLastError();
    if (!cleanup() && !error) {
        error = L"Could not clean up the private runtime.";
        code = GetLastError();
    }
    if (!error) return 0;
    WCHAR message[600];
    StringCchPrintfW(message, ARRAYSIZE(message), L"%ls\n%ls\nError code: %lu", error, root, code);
    MessageBoxW(NULL, message, L"BFME 1 Pro AI Launcher", MB_ICONERROR);
    return 1;
}
