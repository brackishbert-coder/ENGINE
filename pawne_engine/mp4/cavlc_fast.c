/* HIGH-LEVEL, OUT-OF-SYSTEM WORK
 *
 * The per-macroblock half of the engine's H.264 P-slice writer, in C.
 *
 * Everything above this (the transform, the quantizer, the motion search, the rebuild) stays in numpy,
 * where it is already array work. What is left is a loop over every macroblock writing variable length
 * codes one at a time, which Python does slowly: it was 57% of a film's render time.
 *
 * This file writes exactly the bits h264_transform.py writes. The tables come from cavlc_tables.py
 * through build_cavlc_fast.py, so they cannot drift apart, and the Python path stays in place as the
 * reference: cavlc_fast.py can run both and compare, byte for byte.
 *
 * ITU-T Recommendation H.264, clauses 7.3.4, 7.3.5 and 9.2.
 */
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#include "cavlc_tables_generated.h"

/* ------------------------------------------------------------------ the bit sink */
typedef struct {
    uint8_t *buf;
    long cap;
    long len;        /* whole bytes written */
    uint32_t acc;    /* the bits not yet a whole byte, left aligned in the low `nbits` */
    int nbits;
    long bits;       /* how many bits in all: the readout the Python kept by summing string lengths */
    int overflow;
} Bits;

static void bits_init(Bits *b, uint8_t *buf, long cap)
{
    b->buf = buf; b->cap = cap; b->len = 0; b->acc = 0; b->nbits = 0; b->bits = 0; b->overflow = 0;
}

/* value's low n bits, most significant first; n <= 25 keeps the accumulator safe */
static void put(Bits *b, uint32_t value, int n)
{
    if (n <= 0) return;
    b->bits += n;
    b->acc = (b->acc << n) | (value & ((n >= 32) ? 0xFFFFFFFFu : ((1u << n) - 1u)));
    b->nbits += n;
    while (b->nbits >= 8) {
        b->nbits -= 8;
        if (b->len < b->cap) b->buf[b->len] = (uint8_t)(b->acc >> b->nbits);
        else b->overflow = 1;
        b->len++;
    }
}

/* n may need more than 25 bits: split it */
static void put_wide(Bits *b, uint32_t value, int n)
{
    while (n > 24) {
        n -= 24;
        put(b, value >> n, 24);
    }
    put(b, value, n);
}

static int bitlen(uint32_t v)
{
    int n = 0;
    while (v) { n++; v >>= 1; }
    return n;
}

/* unsigned Exp-Golomb: (n+1) in binary, preceded by that many less one zeros */
static void ue(Bits *b, uint32_t n)
{
    uint32_t v = n + 1;
    put_wide(b, v, 2 * bitlen(v) - 1);
}

static void se(Bits *b, int32_t n)
{
    ue(b, (n <= 0) ? (uint32_t)(-2 * n) : (uint32_t)(2 * n - 1));
}

/* `z` zeros then a one */
static void zeros_then_one(Bits *b, int z)
{
    while (z >= 24) { put(b, 0, 24); z -= 24; }
    put(b, 1, z + 1);
}

/* ------------------------------------------------------------------ one block, clause 9.2 */
static int write_block(Bits *b, const int32_t *coeffs, int nC, int max_coeff)
{
    int nz[16], total = 0, i, j;
    for (i = 0; i < max_coeff; i++)
        if (coeffs[i]) nz[total++] = i;

    int t1 = 0;
    for (i = total - 1; i >= 0; i--) {
        int v = coeffs[nz[i]];
        if ((v == 1 || v == -1) && t1 < 3) t1++;
        else break;
    }

    if (nC == -1) {
        put(b, CHROMA_DC_COEFF_TOKEN_BITS[total * 4 + t1], CHROMA_DC_COEFF_TOKEN_LEN[total * 4 + t1]);
    } else {
        int k = (nC < 2) ? 0 : (nC < 4) ? 1 : (nC < 8) ? 2 : 3;
        put(b, COEFF_TOKEN_BITS[k][total * 4 + t1], COEFF_TOKEN_LEN[k][total * 4 + t1]);
    }
    if (total == 0) return 0;

    int32_t levels[16];
    for (j = 0; j < total; j++) levels[j] = coeffs[nz[total - 1 - j]];   /* highest frequency first */

    for (j = 0; j < t1; j++) put(b, levels[j] < 0 ? 1 : 0, 1);

    int sl = (total > 10 && t1 < 3) ? 1 : 0;
    for (j = t1; j < total; j++) {
        int32_t lv = levels[j];
        int32_t code = (lv > 0) ? (2 * lv - 2) : (-2 * lv - 1);
        if (j == t1 && t1 < 3) code -= 2;
        if (sl == 0) {
            if (code < 14) {
                zeros_then_one(b, code);
            } else if (code < 30) {
                zeros_then_one(b, 14);
                put(b, (uint32_t)(code - 14), 4);
            } else {
                if (code - 30 >= 4096) return -1;          /* level too large for Baseline CAVLC */
                zeros_then_one(b, 15);
                put(b, (uint32_t)(code - 30), 12);
            }
        } else {
            if (code < (15 << sl)) {
                zeros_then_one(b, code >> sl);
                put(b, (uint32_t)(code & ((1 << sl) - 1)), sl);
            } else {
                if (code - (15 << sl) >= 4096) return -1;
                zeros_then_one(b, 15);
                put(b, (uint32_t)(code - (15 << sl)), 12);
            }
        }
        if (sl == 0) sl = 1;
        int32_t a = lv < 0 ? -lv : lv;
        if (a > (3 << (sl - 1)) && sl < 6) sl++;
    }

    int tz;
    if (total < max_coeff) {
        tz = nz[total - 1] + 1 - total;
        if (nC == -1)
            put(b, CHROMA_DC_TOTAL_ZEROS_BITS[total - 1][tz], CHROMA_DC_TOTAL_ZEROS_LEN[total - 1][tz]);
        else
            put(b, TOTAL_ZEROS_BITS[total - 1][tz], TOTAL_ZEROS_LEN[total - 1][tz]);
    } else {
        tz = 0;
    }

    int left = tz;
    for (j = 0; j < total - 1; j++) {
        if (left <= 0) break;
        int run = nz[total - 1 - j] - nz[total - 2 - j] - 1;
        int r = (left < 7 ? left : 7) - 1;
        put(b, RUN_BITS[r][run], RUN_LEN[r][run]);
        left -= run;
    }
    return total;
}

