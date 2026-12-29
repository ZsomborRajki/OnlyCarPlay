#include "../src/app.h"

/* Run a whole frame in one emulator call. Pitch zero models render_nv12
   reusing the same staged input and output buffers, excluding copies. */
void convert_frame(u32 *dst, const u8 *y0, const u8 *y1, const u8 *uv, int pitch)
{
  for (int r = 0; r < 480; r += 2) {
    nv12_two_rows_to_bgra(dst, dst + 640, y0, y1, uv, 640);
    if (pitch) {
      y0 += pitch * 2;
      y1 += pitch * 2;
      uv += pitch;
      dst += 640 * 2;
    }
  }
}
