#pragma once
#include "app.h"
#include "decoder.h"
#include "inside.h"

enum { MAP_LATE = -2, MAP_LOST, MAP_EMPTY, MAP_PICTURE, MAP_BEHIND };

int map_init(void);

void map_poll(u32 now);
void map_gone(void);
void map_end(void);

extern volatile u32 map_stream;
void map_allow(int display);
int map_open(void);
int map_next(soft_picture *frame);
void map_close(void);