/* ------------------------------------------------------------------ motion vector prediction, clause 8.4.1.3 */
static int32_t median3(int32_t a, int32_t b, int32_t c)
{
    if (a > b) { int32_t t = a; a = b; b = t; }
    if (b > c) { int32_t t = b; b = c; c = t; }
    if (a > b) { int32_t t = a; a = b; b = t; }
    return b;
}

static void mv_pred(const int32_t *mvg, int my, int mx, int mbw,
                    int32_t pred[2], int32_t skipmv[2])
{
    /* every macroblock already visited has a vector, so availability is the raster bound */
    int haveA = mx > 0, haveB = my > 0, haveC = (my > 0 && mx + 1 < mbw), haveD = (my > 0 && mx > 0);
    const int32_t *A = haveA ? &mvg[(my * mbw + mx - 1) * 2] : NULL;
    const int32_t *B = haveB ? &mvg[((my - 1) * mbw + mx) * 2] : NULL;
    const int32_t *C = haveC ? &mvg[((my - 1) * mbw + mx + 1) * 2] : NULL;
    if (!C) C = haveD ? &mvg[((my - 1) * mbw + mx - 1) * 2] : NULL;
    if (!B && !C && A) { B = A; C = A; }

    int n = (A ? 1 : 0) + (B ? 1 : 0) + (C ? 1 : 0);
    if (n == 1) {
        const int32_t *only = A ? A : (B ? B : C);
        pred[0] = only[0]; pred[1] = only[1];
    } else {
        int32_t a0 = A ? A[0] : 0, a1 = A ? A[1] : 0;
        int32_t b0 = B ? B[0] : 0, b1 = B ? B[1] : 0;
        int32_t c0 = C ? C[0] : 0, c1 = C ? C[1] : 0;
        pred[0] = median3(a0, b0, c0);
        pred[1] = median3(a1, b1, c1);
    }

    const int32_t *Araw = haveA ? &mvg[(my * mbw + mx - 1) * 2] : NULL;
    const int32_t *Braw = haveB ? &mvg[((my - 1) * mbw + mx) * 2] : NULL;
    if (!Araw || !Braw || (Araw[0] == 0 && Araw[1] == 0) || (Braw[0] == 0 && Braw[1] == 0)) {
        skipmv[0] = 0; skipmv[1] = 0;
    } else {
        skipmv[0] = pred[0]; skipmv[1] = pred[1];
    }
}

static int nC_of(const int16_t *grid, int by, int bx, int width)
{
    int haveA = bx > 0, haveB = by > 0;
    int a = haveA ? grid[by * width + bx - 1] : 0;
    int b = haveB ? grid[(by - 1) * width + bx] : 0;
    if (haveA && haveB) return (a + b + 1) >> 1;
    if (haveA) return a;
    if (haveB) return b;
    return 0;
}

/* ------------------------------------------------------------------ the whole slice */
/* Returns the number of bytes of RBSP written, or a negative number on a problem:
 *   -1 a level too large for Baseline CAVLC,  -2 the output buffer was too small,  -3 bad arguments.
 */
