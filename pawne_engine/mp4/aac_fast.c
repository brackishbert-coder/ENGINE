/* HIGH-LEVEL, OUT-OF-SYSTEM WORK
 *
 * The scale factor path of the engine's AAC encoder, in C.
 *
 * aac_encoder.shape_channel picks one scale factor per band, and the choice is a shortest path: the
 * factor may move only by the steps the standard has a code for, and each move costs its code's bits.
 * The path was worked out with numpy, but every operation is on about sixty-five numbers, so almost all
 * of the time went on calling numpy rather than on arithmetic: it was four fifths of the audio encoder,
 * which is a quarter of a film's render.
 *
 * Only f64 addition and comparison happen here, in the same order as the Python, so the result is the
 * same to the bit. The cost matrix, which needs logarithms, is still worked out in numpy and passed in.
 *
 * Ties: the Python keeps the first delta that reaches a candidate (it updates on a strict <, walking the
 * deltas in sorted order), and numpy's argmin takes the first smallest. Both are matched exactly.
 */
#include <stdlib.h>
#include <stdint.h>

/* cost: nbands x ncands, row major. deltas and pens: ndeltas long, deltas sorted as the Python sorts them.
 * path: nbands long, filled with the chosen candidate index per band.
 * Returns 0, or -1 for bad arguments. */
int sf_path(int nbands, int ncands, const double *cost,
            int ndeltas, const int32_t *deltas, const double *pens,
            int32_t *path)
{
    if (nbands < 1 || ncands < 1 || ndeltas < 1) return -1;

    double *best = malloc((size_t)ncands * sizeof(double));
    double *next = malloc((size_t)ncands * sizeof(double));
    int32_t *back = NULL;
    if (nbands > 1) back = malloc((size_t)(nbands - 1) * ncands * sizeof(int32_t));
    if (!best || !next || (nbands > 1 && !back)) { free(best); free(next); free(back); return -1; }

    for (int j = 0; j < ncands; j++) best[j] = cost[j];

    for (int r = 1; r < nbands; r++) {
        int32_t *arg = back + (size_t)(r - 1) * ncands;
        for (int j = 0; j < ncands; j++) { next[j] = 1e18; arg[j] = 0; }
        for (int e = 0; e < ndeltas; e++) {
            const int d = deltas[e];
            const double pen = pens[e];
            /* every source j reaches exactly one target j + d, which is how the Python's slices line up */
            int lo = (d >= 0) ? 0 : -d;
            int hi = (d >= 0) ? ncands - d : ncands;
            for (int j = lo; j < hi; j++) {
                const double v = best[j] + pen;
                const int t = j + d;
                if (v < next[t]) { next[t] = v; arg[t] = j; }
            }
        }
        const double *row = cost + (size_t)r * ncands;
        for (int j = 0; j < ncands; j++) best[j] = next[j] + row[j];
    }

    int k = 0;                                   /* numpy's argmin: the first smallest */
    for (int j = 1; j < ncands; j++) if (best[j] < best[k]) k = j;
    path[nbands - 1] = k;
    for (int r = nbands - 2; r >= 0; r--) {
        k = back[(size_t)r * ncands + k];
        path[r] = k;
    }

    free(best); free(next); free(back);
    return 0;
}
