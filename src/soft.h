#pragma once
enum { SOFT_PADDING = 64, SOFT_WIDEST = 1280, SOFT_HIGHEST = 1024 };
typedef struct { const unsigned char *y, *u, *v; int row, uv_row, w, h; } soft_picture;
int soft_open(void);
int soft_decode(const unsigned char *p, int n, soft_picture *out);
void soft_close(void);
const char *soft_said(void);
