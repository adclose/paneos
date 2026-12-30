#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Draws the moving counterparts of nerdy.py: code-rain, black-hole-moving and orrery, slow loops without a seam. Needs ffmpeg besides nerdy.py's modules.
Usage: moving.py [name...]; the videos and their still pictures go to overlay/usr/share/backgrounds/paneos/live"""
import math, os, random, subprocess, sys
import cairo, numpy as np
from numba import njit, prange
from PIL import Image
from scipy.ndimage import gaussian_filter
import nerdy; from nerdy import BLUE, GOLD, MINT, PINK, SKY, VIOLET, WHITE, _vn
W, H, FPS = 2560, 1440, 30; OUT = os.path.dirname(os.path.abspath(__file__)) + "/../overlay/usr/share/backgrounds/paneos/live"
class Film:
    def __init__(self, name, crf): self.name = name; self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-aq-mode", "3", "-maxrate", "4M", "-bufsize", "12M", "-g", "150", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart", f"{OUT}/{name}.mp4"], stdin=subprocess.PIPE); self.n = 0
    def add(self, a, poster=False):
        self.p.stdin.write(a.tobytes()); self.n += 1
        if poster: Image.fromarray(a).save(f"{OUT}/{self.name}.jpg", quality=88)
    def end(self): self.p.stdin.close(); self.p.wait(); print(self.name, self.n, "frames", os.path.getsize(f"{OUT}/{self.name}.mp4") >> 20, "MB", flush=True)
def dither(shape): return np.random.default_rng(1).random(shape, np.float32)[..., None]   # the same in every frame, so that it costs nothing in the video

def code_rain(seconds=60):
    """Columns of letters, digits and symbols that light up and fade as a drop runs down each"""
    cw, ch = 20, 30; cols, rows = W // cw, H // ch; r = np.random.default_rng(7); G = "0123456789ABCDEFGHJKLMNPQRSTUVWXYZ{}[]()<>=+-*/%&|^~#$@!?;:_λπΣΔΩ∞∫∂√≠≈∇"; A = []
    for g in G + "\uffff":   # the last is how the font shows a sign it lacks; those are left out
        s = cairo.ImageSurface(cairo.FORMAT_A8, cw * 2, ch * 2); c = cairo.Context(s); c.select_font_face("Cascadia Mono", 0, 0); c.set_font_size(46); e = c.text_extents(g); c.move_to(cw - e.x_bearing - e.width / 2, 46); c.show_text(g); s.flush(); A.append(np.asarray(Image.fromarray(np.ndarray((ch * 2, s.get_stride()), np.uint8, s.get_data())[:, :cw * 2].copy()).resize((cw, ch), Image.LANCZOS), np.float32) / 255)
    box = A.pop(); A = [a for a in A if np.abs(a - box).sum() > 1]; n_g = len(A); A = np.stack(A); N = seconds * FPS; drops = []
    for x in range(cols):
        lap = rows + 46
        for k in range(r.integers(1, 3)): v = int(r.integers(2, 6)); drops.append((x, v, r.random() * lap, r.uniform(9, 26), r.uniform(.35, 1) ** 1.4, lap))   # whole laps in one loop
    D = np.array(drops); pick = r.integers(0, n_g, (rows, cols)); when = r.integers(0, N, (rows, cols)); every = N // r.integers(3, 9, (rows, cols)); alt = r.integers(0, n_g, (8, rows, cols)); Y = np.arange(rows)[:, None]; f = Film("code-rain", 27); dz = dither((H, W)); ground = np.linspace(1, .4, H, dtype=np.float32)[:, None, None] * np.array((2, 8, 7), np.float32); base = None
    for n in range(N):
        t = n / N; L = np.zeros((rows, cols), np.float32); head = np.zeros((rows, cols), np.float32); pos = (D[:, 2] + t * D[:, 1] * D[:, 5]) % D[:, 5]; d = pos[None] - Y; tail = np.where(d >= 0, np.exp(-np.maximum(d, 0) / D[:, 3] * 1.9), 0) * D[:, 4]; hd = np.clip(1 - np.abs(d - .5) / .75, 0, 1) * D[:, 4]
        for i, x in enumerate(D[:, 0].astype(int)): np.maximum(L[:, x], tail[:, i], out=L[:, x]); np.maximum(head[:, x], hd[:, i], out=head[:, x])
        q = ((n + when) // every) % (N // every); g = np.where(q == 0, pick, np.take_along_axis(alt, (q % 8)[None], 0)[0]); M = A[g].transpose(0, 2, 1, 3).reshape(rows * ch, cols * cw); up = lambda a: np.repeat(np.repeat(a, ch, 0), cw, 1); l, h = up(L) * M, up(head) * M; img = np.empty((H, W, 3), np.float32); l = l ** .72; img[..., 0] = 34 * l + 190 * h; img[..., 1] = 232 * l + 60 * h; img[..., 2] = 122 * l + 140 * h; gl = np.asarray(Image.fromarray(np.minimum(L * .8 + head, 1.2)).resize((W, H), Image.BICUBIC)); img[..., 1] += 17 * gl; img[..., 2] += 11 * gl; f.add(np.clip(img + ground + dz, 0, 255).astype(np.uint8), n == N // 3)
    f.end()

@njit(parallel=True, fastmath=True)
def _trace(w, h, ss, tilt, dist, zoom, roll, sky):
    """As in nerdy.py, but keeps where each ray meets the disk, so that only the disk's pattern has to be worked out for every frame"""
    hit = np.zeros((h * ss, w * ss, 3, 3), np.float32); back = np.zeros((h * ss, w * ss, 3), np.float32); ct, st, cr, sr = math.cos(tilt), math.sin(tilt), math.cos(roll), math.sin(roll); sh, sw, _ = sky.shape
    for j in prange(h * ss):
        for i in range(w * ss):
            u0 = ((i + .5) / ss - w / 2) / h * zoom; v0 = -((j + .5) / ss - h / 2) / h * zoom; u, v = u0 * cr - v0 * sr, u0 * sr + v0 * cr; x, y, z = 0., dist * st, -dist * ct; n = math.sqrt(1 + u * u + v * v); dx, dy, dz = u / n, (v * ct - st) / n, (v * st + ct) / n; hx, hy, hz = y * dz - z * dy, z * dx - x * dz, x * dy - y * dx; h2 = hx * hx + hy * hy + hz * hz; gone = False; k = 0
            for _ in range(900):
                r2 = x * x + y * y + z * z; r = math.sqrt(r2)
                if r < 1.0: gone = True; break
                if r > dist * 1.6 and x * dx + y * dy + z * dz > 0: break
                s = min(.9, max(.012, .055 * r * (1 if abs(y) > .25 * r else max(.12, abs(y) / (.25 * r))))); a = -1.5 * h2 / (r2 * r2 * r); dx += a * x * s; dy += a * y * s; dz += a * z * s; ox, oy, oz = x, y, z; x += dx * s; y += dy * s; z += dz * s
                if oy * y < 0 and k < 3:
                    f = oy / (oy - y); px, pz = ox + (x - ox) * f, oz + (z - oz) * f; p = math.sqrt(px * px + pz * pz)
                    if 2.6 < p < 13.5: sp = .62 / math.sqrt(p / 2.6) * .92; l = math.sqrt(dx * dx + dy * dy + dz * dz); co = (-pz * dx + px * dz) / (p * l); hit[j, i, k, 0] = p; hit[j, i, k, 1] = math.atan2(pz, px) + 9 / math.sqrt(p); hit[j, i, k, 2] = math.sqrt(1 - sp * sp) / (1 + sp * co) * math.sqrt(1 - 1 / p); k += 1
            if not gone: l = math.sqrt(dx * dx + dy * dy + dz * dz); su = int((math.atan2(dx, dz) / 6.28318 + .5) * sw) % sw; sv = min(sh - 1, max(0, int((.5 - math.asin(max(-1., min(1., dy / l))) / 3.14159) * sh))); back[j, i] = sky[sv, su]
    return hit, back
