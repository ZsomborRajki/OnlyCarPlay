#include "h264.h"

static u32 read_be32(const u8 *p)
{
  return ((u32)p[0] << 24) | ((u32)p[1] << 16) | ((u32)p[2] << 8) | p[3];
}

static int collect_nal(h264_frame *out, const u8 *p, u32 from, u32 to)
{
  while (to > from && !p[to - 1]) to--;
  if (to == from || (p[from] & 0x80)) return 0;
  int type = p[from] & 31;
  if (type >= 1 && type <= 5) out->has_vcl = 1;
  if (type == 5) out->has_idr = 1;
  if (type == 9 || type == 7) out->config_at = to;
  if (type == 8) {
    out->pps = p + from;
    out->pps_len = to - from;
  }
  if (type == 7 && !out->sps) {
    out->sps = p + from;
    out->sps_len = to - from;
  }
  return 1;
}

int h264_parse_avcc(h264_frame *out, u8 *buf, u32 len)
{
  u32 at, nal_len;
  for (at = 0; len - at > 4; at += 4 + nal_len) {
    nal_len = read_be32(buf + at);
    if (!nal_len || nal_len > len - at - 4) break;
  }
  if (!len || at != len) return 0;
  memset(out, 0, sizeof *out);
  int bad = 0;
  for (at = 0; at < len; at += 4 + nal_len) {
    nal_len = read_be32(buf + at);
    buf[at] = 0;
    buf[at + 1] = 0;
    buf[at + 2] = 0;
    buf[at + 3] = 1;
    if (!collect_nal(out, buf, at + 4, at + 4 + nal_len)) bad = 1;
  }
  out->valid = !bad;
  return 1;
}

static void parse_annexb(h264_frame *out, const u8 *buf, u32 len, int complete, int config_only)
{
  u32 at = 0, from = 0;
  int open = 0, bad = 0;
  memset(out, 0, sizeof *out);
  int starts = len > 4 && !buf[0] && !buf[1] && (buf[2] == 1 || (!buf[2] && buf[3] == 1));
  for (;;) {
    int code = at + 3 <= len && !buf[at] && !buf[at + 1] && buf[at + 2] == 1;
    if (code || at >= len) {
      if (!code && !complete) break;
      if (open && !collect_nal(out, buf, from, at < len ? at : len)) bad = 1;
      if (!code) break;
      if (config_only && at + 3 < len) {
        int type = buf[at + 3] & 31;
        if (type >= 1 && type <= 5) break;
      }
      open = 1;
      at += 3;
      from = at;
    } else {
      at++;
    }
  }
  out->valid = starts && !bad;
}

void h264_parse_annexb(h264_frame *out, const u8 *buf, u32 len)
{
  parse_annexb(out, buf, len, 1, 0);
}

void h264_read_config(h264_frame *out, const u8 *buf, u32 len)
{
  parse_annexb(out, buf, len, 1, 1);
}

enum avcc_layout { AVCC_INVALID, AVCC_PARTIAL, AVCC_EXACT };

static enum avcc_layout probe_avcc(h264_frame *f, const u8 *buf, u32 available, u32 len)
{
  u32 at = 0;
  f->valid = 1;
  while (len - at > 4) {
    if (at + 4 > available) return AVCC_PARTIAL;
    u32 n = read_be32(buf + at);
    at += 4;
    if (!n || n > len - at) return AVCC_INVALID;
    if (n <= available - at) {
      if (!collect_nal(f, buf, at, at + n)) f->valid = 0;
    } else if (at < available && (buf[at] & 0x80)) {
      f->valid = 0;
    }
    at += n;
  }
  return at == len ? AVCC_EXACT : AVCC_INVALID;
}

int h264_probe_sps(h264_sps *out, const u8 *buf, u32 available, u32 len)
{
  h264_frame f = {0};
  if (available > len) return 0;
  enum avcc_layout layout = probe_avcc(&f, buf, available, len);
  if (layout != AVCC_INVALID && f.valid && f.sps && h264_parse_sps(out, f.sps, f.sps_len)) return 1;
  if (layout == AVCC_EXACT) return 0;
  parse_annexb(&f, buf, available, available == len, 0);
  return f.valid && f.sps && h264_parse_sps(out, f.sps, f.sps_len);
}

