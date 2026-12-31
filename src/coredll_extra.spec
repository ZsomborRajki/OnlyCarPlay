@dll COREDLL.dll
void InitializeCriticalSection(void *cs);
void EnterCriticalSection(void *cs);
void LeaveCriticalSection(void *cs);
void *VirtualAllocEx(HANDLE process, void *at, DWORD bytes, DWORD type, DWORD protect);
BOOL FlushInstructionCache(HANDLE process, const void *at, DWORD bytes);
DWORD VirtualQuery(const void *at, void *info, DWORD bytes);
BOOL DeviceIoControl(HANDLE device, DWORD code, void *in, DWORD in_bytes, void *out, DWORD out_bytes, DWORD *got, void *overlapped);
