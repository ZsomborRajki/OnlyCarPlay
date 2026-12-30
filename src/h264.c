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
  if (type == 9 || type == 6) out->has_prefix = 1;
  if (type == 9 || type == 7) out->config_at = to;
  if (type == 8) out->has_pps = 1;
  if (type == 7 && out->sps) out->multiple_sps = 1;
  else if (type == 7) {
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

static void save_parameter(h264_config *cfg, const u8 *nal, u32 len, u32 *old);

static u32 parse_annexb(h264_frame *out, const u8 *buf, u32 len, int complete, h264_config *cfg, u32 *old)
{
  u32 at = 0, from = 0;
  int open = 0, bad = 0;
  memset(out, 0, sizeof *out);
  int starts = len > 4 && !buf[0] && !buf[1] && (buf[2] == 1 || (!buf[2] && buf[3] == 1));
  for (;;) {
    int code = at + 3 <= len && !buf[at] && !buf[at + 1] && buf[at + 2] == 1;
    if (code || at >= len) {
      if (!code && !complete) {
        if (open && from < len && (buf[from] & 0x80)) bad = 1;
        break;
      }
      if (open) {
        if (!collect_nal(out, buf, from, at)) bad = 1;
        else if (cfg) save_parameter(cfg, buf + from, at - from, old);
      }
      if (!code) break;
      if (cfg && at + 3 < len) {
        int type = buf[at + 3] & 31;
        if (type >= 1 && type <= 5) return at + 3;
      }
      open = 1;
      at += 3;
      from = at;
    } else {
      at++;
    }
  }
  out->valid = starts && !bad;
  return len;
}

void h264_parse_annexb(h264_frame *out, const u8 *buf, u32 len)
{
  parse_annexb(out, buf, len, 1, 0, 0);
}

int h264_probe_sps(h264_sps *out, u32 from, u32 len, h264_copy_fn copy)
{
  enum { MAX_EXTRA_HEADERS = 8 };
  u8 buf[256], header[5];
  u32 available = len < sizeof buf ? len : sizeof buf;
  copy(buf, from, 0, available);
  h264_frame f = {0};
  u32 at = 0, extra = 0;
  int bad = 0;
  while (len - at > 4) {
    const u8 *p;
    if (at + 5 <= available) {
      p = buf + at;
    } else {
      if (extra++ == MAX_EXTRA_HEADERS)
        return !bad && f.sps == buf + 4 && h264_parse_sps(out, f.sps, f.sps_len);
      copy(header, from, at, sizeof header);
      p = header;
    }
    u32 n = read_be32(p);
    if (!n || n > len - at - 4) break;
    at += 4;
    if (at + n <= available) {
      if (!collect_nal(&f, buf, at, at + n)) bad = 1;
    } else if ((p[4] & 0x80) || (n == 1 && !p[4])) {
      bad = 1;
    }
    at += n;
  }
  if (at == len) return !bad && f.sps && h264_parse_sps(out, f.sps, f.sps_len);
  parse_annexb(&f, buf, available, available == len, 0, 0);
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

static void rb_init(bit_reader *r, const u8 *nal, u32 len)
{
  u32 zeros = 0, out_n = 0;
  r->pos = r->over = 0;
  for (u32 i = 1; i < len && out_n < sizeof r->data; i++) {
    if (zeros >= 2 && nal[i] == 3) {
      zeros = 0;
      continue;
    }
    zeros = nal[i] ? 0 : zeros + 1;
    r->data[out_n++] = nal[i];
  }
  r->bits = out_n * 8u;
}

static void save_parameter(h264_config *cfg, const u8 *nal, u32 len, u32 *old)
{
  int type = nal[0] & 31;
  if (type != 7 && type != 8) return;
  while (len && !nal[len - 1]) len--;
  bit_reader r;
  rb_init(&r, nal, len);
  if (type == 7) rb_bits(&r, 24);
  u32 id = rb_ue(&r);
  if (r.over || id >= (type == 7 ? 32u : 256u)) {
    cfg->count = cfg->len = *old = 0;
    return;
  }
  if (type == 8) id += 32;
  cfg->latest[type == 8] = id;
  u32 at = 0;
  for (u32 i = 0; i < cfg->count; i++) {
    u32 n = cfg->sets[i].len;
    if (cfg->sets[i].id == id) {
      cfg->len -= n;
      cfg->count--;
      memmove(cfg->data + at, cfg->data + at + n, cfg->len - at);
      memmove(cfg->sets + i, cfg->sets + i + 1, (cfg->count - i) * sizeof cfg->sets[0]);
      if (i < *old) (*old)--;
      break;
    }
    at += n;
  }
  if (len > 1020 || cfg->count == H264_MAX_PARAMETERS || len + 4 > sizeof cfg->data - cfg->len) return;
  u8 *dst = cfg->data + cfg->len;
  dst[0] = dst[1] = dst[2] = 0;
  dst[3] = 1;
  memcpy(dst + 4, nal, len);
  cfg->sets[cfg->count].id = id;
  cfg->sets[cfg->count++].len = len + 4;
  cfg->len += len + 4;
}

u32 h264_update_config(h264_config *cfg, const u8 *buf, u32 len, u8 *missing, u32 *insert_at, int latest)
{
  h264_frame headers;
  u32 old = cfg->count;
  parse_annexb(&headers, buf, len, 1, cfg, &old);
  *insert_at = headers.config_at;
  if (!missing) return 0;
  u32 written = 0;
  for (int pps = 0; pps <= 1; pps++) {
    u32 at = 0;
    for (u32 i = 0; i < old; i++) {
      u32 n = cfg->sets[i].len;
      u32 id = cfg->sets[i].id;
      if ((id >= 32) == pps && (!latest || id == cfg->latest[pps])) {
        memcpy(missing + written, cfg->data + at, n);
        written += n;
      }
      at += n;
    }
  }
  return written;
}

u32 h264_key_headers(h264_config *cfg, const u8 *buf, u32 len, u8 *missing, u32 *insert_at)
{
  h264_frame headers;
  u32 old = cfg->count;
  u32 slice = parse_annexb(&headers, buf, len, 1, cfg, &old);
  *insert_at = headers.config_at;
  if (!old || slice == len || (buf[slice] & 31) != 5) return 0;
  bit_reader r;
  rb_init(&r, buf + slice, len - slice);
  rb_ue(&r);
  rb_ue(&r);
  u32 pps = rb_ue(&r);
  if (r.over || pps >= 256) return 0;
  u32 sps = cfg->latest[0], pps_at = 0, pps_len = 0;
  for (u32 i = 0; i < cfg->count; i++) {
    u32 n = cfg->sets[i].len;
    if (cfg->sets[i].id == pps + 32) {
      rb_init(&r, cfg->data + pps_at + 4, n - 4);
      rb_ue(&r);
      sps = rb_ue(&r);
      if (r.over || sps >= 32) return 0;
      if (i < old) pps_len = n;
      break;
    }
    pps_at += n;
  }
  u32 at = 0, written = 0;
  for (u32 i = 0; i < old; i++) {
    u32 n = cfg->sets[i].len;
    if (cfg->sets[i].id == sps) {
      memcpy(missing, cfg->data + at, n);
      written = n;
      break;
    }
    at += n;
  }
  if (pps_len) memcpy(missing + written, cfg->data + pps_at, pps_len);
  return written + pps_len;
}

typedef struct { u32 sps, pps; int idr; } recovery_ids;

static int check_recovery_ids(recovery_ids *ids, const u8 *buf, u32 len)
{
  for (u32 at = 0; at < len; ) {
    if (len - at >= 4 && !buf[at] && !buf[at + 1] && !buf[at + 2]) at++;
    if (len - at < 4 || buf[at] || buf[at + 1] || buf[at + 2] != 1) return 0;
    u32 start = at + 3;
    at = start;
    while (at + 3 <= len && (buf[at] || buf[at + 1] || buf[at + 2] != 1)) at++;
    if (at + 3 > len) at = len;
    u32 end = at;
    while (end > start && !buf[end - 1]) end--;
    if (end == start || (buf[start] & 0x80)) return 0;
    int type = buf[start] & 31;
    if (type >= 1 && type <= 4) return 0;
    if (type != 7 && type != 8 && type != 5) continue;
    bit_reader r;
    rb_init(&r, buf + start, end - start);
    if (type == 7) {
      if (ids->sps != 32) return 0;
      rb_bits(&r, 24);
      ids->sps = rb_ue(&r);
      if (ids->sps >= 32) return 0;
    } else if (type == 8) {
      if (ids->pps != 256 || ids->sps == 32) return 0;
      ids->pps = rb_ue(&r);
      if (ids->pps >= 256 || rb_ue(&r) != ids->sps) return 0;
    } else {
      rb_ue(&r);
      u32 slice = rb_ue(&r);
      if ((slice != 2 && slice != 7) || ids->pps == 256 || rb_ue(&r) != ids->pps) return 0;
      ids->idr = 1;
    }
    if (r.over) return 0;
  }
  return 1;
}

int h264_can_restart(const u8 *cfg, u32 cfg_len, const u8 *frame, u32 len, u32 at)
{
  recovery_ids ids = {32, 256, 0};
  return check_recovery_ids(&ids, frame, at) && !ids.idr &&
         check_recovery_ids(&ids, cfg, cfg_len) && !ids.idr &&
         check_recovery_ids(&ids, frame + at, len - at) && ids.idr;
}

static int limited_bt601(bit_reader *r)
{
  enum { UNSPECIFIED = 2, BT470_BG = 5, SMPTE_170M = 6 };
  if (!rb_bit(r)) return !r->over;
  if (rb_bit(r) && rb_bits(r, 8) == 255) rb_bits(r, 32);
  if (rb_bit(r)) rb_bit(r);
  if (!rb_bit(r)) return !r->over;
  rb_bits(r, 3);
  if (rb_bit(r)) return 0;
  if (!rb_bit(r)) return !r->over;
  rb_bits(r, 16);
  u32 matrix = rb_bits(r, 8);
  return !r->over && (matrix == UNSPECIFIED || matrix == BT470_BG || matrix == SMPTE_170M);
}

static int parse_sps(h264_sps *out, const u8 *nal, u32 len, int require_limited_bt601)
{
  bit_reader r;
  u32 chroma = 1;
  memset(out, 0, sizeof *out);
  if (len < 5 || (nal[0] & 31) != 7) return 0;
  rb_init(&r, nal, len);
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
  return out->width > 0 && out->height > 0 && (!require_limited_bt601 || limited_bt601(&r));
}

int h264_parse_sps(h264_sps *out, const u8 *nal, u32 len)
{
  return parse_sps(out, nal, len, 0);
}

int h264_parse_limited_bt601_sps(h264_sps *out, const u8 *nal, u32 len)
{
  return parse_sps(out, nal, len, 1);
}
