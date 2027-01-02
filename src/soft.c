#include "config.h"
#include <arm_neon.h>
#include "libavutil/avassert.h"
#include "libavutil/buffer.h"
#include "libavutil/cpu.h"
#include "libavutil/imgutils.h"
#include "libavutil/pixdesc.h"
#include "libavutil/timecode.h"
#include "libavutil/video_enc_params.h"
#include "libavcodec/codec_internal.h"
#include "libavcodec/h264dec.h"
#include "libavcodec/internal.h"
#include "libavcodec/profiles.h"
#include "libavcodec/threadframe.h"
#include "soft.h"

void *ihu_alloc(size_t n);
void ihu_free(void *p);
__attribute__((returns_twice)) int soft_mark(unsigned *);
__attribute__((noreturn)) void soft_back(unsigned *);

enum { MOST = 32 << 20, HEAD = 64 };
typedef struct block { struct block *next, *before; void *raw; size_t n; } block;
static block *all;
static size_t used;
static block *head(void *p) { return (block *)((uint8_t *)p - HEAD); }

void *av_malloc(size_t n)
{
  if (n > MOST || used + n > MOST) return 0;
  uint8_t *raw = ihu_alloc(n + HEAD + 64);
  if (!raw) return 0;
  uint8_t *p = (uint8_t *)(((uintptr_t)raw + 63) & ~(uintptr_t)63) + HEAD;
  block *b = head(p);
  b->raw = raw; b->n = n; b->before = 0; b->next = all;
  if (all) all->before = b;
  all = b; used += n;
  return p;
}
void av_free(void *p)
{
  if (!p) return;
  block *b = head(p);
  if (b->next) b->next->before = b->before;
  if (b->before) b->before->next = b->next; else all = b->next;
  used -= b->n;
  ihu_free(b->raw);
}
void *av_mallocz(size_t n) { return av_malloc(n); }
static int product(size_t a, size_t b, size_t *n) { return !__builtin_mul_overflow(a, b, n); }
void *av_malloc_array(size_t a, size_t b) { size_t n; return product(a, b, &n) ? av_malloc(n) : 0; }
void *av_calloc(size_t a, size_t b) { return av_malloc_array(a, b); }
void av_freep(void *where) { void *p; memcpy(&p, where, sizeof p); memset(where, 0, sizeof p); av_free(p); }
static void *larger(void *p, size_t n)
{
  void *to = av_malloc(n ? n : 1);
  if (to && p) { size_t old = head(p)->n; memcpy(to, p, old < n ? old : n); av_free(p); }
  return to;
}
void *av_realloc_f(void *p, size_t a, size_t b) { size_t n; void *to = product(a, b, &n) ? larger(p, n) : 0; if (!to) av_free(p); return to; }
int av_reallocp_array(void *where, size_t a, size_t b)
{
  void *p;
  memcpy(&p, where, sizeof p);
  p = av_realloc_f(p, a, b);
  memcpy(where, &p, sizeof p);
  return p ? 0 : AVERROR(ENOMEM);
}
void *av_fast_realloc(void *p, unsigned *size, size_t least)
{
  if (least <= *size) return p;
  size_t n = least + least / 16 + 32;
  void *to = larger(p, n);
  if (to) *size = n;
  return to;
}
void av_fast_malloc(void *where, unsigned *size, size_t least)
{
  void *p;
  memcpy(&p, where, sizeof p);
  if (p && least <= *size) return;
  av_free(p);
  size_t n = least + least / 16 + 32;
  p = av_malloc(n);
  *size = p ? n : 0;
  memcpy(where, &p, sizeof p);
}
void av_fast_mallocz(void *where, unsigned *size, size_t least) { av_fast_malloc(where, size, least); }

struct AVBuffer { int refs, picture; };
static struct { uint8_t *p; size_t n; } spare[H264_MAX_PICTURE_COUNT];