@njit(parallel=True, fastmath=True)
def _pattern(np_, na):
    """The disk's streaks by radius and angle; they repeat every half turn"""
    t = np.zeros((np_, na), np.float32)
    for a in prange(np_):
        p = 2.6 + 10.9 * a / np_
        for b in range(na): w = math.pi * b / na * 2; cx, cz = math.cos(w), math.sin(w); t[a, b] = .30 + 1.05 * _vn(p * 3.4, cx * 2.1 + 5, 1) * _vn(p * 9, cz * 2.7 + 9, 2) + .55 * _vn(p * 24, cx * 1.4 + cz * 3 + 7, 3) * _vn(p * 5 + 3, cz * 3 + 4, 4)
    return t
@njit(parallel=True, fastmath=True)
def _shade(hit, back, tex, turn, w, h, ss):
    out = np.zeros((h, w, 3), np.float32); np_, na = tex.shape
    for j in prange(h):
        for i in range(w):
            R = G = B = 0.
            for q in range(ss * ss):
                y, x = j * ss + q // ss, i * ss + q % ss; T = 1.
                for k in range(3):
                    p = hit[y, x, k, 0]
                    if p == 0: break
                    e = min(1, (p - 2.6) / .7) * max(0, 1 - (p - 2.6) / 10.9) ** 1.7; u = (p - 2.6) / 10.9 * (np_ - 1); v = ((hit[y, x, k, 1] - turn) / math.pi % 1) * na; a, b = int(u), int(v); f, g = u - a, v - b; b %= na; b2 = (b + 1) % na; a2 = min(a + 1, np_ - 1); t = (tex[a, b] * (1 - g) + tex[a, b2] * g) * (1 - f) + (tex[a2, b] * (1 - g) + tex[a2, b2] * g) * f; d = hit[y, x, k, 2]; I = e * t * d ** 3 * (2.6 / p) ** .9 * 3.4; c = min(1, max(0, (d * (3.3 / p) ** .5 - .25) / .95)); R += T * I * (.16 + .84 * c ** 1.5); G += T * I * (.42 + .50 * c); B += T * I * (.95 + .05 * c); T *= 1 - min(.93, e * t * 1.5)
                R += T * back[y, x, 0]; G += T * back[y, x, 1]; B += T * back[y, x, 2]
            n = ss * ss; out[j, i, 0] = R / n; out[j, i, 1] = G / n; out[j, i, 2] = B / n
    return out
