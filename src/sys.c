#include "app.h"

wchar_t g_base_dir[260];
const wchar_t *g_data_dir;
void *(*sys_copy)(void *, const void *, size_t) = memcpy;

enum { FAULT_MS = 2000 };

static int (*set_prio)(HANDLE, int);
static volatile u32 fault_at;

int sys_faulted(void)
{
  u32 at = fault_at;
  return at && GetTickCount() - at < FAULT_MS;
}

static LONG on_fault(void **info)
{
  static int busy;
  (void)info;
  fault_at = GetTickCount();
  if (__atomic_exchange_n(&busy, 1, __ATOMIC_ACQUIRE)) return 0;
  cluster_emergency_restore();
  dipo_emergency_restore();
  song_emergency_restore();
  __atomic_store_n(&busy, 0, __ATOMIC_RELEASE);
  return 0;
}

void sys_init(void)
{
  HANDLE core = LoadLibraryW(L"coredll.dll");
  void *(*fast)(void *, const void *, size_t) = core ? GetProcAddressW(core, L"memcpy") : 0;
  void *(*add_veh)(DWORD, void *) = core ? GetProcAddressW(core, L"AddVectoredExceptionHandler") : 0;
  if (fast) sys_copy = fast;
  set_prio = core ? GetProcAddressW(core, L"CeSetThreadPriority") : 0;
  if (add_veh) add_veh(1, on_fault);
}

__attribute__((noinline)) void sys_touch_stack(int pages)
{
  char page[3800];
  page[0] = page[3799] = (char)pages;
  __asm__ volatile("" : : "r"(page) : "memory");
  if (pages > 1) sys_touch_stack(pages - 1);
  __asm__ volatile("" : : "r"(page) : "memory");
}

int sys_spawn_thread(DWORD (*fn)(void *), DWORD stack, int prio)
{
  DWORD tid = 0;
  HANDLE th = CreateThread(0, stack, fn, 0, stack ? 0x10000u : 0u, &tid);
  if (!th) return 0;
  if (set_prio) set_prio(th, prio);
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

void *sys_ipi(const char *name)
{
  static u32 room[512];
  static HANDLE ipi;
  if (!ipi) ipi = sys_load_dll("IPILib.dll");
  void *(*instance)(void) = sys_sym(ipi, "?GetInstance@IPI_ExternalInterface@@KAPAV1@XZ");
  void (*make)(void *) = sys_sym(ipi, "??_FIPI_ExternalInterface@@QAAXXZ");
  if (!instance || !make) return 0;
  if (!instance()) make(room);
  return instance() ? sys_sym(ipi, name) : 0;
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
