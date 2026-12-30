#include "app.h"

void map_rows_to_bgra(u32 *dst0, u32 *dst1, const u8 *y0, const u8 *y1, const u8 *u, const u8 *v, int count)
{
  static const short coeffs[4] __attribute__((aligned(8))) = { 129, 102, -25, -52 };
  if (count < 16) return;
  count -= 16;
  const short *cp = coeffs;
  __asm__ volatile(
    "vld1.16  {d0}, [%[cp]]\n"
    "vmov.i8  d1, #149\n"
    "vmov.i8  q1, #16\n"
    "vmvn.i16 q2, #127\n"
    "1:\n"
    "vld1.8   {d6}, [%[u]]!\n"
    "vld1.8   {d7}, [%[v]]!\n"
    "vaddw.u8 q4, q2, d6\n"
    "vaddw.u8 q5, q2, d7\n"
    "vmul.i16 q6, q4, d0[0]\n"
    "vmul.i16 q7, q5, d0[1]\n"
    "vmul.i16 q12, q4, d0[2]\n"
    "vmla.i16 q12, q5, d0[3]\n"

    "vld2.8   {d16, d17}, [%[y0]]!\n"
    "vqsub.u8 q8, q8, q1\n"
    "vmull.u8 q13, d16, d1\n"
    "vmull.u8 q14, d17, d1\n"
    "vshr.u16 q13, q13, #1\n"
    "vshr.u16 q14, q14, #1\n"
    "vqadd.s16 q3, q13, q6\n"
    "vqadd.s16 q4, q14, q6\n"
    "vqadd.s16 q5, q13, q12\n"
    "vqadd.s16 q15, q14, q12\n"
    "vqadd.s16 q13, q13, q7\n"
    "vqadd.s16 q14, q14, q7\n"
    "vqrshrun.s16 d16, q3, #6\n"
    "vqrshrun.s16 d17, q4, #6\n"
    "vqrshrun.s16 d20, q5, #6\n"
    "vqrshrun.s16 d21, q15, #6\n"
    "vqrshrun.s16 d18, q13, #6\n"
    "vqrshrun.s16 d19, q14, #6\n"
    "vmov.i8  q11, #255\n"
    "vzip.8   d16, d17\n"
    "vzip.8   d18, d19\n"
    "vzip.8   d20, d21\n"
    "vzip.8   q8, q10\n"
    "vzip.8   q9, q11\n"
    "vzip.16  q8, q9\n"
    "vzip.16  q10, q11\n"
    "vstmia   %[dst0]!, {d16-d23}\n"

    "vld2.8   {d16, d17}, [%[y1]]!\n"
    "vqsub.u8 q8, q8, q1\n"
    "vmull.u8 q13, d16, d1\n"
    "vmull.u8 q14, d17, d1\n"
    "vshr.u16 q13, q13, #1\n"
    "vshr.u16 q14, q14, #1\n"
    "vqadd.s16 q3, q13, q6\n"
    "vqadd.s16 q4, q14, q6\n"
    "vqadd.s16 q5, q13, q12\n"
    "vqadd.s16 q15, q14, q12\n"
    "vqadd.s16 q13, q13, q7\n"
    "vqadd.s16 q14, q14, q7\n"
    "vqrshrun.s16 d16, q3, #6\n"
    "vqrshrun.s16 d17, q4, #6\n"
    "vqrshrun.s16 d20, q5, #6\n"
    "vqrshrun.s16 d21, q15, #6\n"
    "vqrshrun.s16 d18, q13, #6\n"
    "vqrshrun.s16 d19, q14, #6\n"
    "vmov.i8  q11, #255\n"
    "vzip.8   d16, d17\n"
    "vzip.8   d18, d19\n"
    "vzip.8   d20, d21\n"
    "vzip.8   q8, q10\n"
    "vzip.8   q9, q11\n"
    "vzip.16  q8, q9\n"
    "vzip.16  q10, q11\n"
    "vstmia   %[dst1]!, {d16-d23}\n"

    "subs     %[count], %[count], #16\n"
    "bge      1b\n"
    : [dst0] "+r"(dst0), [dst1] "+r"(dst1), [y0] "+r"(y0), [y1] "+r"(y1), [u] "+r"(u), [v] "+r"(v), [count] "+r"(count)
    : [cp] "r"(cp)
    : "q0", "q1", "q2", "q3", "q4", "q5", "q6", "q7",
      "q8", "q9", "q10", "q11", "q12", "q13", "q14", "q15",
      "cc", "memory");
}
