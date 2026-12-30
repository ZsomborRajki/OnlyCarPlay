#include "navigation.h"
#include "h264.h"

map_source navigation;

static u8 *packet;
static int decoding;

int map_open(HANDLE wake)
{
  if (!navigation.open(MAP_W, MAP_H, MAP_RATE, wake)) return 0;
  packet = ihu_alloc(MAP_MAX_BYTES + SOFT_PADDING);
  if (packet) return 1;
  navigation.close();
  diag_fail_map();
  return 0;
}

void map_reset(void)
{
  if (decoding) soft_close();
  decoding = 0;
}

void map_close(void)
{
  map_reset();
  if (!packet) return;
  navigation.close();
  ihu_free(packet);
  packet = 0;
}

int map_next(map_picture *frame)
{
  u32 captured = 0;
  int n = navigation.read(packet, MAP_MAX_BYTES, &captured);
  if (!n) return MAP_EMPTY;
  if (n < 0 || n > MAP_MAX_BYTES || GetTickCount() - captured >= MAP_STALE_MS) return MAP_LOST;
  frame->captured = captured;
  frame->read_at = diag_now();
  h264_frame info;
  h264_parse_annexb(&info, packet, (u32)n);
  if (!info.valid || !info.has_vcl) return MAP_LOST;
  if (info.sps) {
    h264_sps s;
    if (info.multiple_sps || !h264_parse_limited_bt601_sps(&s, info.sps, info.sps_len) ||
        s.width != MAP_W || s.height != MAP_H)
      return MAP_LOST;
  }
  if (!decoding) {
    if (!info.sps || !info.has_pps || !info.has_idr || !h264_can_restart(0, 0, packet, (u32)n, 0))
      return MAP_LOST;
    if (!soft_open()) return MAP_LOST;
    decoding = 1;
  }
  memset(packet + n, 0, SOFT_PADDING);
  u64 start = diag_now();
  soft_picture *p = &frame->image;
  int decoded = soft_decode(packet, n, p);
  frame->decoded_at = diag_now();
  if (decoded != 1 || !p->y || !p->u || !p->v || p->w != MAP_W || p->h != MAP_H ||
      p->row < MAP_W || p->uv_row < MAP_W / 2 || p->row > 4096 || p->uv_row > 2048) {
    diag_fail_map();
    return MAP_LOST;
  }
  diag_on_map_decode(start, frame->decoded_at);
  return MAP_PICTURE;
}
