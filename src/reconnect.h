#pragma once
#include "types.h"

enum { RECONNECT_FAILED = 1, RECONNECT_AWAITS, RECONNECT_ACTS };

extern volatile int reconnect_runs;

void reconnect_init(void);
int reconnect_due(u32 now);
void reconnect_poll(u32 now);
void reconnect_full(void);
void reconnect_gone(void);
