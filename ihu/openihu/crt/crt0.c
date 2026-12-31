/* OpenIHU SDK - tiny C runtime for WinCE7 ARM apps on the Volvo SPA IHU.
 * Provides the process entry point and the few routines the compiler may emit
 * calls to. No Microsoft CRT is linked. by X119 / OpenIHU. */
#include <arm_neon.h>
#include <ihu/ihu.h>

int ihu_main(void);

/* the CE loader calls this with (hInstance, hPrev, cmdline, show); we ignore them */
int WinMainCRTStartup(HINSTANCE inst, HINSTANCE prev, LPWSTR cmd, int show)
{
  (void)prev; (void)show;
  ihu_instance = inst;
  ihu_cmdline = cmd;
  return ihu_main();
}

HINSTANCE ihu_instance;
LPWSTR ihu_cmdline;

void *memset(void *d, int c, size_t n)
{
  BYTE *p = d;
  if (n < 8) { while (n--) *p++ = (BYTE)c; return d; }
  uint8x8_t v = vdup_n_u8((BYTE)c);
  for (; n > 8; n -= 8, p += 8) vst1_u8(p, v);
  vst1_u8(p + n - 8, v);
  return d;
}
void *memcpy(void *d, const void *s, size_t n)
{
  BYTE *p = d; const BYTE *q = s;
  if (n < 8) { while (n--) *p++ = *q++; return d; }
  for (; n > 8; n -= 8, p += 8, q += 8) vst1_u8(p, vld1_u8(q));
  vst1_u8(p + n - 8, vld1_u8(q + n - 8));
  return d;
}
void *memmove(void *d, const void *s, size_t n)
{
  BYTE *p = d; const BYTE *q = s;
  if (p < q) while (n--) *p++ = *q++;
  else { p += n; q += n; while (n--) *--p = *--q; }
  return d;
}
int memcmp(const void *a, const void *b, size_t n)
{
  const BYTE *p = a, *q = b;
  for (; n; n--, p++, q++) if (*p != *q) return *p - *q;
  return 0;
}
size_t strlen(const char *s) { size_t n = 0; while (s[n]) n++; return n; }
size_t ihu_wcslen(const wchar_t *s) { size_t n = 0; while (s[n]) n++; return n; }