static AVBufferRef *new_ref(AVBuffer *b, uint8_t *data, size_t n)
{
  AVBufferRef *r = av_malloc(sizeof *r);
  if (r) { r->buffer = b; r->data = data; r->size = n; b->refs++; }
  return r;
}
static AVBufferRef *new_buffer(uint8_t *data, size_t n, int picture)
{
  AVBuffer *b = data ? av_malloc(sizeof *b) : 0;
  AVBufferRef *r = 0;
  if (b) { b->picture = picture; r = new_ref(b, data, n); }
  if (!r) av_free(b);
  return r;
}
AVBufferRef *av_buffer_create(uint8_t *data, size_t n, void (*end)(void *, uint8_t *), void *opaque, int flags) { return 0; }
void av_buffer_unref(AVBufferRef **where)
{
  AVBufferRef *r = where ? *where : 0;
  if (!r) return;
  *where = 0;
  AVBuffer *b = r->buffer;
  if (!--b->refs) {
    int i = 0;
    while (b->picture && i < FF_ARRAY_ELEMS(spare) && spare[i].p) i++;
    if (b->picture && i < FF_ARRAY_ELEMS(spare)) { spare[i].p = r->data; spare[i].n = r->size; } else av_free(r->data);
    av_free(b);
  }
  av_free(r);
}
int av_buffer_is_writable(const AVBufferRef *r) { return r->buffer->refs == 1; }
int av_buffer_get_ref_count(const AVBufferRef *r) { return r->buffer->refs; }

static void blank(AVFrame *f)
{
  memset(f, 0, sizeof *f);
  f->pts = f->pkt_dts = f->best_effort_timestamp = AV_NOPTS_VALUE;
  f->format = -1; f->extended_data = f->data;
  f->sample_aspect_ratio = (AVRational){ 0, 1 };
}
AVFrame *av_frame_alloc(void) { AVFrame *f = av_malloc(sizeof *f); if (f) blank(f); return f; }
void av_frame_unref(AVFrame *f) { if (f) { av_buffer_unref(&f->buf[0]); blank(f); } }
void av_frame_free(AVFrame **where) { if (where && *where) { av_frame_unref(*where); av_freep(where); } }
int av_frame_ref(AVFrame *to, const AVFrame *from)
{
  AVBufferRef *r = from->buf[0] ? new_ref(from->buf[0]->buffer, from->buf[0]->data, from->buf[0]->size) : 0;
  if (!r) return AVERROR(ENOMEM);
  *to = *from;
  to->buf[0] = r; to->extended_data = to->data;
  return 0;
}
int av_frame_copy_props(AVFrame *to, const AVFrame *from) { return 0; }
int av_frame_copy(AVFrame *to, const AVFrame *from) { return AVERROR(ENOSYS); }

static inline uint16x4_t apart(int8x8_t ref_a, int8x8_t ref_b, int16x8_t mv_a, int16x8_t mv_b)
{
  uint32x4_t far = vreinterpretq_u32_u16(vcgeq_u16(vreinterpretq_u16_s16(vabdq_s16(mv_a, mv_b)), vdupq_n_u16(4)));
  uint16x4_t refs = vget_high_u16(vmovl_u8(vreinterpret_u8_s8(veor_s8(ref_a, ref_b))));
  uint16x4_t either = vorr_u16(refs, vmovn_u32(vtstq_u32(far, far)));
  return vtst_u16(either, either);
}

static inline uint16x4_t strength(const uint8_t *nnz, int8_t (*ref)[40], int16_t (*mv)[40][2], int at, int back, int both)
{
#define APART(a, b) apart(vld1_s8(ref[a] + at - 4), vld1_s8(ref[b] + at - 4 - back), vld1q_s16(mv[a][at]), vld1q_s16(mv[b][at - back]))
  uint16x4_t moved = APART(0, 0);
  if (both) moved = vand_u16(vorr_u16(moved, APART(1, 1)), vorr_u16(APART(0, 1), APART(1, 0)));
  uint16x4_t coded = vget_high_u16(vmovl_u8(vorr_u8(vld1_u8(nnz + at - 4), vld1_u8(nnz + at - 4 - back))));
  return vbsl_u16(vtst_u16(coded, coded), vdup_n_u16(2), vshr_n_u16(moved, 15));
}

