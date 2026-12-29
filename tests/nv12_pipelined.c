#include "../src/app.h"

/* Experimental alternative for matched timing runs only.
   Bias UV with XOR to use signed 8-bit multiplies. Blue needs 129 * U,
   computed as (U << 7) + U. Only blue can overflow signed 16 bits:
   Y scales to at most 17805, red adds at most 12954 and green 9856. */

#define NV12_LOAD_CONSTS \
  "vmov.i8  d0, #149\n" \
  "vmov.i8  d1, #102\n" \
  "vmov.i8  q1, #16\n" \
  "vmov.i8  q2, #128\n" \
  "vmov.i8  q11, #255\n" \
  "vmov.i8  d30, #0xe7\n" \
  "vmov.i8  d31, #0xcc\n"

#define NV12_LOAD_FIRST \
  "vld2.8   {d12, d13}, [%[uv]]!\n" \
  "vld2.8   {d8, d9}, [%[y0]]!\n" \
  "veor     q6, q6, q2\n" \
  "vqsub.u8 q4, q4, q1\n" \
  "vshll.s8 q3, d12, #7\n" \
  "vmull.s8 q12, d12, d30\n" \
  "vmull.u8 q13, d8, d0\n" \
  "vmull.u8 q14, d9, d0\n" \
  "vmlal.s8 q12, d13, d31\n" \
  "vshr.u16 q13, q13, #1\n" \
  "vmull.s8 q7, d13, d1\n" \
  "vaddw.s8 q6, q3, d12\n" \
  "vshr.u16 q14, q14, #1\n"

#define NV12_ROW0_AND_ROW1_ADD(DST_ALIGN) \
  "vqadd.s16 q3, q13, q6\n" \
  "vqadd.s16 q4, q14, q6\n" \
  "vadd.i16  q5, q13, q12\n" \
  "vadd.i16  q10, q14, q12\n" \
  "vadd.i16  q13, q13, q7\n" \
  "vadd.i16  q14, q14, q7\n" \
  "vqrshrun.s16 d16, q3, #6\n" \
  "vld2.8   {d6, d7}, [%[y1]]!\n" \
  "vqrshrun.s16 d17, q4, #6\n" \
  "vqrshrun.s16 d18, q5, #6\n" \
  "vqsub.u8 q3, q3, q1\n" \
  "vqrshrun.s16 d19, q10, #6\n" \
  "vzip.8   d16, d17\n" \
  "vqrshrun.s16 d20, q13, #6\n" \
  "vmull.u8 q13, d6, d0\n" \
  "vqrshrun.s16 d21, q14, #6\n" \
  "vmull.u8 q14, d7, d0\n" \
  "vzip.8   d18, d19\n" \
  "vshr.u16 q13, q13, #1\n" \
  "vzip.8   d20, d21\n" \
  "vshr.u16 q14, q14, #1\n" \
  "vst4.8   {d16, d18, d20, d22}, [%[dst0]" DST_ALIGN "]!\n" \
  "vqadd.s16 q3, q13, q6\n" \
  "vqadd.s16 q4, q14, q6\n" \
  "vst4.8   {d17, d19, d21, d23}, [%[dst0]" DST_ALIGN "]!\n" \
  "vadd.i16  q5, q13, q12\n" \
  "vadd.i16  q10, q14, q12\n" \
  "vadd.i16  q13, q13, q7\n" \
  "vadd.i16  q14, q14, q7\n"

