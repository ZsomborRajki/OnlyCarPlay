#include <arm_neon.h>
#include "app.h"

void nv12_row_to_bgra(u32 *dst, const u8 *y, const u8 *uv, int count)
{
  const uint8x8_t black = vdup_n_u8(16);
  const uint8x8_t gain = vdup_n_u8(149);
  const int16x8_t mid = vdupq_n_s16(128);
  uint8x16x4_t out;
  out.val[3] = vdupq_n_u8(255);
  for (; count >= 16; count -= 16, dst += 16, y += 16, uv += 16) {
    const uint8x16_t luma = vld1q_u8(y);
    const uint8x8x2_t chroma = vld2_u8(uv);
    const int16x8_t lo = vreinterpretq_s16_u16(vshrq_n_u16(vmull_u8(vqsub_u8(vget_low_u8(luma), black), gain), 1));
    const int16x8_t hi = vreinterpretq_s16_u16(vshrq_n_u16(vmull_u8(vqsub_u8(vget_high_u8(luma), black), gain), 1));
    const int16x8_t cb = vsubq_s16(vreinterpretq_s16_u16(vmovl_u8(chroma.val[0])), mid);
    const int16x8_t cr = vsubq_s16(vreinterpretq_s16_u16(vmovl_u8(chroma.val[1])), mid);
    const int16x8_t blue = vmulq_n_s16(cb, 129);
    const int16x8_t red = vmulq_n_s16(cr, 102);
    const int16x8_t green = vmlaq_n_s16(vmulq_n_s16(cb, -25), cr, -52);
    const int16x8x2_t bb = vzipq_s16(blue, blue);
    const int16x8x2_t gg = vzipq_s16(green, green);
    const int16x8x2_t rr = vzipq_s16(red, red);
    out.val[0] = vcombine_u8(vqrshrun_n_s16(vqaddq_s16(lo, bb.val[0]), 6), vqrshrun_n_s16(vqaddq_s16(hi, bb.val[1]), 6));
    out.val[1] = vcombine_u8(vqrshrun_n_s16(vqaddq_s16(lo, gg.val[0]), 6), vqrshrun_n_s16(vqaddq_s16(hi, gg.val[1]), 6));
    out.val[2] = vcombine_u8(vqrshrun_n_s16(vqaddq_s16(lo, rr.val[0]), 6), vqrshrun_n_s16(vqaddq_s16(hi, rr.val[1]), 6));
    vst4q_u8((u8 *)dst, out);
  }
}

#if IPLAYVIEW_NEON_SCALE
void nv12_scale_row(u8 *dst, const u8 *src, const nv12_lookup *map, int count)
{
  for (; count >= 16; count -= 16, dst += 16, map++) {
    const u8 *base = src + map->offset;
    const uint8x8x3_t window = {{ vld1_u8(base), vld1_u8(base + 8), vld1_u8(base + 16) }};
    const uint8x8_t lo = vtbl3_u8(window, vld1_u8(map->indices));
    const uint8x8_t hi = vtbl3_u8(window, vld1_u8(map->indices + 8));
    vst1q_u8(dst, vcombine_u8(lo, hi));
  }
}
#endif