int encode_p_slice(int mbh, int mbw, int qp, int since_idr,
                   const int32_t *zl, const int32_t *zc0, const int32_t *zc1,
                   const int32_t *dc0, const int32_t *dc1,
                   const int32_t *cbp, const int32_t *mv,
                   int nregions, const int32_t *region_x0, const int32_t *region_x1,
                   int64_t *region_bits, int32_t *counts,
                   uint8_t *out, long out_cap)
{
    if (mbh <= 0 || mbw <= 0 || nregions <= 0) return -3;
    const int lw = mbw * 4;                 /* luma blocks across */
    const int cw = mbw * 2;                 /* chroma blocks across */
    int16_t *tcl = calloc((size_t)(mbh * 4) * lw, sizeof(int16_t));
    int16_t *tcc0 = calloc((size_t)(mbh * 2) * cw, sizeof(int16_t));
    int16_t *tcc1 = calloc((size_t)(mbh * 2) * cw, sizeof(int16_t));
    int32_t *mvg = calloc((size_t)mbh * mbw * 2, sizeof(int32_t));
    if (!tcl || !tcc0 || !tcc1 || !mvg) { free(tcl); free(tcc0); free(tcc1); free(mvg); return -3; }

    /* which region every macroblock column falls in, worked out once instead of per macroblock */
    int *region_of = calloc((size_t)mbw, sizeof(int));
    if (!region_of) { free(tcl); free(tcc0); free(tcc1); free(mvg); return -3; }
    for (int mx = 0; mx < mbw; mx++) {
        region_of[mx] = 0;
        for (int r = 0; r < nregions; r++)
            if (region_x0[r] <= mx * 16 && mx * 16 < region_x1[r]) { region_of[mx] = r; break; }
    }

    Bits B;
    bits_init(&B, out, out_cap);

    /* slice header: first_mb 0, slice_type P (all slices P), pps 0, frame_num since the keyframe,
       no reference override, no list change, no adaptive marking, the quantizer, deblocking off */
    ue(&B, 0); ue(&B, 5); ue(&B, 0); put(&B, (uint32_t)(since_idr & 15), 4);
    put(&B, 0, 1); put(&B, 0, 1); put(&B, 0, 1); se(&B, qp - 26); ue(&B, 1);

    int rc = 0;
    long run = 0, coded = 0;
    for (int my = 0; my < mbh && rc == 0; my++) {
        for (int mx = 0; mx < mbw; mx++) {
            const int at = my * mbw + mx;
            const int cp = cbp[at];
            int32_t m[2] = { mv[at * 2], mv[at * 2 + 1] };
            int32_t pred[2], skipmv[2];
            mv_pred(mvg, my, mx, mbw, pred, skipmv);
            const long bits_before = B.bits;
            mvg[at * 2] = m[0]; mvg[at * 2 + 1] = m[1];

            if (cp == 0 && m[0] == skipmv[0] && m[1] == skipmv[1]) { run++; continue; }

            ue(&B, (uint32_t)run); run = 0; coded++;
            ue(&B, 0); se(&B, m[0] - pred[0]); se(&B, m[1] - pred[1]);
            ue(&B, (uint32_t)CBP_TO_CODE[cp]);
            if (cp) se(&B, 0);

            for (int b8 = 0; b8 < 4; b8++) {
                if (!((cp >> b8) & 1)) continue;
                for (int b4 = 0; b4 < 4; b4++) {
                    int by = my * 4 + (b8 / 2) * 2 + b4 / 2;
                    int bx = mx * 4 + (b8 % 2) * 2 + b4 % 2;
                    int got = write_block(&B, &zl[((size_t)by * lw + bx) * 16], nC_of(tcl, by, bx, lw), 16);
                    if (got < 0) { rc = -1; break; }
                    tcl[by * lw + bx] = (int16_t)got;
                }
                if (rc) break;
            }
            if (rc) break;

            int ccp = cp >> 4;
            if (ccp) {
                if (write_block(&B, &dc0[at * 4], -1, 4) < 0) { rc = -1; break; }
                if (write_block(&B, &dc1[at * 4], -1, 4) < 0) { rc = -1; break; }
            }
            if (ccp == 2) {
                for (int k = 0; k < 2 && rc == 0; k++) {
                    const int32_t *zc = k ? zc1 : zc0;
                    int16_t *grid = k ? tcc1 : tcc0;
                    for (int b4 = 0; b4 < 4; b4++) {
                        int by = my * 2 + b4 / 2;
                        int bx = mx * 2 + b4 % 2;
                        int got = write_block(&B, &zc[((size_t)by * cw + bx) * 16 + 1], nC_of(grid, by, bx, cw), 15);
                        if (got < 0) { rc = -1; break; }
                        grid[by * cw + bx] = (int16_t)got;
                    }
                }
            }
            if (rc) break;
            region_bits[region_of[mx]] += B.bits - bits_before;
        }
    }
    if (rc == 0 && run) ue(&B, (uint32_t)run);

    /* rbsp_trailing_bits: a one, then zeros to the byte */
    if (rc == 0) {
        put(&B, 1, 1);
        if (B.nbits) put(&B, 0, 8 - B.nbits);
    }

    counts[0] = (int32_t)coded;
    counts[1] = (int32_t)((long)mbh * mbw - coded);

    free(tcl); free(tcc0); free(tcc1); free(mvg); free(region_of);
    if (rc) return rc;
    if (B.overflow) return -2;
    return (int)B.len;
}
