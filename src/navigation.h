#pragma once
#include "app.h"
#include "decoder.h"

enum { MAP_W = 640, MAP_H = 384, MAP_RATE = 15, MAP_STALE_MS = 1500, MAP_MAX_BYTES = 256 * 1024 };
enum { MAP_LOST = -1, MAP_EMPTY = 0, MAP_PICTURE = 1 };

typedef struct {
  int (*open)(int width, int height, int rate, HANDLE wake);
  int (*read)(u8 *data, u32 capacity, u32 *captured);
  void (*close)(void);
} map_source;

typedef struct {
  soft_picture image;
  u32 captured;
  u64 read_at, decoded_at;
} map_picture;

extern map_source navigation;
int map_open(HANDLE wake);
int map_next(map_picture *frame);
void map_reset(void);
void map_close(void);
