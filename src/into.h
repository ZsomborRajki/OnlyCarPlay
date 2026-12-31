#pragma once
#include "types.h"

extern u32 into_at;

int into_ready(u32 now);
u32 into_room(u32 bytes);
void into_gone(void);
