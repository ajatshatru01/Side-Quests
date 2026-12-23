// Let Windows chess GUIs launch the adjacent UCI script by selecting an EXE.
#include <windows.h>
#include <stdio.h>
#include <wchar.h>

int main(void) {
    wchar_t directory[32768];
    DWORD length = GetModuleFileNameW(NULL, directory, 32768);
    if (!length || length >= 32768) return 1;
    wchar_t *slash = wcsrchr(directory, L'\\');
    if (!slash) return 1;
    *slash = L'\0';
    if (!SetCurrentDirectoryW(directory)) return 1;

    const wchar_t *python = L"..\\..\\.venv\\Scripts\\python.exe";
    wchar_t command[] = L"python.exe -B -u uci.py";
    STARTUPINFOW startup = {0};
    PROCESS_INFORMATION child = {0};
    startup.cb = sizeof(startup);
    startup.dwFlags = STARTF_USESTDHANDLES;
    startup.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    startup.hStdOutput = GetStdHandle(STD_OUTPUT_HANDLE);
    startup.hStdError = GetStdHandle(STD_ERROR_HANDLE);
    if (!CreateProcessW(python, command, NULL, NULL, TRUE, 0, NULL, NULL,
                        &startup, &child)) {
        fprintf(stderr, "Cannot start Rohu (Windows error %lu). Check rohu\\.venv.\n",
                GetLastError());
        return 1;
    }
    CloseHandle(child.hThread);
    DWORD status = 1;
    if (WaitForSingleObject(child.hProcess, INFINITE) == WAIT_OBJECT_0)
        GetExitCodeProcess(child.hProcess, &status);
    CloseHandle(child.hProcess);
    return (int)status;
}
