#include "navigation.h"
#include "h264.h"

map_source navigation;

static u8 *packet;
static int decoding;
static h264_config config;

int map_open(HANDLE wake)
{
  if (!navigation.open(MAP_W, MAP_H, MAP_RATE, wake)) return 0;
  packet = ihu_alloc(MAP_MAX_BYTES + H264_CONFIG_CAP + SOFT_PADDING);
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
  config.count = config.len = 0;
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
  if (n < 0 || n > MAP_MAX_BYTES) goto lost;
  frame->captured = captured;
  frame->read_at = diag_now();
  h264_frame info;
  h264_parse_annexb(&info, packet, (u32)n);
  if (!info.valid || !info.has_vcl) goto lost;
  // Never combine a replacement (even a rejected one) with the previous sets.
  if (info.sps || info.has_pps) config.count = config.len = 0;
  if (GetTickCount() - captured >= MAP_STALE_MS) return MAP_LOST;
  if (info.sps) {
    h264_sps s;
    if (info.multiple_sps || !h264_parse_limited_bt601_sps(&s, info.sps, info.sps_len) ||
        s.width != MAP_W || s.height != MAP_H)
      return MAP_LOST;
  }
  if (!decoding) {
    // A silent feed can resume with inter pictures before its next IDR.
    if (!info.has_idr) return MAP_LOST;
    u32 at = config.len ? info.config_at : 0;
    if (!h264_can_restart(config.data, config.len, packet, (u32)n, at)) goto lost;
    if (config.len) {
      memmove(packet + at + config.len, packet + at, n - at);
      memcpy(packet + at, config.data, config.len);
      n += config.len;
    }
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
    goto lost;
  }
  if (info.sps && info.has_pps) {
    u32 at;
    h264_update_config(&config, packet, (u32)n, 0, &at, 0);
  }
  diag_on_map_decode(start, frame->decoded_at);
  return MAP_PICTURE;

lost:
  config.count = config.len = 0;
  return MAP_LOST;
}