#define NV12_ROW1_TAIL_OVERLAP(DST_ALIGN, PRE_STORE) \
  "vld2.8   {d12, d13}, [%[uv]]!\n" \
  "vqrshrun.s16 d16, q3, #6\n" \
  "vqrshrun.s16 d17, q4, #6\n" \
  "veor     q6, q6, q2\n" \
  "vld2.8   {d8, d9}, [%[y0]]!\n" \
  "vqrshrun.s16 d18, q5, #6\n" \
  "vmull.s8 q12, d12, d30\n" \
  "vqrshrun.s16 d19, q10, #6\n" \
  "vshll.s8 q3, d12, #7\n" \
  "vqsub.u8 q4, q4, q1\n" \
  "vzip.8   d16, d17\n" \
  "vqrshrun.s16 d20, q13, #6\n" \
  "vmlal.s8 q12, d13, d31\n" \
  "vqrshrun.s16 d21, q14, #6\n" \
  "vmull.u8 q13, d8, d0\n" \
  "vzip.8   d18, d19\n" \
  "vmull.s8 q7, d13, d1\n" \
  "vzip.8   d20, d21\n" \
  "vmull.u8 q14, d9, d0\n" \
  "vaddw.s8 q6, q3, d12\n" \
  "vst4.8   {d16, d18, d20, d22}, [%[dst1]" DST_ALIGN "]!\n" \
  "vshr.u16 q13, q13, #1\n" \
  "vshr.u16 q14, q14, #1\n" \
  PRE_STORE \
  "vst4.8   {d17, d19, d21, d23}, [%[dst1]" DST_ALIGN "]!\n"

#define NV12_ROW1_TAIL_DRAIN(DST_ALIGN) \
  "vqrshrun.s16 d16, q3, #6\n" \
  "vqrshrun.s16 d17, q4, #6\n" \
  "vqrshrun.s16 d18, q5, #6\n" \
  "vqrshrun.s16 d19, q10, #6\n" \
  "vzip.8   d16, d17\n" \
  "vqrshrun.s16 d20, q13, #6\n" \
  "vqrshrun.s16 d21, q14, #6\n" \
  "vzip.8   d18, d19\n" \
  "vzip.8   d20, d21\n" \
  "vst4.8   {d16, d18, d20, d22}, [%[dst1]" DST_ALIGN "]!\n" \
  "vst4.8   {d17, d19, d21, d23}, [%[dst1]" DST_ALIGN "]!\n"

/* Start with one 16-pixel block ready. Process two at a time while
   there is a third to preload. For even block counts overlap one more
   pair, then drain the last block without reading past the row. */
#define NV12_PIPELINED(DST_ALIGN) \
  __asm__ volatile( \
    NV12_LOAD_CONSTS \
    NV12_LOAD_FIRST \
    "subs     %[count], %[count], #48\n" \
    "blt      2f\n" \
    "1:\n" \
    NV12_ROW0_AND_ROW1_ADD(DST_ALIGN) \
    NV12_ROW1_TAIL_OVERLAP(DST_ALIGN, "") \
    NV12_ROW0_AND_ROW1_ADD(DST_ALIGN) \
    NV12_ROW1_TAIL_OVERLAP(DST_ALIGN, "subs %[count], %[count], #32\n") \
    "bge      1b\n" \
    "2:\n" \
    "adds     %[count], %[count], #16\n" \
    "blt      3f\n" \
    NV12_ROW0_AND_ROW1_ADD(DST_ALIGN) \
    NV12_ROW1_TAIL_OVERLAP(DST_ALIGN, "") \
    "3:\n" \
    NV12_ROW0_AND_ROW1_ADD(DST_ALIGN) \
    NV12_ROW1_TAIL_DRAIN(DST_ALIGN) \
    : [dst0] "+r"(dst0), [dst1] "+r"(dst1), [y0] "+r"(y0), [y1] "+r"(y1), [uv] "+r"(uv), [count] "+l"(count) \
    : \
    : "q0", "q1", "q2", "q3", "q4", "q5", "q6", "q7", \
      "q8", "q9", "q10", "q11", "q12", "q13", "q14", "q15", \
      "cc", "memory")

void nv12_two_rows_to_bgra(u32 *dst0, u32 *dst1, const u8 *y0, const u8 *y1, const u8 *uv, int count)
{
  if (count < 16) return;
  if (__builtin_expect(!(((u32)(size_t)dst0 | (u32)(size_t)dst1) & 15u), 1)) {
    NV12_PIPELINED(":128");
  } else {
    NV12_PIPELINED("");
  }
}