static void strengths(int16_t to[2][4][4], uint8_t nnz[40], int8_t ref[2][40], int16_t mv[2][40][2], int both, int edges, int step, int mask0, int mask1, int field)
{
  uint16x4x4_t rows;
#pragma unroll
  for (int i = 0; i < 4; i++) rows.val[i] = strength(nnz, ref, mv, 12 + 8 * i, 1, both);
  vst4_u16((uint16_t *)to[0], rows);
  for (int i = 0; i < edges; i++) vst1_u16((uint16_t *)to[1][i], strength(nnz, ref, mv, 12 + 8 * i, 8, both));
}

int ff_thread_get_buffer(AVCodecContext *c, AVFrame *f, int flags)
{
  int row = FFALIGN(c->coded_width, 32) + 32, rows = FFALIGN(c->coded_height, 32) + 2, i = 0;
  size_t n = (size_t)row * rows + (size_t)row * (rows / 2 + 1) + 64;
  uint8_t *p = 0;
  while (i < FF_ARRAY_ELEMS(spare) && !(spare[i].p && spare[i].n == n)) i++;
  if (i < FF_ARRAY_ELEMS(spare)) { p = spare[i].p; spare[i].p = 0; }
  else for (i = 0; i < FF_ARRAY_ELEMS(spare); i++) av_freep(&spare[i].p);
  if (!p) p = av_malloc(n);
  f->buf[0] = new_buffer(p, n, 1);
  if (!f->buf[0]) { av_free(p); return AVERROR(ENOMEM); }
  f->width = c->width; f->height = c->height; f->format = c->pix_fmt;
  f->linesize[0] = row; f->linesize[1] = f->linesize[2] = row / 2;
  f->data[0] = p; f->data[1] = p + (size_t)row * rows; f->data[2] = f->data[1] + (size_t)(row / 2) * (rows / 2 + 1);
  f->extended_data = f->data;
  ((H264Context *)c->priv_data)->h264dsp.h264_loop_filter_strength = strengths;
  return 0;
}
int ff_thread_get_ext_buffer(AVCodecContext *c, ThreadFrame *f, int flags) { return ff_thread_get_buffer(c, f->f, flags); }
void ff_thread_release_ext_buffer(ThreadFrame *f) { if (f->f) av_frame_unref(f->f); }
int ff_thread_ref_frame(ThreadFrame *to, const ThreadFrame *from) { return av_frame_ref(to->f, from->f); }
int ff_thread_replace_frame(ThreadFrame *to, const ThreadFrame *from) { av_frame_unref(to->f); return av_frame_ref(to->f, from->f); }

static const AVPixFmtDescriptor yuv420 = { .name = "yuv420p", .nb_components = 3, .log2_chroma_w = 1, .log2_chroma_h = 1, .flags = AV_PIX_FMT_FLAG_PLANAR,
  .comp = { { 0, 1, 0, 0, 8 }, { 1, 1, 0, 0, 8 }, { 2, 1, 0, 0, 8 } } };
