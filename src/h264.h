#pragma once
#include "types.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
  int valid;
  int has_idr;
  int has_vcl;
  const u8 *pps;
  u32 pps_len;
  const u8 *sps;
  u32 sps_len;
  u32 config_at;
} h264_frame;

typedef struct {
  int width;
  int height;
} h264_sps;

int h264_parse_avcc(h264_frame *out, u8 *buf, u32 len);
void h264_parse_annexb(h264_frame *out, const u8 *buf, u32 len);
void h264_read_config(h264_frame *out, const u8 *buf, u32 len);
int h264_probe_sps(h264_sps *out, const u8 *buf, u32 available, u32 len);
int h264_parse_sps(h264_sps *out, const u8 *nal, u32 len);

#ifdef __cplusplus
}
#endif
