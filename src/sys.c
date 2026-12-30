#include "app.h"

wchar_t g_base_dir[260];
const wchar_t *g_data_dir;
void *(*sys_copy)(void *, const void *, size_t) = memcpy;

static LONG on_fault(void **info)
{
  (void)info;
  cluster_emergency_restore();
  return 0;
}

void sys_init(void)
{
  HANDLE core = LoadLibraryW(L"coredll.dll");
  void *(*fast)(void *, const void *, size_t) = core ? GetProcAddressW(core, L"memcpy") : 0;
  void *(*add_veh)(DWORD, void *) = core ? GetProcAddressW(core, L"AddVectoredExceptionHandler") : 0;
  if (fast) sys_copy = fast;
  if (add_veh) add_veh(1, on_fault);
}

void sys_zero(void *dst, size_t n)
{
  u8 *p = (u8 *)dst;
  while (n && ((size_t)p & 3u)) {
    *p++ = 0;
    n--;
  }
  u32 *w = (u32 *)(void *)p;
  while (n >= 16) {
    w[0] = 0;
    w[1] = 0;
    w[2] = 0;
    w[3] = 0;
    w += 4;
    n -= 16;
  }
  while (n >= 4) {
    *w++ = 0;
    n -= 4;
  }
  p = (u8 *)w;
  while (n--) *p++ = 0;
}

__attribute__((noinline)) void sys_touch_stack(int pages)
{
  char page[3800];
  page[0] = page[3799] = (char)pages;
  __asm__ volatile("" : : "r"(page) : "memory");
  if (pages > 1) sys_touch_stack(pages - 1);
  __asm__ volatile("" : : "r"(page) : "memory");
}

int sys_spawn_thread(DWORD (*fn)(void *), void *arg, DWORD stack, int prio)
{
  DWORD tid = 0;
  HANDLE th = CreateThread(0, stack, fn, arg, stack ? 0x10000u : 0u, &tid);
  if (!th) return 0;
  static int (*set_prio)(HANDLE, int);
  if (!set_prio) {
    HANDLE core = LoadLibraryW(L"coredll.dll");
    if (core) set_prio = GetProcAddressW(core, L"CeSetThreadPriority");
  }
  if (prio != 251 && set_prio) set_prio(th, prio);
  CloseHandle(th);
  return 1;
}

HANDLE sys_load_dll(const char *name)
{
  wchar_t w[80];
  int i = 0;
  for (; name[i] && i < 79; i++) w[i] = (wchar_t)name[i];
  w[i] = 0;
  return LoadLibraryW(w);
}

void *sys_sym(HANDLE dll, const char *name)
{
  wchar_t w[220];
  int i = 0;
  if (!dll) return 0;
  for (; name[i] && i < 219; i++) w[i] = (wchar_t)name[i];
  w[i] = 0;
  return GetProcAddressW(dll, w);
}

int sys_write_file(const wchar_t *path, const void *data, DWORD n)
{
  DWORD put = 0;
  HANDLE h = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL | 0x80000000u, 0);
  if (h == INVALID_HANDLE_VALUE) return 0;
  int ok = WriteFile(h, data, n, &put, 0) && put == n;
  ok = FlushFileBuffers(h) && ok;
  CloseHandle(h);
  return ok;
}

#if IPLAYVIEW_DIAG || IPLAYVIEW_GRAPHICS_DIAG
static int export_status;

int report_status(void)
{
  return __atomic_load_n(&export_status, __ATOMIC_ACQUIRE);
}

static int usb_mount(const wchar_t *name)
{
  if (name[0] != L'U' || name[1] != L'H' || !name[2]) return 0;
  for (int i = 2; name[i]; i++) {
    if (name[i] < L'0' || name[i] > L'9') return 0;
  }
  return 1;
}

static int save_report(void)
{
  const char *data;
  u32 size = report_snapshot(&data);
  if (!size) return REPORT_NOT_READY;
#if IPLAYVIEW_DIAG
  const wchar_t *name = L"performance";
#else
  const wchar_t *name = L"graphics";
#endif
  wchar_t path[320];
  WIN32_FIND_DATAW fd;
  int result = REPORT_NO_DRIVE;
  HANDLE search = FindFirstFileW(L"\\UH*", &fd);
  if (search != INVALID_HANDLE_VALUE) {
    do {
      if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || !usb_mount(fd.cFileName)) continue;
      wsprintfW(path, L"\\%s\\iPlayView-%s.txt", fd.cFileName, name);
      result = sys_write_file(path, data, size) ? REPORT_SAVED : REPORT_FAILED;
      if (result == REPORT_SAVED) break;
    } while (FindNextFileW(search, &fd));
    FindClose(search);
  }
  return result;
}

static DWORD export_worker(void *unused)
{
  (void)unused;
  __atomic_store_n(&export_status, save_report(), __ATOMIC_RELEASE);
  return 0;
}

void report_export(void)
{
  if (__atomic_exchange_n(&export_status, REPORT_BUSY, __ATOMIC_ACQ_REL) == REPORT_BUSY) return;
  if (!sys_spawn_thread(export_worker, 0, 64 * 1024, 253))
    __atomic_store_n(&export_status, REPORT_FAILED, __ATOMIC_RELEASE);
}
#endif
