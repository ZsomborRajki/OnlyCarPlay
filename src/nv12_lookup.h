#pragma once
#include "types.h"

typedef struct {
  u16 offset;
  u8 indices[16];
} nv12_lookup;

static inline int nv12_build_lookups(nv12_lookup *luma, nv12_lookup *chroma, const u16 *map_y, const u16 *map_uv, int width, int count)
{
  if (width < 24 || (width & 1) || count % 16) return 0;
  for (int x = 0; x < count; x += 16, luma++, chroma++) {
    int base = 2 * map_uv[x / 2];
    if (base > width - 24) base = width - 24;
    luma->offset = chroma->offset = (u16)base;
    for (int j = 0; j < 16; j++) {
      int y = map_y[x + j] - base;
      int uv = 2 * map_uv[(x + j) / 2] + (j & 1) - base;
      if ((unsigned)y >= 24 || (unsigned)uv >= 24) return 0;
      luma->indices[j] = (u8)y;
      chroma->indices[j] = (u8)uv;
    }
  }
  return 1;
}
