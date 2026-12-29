#include <assert.h>
#include "../src/nv12_lookup.h"

static void check_width(int width)
{
  enum { count = 640, groups = count / 16 };
  u16 map_y[count], map_uv[count / 2];
  nv12_lookup y[groups], uv[groups];
  for (int x = 0; x < count; x++) map_y[x] = x * width / count;
  for (int x = 0; x < count / 2; x++) map_uv[x] = x * width / count;
  assert(nv12_build_lookups(y, uv, map_y, map_uv, width, count));
  for (int i = 0; i < groups; i++) {
    assert(y[i].offset + 24 <= width);
    assert(uv[i].offset + 24 <= width);
    for (int j = 0; j < 16; j++) {
      int x = 16 * i + j;
      assert(y[i].indices[j] < 24);
      assert(uv[i].indices[j] < 24);
      assert(y[i].offset + y[i].indices[j] == map_y[x]);
      assert(uv[i].offset + uv[i].indices[j] == 2 * map_uv[x / 2] + x % 2);
    }
  }
  assert(y[groups - 1].offset == width - 24);
  assert(uv[groups - 1].offset == width - 24);
}

int main(void)
{
  check_width(748);
  check_width(704);
  return 0;
}