def black_hole(seconds=120):
    sky = nerdy.sky(); hit, back = _trace(W, H, 2, math.radians(6.5), 21., 1.06, math.radians(-9), sky); tex = _pattern(1400, 4096); N = seconds * FPS; f = Film("black-hole-moving", 24); dz = dither((H, W)) - .5; small = lambda a, s: np.asarray(Image.fromarray(gaussian_filter(np.asarray(Image.fromarray(a).resize((W // 8, H // 8), Image.BOX)), s)).resize((W, H), Image.BICUBIC))
    for n in range(N):
        a = _shade(hit, back, tex, math.pi * n / N, W, H, 2); a = a + np.stack([.10 * small(a[..., i], 2.2) + .05 * small(a[..., i], 8.6) for i in range(3)], -1); a = np.exp(-a * 1.55); f.add(np.clip((1 - a) ** .92 * 255 + dz + .5, 0, 255).astype(np.uint8), n == 0)
    f.end()

def orrery(seconds=120):
    """The planets, their distances and speeds squeezed to fit: in one loop each goes round a whole number of times, the inner ones more often"""
    P = [("Mercury", 150, 7, (.72, .68, .64), 8, .2056, 77), ("Venus", 225, 13, (.98, .84, .56), 6, .0068, 131), ("Earth", 312, 14, (.32, .66, 1), 5, .0167, 103), ("Mars", 400, 10, (.96, .46, .28), 4, .0934, 336), ("Jupiter", 590, 36, (.92, .76, .60), 2, .0484, 14), ("Saturn", 775, 30, (.95, .84, .60), 1, .0542, 93), ("Uranus", 945, 21, (.62, .90, .92), 1, .0472, 173), ("Neptune", 1090, 20, (.34, .50, 1), 1, .0086, 48)]
    nerdy.W, nerdy.H = W, H; g = nerdy.stars(nerdy.ground((.012, .018, .040), (.040, .062, .125), cy=.5), 3600, 14, .85); sq = .44; tl = -.12; X, Y = W / 2, H / 2 + 6; to = lambda a, b: (X + a * math.cos(tl) - b * sq * math.sin(tl), Y + a * math.sin(tl) + b * sq * math.cos(tl)); I = nerdy.Ink(); c = I.c; rr = random.Random(3)
    def orbit(R, e, w, M):
        E = M
        for _ in range(6): E -= (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
        a, b = R * (math.cos(E) - e), R * math.sqrt(1 - e * e) * math.sin(E); q = math.radians(w); return a * math.cos(q) - b * math.sin(q), a * math.sin(q) + b * math.cos(q)
    for nme, R, z, col, laps, e, w in P:
        c.new_path(); [c.line_to(*to(*orbit(R, e, w, k / 180 * math.pi))) for k in range(361)]; c.set_source_rgba(*SKY, .34); c.set_line_width(1.8); c.stroke()
    for _ in range(2600): R = rr.gauss(487, 17); t = rr.random() * 6.2832; c.set_source_rgba(.75, .80, .88, rr.uniform(.12, .6)); c.arc(*to(R * math.cos(t), R * math.sin(t)), rr.uniform(.6, 1.5), 0, 7); c.fill()
    g = I.over(g, .12, 6); y, x = np.mgrid[0:H, 0:W].astype(np.float32); d = np.hypot(x - X, y - Y); g += np.exp(-(d / 60) ** 1.1)[..., None] * np.array((1.1, .62, .22)) + np.exp(-(d / 260))[..., None] * np.array((.16, .085, .03)); m = np.clip((43 - d) / 1.5, 0, 1)[..., None]; g = g * (1 - m) + m * np.array((1, .95, .80)); base = np.clip(g * 255 + dither((H, W)), 0, 255).astype(np.uint8); N = seconds * FPS; f = Film("orrery", 23); s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); buf = np.ndarray((H, W, 4), np.uint8, s.get_data()); b4 = np.dstack([base[..., 2], base[..., 1], base[..., 0], np.full((H, W), 255, np.uint8)]); st = [rr.random() * 6.2832 for _ in P]
    for n in range(N):
        s.flush(); buf[:] = b4; s.mark_dirty(); c = cairo.Context(s); c.set_line_cap(cairo.LINE_CAP_ROUND); q = []
        for (nme, R, z, col, laps, e, w), m0 in zip(P, st):
            M = m0 - 2 * math.pi * laps * n / N; a, b = orbit(R, e, w, M); q.append((b, a, nme, z, col)); pts = [to(*orbit(R, e, w, M + k * .012)) for k in range(0, 60)]
            for k in range(0, 58, 2): c.set_source_rgba(*col, .62 * (1 - k / 58) ** 1.6); c.set_line_width(2.8); c.move_to(*pts[k]); c.line_to(*pts[k + 2]); c.stroke()
        for b, a, nme, z, col in sorted(q):
            px, py = to(a, b); z *= 1 + b / 9000; dx, dy = X - px, Y - py; l = math.hypot(dx, dy); fx, fy = px + dx / l * z * .55, py + dy / l * z * .55; gr = cairo.RadialGradient(fx, fy, 0, px, py, z * 1.45); gr.add_color_stop_rgb(0, *np.minimum(1, np.array(col) + .22)); gr.add_color_stop_rgb(.45, *col); gr.add_color_stop_rgb(1, *(np.array(col) * .16))
            if nme == "Saturn":
                for half in (0, 1):
                    c.save(); c.translate(px, py); c.rotate(-.42); c.scale(1, .34); c.set_source_rgba(.88, .80, .62, .85); c.set_line_width(z * .42); c.new_path(); c.arc(0, 0, z * 1.95, math.pi * (1 - half), math.pi * (2 - half)); c.set_line_cap(cairo.LINE_CAP_BUTT); c.stroke(); c.restore()
                    if not half: c.set_source(gr); c.arc(px, py, z, 0, 7); c.fill()
            else: c.set_source(gr); c.arc(px, py, z, 0, 7); c.fill()
            nerdy.text(c, px, py + z + (30 if nme != "Saturn" else 40), nme, 20, WHITE, .72, center=True)
        s.flush(); f.add(np.ascontiguousarray(buf[..., 2::-1]), n == 0)
    f.end()
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for f in (code_rain, orrery, black_hole):
        if len(sys.argv) < 2 or f.__name__ in sys.argv[1:]: f()
