#pragma once
#include "types.h"

#define LOG(...) ((void)0)
#define LOGE(...) ((void)0)

#ifdef __cplusplus
extern "C" {
#endif

enum { INTO_CLOSED = -2, INTO_OTHER };

extern u32 into_at;
extern int into_has_map;

int into_ready(u32 now);
u32 into_room(u32 bytes);
void into_gone(void);

#ifdef __cplusplus
}
#endif