typedef struct {
  u8 data[256];
  u32 bits;
  u32 pos;
  int over;
} bit_reader;

static u32 rb_bit(bit_reader *r)
{
  if (r->pos >= r->bits) {
    r->over = 1;
    return 0;
  }
  u32 v = (r->data[r->pos >> 3] >> (7 - (r->pos & 7))) & 1u;
  r->pos++;
  return v;
}

static u32 rb_bits(bit_reader *r, int n)
{
  u32 v = 0;
  while (n--) v = (v << 1) | rb_bit(r);
  return v;
}

static u32 rb_ue(bit_reader *r)
{
  int zeros = 0;
  while (!rb_bit(r)) {
    if (r->over || ++zeros > 31) {
      r->over = 1;
      return 0;
    }
  }
  return zeros ? ((1u << zeros) - 1u) + rb_bits(r, zeros) : 0;
}

static int rb_se(bit_reader *r)
{
  u32 v = rb_ue(r);
  return (v & 1u) ? (int)((v + 1u) / 2u) : -(int)(v / 2u);
}

int h264_parse_sps(h264_sps *out, const u8 *nal, u32 len)
{
  bit_reader r;
  u32 zeros = 0, out_n = 0, chroma = 1;
  memset(out, 0, sizeof *out);
  memset(&r, 0, sizeof r);
  if (len < 5 || (nal[0] & 31) != 7) return 0;
  for (u32 i = 1; i < len && out_n < sizeof r.data; i++) {
    if (zeros >= 2 && nal[i] == 3) {
      zeros = 0;
      continue;
    }
    zeros = nal[i] ? 0 : zeros + 1;
    r.data[out_n++] = nal[i];
  }
  r.bits = out_n * 8u;
  int profile = (int)rb_bits(&r, 8);
  rb_bits(&r, 16);
  rb_ue(&r);
  switch (profile) {
  case 100: case 110: case 122: case 244: case 44:
  case 83: case 86: case 118: case 128:
    chroma = rb_ue(&r);
    if (chroma > 3) return 0;
    if (chroma == 3) rb_bit(&r);
    rb_ue(&r);
    rb_ue(&r);
    rb_bit(&r);
    if (rb_bit(&r)) {
      int lists = chroma == 3 ? 12 : 8;
      for (int i = 0; i < lists; i++) {
        if (!rb_bit(&r)) continue;
        int last = 8, next = 8, count = i < 6 ? 16 : 64;
        for (int j = 0; j < count && !r.over; j++) {
          if (next) next = (last + rb_se(&r)) & 255;
          if (next) last = next;
        }
      }
    }
  }
  rb_ue(&r);
  u32 poc = rb_ue(&r);
  if (poc == 0) {
    rb_ue(&r);
  } else if (poc == 1) {
    rb_bit(&r);
    rb_se(&r);
    rb_se(&r);
    u32 nref = rb_ue(&r);
    if (nref > 255) return 0;
    while (nref--) rb_se(&r);
  } else if (poc > 2) {
    return 0;
  }
  rb_ue(&r);
  rb_bit(&r);
  u32 mb_w = rb_ue(&r) + 1u;
  u32 mb_h = rb_ue(&r) + 1u;
  u32 progressive = rb_bit(&r);
  if (!progressive) {
    rb_bit(&r);
    mb_h *= 2u;
  }
  rb_bit(&r);
  u32 cl = 0, cr = 0, ct = 0, cb = 0;
  if (rb_bit(&r)) {
    cl = rb_ue(&r);
    cr = rb_ue(&r);
    ct = rb_ue(&r);
    cb = rb_ue(&r);
  }
  if (r.over || mb_w > 256 || mb_h > 256 || cl > 4096 || cr > 4096 || ct > 4096 || cb > 4096) return 0;
  u32 sx = (chroma == 1 || chroma == 2) ? 2u : 1u;
  u32 sy = (chroma == 1 ? 2u : 1u) * (progressive ? 1u : 2u);
  out->width = (int)(mb_w * 16u) - (int)(sx * (cl + cr));
  out->height = (int)(mb_h * 16u) - (int)(sy * (ct + cb));
  return out->width > 0 && out->height > 0;
}
