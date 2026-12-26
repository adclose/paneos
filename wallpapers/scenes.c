// SPDX-License-Identifier: GPL-3.0-or-later
// PaneOS moving wallpapers: five original, seamlessly looping scenes, computed from scratch.
// gcc -O3 -march=native -ffast-math -fopenmp scenes.c -o scenes -lm
// ./scenes <dunes|peaks|aurora|ocean|silk> <width> <height> <frames> [from] [to]   -> raw rgb24 on stdout (frames from..to-1; all by default)
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { float x, y, z; } v3;
#define TAU 6.28318530718f
static inline v3 V(float x, float y, float z) { return (v3){x, y, z}; }
static inline v3 add(v3 a, v3 b) { return V(a.x + b.x, a.y + b.y, a.z + b.z); }
static inline v3 mul(v3 a, float k) { return V(a.x * k, a.y * k, a.z * k); }
static inline v3 had(v3 a, v3 b) { return V(a.x * b.x, a.y * b.y, a.z * b.z); }
static inline v3 mix3(v3 a, v3 b, float t) { return add(mul(a, 1 - t), mul(b, t)); }
static inline float dot(v3 a, v3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline v3 norm(v3 a) { return mul(a, 1 / sqrtf(dot(a, a) + 1e-20f)); }
static inline float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float sat(float x) { return clampf(x, 0, 1); }
static inline float sstep(float a, float b, float x) { x = sat((x - a) / (b - a)); return x * x * (3 - 2 * x); }
static inline float mixf(float a, float b, float t) { return a + (b - a) * t; }
static inline uint32_t hash(uint32_t x, uint32_t y, uint32_t s) { x = x * 374761393u + y * 668265263u + s * 2246822519u; x = (x ^ (x >> 13)) * 1274126177u; x = (x ^ (x >> 16)) * 2654435761u; return x ^ (x >> 15); }
static inline float h01(uint32_t x, uint32_t y, uint32_t s) { return hash(x, y, s) * (1.f / 4294967296.f); }
static inline int wrap(int a, int n) { a %= n; return a < 0 ? a + n : a; }
// gradient noise with period p (integer lattice), about -1..1
static float gn(float x, float y, int px, int py, uint32_t s) {
    int xi = (int)floorf(x), yi = (int)floorf(y); float fx = x - xi, fy = y - yi, r[4];
    for (int k = 0; k < 4; k++) { int dx = k & 1, dy = k >> 1; float a = TAU * h01(wrap(xi + dx, px), wrap(yi + dy, py), s); r[k] = cosf(a) * (fx - dx) + sinf(a) * (fy - dy); }
    float u = fx * fx * fx * (fx * (fx * 6 - 15) + 10), v = fy * fy * fy * (fy * (fy * 6 - 15) + 10);
    return 1.5f * mixf(mixf(r[0], r[1], u), mixf(r[2], r[3], u), v);
}
static float fbm(float x, float y, int p, int oct, uint32_t s) { float a = .5f, t = 0; for (int i = 0; i < oct; i++) { t += a * gn(x, y, p, p, s + i); x *= 2; y *= 2; p *= 2; a *= .5f; } return t; }
static float ridge(float x, float y, int p, int oct, uint32_t s) { float a = .5f, t = 0, w = 1; for (int i = 0; i < oct; i++) { float n = 1 - fabsf(gn(x, y, p, p, s + i)); n *= n; n *= w; w = sat(n * 1.6f); t += a * n; x *= 2; y *= 2; p *= 2; a *= .48f; } return t; }

// ---- square periodic maps
typedef struct { int n; float *h; v3 *c; } map;
static map newmap(int n) { return (map){n, calloc((size_t)n * n, 4), calloc((size_t)n * n, sizeof(v3))}; }
#define AT(m, i, j) ((size_t)((j) & ((m).n - 1)) * (m).n + ((i) & ((m).n - 1)))
static inline float sh(const map *m, float u, float v) { // u, v in periods
    u *= m->n; v *= m->n; float a = floorf(u), b = floorf(v); int i = a, j = b; u -= a; v -= b;
    return mixf(mixf(m->h[AT(*m, i, j)], m->h[AT(*m, i + 1, j)], u), mixf(m->h[AT(*m, i, j + 1)], m->h[AT(*m, i + 1, j + 1)], u), v);
}
static inline v3 sc(const map *m, float u, float v) {
    u *= m->n; v *= m->n; float a = floorf(u), b = floorf(v); int i = a, j = b; u -= a; v -= b;
    return mix3(mix3(m->c[AT(*m, i, j)], m->c[AT(*m, i + 1, j)], u), mix3(m->c[AT(*m, i, j + 1)], m->c[AT(*m, i + 1, j + 1)], u), v);
}
static map half(const map *m) { map r = newmap(m->n / 2);
    for (int j = 0; j < r.n; j++) for (int i = 0; i < r.n; i++) { size_t k = AT(r, i, j); v3 c = V(0, 0, 0); float h = 0;
        for (int q = 0; q < 4; q++) { size_t s = AT(*m, 2 * i + (q & 1), 2 * j + (q >> 1)); h += m->h[s]; c = add(c, m->c[s]); } r.h[k] = h / 4; r.c[k] = mul(c, .25f); }
    return r; }
#define LEV 7
static void pyramid(map *l) { for (int i = 1; i < LEV; i++) l[i] = half(&l[i - 1]); }
static float shadow(const map *m, float u, float v, float P, v3 sun, float soft, float maxh) { // sunlight reaching a point of a height map
    float h = sh(m, u, v) + .002f, s = 1, t = P / m->n * 2; float f = 1 / sqrtf(sun.x * sun.x + sun.z * sun.z);
    for (int i = 0; i < 260; i++) { float y = h + sun.y * f * t; if (y > maxh) break; float d = y - sh(m, u + sun.x * f * t / P, v + sun.z * f * t / P); s = fminf(s, .5f + .5f * soft * d / t); if (s <= 0) return 0; t += fmaxf(P / m->n * 1.5f, t * .035f); }
    return sat(s) * sat(s) * (3 - 2 * sat(s)); }
static v3 mapnormal(const map *m, int i, int j, float P) { float e = P / m->n; return norm(V(m->h[AT(*m, i - 1, j)] - m->h[AT(*m, i + 1, j)], 2 * e, m->h[AT(*m, i, j - 1)] - m->h[AT(*m, i, j + 1)])); }

static int W, H, F, from, to; static float *img; // linear rgb
static uint8_t *out; static float expo = 1, satu = 1.12f;
static inline float tone(float x) { x = fmaxf(x, 0); x = x * (2.51f * x + .03f) / (x * (2.43f * x + .59f) + .14f); return powf(sat(x), 1 / 2.2f); }
static void put(int f) {
    #pragma omp parallel for
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { float *p = img + 3 * ((size_t)y * W + x); float vx = (x + .5f) / W - .5f, vy = (y + .5f) / H - .5f, vig = 1 - .28f * (vx * vx + vy * vy);
        float d = h01(x, y, 7) + h01(x, y, 1007) - 1, lum = .2126f * p[0] + .7152f * p[1] + .0722f * p[2]; for (int k = 0; k < 3; k++) out[3 * ((size_t)y * W + x) + k] = clampf(tone(fmaxf(lum + (p[k] - lum) * satu, 0) * vig * expo) * 255 + .5f + d * .9f, 0, 255); }
    fwrite(out, 1, (size_t)W * H * 3, stdout); (void)f;
}
#define PX(x, y) (*(v3 *)(img + 3 * ((size_t)(y) * W + (x))))

// ---- terrain flight: each screen column is one vertical slice of the world, drawn front to back
typedef struct { map lev[LEV], cl[LEV]; float P, cam, hor, fov, haze, clampy; int clouds; v3 sun; } land;
typedef v3 (*skyf)(v3 d, float t);
static void fly(land *L, skyf sky, v3 hz, v3 hzsun, float t) {
    const int SS = 2; float asp = (float)W / H; int hh = H * SS;
    #pragma omp parallel
    { v3 *col = malloc(hh * sizeof(v3));
    #pragma omp for schedule(dynamic, 8)
    for (int x = 0; x < W; x++) { v3 acc[2];  (void)acc;
        for (int y = 0; y < H; y++) PX(x, y) = V(0, 0, 0);
        for (int sx = 0; sx < SS; sx++) {
            float dx = ((x + (sx + .5f) / SS) / W * 2 - 1) * asp * L->fov, dl = sqrtf(1 + dx * dx); v3 far = sky(norm(V(dx, .004f, 1)), t);
            float cz = t * L->P, cx = .37f * L->P; int filled = hh, joined = 0; v3 pc = V(0, 0, 0); float z = .06f, sdot = dx * L->sun.x + L->sun.z;
            while (filled > 0 && z < 60 * L->P / 6) {
                float dz = fmaxf(.0011f, z * .0021f), wz = cz + z, wx = cx + dx * z, foot = fmaxf(dz, 2 * L->fov * z * 1.4f / H);
                float lf = clampf(log2f(foot * L->lev[0].n / L->P), 0, LEV - 1.01f); int l0 = lf; float lt = lf - l0;
                float u = wx / L->P, v = wz / L->P, h = mixf(sh(&L->lev[l0], u, v), sh(&L->lev[l0 + 1], u, v), lt), a = 0, ch = 0;
                float top = h;
                if (L->clouds) { ch = mixf(sh(&L->cl[l0], u + t, v), sh(&L->cl[l0 + 1], u + t, v), lt); a = sstep(-.045f, .060f, ch - h); top = mixf(h, fmaxf(ch, h), a); }
                float sy = (L->hor - (top - L->cam) / (z * 2 * L->fov)) * hh; int yi = sy < 0 ? 0 : (int)ceilf(sy);
                if (yi < filled) {
                    v3 c = mix3(sc(&L->lev[l0], u, v), sc(&L->lev[l0 + 1], u, v), lt);
                    if (a > 0) c = mix3(c, mix3(sc(&L->cl[l0], u + t, v), sc(&L->cl[l0 + 1], u + t, v), lt), a);
                    float fog = 1 - expf(-powf(z * dl * L->haze, 1.5f)); v3 d = norm(V(dx, 0, 1)); float s = sat(dot(d, norm(V(L->sun.x, 0, L->sun.z)))); (void)sdot;
                    c = mix3(c, mix3(mix3(hz, hzsun, s * s * s), far, sstep(.35f, .97f, fog)), fog);
                    for (int y = yi; y < filled; y++) col[y] = joined ? mix3(c, pc, (y - yi + .5f) / (filled - yi)) : c;
                    filled = yi; pc = c; joined = 1;
                } else joined = 0;
                z += dz;
            }
            for (int y = 0; y < filled; y++) { v3 d = norm(V(dx, (L->hor - (y + .5f) / hh) * 2 * L->fov, 1)); col[y] = sky(d, t); }
            for (int y = 0; y < H; y++) PX(x, y) = add(PX(x, y), mul(add(col[2 * y], col[2 * y + 1]), .25f));
        } }
    free(col); }
}
static map skymap; // a periodic field for clouds in the sky
static float skycloud(v3 d, float t, float sc_, float lift) { float k = sc_ / (d.y + lift); return sh(&skymap, d.x * k + t, d.z * k); }

// ---- 1. dunes
static v3 dsun; static v3 dunesky(v3 d, float t) { float y = sat(d.y * 2.2f); v3 c = mix3(V(1.15f, .60f, .33f), V(.20f, .34f, .62f), powf(y, .55f)); float s = sat(dot(d, dsun)); c = add(c, mul(V(1.f, .50f, .20f), .55f * powf(s, 6) + 1.2f * powf(s, 90))); if (s > .99965f) c = add(c, mul(V(6, 4, 2.4f), sstep(.99965f, .9998f, s)));
    float k = sstep(.50f, .82f, skycloud(d, t, .10f, .10f)) * sstep(.02f, .12f, d.y) * .55f; return mix3(c, add(mul(V(1.25f, .72f, .50f), .85f), mul(V(1, .5f, .25f), powf(s, 8))), k); }
static void dunes(void) {
    int n = 4096; land L = {.P = 6, .cam = 1.12f, .hor = .40f, .fov = .50f, .haze = .085f, .sun = norm(V(-.34f, .155f, .92f))}; dsun = L.sun; expo = .50f; satu = 1.2f; map m = L.lev[0] = newmap(n);
    #pragma omp parallel for schedule(dynamic, 16)
    for (int j = 0; j < n; j++) for (int i = 0; i < n; i++) { float x = 6.f * i / n, y = 6.f * j / n;
        float wx = x + .42f * fbm(x * .5f, y * .5f, 3, 3, 11), wy = y + .42f * fbm(x * .5f + 9, y * .5f, 3, 3, 21);
        // crescent ridges: a long windward slope and a steep slip face, warped into one another
        float a = wx * 1.f + wy * .5f + .35f * gn(wx * .5f, wy * .5f, 3, 3, 31); a -= floorf(a); float saw = a < .74f ? sstep(0, .80f, a) * 1.0175f : powf(1 - (a - .74f) / .26f, 1.35f);
        float b = wx * .5f - wy * 1.f + .4f * gn(wx, wy, 6, 6, 41); b -= floorf(b); float s2 = b < .7f ? b / .7f : 1 - (b - .7f) / .3f; s2 = s2 * s2 * (3 - 2 * s2);
        float amp = .55f + .45f * sat(.5f + 1.1f * gn(x * .5f, y * .5f, 3, 3, 51)); m.h[AT(m, i, j)] = .47f * amp * saw + .13f * s2 * (1 - .5f * saw) + .12f * fbm(x * .5f, y * .5f, 3, 2, 61); }
    #pragma omp parallel for schedule(dynamic, 16)
    for (int j = 0; j < n; j++) for (int i = 0; i < n; i++) { size_t k = AT(m, i, j); float x = 6.f * i / n, y = 6.f * j / n; v3 N = mapnormal(&m, i, j, 6);
        float rp = sinf(TAU * (x * 34 + y * 12 + 1.7f * gn(x * 4, y * 4, 24, 24, 71) + .5f * gn(x * 12, y * 12, 72, 72, 72))) * sstep(.8f, .97f, N.y); N = norm(add(N, mul(V(.94f, 0, .33f), .11f * rp)));
        float s = shadow(&m, i / (float)n, j / (float)n, 6, L.sun, 26, .9f), l = sat(dot(N, L.sun)); float g = .94f + .06f * fbm(x * 40, y * 40, 240, 2, 81);
        v3 alb = mul(mix3(V(.80f, .44f, .22f), V(.90f, .56f, .31f), sat(m.h[k] * 1.6f)), g);
        v3 li = add(mul(V(3.6f, 2.25f, 1.25f), l * s), add(mul(V(.20f, .25f, .42f), .5f + .5f * N.y), mul(V(.42f, .20f, .10f), .5f - .5f * N.x * .8f))); m.c[k] = mul(had(alb, li), .80f); }
    pyramid(L.lev); for (int f = 0; f < F; f++) if (f >= from && f < to) { fly(&L, dunesky, V(.86f, .53f, .38f), V(1.30f, .76f, .42f), (float)f / F); put(f); }
}
// ---- 2. peaks above a sea of clouds
static v3 psun; static v3 peaksky(v3 d, float t) { float y = sat(d.y * 1.9f); v3 c = mix3(V(1.05f, .62f, .52f), V(.13f, .25f, .56f), powf(y, .50f)); c = mix3(c, V(.72f, .46f, .62f), .55f * expf(-powf((y - .14f) / .12f, 2))); float s = sat(dot(d, psun)); c = add(c, mul(V(1.f, .52f, .26f), .50f * powf(s, 5) + .9f * powf(s, 60)));
    float k = sstep(.52f, .9f, skycloud(d, t, .13f, .08f)) * sstep(.03f, .16f, d.y) * .6f; return mix3(c, add(V(.95f, .62f, .62f), mul(V(.9f, .4f, .2f), powf(s, 6))), k); }
static void peaks(void) {
    int n = 4096; land L = {.P = 6, .cam = .74f, .hor = .36f, .fov = .50f, .haze = .070f, .clouds = 1, .sun = norm(V(.86f, .30f, -.20f))}; psun = L.sun; expo = .64f; satu = 1.15f; map m = L.lev[0] = newmap(n), c = L.cl[0] = newmap(n);
    #pragma omp parallel for schedule(dynamic, 16)
    for (int j = 0; j < n; j++) for (int i = 0; i < n; i++) { float x = 6.f * i / n, y = 6.f * j / n;
        float wx = x + .16f * fbm(x, y, 6, 4, 111), wy = y + .16f * fbm(x + 3, y, 6, 4, 121); float big = sat(.42f + 1.05f * gn(x * .5f + .2f, y * .5f, 3, 3, 134));
        { float rg = ridge(wx, wy, 6, 9, 141), soft = 1 - fabsf(gn(wx, wy, 6, 6, 141)); m.h[AT(m, i, j)] = (.52f * rg + .20f * soft * soft + .16f * big) * (.18f + .95f * big); float side = fabsf(x - .37f * 6); if (side > 3) side = 6 - side; side += .22f * gn(y * .5f, 1.5f, 3, 4, 137); m.h[AT(m, i, j)] *= .16f + .84f * sstep(.02f, 1.15f, side); }
        float q = 0, a = .5f; int p = 9; float cx = x * 1.5f + .3f * fbm(x, y, 6, 3, 151), cy = y * 1.5f + .3f * fbm(x, y + 2, 6, 3, 161); for (int o = 0; o < 7; o++) { q += a * fabsf(gn(cx, cy, p, p, 171 + o)); cx *= 2; cy *= 2; p *= 2; a *= .5f; }
        c.h[AT(c, i, j)] = .205f + .17f * q + .05f * gn(x * .5f, y * .5f, 3, 3, 181); }
    #pragma omp parallel for schedule(dynamic, 16)
    for (int j = 0; j < n; j++) for (int i = 0; i < n; i++) { size_t k = AT(m, i, j); float x = 6.f * i / n, y = 6.f * j / n, u = i / (float)n, v = j / (float)n; v3 N = mapnormal(&m, i, j, 6);
        float s = shadow(&m, u, v, 6, L.sun, 22, 1.5f), l = sat(dot(N, L.sun)); float sn = sstep(.40f, .62f, N.y + .16f * fbm(x * 6, y * 6, 36, 4, 191) + .30f * (m.h[k] - .32f));
        v3 rock = mul(mix3(V(.17f, .13f, .14f), V(.30f, .23f, .22f), .5f + .5f * fbm(x * 9, y * 9, 54, 4, 201)), 1), alb = mix3(rock, V(.90f, .91f, .97f), sn);
        m.c[k] = mul(had(alb, add(mul(V(3.5f, 1.95f, 1.25f), l * s), add(mul(V(.30f, .36f, .62f), .55f + .45f * N.y), mul(V(.30f, .18f, .20f), .5f - .5f * N.y)))), .74f);
        k = AT(c, i, j); N = mapnormal(&c, i, j, 6); N = norm(V(N.x * .8f, N.y, N.z * .8f)); s = .35f + .65f * shadow(&c, u, v, 6, L.sun, 5, .7f); l = sat(dot(N, L.sun) * .72f + .28f); float d = sat((c.h[k] - .20f) * 6);
        c.c[k] = add(mul(V(2.05f, 1.18f, .88f), l * s * .78f), mul(mix3(V(.24f, .25f, .44f), V(.40f, .39f, .58f), d), .85f)); }
    pyramid(L.lev); pyramid(L.cl); for (int f = 0; f < F; f++) if (f >= from && f < to) { fly(&L, peaksky, V(.80f, .56f, .60f), V(1.25f, .74f, .52f), (float)f / F); put(f); }
}
// ---- 3. aurora over a lake
#define AN 1024
static float adn[AN * AN];
static v3 night(v3 d, float t, float blur) { // sky with stars and curtains of light; d is a unit vector looking along +z
    float y = sat(d.y); v3 c = mix3(V(.020f, .050f, .085f), V(.004f, .010f, .030f), powf(y, .5f)); c = add(c, mul(V(.02f, .075f, .070f), expf(-y * 7)));
    if (blur < .5f && d.y > 0) { float az = atan2f(d.x, d.z) * 210, el = asinf(d.y) * 210; int i = floorf(az), j = floorf(el); for (int q = 0; q < 9; q++) { int a = i + q % 3 - 1, b = j + q / 3 - 1; float r = h01(a + 5000, b, 3); if (r > .955f) { float fx = az - a - h01(a + 5000, b, 4), fy = el - b - h01(a + 5000, b, 5), m = powf((r - .955f) / .045f, 5), tw = .8f + .2f * sinf(TAU * (t * (int)(4 + 7 * h01(a + 5000, b, 6)) + h01(a + 5000, b, 8))); c = add(c, mul(mix3(V(.75f, .85f, 1.1f), V(1.1f, .92f, .75f), h01(a + 5000, b, 9)), (.10f + 2.6f * m) * tw * expf(-(fx * fx + fy * fy) * (52 - 26 * m)))); } } }
    v3 g = V(0, 0, 0); float dy = fmaxf(d.y, .012f), jit = h01((uint32_t)(int)(d.x * 9e5f), (uint32_t)(int)(d.y * 9e5f), 77);
    for (int k = 0; k < 64; k++) { float h = (k + jit) / 64, r = (1 + h * .75f) / (dy + .06f) * .115f; float u = d.x * r + .5f, v = d.z * r; u -= floorf(u); v -= floorf(v); u *= AN; v *= AN; int i = u, j = v; float fu = u - i, fv = v - j;
        #define A(a, b) adn[((b) & (AN - 1)) * AN + ((a) & (AN - 1))]
        float a = mixf(mixf(A(i, j), A(i + 1, j), fu), mixf(A(i, j + 1), A(i + 1, j + 1), fu), fv); float e = a * (expf(-h * 3.1f) * sstep(0, .07f, h));
        v3 q = mix3(mix3(V(.05f, 1.15f, .46f), V(.05f, .80f, .95f), sstep(.12f, .45f, h)), V(.62f, .16f, .95f), sstep(.36f, .9f, h)); g = add(g, mul(q, e)); }
    return add(c, mul(g, .127f * sstep(.0f, .13f, d.y) * (1 - .45f * sstep(.35f, .8f, d.y)))); }
static float *ridgeh[3];
static void aurora(void) {
    expo = .80f; satu = 1.1f;
    int rw = W * 2; for (int r = 0; r < 3; r++) { ridgeh[r] = malloc(rw * 4); for (int i = 0; i < rw; i++) { float x = (float)i / rw * (5 + 3 * r); ridgeh[r][i] = (r == 0 ? .135f : r == 1 ? .062f : .024f) * (.30f + 1.15f * (.65f * ridge(x * 1.4f + 3 * r, 7.3f * r + .4f, 64, 7, 300 + 20 * r) + .35f * (.5f + gn(x * .6f, 3.3f * r + .2f, 64, 64, 330 + r)))) * (r == 0 ? .50f + .85f * expf(-powf((float)i / rw - .70f, 2) * 22) + .30f * expf(-powf((float)i / rw - .16f, 2) * 60) : 1) + (r == 2 ? .006f * h01(i / 3, 1, 9) * (.5f + h01(i, 2, 9)) : 0); } }
    int sw = W / 2, sH = H / 2; v3 *skyb = malloc(sizeof(v3) * sw * sH); float horizon = .660f, fov = .60f, asp = (float)W / H;
    for (int f = 0; f < F; f++) if (f >= from && f < to) { float t = (float)f / F, ca = cosf(TAU * t), sa = sinf(TAU * t);
        #pragma omp parallel for
        for (int j = 0; j < AN; j++) for (int i = 0; i < AN; i++) { float x = 4.f * i / AN, y = 4.f * j / AN;
            float wx = x + .55f * gn(x + .30f * ca, y + .30f * sa, 4, 4, 401) + .16f * gn(x * 3 + .5f * sa, y * 3 + .5f * ca, 12, 12, 402), wy = y + .55f * gn(x + .30f * sa, y - .30f * ca, 4, 4, 403);
            float l1 = 1 - fabsf(gn(wx * .5f, wy * 1.5f, 2, 6, 404)) * 1.0f, l2 = 1 - fabsf(gn(wx * .5f + 5, wy + 2, 2, 4, 405)); l1 = powf(sat(l1), 34); l2 = powf(sat(l2), 60);
            float ray = .55f + .75f * sat(.5f + .8f * gn(x * 16 + 1.2f * ca, y * 5 + 1.2f * sa, 64, 20, 406)) * sat(.6f + .8f * gn(x * 5 + .6f * sa, y * 2, 20, 8, 407)); adn[j * AN + i] = (1.25f * l1 + .75f * l2) * ray * sat(.50f + 1.3f * gn(x * .5f + .2f * ca, y * .5f + .2f * sa, 2, 2, 408)); }
        // curtains and glow at half size (they are soft); stars, ridges and water at full size
        #pragma omp parallel for schedule(dynamic, 8)
        for (int y = 0; y < sH; y++) for (int x = 0; x < sw; x++) { v3 d = norm(V(((x + .5f) / sw * 2 - 1) * asp * fov, (horizon - (y + .5f) / sH * horizon * 1.02f) * 2 * fov, 1)); skyb[y * sw + x] = night(d, t, 1); }
        #pragma omp parallel for schedule(dynamic, 8)
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { float fy = (y + .5f) / H, fx = (x + .5f) / W, sx = fx, elev = horizon - fy; v3 c; float dim = 1; int water = elev < 0;
            if (water) { float z = .05f / (-elev + .0035f), X = (fx - .5f) * z * 3.2f, near = sat(-elev * 3.2f);
                float w1 = gn(X * 5 + 3 * ca, z * 16 + 3 * sa, 4096, 4096, 501), w2 = gn(X * 17 + 4 * sa, z * 46 + 4 * ca, 4096, 4096, 502), w3 = gn(X * 2.2f + sa, z * 5 + 1.4f * ca, 4096, 4096, 503); float at = 1 / (1 + z * z * .55f);
                elev = -elev * .96f + (.012f * w3 + .010f * w1 + .005f * w2 * at) * (.35f + 1.3f * near); sx += (.0035f * w1 + .002f * w2 * at) * (.4f + near); if (elev < 0) elev = -elev; dim = .60f - .28f * near; }
            float px = clampf(sx * sw - .5f, 0, sw - 1.001f), py = clampf((horizon - elev) / (horizon * 1.02f) * sH - .5f, 0, sH - 1.001f); int i = px, j = py; float u = px - i, v = py - j; int i1 = i + (i < sw - 1), j1 = j + (j < sH - 1);
            c = mix3(mix3(skyb[j * sw + i], skyb[j * sw + i1], u), mix3(skyb[j1 * sw + i], skyb[j1 * sw + i1], u), v);
            if (!water) { v3 d = norm(V((sx * 2 - 1) * asp * fov, elev * 2 * fov, 1)); float az = atan2f(d.x, d.z) * 210, el = asinf(d.y) * 210; int a0 = floorf(az), b0 = floorf(el); for (int q = 0; q < 9; q++) { int a = a0 + q % 3 - 1, b = b0 + q / 3 - 1; float r = h01(a + 5000, b, 3); if (r > .95f) { float ex = az - a - h01(a + 5000, b, 4), ey = el - b - h01(a + 5000, b, 5), m = powf((r - .95f) / .05f, 6), tw = .8f + .2f * sinf(TAU * (t * (int)(5 + 9 * h01(a + 5000, b, 6)) + h01(a + 5000, b, 8))); c = add(c, mul(mix3(V(.75f, .85f, 1.1f), V(1.1f, .92f, .75f), h01(a + 5000, b, 9)), (.07f + 1.9f * m) * tw * sat(elev * 9) * expf(-(ex * ex + ey * ey) * (60 - 34 * m)))); } } }
            for (int r = 0; r < 3; r++) { float q = clampf(sx, 0, .9999f) * (rw - 1); int k = q; float hh = mixf(ridgeh[r][k], ridgeh[r][k + (k < rw - 1)], q - k), e = (water ? 2.f : 1.f) / H, m = sstep(hh + e, hh - e, elev);
                v3 rc = r == 0 ? V(.010f, .030f, .044f) : r == 1 ? V(.006f, .017f, .026f) : V(.0022f, .006f, .009f); if (r == 0) { int k2 = k + 3 < rw ? k + 3 : k; (void)k2; float sn = sstep(.045f, .15f, elev + .035f * fbm(sx * 60 + elev * 70, elev * 90, 4096, 4, 601)) * sat(.55f + .9f * fbm(sx * 34 + elev * 90, elev * 26, 4096, 4, 611)); rc = add(rc, mul(V(.05f, .16f, .15f), sn * .34f)); }
                rc = add(rc, mul(V(.012f, .040f, .040f), sat(1 - elev / (hh + .001f)) * (r == 0 ? .75f : .25f))); c = mix3(c, rc, m); }
            c = mul(c, dim); if (water) c = add(c, V(.0012f, .005f, .009f)); PX(x, y) = mul(c, 1.5f); }
        put(f); }
}
// ---- 4. ocean at sunset
#define ON 1024
#define NW 90
typedef struct { float sx, sz, vr; } slope;
static slope *ol[9]; static v3 osun;
static v3 osky(v3 d, float t) { float y = sat(d.y * 1.7f); v3 c = mix3(V(1.25f, .46f, .18f), V(.07f, .12f, .36f), powf(y, .46f)); c = mix3(c, V(.78f, .30f, .42f), .60f * expf(-powf((y - .17f) / .13f, 2))); float s = sat(dot(d, osun)); c = add(c, mul(V(1.2f, .52f, .18f), .60f * powf(s, 7) + 1.1f * powf(s, 90)));
    float n = skycloud(d, t, .085f, .055f), k = sstep(.44f, .80f, n) * sstep(.012f, .09f, d.y); v3 cc = mix3(V(1.45f, .60f, .34f), V(.38f, .20f, .36f), sat(sstep(.55f, 1.f, n) * .9f + y * .5f - .2f)); cc = add(cc, mul(V(1.6f, .8f, .3f), powf(s, 14) * .8f)); return mix3(c, cc, k * .85f); }
static void ocean(void) {
    expo = .62f; satu = 1.22f;
    static struct { int kx, kz, w; float a, ph; } wv[NW]; float P = 14; for (int i = 0; i < NW; i++) { float k = 2.2f * powf(48.f, (float)i / NW), th = (h01(i, 1, 41) - .5f) * 2.3f + 1.75f; wv[i].kx = lrintf(k * cosf(th)); wv[i].kz = lrintf(-k * sinf(th)); if (!wv[i].kx && !wv[i].kz) wv[i].kx = 1; float kk = sqrtf(wv[i].kx * wv[i].kx + wv[i].kz * wv[i].kz); wv[i].w = lrintf(sqrtf(9.8f * kk * TAU / P) * (F / 30.f) * .13f / TAU); if (wv[i].w < 1) wv[i].w = 1; wv[i].a = .036f * powf(kk, -.06f) * (.6f + .8f * h01(i, 2, 41)); wv[i].ph = TAU * h01(i, 3, 41); }
    for (int l = 0; l < 9; l++) ol[l] = malloc(sizeof(slope) * (ON >> l) * (ON >> l)); static float sn[4096]; for (int i = 0; i < 4096; i++) sn[i] = sinf(TAU * i / 4096);
    float hor = .455f, fov = .52f, asp = (float)W / H, cam = 1.25f;
    for (int f = 0; f < F; f++) if (f >= from && f < to) { float t = (float)f / F;
        #pragma omp parallel for schedule(dynamic, 8)
        for (int j = 0; j < ON; j++) for (int i = 0; i < ON; i++) { float sx = 0, sz = 0; for (int w = 0; w < NW; w++) { int p = (wv[w].kx * i + wv[w].kz * j) * (4096 / ON) + (int)((wv[w].ph / TAU - t * wv[w].w) * 4096); float s = sn[p & 4095], c = wv[w].a * (s + .32f * sn[(2 * p + 700) & 4095]) , q = 1 / sqrtf(wv[w].kx * wv[w].kx + wv[w].kz * wv[w].kz); sx += c * wv[w].kx * q; sz += c * wv[w].kz * q; } ol[0][j * ON + i] = (slope){sx, sz, 0}; }
        for (int l = 1; l < 9; l++) { int n = ON >> l; for (int j = 0; j < n; j++) for (int i = 0; i < n; i++) { slope r = {0, 0, 0}; float q2 = 0; for (int q = 0; q < 4; q++) { slope s = ol[l - 1][(2 * j + (q >> 1)) * 2 * n + 2 * i + (q & 1)]; r.sx += s.sx / 4; r.sz += s.sz / 4; q2 += (s.vr + s.sx * s.sx + s.sz * s.sz) / 4; } r.vr = fmaxf(q2 - r.sx * r.sx - r.sz * r.sz, 0); ol[l][j * n + i] = r; } }
        #pragma omp parallel for schedule(dynamic, 8)
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { v3 acc = V(0, 0, 0); for (int q = 0; q < 2; q++) { v3 d = norm(V(((x + .25f + .5f * q) / W * 2 - 1) * asp * fov, (hor - (y + .25f + .5f * q) / H) * 2 * fov, 1)), c;
                if (d.y > -.0008f) c = osky(d, t); else { float r = cam / -d.y, X = d.x * r, Z = d.z * r; float foot = r * r * fov * 2 / H / cam * .55f + r * fov / H, lf = clampf(log2f(foot * ON / P), 0, 7.99f); int l = lf; float lt = lf - l; slope s[2];
                    for (int e = 0; e < 2; e++) { int n = ON >> (l + e); float u = X / P * n, v = Z / P * n, a = floorf(u), b = floorf(v); int i = a, j = b; u -= a; v -= b;
                        #define S(a, b) ol[l + e][((b) & (n - 1)) * n + ((a) & (n - 1))]
                        slope p = S(i, j), r1 = S(i + 1, j), r2 = S(i, j + 1), r3 = S(i + 1, j + 1);
                        #define B(m) mixf(mixf(p.m, r1.m, u), mixf(r2.m, r3.m, u), v)
                        s[e] = (slope){B(sx), B(sz), B(vr)}; }
                    float sx = mixf(s[0].sx, s[1].sx, lt), sz = mixf(s[0].sz, s[1].sz, lt), vr = mixf(s[0].vr, s[1].vr, lt) + .0006f; v3 N = norm(V(-sx, 1, -sz)); float nd = -dot(N, d); if (nd < .02f) nd = .02f; v3 R = add(d, mul(N, 2 * nd)); if (R.y < .015f) R.y = .015f + .3f * (.015f - R.y); R.y += .55f * sqrtf(vr); R = norm(R);
                    float fr = .02f + .98f * powf(1 - nd, 5) / (1 + 6 * sqrtf(vr)); v3 deep = mul(V(.020f, .070f, .105f), 1 + 2.2f * sat(sz + .15f)); c = add(mul(deep, 1 - fr), mul(osky(R, t), fr));
                    v3 hv = norm(add(osun, mul(d, -1))); float hx = -hv.x / hv.y - sx, hz = -hv.z / hv.y - sz, gl = expf(-(hx * hx + hz * hz) / (2 * vr + .0016f)) / (2 * vr + .0016f); c = add(c, mul(V(1.f, .50f, .20f), fminf(gl * .020f, 9)));
                    float fog = 1 - expf(-r * .0085f); v3 hd = norm(V(d.x, .012f, d.z)); c = mix3(c, osky(hd, t), fog * .8f); }
                if (dot(d, osun) > .9994f && d.y > -.0008f) c = add(c, mul(V(7, 4, 1.8f), sstep(.9994f, .99965f, dot(d, osun)))); acc = add(acc, c); } PX(x, y) = mul(acc, .46f); }
        put(f); }
}
// ---- 5. silk: folds of light
static void silk(void) {
    v3 pal[6] = {{.010f, .030f, .16f}, {.020f, .13f, .62f}, {.05f, .42f, 1.05f}, {.30f, .20f, .95f}, {.95f, .25f, .62f}, {1.35f, .62f, .32f}}; float asp = (float)W / H;
    for (int f = 0; f < F; f++) if (f >= from && f < to) { float a = TAU * f / F;
        #pragma omp parallel for schedule(dynamic, 16)
        for (int x = 0; x < W; x++) { float u = (x + .5f) / W * asp; struct { float cy, wd, tw, ph, k0; } P[7]; // what depends only on the column
            for (int l = 0; l < 7; l++) { float q = l / 6.f, p = l * 1.31f; P[l].cy = .14f + .74f * q + .150f * sinf(u * 1.55f + p + a) + .075f * sinf(u * 3.1f - p * 1.7f - a) + .028f * sinf(u * 5.9f + p * 2.3f + 2 * a);
                P[l].tw = .5f + .5f * sinf(u * 1.15f + p * 2.1f - a); P[l].wd = .055f + .165f * P[l].tw; P[l].ph = u * 2.2f + p + a + 1.4f * sinf(u * 1.3f + p - a); P[l].k0 = l * .72f + u * .85f + .35f * sinf(a + p); }
            for (int y = 0; y < H; y++) { float v = (y + .5f) / H; v3 c = mix3(V(.010f, .022f, .10f), V(.030f, .012f, .085f), u / asp);
            for (int l = 0; l < 7; l++) { float s = (v - P[l].cy) / P[l].wd, as = fabsf(s); if (as > 1.02f) { if (as < 3.5f) c = add(c, mul(pal[(l * 2 + 1) % 6], .030f * expf(-(as - 1) * 2.6f))); continue; }
                float fold = sinf(s * 2.6f + P[l].ph), nx = cosf(s * 2.6f + P[l].ph - 1.4f * sinf(u * 1.3f + l * 1.31f - a)), sh_ = .5f + .5f * fold, sp = sat(1 - fabsf(nx - .25f) * .8f); sp *= sp; float spec = sp * sp * sp, k = P[l].k0 + .9f * sh_, kf = k - 6 * floorf(k / 6); int i = kf; v3 b = mix3(pal[i], pal[(i + 1) % 6], sstep(0, 1, kf - i));
                float e = (1 - as) * 13, edge = expf(-e * e), al = sstep(1.f, .965f, as) * (.60f + .32f * sh_); v3 col = add(mul(b, .16f + .98f * sh_ * sh_), add(mul(V(.75f, .85f, 1.1f), .26f * spec), mul(add(b, V(.10f, .14f, .22f)), .38f * edge))); c = add(mul(c, 1 - al), mul(col, al)); }
            PX(x, y) = mul(c, .92f); } }
        put(f); }
}
int main(int ac, char **av) {
    if (ac < 5) return 2; W = atoi(av[2]); H = atoi(av[3]); F = atoi(av[4]); from = ac > 5 ? atoi(av[5]) : 0; to = ac > 6 ? atoi(av[6]) : ac > 5 ? from + 1 : F; img = malloc((size_t)W * H * 12); out = malloc((size_t)W * H * 3);
    skymap = newmap(1024);
    #pragma omp parallel for
    for (int j = 0; j < 1024; j++) for (int i = 0; i < 1024; i++) { float x = i / 128.f, y = j / 128.f, wx = x + .5f * fbm(x, y, 8, 3, 901), wy = y + .5f * fbm(x, y, 8, 3, 911); float a = .5f, q = 0, X = wx * .5f, Y = wy * 2; int px = 4, py = 16; for (int o = 0; o < 6; o++) { q += a * gn(X, Y, px, py, 921 + o); X *= 2; Y *= 2; px *= 2; py *= 2; a *= .5f; } skymap.h[AT(skymap, i, j)] = .5f + .95f * q; }
    osun = norm(V(.10f, .075f, 1)); char *s = av[1];
    if (!strcmp(s, "dunes")) dunes(); else if (!strcmp(s, "peaks")) peaks(); else if (!strcmp(s, "aurora")) aurora(); else if (!strcmp(s, "ocean")) ocean(); else if (!strcmp(s, "silk")) silk(); else return 2;
}
