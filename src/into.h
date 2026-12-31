#pragma once
#include "types.h"

typedef struct { u32 at, words; } into_code;

extern u32 into_at;

int into_ready(u32 now);
int into_same(u32 from, const into_code *code, u32 parts, u32 is);
u32 into_room(u32 bytes);
void into_gone(void);