static int is_420(int f) { return f == AV_PIX_FMT_YUV420P || f == AV_PIX_FMT_YUVJ420P; }
const AVPixFmtDescriptor *av_pix_fmt_desc_get(enum AVPixelFormat f) { return is_420(f) ? &yuv420 : 0; }
const char *av_get_pix_fmt_name(enum AVPixelFormat f) { return is_420(f) ? yuv420.name : "another"; }
int av_pix_fmt_get_chroma_sub_sample(enum AVPixelFormat f, int *x, int *y) { *x = *y = 1; return is_420(f) ? 0 : AVERROR(ENOSYS); }
int ff_get_format(AVCodecContext *c, const enum AVPixelFormat *f) { return is_420(*f) ? *f : AVERROR(ENOSYS); }
int av_image_check_size(unsigned w, unsigned h, int offset, void *log) { return w && h && w <= SOFT_WIDEST && h <= SOFT_HIGHEST ? 0 : AVERROR(EINVAL); }
void av_image_copy(uint8_t *const to[4], const int to_row[4], const uint8_t *const from[4], const int from_row[4], enum AVPixelFormat f, int w, int h)
{
  for (int p = 0; p < 3; p++) for (int y = 0; y < (p ? (h + 1) / 2 : h); y++) memcpy(to[p] + y * to_row[p], from[p] + y * from_row[p], p ? (w + 1) / 2 : w);
}
void av_memcpy_backptr(uint8_t *to, int back, int n) { for (; n-- > 0; to++) *to = to[-back]; }

void av_log(void *who, int level, const char *f, ...) { }
void av_log_once(void *who, int first, int then, int *state, const char *f, ...) { }
void avpriv_report_missing_feature(void *who, const char *f, ...) { }
void avpriv_request_sample(void *who, const char *f, ...) { }
int av_strerror(int e, char *to, size_t n) { if (n) *to = 0; return 0; }
const char *av_default_item_name(void *c) { return "h264"; }
const char *av_color_primaries_name(enum AVColorPrimaries v) { return v < AVCOL_PRI_NB ? "" : 0; }
const char *av_color_transfer_name(enum AVColorTransferCharacteristic v) { return v < AVCOL_TRC_NB ? "" : 0; }
const char *av_color_space_name(enum AVColorSpace v) { return v < AVCOL_SPC_NB ? "" : 0; }
char av_get_picture_type_char(enum AVPictureType t) { return '?'; }
const AVProfile ff_h264_profiles[] = { { AV_PROFILE_UNKNOWN } };

int av_get_cpu_flags(void) { return AV_CPU_FLAG_ARMV5TE | AV_CPU_FLAG_ARMV6 | AV_CPU_FLAG_ARMV6T2 | AV_CPU_FLAG_VFP | AV_CPU_FLAG_VFPV3 | AV_CPU_FLAG_NEON; }
int av_dict_set(AVDictionary **d, const char *key, const char *value, int flags) { return 0; }
AVFrameSideData *av_frame_get_side_data(const AVFrame *f, enum AVFrameSideDataType t) { return 0; }
void av_frame_remove_side_data(AVFrame *f, enum AVFrameSideDataType t) { }
void av_frame_side_data_free(AVFrameSideData ***d, int *n) { }
uint8_t *av_packet_get_side_data(const AVPacket *p, enum AVPacketSideDataType t, size_t *n) { if (n) *n = 0; return 0; }
int ff_frame_new_side_data(const AVCodecContext *c, AVFrame *f, enum AVFrameSideDataType t, size_t n, AVFrameSideData **d) { if (d) *d = 0; return 0; }
int ff_frame_new_side_data_from_buf(const AVCodecContext *c, AVFrame *f, enum AVFrameSideDataType t, AVBufferRef **b) { return 0; }
AVVideoEncParams *av_video_enc_params_create_side_data(AVFrame *f, enum AVVideoEncParamsType t, unsigned n) { return 0; }
int av_reduce(int *n, int *d, int64_t num, int64_t den, int64_t most) { *n = 0; *d = 1; return 1; }
int ff_set_sar(AVCodecContext *c, AVRational sar) { c->sample_aspect_ratio = sar; return 0; }
uint32_t av_timecode_get_smpte(AVRational r, int drop, int h, int m, int s, int f) { return 0; }
char *av_timecode_make_smpte_tc_string2(char *to, AVRational r, uint32_t t, int no_drop, int skip) { *to = 0; return to; }
int ff_h2645_sei_ctx_replace(H2645SEI *to, const H2645SEI *from) { return 0; }
int ff_h2645_sei_to_frame(AVFrame *f, H2645SEI *s, enum AVCodecID id, AVCodecContext *c, const H2645VUI *v, unsigned luma, unsigned chroma, int seed) { return 0; }
int ff_h264_sei_decode(H264SEIContext *s, GetBitContext *gb, const struct H264ParamSets *ps, void *log) { return 0; }
int ff_h264_sei_process_picture_timing(H264SEIPictureTiming *t, const SPS *sps, void *log) { return 0; }
const char *ff_h264_sei_stereo_mode(const H2645SEIFramePacking *p) { return 0; }
void ff_h264_sei_uninit(H264SEIContext *s) { s->recovery_point.recovery_frame_cnt = -1; s->picture_timing.present = 0; }
int ff_h274_apply_film_grain(AVFrame *to, const AVFrame *from, H274FilmGrainDatabase *db, const AVFilmGrainParams *p) { return AVERROR(ENOSYS); }
int ff_hwaccel_frame_priv_alloc(AVCodecContext *c, void **p) { return 0; }
int ff_thread_can_start_frame(AVCodecContext *c) { return 1; }
void ff_thread_finish_setup(AVCodecContext *c) { }
void ff_thread_report_progress(ThreadFrame *f, int n, int field) { }
void ff_thread_await_progress(const ThreadFrame *f, int n, int field) { }

