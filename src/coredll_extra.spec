@dll COREDLL.dll
void InitializeCriticalSection(void *cs);
void EnterCriticalSection(void *cs);
void LeaveCriticalSection(void *cs);
void *VirtualAllocEx(HANDLE process, void *at, DWORD bytes, DWORD type, DWORD protect);
BOOL FlushInstructionCache(HANDLE process, const void *at, DWORD bytes);
