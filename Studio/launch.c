#define UNICODE
#include <wchar.h>
#include <windows.h>
int WINAPI WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR args, int show) {
  wchar_t dir[1024], py[1200], cmd[2600];
  DWORD n = GetModuleFileNameW(NULL, dir, 1024);
  if (!n || n >= 1024)
    return 1;
  wchar_t *last = wcsrchr(dir, L'\\');
  if (!last)
    return 1;
  *last = 0;
  swprintf(py, 1200, L"%ls\\runtime\\pythonw.exe", dir);
  swprintf(cmd, 2600, L"\"%ls\" -B -X utf8 \"%ls\\boot.py\"", py, dir);
  STARTUPINFOW si = {sizeof(si)};
  PROCESS_INFORMATION proc = {0};
  if (!CreateProcessW(py, cmd, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, dir,
                      &si, &proc)) {
    MessageBoxW(
        NULL,
        L"Program dosyaları bulunamadı. Denge AI Studio'yu yeniden kurun.",
        L"Denge AI Studio", MB_ICONERROR);
    return 1;
  }
  CloseHandle(proc.hThread);
  CloseHandle(proc.hProcess);
  return 0;
}