extern const FFCodec ff_h264_decoder;
static AVCodecContext *context;
static AVFrame *shown;
static unsigned mark[32];
static int marked;

void abort(void) { if (marked) soft_back(mark); for (;;) ; }

static int each(AVCodecContext *c, int (*f)(AVCodecContext *, void *), void *arg, int *ret, int count, int size)
{
  for (int i = 0; i < count; i++) { int r = f(c, (char *)arg + i * size); if (ret) ret[i] = r; }
  return 0;
}

void soft_close(void)
{
  context = 0; shown = 0;
  memset(spare, 0, sizeof spare);
  while (all) { block *b = all; all = b->next; ihu_free(b->raw); }
  used = 0;
}

int soft_open(void)
{
  int ok = 0;
  if (!soft_mark(mark)) {
    marked = 1;
    AVCodecContext *c = av_mallocz(sizeof *c);
    if (c && (c->priv_data = av_mallocz(ff_h264_decoder.priv_data_size)) && (c->internal = av_mallocz(sizeof *c->internal)) && (shown = av_frame_alloc())) {
      c->codec_id = AV_CODEC_ID_H264; c->codec_type = AVMEDIA_TYPE_VIDEO; c->codec = &ff_h264_decoder.p;
      c->pix_fmt = c->sw_pix_fmt = AV_PIX_FMT_NONE; c->thread_count = 1; c->execute = each;
      c->err_recognition = AV_EF_EXPLODE; c->flags = AV_CODEC_FLAG_LOW_DELAY | AV_CODEC_FLAG_OUTPUT_CORRUPT;
      context = c;
      ok = ff_h264_decoder.init(c) >= 0;
    }
  }
  marked = 0;
  if (!ok) soft_close();
  return ok;
}

int soft_decode(const unsigned char *p, int n, soft_picture *out)
{
  int whole = 0;
  if (!soft_mark(mark)) {
    marked = 1;
    H264Context *h = context->priv_data;
    AVPacket packet = { .data = (uint8_t *)p, .size = n };
    int got = 0;
    av_frame_unref(shown);
    if (ff_h264_decoder.cb.decode(context, shown, &got, &packet) >= 0 && h->cur_pic_ptr && h->cur_pic_ptr->f->data[0]) {
      const AVFrame *f = h->cur_pic_ptr->f;
      *out = (soft_picture){ f->data[0], f->data[1], f->data[2], f->linesize[0], f->linesize[1], f->width, f->height };
      whole = 1;
    }
  }
  marked = 0;
  return whole;
}
