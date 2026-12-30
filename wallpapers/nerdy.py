#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Draws PaneOS's science, code, spaceship and anime wallpapers, 3840x2160, from nothing but numbers.
Needs numpy, scipy, numba, pycairo, matplotlib, pillow and rdkit. Usage: nerdy.py [name...]; the pictures go to overlay/usr/share/backgrounds/paneos/nerdy"""
import glob, json, math, os, random, sys
import cairo, numpy as np
from numba import njit, prange
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
W, H = 3840, 2160; HERE = os.path.dirname(os.path.abspath(__file__)); OUT = HERE + "/../overlay/usr/share/backgrounds/paneos/nerdy"
BLUE, SKY, GOLD, PINK, MINT, VIOLET, WHITE = (.04, .47, .83), (.30, .78, 1), (1, .72, .33), (1, .40, .64), (.36, .93, .66), (.55, .49, 1), (.92, .96, 1)

def ground(a=(.020, .034, .066), b=(.050, .086, .150), cx=.5, cy=.45):
    """A dark blue ground, a little lighter around (cx, cy)"""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); d = np.clip(np.hypot((x / W - cx) * 1.25, y / H - cy) / .85, 0, 1)[..., None]; return np.array(b, np.float32) * (1 - d) ** 1.6 + np.array(a, np.float32) * (1 - (1 - d) ** 1.6)
def save(img, name):
    """Fine noise keeps the dark gradients free of bands"""
    r = np.random.default_rng(1); img = np.clip(img, 0, 1) * 255 + r.normal(0, .75, (H, W, 1)); os.makedirs(OUT, exist_ok=True); Image.fromarray(np.clip(img + .5, 0, 255).astype(np.uint8)).save(f"{OUT}/{name}.jpg", quality=90, subsampling=0, optimize=True, progressive=True); print(name, os.path.getsize(f"{OUT}/{name}.jpg") // 1024, "kB", flush=True)
class Ink:
    """A transparent cairo sheet that can be laid over a picture, with a glow"""
    def __init__(self): self.s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); self.c = cairo.Context(self.s); self.c.set_line_cap(cairo.LINE_CAP_ROUND); self.c.set_line_join(cairo.LINE_JOIN_ROUND)
    def rgba(self): a = np.ndarray((H, W, 4), np.uint8, self.s.get_data()).astype(np.float32) / 255; return a[..., 2::-1], a[..., 3:]
    def over(self, img, glow=0, size=18):
        c, a = self.rgba(); img = img * (1 - a) + c
        if glow: img = img + glow * np.stack([gaussian_filter(c[..., i], size) for i in range(3)], -1) + glow * .6 * np.stack([gaussian_filter(c[..., i], size * 4) for i in range(3)], -1)
        return img
def text(c, x, y, t, size, rgb=WHITE, a=1, font="Selawik", bold=False, center=False, angle=0):
    c.save(); c.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size); e = c.text_extents(t); c.translate(x, y); c.rotate(angle)
    if center: c.translate(-e.x_advance / 2, 0)
    c.set_source_rgba(*rgb, a); c.move_to(0, 0); c.show_text(t); c.restore(); c.new_path()
def ramp(t, *stops):
    """Colors for t in 0..1 along (position, color) stops"""
    p = [s[0] for s in stops]; return np.stack([np.interp(t, p, [s[1][i] for s in stops]) for i in range(3)], -1).astype(np.float32)
@njit(parallel=True, fastmath=True)
def splat(img, x, y, r, g, b):
    """Adds light at points, spread over the four nearest pixels. (Columns are split between threads, so no two touch the same one.)"""
    h, w, _ = img.shape; n = 8
    for k in prange(n):
        lo, hi = w * k // n, w * (k + 1) // n
        for i in range(len(x)):
            u, v = int(x[i]), int(y[i])
            if 0 <= v < h - 1 and lo <= u < hi and u < w - 1:
                f, q = x[i] - u, y[i] - v
                for dy, dx, s in ((0, 0, (1 - f) * (1 - q)), (0, 1, f * (1 - q)), (1, 0, (1 - f) * q), (1, 1, f * q)): img[v + dy, u + dx, 0] += r[i] * s; img[v + dy, u + dx, 1] += g[i] * s; img[v + dy, u + dx, 2] += b[i] * s
def bloom(img, amount=.5, size=14): return img + amount * np.stack([gaussian_filter(img[..., i], size) for i in range(3)], -1) + amount * .5 * np.stack([gaussian_filter(img[..., i], size * 4) for i in range(3)], -1)
def noise(h, w, cell, octaves=5, seed=0):
    r = np.random.default_rng(seed); out = np.zeros((h, w), np.float32); a = 1; t = 0
    for _ in range(octaves):
        g = r.random((int(h / cell) + 4, int(w / cell) + 4)).astype(np.float32); y, x = np.mgrid[0:h, 0:w].astype(np.float32); out += a * map_coordinates(g, [y / cell + 1, x / cell + 1], order=3, mode="nearest"); t += a; a *= .5; cell = max(1, cell / 2)
    return out / t
def stars(img, n=5200, seed=3, bright=1):
    r = np.random.default_rng(seed); x, y = r.random(n) * (W - 2), r.random(n) * (H - 2); m = r.pareto(2.2, n) * .11 * bright; c = ramp(r.random(n), (0, (.7, .82, 1)), (.6, (1, 1, 1)), (1, (1, .85, .7))); m = np.minimum(m, 2.5); L = np.zeros_like(img); splat(L, x, y, *(c * m[:, None]).T); return img + L + 2.2 * np.stack([gaussian_filter(L[..., i], 1.6) for i in range(3)], -1)

# ---- mathematics
@njit(parallel=True, fastmath=True)
def _mandel(cx, cy, span, w, h, n):
    out = np.zeros((h, w), np.float32)
    for j in prange(h):
        for i in range(w):
            s = 0.
            for q in range(4):
                a = cx + (i + .25 + .5 * (q & 1) - w / 2) / w * span; b = cy + (j + .25 + .5 * (q >> 1) - h / 2) / w * span; x = y = 0.; k = 0
                while k < n and x * x + y * y < 256: x, y = x * x - y * y + a, 2 * x * y + b; k += 1
                s += 0 if k == n else math.log(k + 2 - math.log2(math.log(x * x + y * y) / 2))
            out[j, i] = s / 4
    return out
def mandelbrot():
    v = _mandel(-.7436447860, .1318252536, .0000285, W, H, 4200); m = v > 0; lo, hi = np.percentile(v[m], (.5, 99.7)); t = np.clip((v - lo) / (hi - lo), 0, 1) ** .8
    c = ramp((t * 2.1) % 1 * m, (0, (.015, .03, .07)), (.22, (.03, .16, .36)), (.42, (.10, .52, .86)), (.55, (.75, .93, 1)), (.68, (.95, .66, .28)), (.82, (.36, .13, .20)), (1, (.015, .03, .07))); save(bloom(c * (.35 + .65 * t[..., None]) * m[..., None], .22, 10), "mandelbrot")
FORMULAS = [r"$e^{i\pi}+1=0$", r"$\int_{-\infty}^{\infty}e^{-x^2}dx=\sqrt{\pi}$", r"$\zeta(s)=\sum_{n=1}^{\infty}\frac{1}{n^s}=\prod_p\frac{1}{1-p^{-s}}$", r"$\hat f(\xi)=\int_{-\infty}^{\infty}f(x)\,e^{-2\pi ix\xi}dx$", r"$\nabla\cdot\mathbf{E}=\frac{\rho}{\varepsilon_0}$", r"$\nabla\times\mathbf{B}=\mu_0\mathbf{J}+\mu_0\varepsilon_0\frac{\partial\mathbf{E}}{\partial t}$",
            r"$i\hbar\frac{\partial}{\partial t}\Psi=\hat H\Psi$", r"$R_{\mu\nu}-\frac{1}{2}Rg_{\mu\nu}+\Lambda g_{\mu\nu}=\frac{8\pi G}{c^4}T_{\mu\nu}$", r"$a^2+b^2=c^2$", r"$V-E+F=2$", r"$x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}$", r"$\oint_{\partial\Omega}\omega=\int_{\Omega}d\omega$", r"$\varphi=\frac{1+\sqrt{5}}{2}$", r"$P(A|B)=\frac{P(B|A)\,P(A)}{P(B)}$", r"$S=k_B\ln\Omega$",
            r"$\Delta x\,\Delta p\geq\frac{\hbar}{2}$", r"$E=mc^2$", r"$\frac{\partial^2u}{\partial t^2}=c^2\nabla^2u$", r"$H=-\sum_i p_i\log_2p_i$", r"$\frac{d}{dt}\frac{\partial L}{\partial\dot q}-\frac{\partial L}{\partial q}=0$", r"$F=G\frac{m_1m_2}{r^2}$", r"$\oint_\gamma f(z)\,dz=2\pi i\sum\mathrm{Res}(f,a_k)$", r"$\sum_{n=0}^{\infty}\frac{x^n}{n!}=e^x$", r"$\rho\left(\frac{\partial\mathbf{v}}{\partial t}+\mathbf{v}\cdot\nabla\mathbf{v}\right)=-\nabla p+\mu\nabla^2\mathbf{v}$",
            r"$z_{n+1}=z_n^2+c$", r"$\pi(x)\sim\frac{x}{\ln x}$", r"$\frac{1}{\pi}=\frac{2\sqrt{2}}{9801}\sum_{k=0}^{\infty}\frac{(4k)!\,(1103+26390k)}{(k!)^4\,396^{4k}}$", r"$\lambda=\frac{h}{p}$", r"$\binom{n}{k}=\frac{n!}{k!\,(n-k)!}$", r"$\aleph_0<2^{\aleph_0}$"]
def formulas():
    import matplotlib; matplotlib.use("Agg"); from matplotlib import pyplot as plt; matplotlib.rcParams["mathtext.fontset"] = "stix"
    def shape(t, size):
        f = plt.figure(figsize=(1, 1), dpi=100); f.text(0, 0, t, fontsize=size, color="w"); f.canvas.draw(); b = f.texts[0].get_window_extent(); f.set_size_inches((b.width + 30) / 100, (b.height + 30) / 100); f.texts[0].set_position((15 / (b.width + 30), (15 - b.y0) / (b.height + 30))); f.patch.set_alpha(0); f.canvas.draw(); a = np.asarray(f.canvas.buffer_rgba())[..., 3].astype(np.float32) / 255; plt.close(f); return a
    r = random.Random(11); img = ground(); full = np.zeros((H, W), bool); C = [WHITE, WHITE, SKY, SKY, GOLD, MINT, PINK, VIOLET]; L = np.zeros((H, W, 3), np.float32); order = [(t, s, .95) for t, s in ((FORMULAS[0], 190), (FORMULAS[7], 118), (FORMULAS[2], 112), (FORMULAS[6], 108), (FORMULAS[23], 84), (FORMULAS[26], 84))]; rest = [f for f in FORMULAS if f not in [o[0] for o in order]]; r.shuffle(rest); order += [(f, r.choice((62, 70, 80)), .8) for f in rest] + [(r.choice(FORMULAS), r.choice((24, 30, 36, 42)), .34) for _ in range(150)]
    for i, (t, s, a) in enumerate(order):
        m = shape(t, s); h, w = m.shape
        for _ in range(700):
            if i == 0: x, y = (W - w) // 2, int(H * .44 - h / 2)
            else: x, y = r.randrange(40, W - w - 40), r.randrange(40, H - h - 40)
            p = 22
            if not full[max(0, y - p):y + h + p, max(0, x - p):x + w + p].any(): full[y:y + h, x:x + w] = True; L[y:y + h, x:x + w] += (m * a)[..., None] * np.array(SKY if i == 0 else r.choice(C)); break
    save(img + bloom(L, .35, 12), "formulas")
@njit(fastmath=True)
def _lorenz(n, dt):
    p = np.zeros((n, 3), np.float64); x, y, z = .1, 0., 20.
    for i in range(n): dx, dy, dz = 10 * (y - x), x * (28 - z) - y, x * y - 8 / 3 * z; x += dx * dt; y += dy * dt; z += dz * dt; p[i] = x, y, z
    return p
def lorenz():
    p = _lorenz(9000000, .00006)[60000:]; a = .55; x = p[:, 0] * math.cos(a) + p[:, 1] * math.sin(a) * .7; k = H * .0182; t = np.linspace(0, 1, len(p)); sp = np.abs(np.gradient(p[:, 2])); c = ramp((t * 3) % 1, (0, SKY), (.3, (.1, .4, 1)), (.55, VIOLET), (.75, PINK), (.9, GOLD), (1, SKY)); L = np.zeros((H, W, 3), np.float32); g = (sp / sp.max() * .8 + .2) * .21
    splat(L, W / 2 + x * k * 1.35, H * .955 - p[:, 2] * k, *(c * g[:, None]).T.astype(np.float32)); L = 1 - np.exp(-L); save(ground() * .8 + bloom(L, .55, 9), "lorenz")
def primes():
    n = 301; s = np.ones(n * n + 1, bool); s[:2] = False
    for i in range(2, n + 1):
        if s[i]: s[i * i::i] = False
    I = Ink(); c = I.c; x = y = 0; dx, dy = 1, 0; run = 1; k = 1; step = 13
    while k < n * n:
        for _ in range(2):
            for _ in range(run):
                px, py = W / 2 + x * step, H / 2 + y * step
                if k <= n * n and s[k] and -20 < px < W + 20 and -20 < py < H + 20:
                    d = math.hypot(x, y) / 150; tw = s[k - 2] or (k + 2 <= n * n and s[k + 2]); c.set_source_rgba(*(GOLD if tw else SKY), max(.22, 1 - d * .62)); c.arc(px, py, 5.2 if tw else 4.6, 0, 7); c.fill()
                x += dx; y += dy; k += 1
            dx, dy = dy, -dx
        run += 1
    save(I.over(ground(), .5, 10), "primes")

# ---- physics
@njit(fastmath=True)
def _vn(x, y, s):
    """Smooth value noise"""
    def h(i, j): q = math.sin(i * 127.1 + j * 311.7 + s * 74.7) * 43758.5453; return q - math.floor(q)
    i, j = math.floor(x), math.floor(y); f, g = x - i, y - j; f = f * f * (3 - 2 * f); g = g * g * (3 - 2 * g); return (h(i, j) * (1 - f) + h(i + 1, j) * f) * (1 - g) + (h(i, j + 1) * (1 - f) + h(i + 1, j + 1) * f) * g
@njit(parallel=True, fastmath=True)
def _hole(w, h, ss, tilt, dist, zoom, roll, sky):
    """Light bent around a black hole that doesn't spin (Schwarzschild; lengths in its radius), with a thin glowing disk: every pixel's ray is followed backwards"""
    out = np.zeros((h, w, 3), np.float32); ct, st = math.cos(tilt), math.sin(tilt); cr, sr = math.cos(roll), math.sin(roll); sh, sw, _ = sky.shape
    for j in prange(h):
        for i in range(w):
            for q in range(ss * ss):
                u0 = (i + (q % ss + .5) / ss - w / 2) / h * zoom; v0 = -(j + (q // ss + .5) / ss - h / 2) / h * zoom; u, v = u0 * cr - v0 * sr, u0 * sr + v0 * cr
                x, y, z = 0., dist * st, -dist * ct; n = math.sqrt(1 + u * u + v * v); dx, dy, dz = u / n, (v * ct - st) / n, (v * st + ct) / n; hx, hy, hz = y * dz - z * dy, z * dx - x * dz, x * dy - y * dx; h2 = hx * hx + hy * hy + hz * hz; T = 1.; R = G = B = 0.; gone = False
                for _ in range(900):
                    r2 = x * x + y * y + z * z; r = math.sqrt(r2)
                    if r < 1.0: gone = True; break
                    if r > dist * 1.6 and x * dx + y * dy + z * dz > 0: break
                    s = min(.9, max(.012, .055 * r * (1 if abs(y) > .25 * r else max(.12, abs(y) / (.25 * r))))); a = -1.5 * h2 / (r2 * r2 * r); dx += a * x * s; dy += a * y * s; dz += a * z * s; ox, oy, oz = x, y, z; x += dx * s; y += dy * s; z += dz * s
                    if oy * y < 0:
                        f = oy / (oy - y); px, pz = ox + (x - ox) * f, oz + (z - oz) * f; p = math.sqrt(px * px + pz * pz)
                        if 2.6 < p < 13.5:
                            an = math.atan2(pz, px); wind = an + 9 / math.sqrt(p); e = min(1, (p - 2.6) / .7) * max(0, 1 - (p - 2.6) / 10.9) ** 1.7; cx, cz = math.cos(wind), math.sin(wind)
                            tex = .30 + 1.05 * _vn(p * 3.4, cx * 2.1 + 5, 1) * _vn(p * 9, cz * 2.7 + 9, 2) + .55 * _vn(p * 24, cx * 1.4 + cz * 3 + 7, 3) * _vn(p * 5 + 3, cz * 3 + 4, 4); sp = .62 / math.sqrt(p / 2.6) * .92; l = math.sqrt(dx * dx + dy * dy + dz * dz); co = (-pz * dx + px * dz) / (p * l); dop = math.sqrt(1 - sp * sp) / (1 + sp * co) * math.sqrt(1 - 1 / p)
                            I = e * tex * dop ** 3 * (2.6 / p) ** .9 * 3.4; k = min(1, max(0, (dop * (3.3 / p) ** .5 - .25) / .95)); R += T * I * (.16 + .84 * k ** 1.5); G += T * I * (.42 + .50 * k); B += T * I * (.95 + .05 * k); T *= 1 - min(.93, e * tex * 1.5)
                            if T < .02: break
                if not gone and T > .02:
                    l = math.sqrt(dx * dx + dy * dy + dz * dz); su = int((math.atan2(dx, dz) / 6.28318 + .5) * sw) % sw; sv = min(sh - 1, max(0, int((.5 - math.asin(max(-1., min(1., dy / l))) / 3.14159) * sh))); R += T * sky[sv, su, 0]; G += T * sky[sv, su, 1]; B += T * sky[sv, su, 2]
                out[j, i, 0] += R; out[j, i, 1] += G; out[j, i, 2] += B
    return out / (ss * ss)
def sky():
    """The stars all around the black hole"""
    r = np.random.default_rng(5); sky = np.zeros((4096, 8192, 3), np.float32); n = 26000; m = np.minimum(r.pareto(2.0, n) * .22, 5); c = ramp(r.random(n), (0, (.65, .8, 1)), (.6, (1, 1, 1)), (1, (1, .82, .62))); splat(sky, r.random(n) * 8190, r.random(n) * 4094, *(c * m[:, None]).T.astype(np.float32)); sky += 1.1 * np.stack([gaussian_filter(sky[..., i], 1.1) for i in range(3)], -1); f = noise(4096, 8192, 900, 6, 4); f = np.clip((f - .47) * 3.2, 0, 1)[..., None]; sky += f * np.array((.010, .022, .050)) + .0035; return sky
def blackhole():
    a = _hole(W, H, 2, math.radians(6.5), 21., 1.06, math.radians(-9), sky()); a = bloom(a, .10, 26); a = 1 - np.exp(-a * 1.55); save(a ** .92, "black-hole")
def fields():
    Q = [(-.62, .02, 1.6), (.50, -.20, -1.1), (.78, .42, 1), (-.05, -.62, -.9), (.05, .66, -.7)]; I = Ink(); c = I.c; k = H / 2
    def e(x, y):
        a = b = 0
        for u, v, q in Q: d = max(1e-4, math.hypot(x - u, y - v)) ** 3; a += q * (x - u) / d; b += q * (y - v) / d
        return a, b
    for u, v, q in Q:
        if q < 0: continue
        for n in range(int(q * 40)):
            t = 2 * math.pi * (n + .5) / int(q * 40); x, y = u + .035 * math.cos(t), v + .035 * math.sin(t); P = [(x, y)]
            for _ in range(5000):
                a, b = e(x, y); l = math.hypot(a, b) or 1; a2, b2 = e(x + a / l * .003, y + b / l * .003); l2 = math.hypot(a2, b2) or 1; x += a2 / l2 * .006; y += b2 / l2 * .006; P.append((x, y))
                if abs(x) > 2.3 or abs(y) > 1.4 or any(p < 0 and math.hypot(x - i, y - j) < .035 for i, j, p in Q): break
            for i in range(0, len(P) - 6, 6): f = i / len(P); d = min(1, .25 + .45 / (.4 + min(math.hypot(P[i][0] - a, P[i][1] - b) for a, b, _ in Q) * 2.2)); c.set_source_rgba(*(np.array(GOLD) * (1 - f) + np.array(SKY) * f), d); c.set_line_width(3.1); c.move_to(W / 2 + P[i][0] * k, H / 2 + P[i][1] * k); c.line_to(W / 2 + P[i + 6][0] * k, H / 2 + P[i + 6][1] * k); c.stroke()
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); x = (x - W / 2) / k; y = (y - H / 2) / k; V = sum(q / np.maximum(.02, np.hypot(x - u, y - v)) for u, v, q in Q); L = np.log1p(np.abs(V) * 2) * 2.2; g = np.abs((L + .5) % 1 - .5) / np.maximum(1e-4, np.hypot(*np.gradient(L))); iso = np.clip(1.6 - g, 0, 1)[..., None] * .16
    for u, v, q in Q:
        X, Y = W / 2 + u * k, H / 2 + v * k; col = GOLD if q > 0 else SKY; g = cairo.RadialGradient(X - 9, Y - 9, 2, X, Y, 40); g.add_color_stop_rgb(0, 1, 1, 1); g.add_color_stop_rgb(1, *col); c.set_source(g); c.arc(X, Y, 38, 0, 7); c.fill(); c.set_source_rgb(.03, .06, .12); c.set_line_width(7); c.move_to(X - 16, Y); c.line_to(X + 16, Y); c.stroke()
        if q > 0: c.move_to(X, Y - 16); c.line_to(X, Y + 16); c.stroke()
    save(I.over(ground() + iso * np.where(V[..., None] > 0, np.array(GOLD), np.array(SKY)), .45, 12), "fields")

# ---- chemistry
EL = "H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og".split()
NAMES = "Hydrogen Helium Lithium Beryllium Boron Carbon Nitrogen Oxygen Fluorine Neon Sodium Magnesium Aluminum Silicon Phosphorus Sulfur Chlorine Argon Potassium Calcium Scandium Titanium Vanadium Chromium Manganese Iron Cobalt Nickel Copper Zinc Gallium Germanium Arsenic Selenium Bromine Krypton Rubidium Strontium Yttrium Zirconium Niobium Molybdenum Technetium Ruthenium Rhodium Palladium Silver Cadmium Indium Tin Antimony Tellurium Iodine Xenon Cesium Barium Lanthanum Cerium Praseodymium Neodymium Promethium Samarium Europium Gadolinium Terbium Dysprosium Holmium Erbium Thulium Ytterbium Lutetium Hafnium Tantalum Tungsten Rhenium Osmium Iridium Platinum Gold Mercury Thallium Lead Bismuth Polonium Astatine Radon Francium Radium Actinium Thorium Protactinium Uranium Neptunium Plutonium Americium Curium Berkelium Californium Einsteinium Fermium Mendelevium Nobelium Lawrencium Rutherfordium Dubnium Seaborgium Bohrium Hassium Meitnerium Darmstadtium Roentgenium Copernicium Nihonium Flerovium Moscovium Livermorium Tennessine Oganesson".split()
def place(z):
    """(row, column) of an element"""
    if 57 <= z <= 71: return 8, 3 + z - 57
    if 89 <= z <= 103: return 9, 3 + z - 89
    for row, (a, b) in enumerate(((1, 2), (3, 10), (11, 18), (19, 36), (37, 54), (55, 86), (87, 118)), 1):
        if a <= z <= b: n = z - a; w = b - a + 1; return row, (1 if n == 0 else 18) if w == 2 else (n + 1 if n < 2 else n + 11) if w == 8 else n + 1 if w == 18 else (n + 1 if n < 2 else n - 13)
def family(z):
    if z in (1, 6, 7, 8, 15, 16, 34): return SKY
    if z in (2, 10, 18, 36, 54, 86, 118): return VIOLET
    if z in (9, 17, 35, 53, 85, 117): return MINT
    if z in (3, 11, 19, 37, 55, 87): return PINK
    if z in (4, 12, 20, 38, 56, 88): return GOLD
    if z in (5, 14, 32, 33, 51, 52): return (.35, .85, .88)
    if 57 <= z <= 71: return (1, .58, .42)
    if 89 <= z <= 103: return (.93, .52, .85)
    return (.62, .72, .86) if z in (13, 31, 49, 50, 81, 82, 83, 84, 113, 114, 115, 116) else (.33, .58, .95)
def elements():
    I = Ink(); c = I.c; s = 180; g = 12; x0 = (W - 18 * s) / 2; y0 = 205
    for z in range(1, 119):
        r, k = place(z); x, y = x0 + (k - 1) * s, y0 + (r - 1) * s + (30 if r > 7 else 0); f = family(z); c.new_path(); q = 16; a, b, w, h = x + g / 2, y + g / 2, s - g, s - g
        for cx, cy, t in ((a + w - q, b + q, -.5), (a + w - q, b + h - q, 0), (a + q, b + h - q, .5), (a + q, b + q, 1)): c.arc(cx, cy, q, t * math.pi, (t + .5) * math.pi)
        c.close_path(); c.set_source_rgba(*f, .13); c.fill_preserve(); c.set_source_rgba(*f, .62); c.set_line_width(2.4); c.stroke(); text(c, a + 14, b + 32, str(z), 24, f, .85); text(c, a + w / 2, b + 104, EL[z - 1], 68, WHITE, .95, bold=True, center=True); text(c, a + w / 2, b + h - 16, NAMES[z - 1], 19 if len(NAMES[z - 1]) < 12 else 16.5, WHITE, .62, center=True)
    save(I.over(ground(), .22, 14), "elements")
MOLS = [("Caffeine", "Cn1cnc2c1c(=O)n(C)c(=O)n2C"), ("Dopamine", "NCCc1ccc(O)c(O)c1"), ("Serotonin", "NCCc1c[nH]c2ccc(O)cc12"), ("Aspirin", "CC(=O)Oc1ccccc1C(=O)O"), ("Vitamin C", "OCC(O)C1OC(=O)C(O)=C1O"), ("Theobromine", "Cn1cnc2c1c(=O)[nH]c(=O)n2C"), ("Vanillin", "COc1cc(C=O)ccc1O"), ("Adrenaline", "CNCC(O)c1ccc(O)c(O)c1"), ("Glucose", "OCC1OC(O)C(O)C(O)C1O"), ("Capsaicin", "COc1cc(CNC(=O)CCCCC=CC(C)C)ccc1O"), ("Penicillin G", "CC1(C)SC2C(NC(=O)Cc3ccccc3)C(=O)N2C1C(=O)O"), ("Quinine", "COc1ccc2nccc(C(O)C3CC4CCN3CC4C=C)c2c1"), ("Cholesterol", "CC(C)CCCC(C)C1CCC2C1(C)CCC1C2CC=C2CC(O)CCC12C"), ("Menthol", "CC(C)C1CCC(C)CC1O"), ("Melatonin", "COc1ccc2[nH]cc(CCNC(C)=O)c2c1"), ("Adenine", "Nc1ncnc2[nH]cnc12"), ("Citric acid", "OC(=O)CC(O)(CC(=O)O)C(=O)O"), ("Beta-carotene", "CC1=C(C(C)(C)CCC1)C=CC(C)=CC=CC(C)=CC=CC=C(C)C=CC=C(C)C=CC1=C(C)CCCC1(C)C")]
def molecules():
    from rdkit import Chem; from rdkit.Chem import AllChem
    I = Ink(); c = I.c; r = random.Random(4); col = {"O": PINK, "N": SKY, "S": GOLD}; full = []; big = {"Caffeine": 118, "Penicillin G": 92, "Cholesterol": 88, "Beta-carotene": 74, "Quinine": 86}
    for name, sm in sorted(MOLS, key=lambda m: -big.get(m[0], 76) * len(m[1]) * (3 if m[0] == "Caffeine" else 1)):
        m = Chem.MolFromSmiles(sm); AllChem.Compute2DCoords(m); P = np.array(m.GetConformer().GetPositions())[:, :2]; best = None
        for t in range(2500):
            a = r.choice((0, math.pi / 6, -math.pi / 6, math.pi / 2)) if t else 0; k = big.get(name, 76) * (1 - t / 6000); R = P @ np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]) * k; lo, hi = R.min(0) - 55, R.max(0) + np.array((55, 105)); w, h = hi - lo
            if w > W - 80 or h > H - 60: continue
            x, y = ((W - w) / 2, (H - h) / 2) if name == "Caffeine" else (r.uniform(30, W - w - 30), r.uniform(20, H - h - 20))
            if all(x + w < u or x > u + p or y + h < v or y > v + q for u, v, p, q in full): best = R - lo + (x, y); full.append((x, y, w, h)); break
        if best is None: continue
        main = name == "Caffeine"; al = 1 if main else .74; A = m.GetAtoms(); inring = m.GetRingInfo()
        def end(i, j): d = best[j] - best[i]; d = d / np.hypot(*d); return best[i] + d * (k * .24 if A[i].GetSymbol() != "C" else 0)
        c.set_line_width(k * .062)
        for b in m.GetBonds():
            i, j = b.GetBeginAtomIdx(), b.GetEndAtomIdx(); p, q = end(i, j), end(j, i); d = q - p; nrm = np.array((-d[1], d[0])) / np.hypot(*d) * k * .145; c.set_source_rgba(*WHITE, al); two = b.GetBondTypeAsDouble() > 1
            if b.GetIsAromatic(): Chem.Kekulize(m, clearAromaticFlags=False); two = m.GetBondWithIdx(b.GetIdx()).GetBondType() == Chem.BondType.DOUBLE
            c.move_to(*p); c.line_to(*q); c.stroke()
            if two:
                ring = [x for x in inring.AtomRings() if i in x and j in x]
                if ring: cen = best[list(ring[0])].mean(0); nrm = nrm if np.dot(nrm, cen - (p + q) / 2) > 0 else -nrm; p2, q2 = p + nrm + d * .13, q + nrm - d * .13
                else: p2, q2 = p + nrm * .85, q + nrm * .85
                c.move_to(*p2); c.line_to(*q2); c.stroke()
        for a in A:
            s = a.GetSymbol()
            if s == "C": continue
            n = a.GetTotalNumHs(); t = s + ("H" if n else ""); x, y = best[a.GetIdx()]; left = n and np.mean([best[b.GetIdx()][0] for b in a.GetNeighbors()]) > x + 4; t = "H" + s if left and n == 1 else t; fs = k * .42; c.select_font_face("Selawik", 0, 1); c.set_font_size(fs); e = c.text_extents(s); e2 = c.text_extents(t); X = x - e.x_advance / 2 - (e2.x_advance - e.x_advance if left and n == 1 else 0); text(c, X, y + fs * .36, t, fs, col.get(s, WHITE), al, bold=True)
            if n > 1: text(c, X + e2.x_advance, y + fs * .52, str(n), fs * .62, col.get(s, WHITE), al, bold=True)
        u, v, w, h = full[-1]; text(c, u + w / 2, v + h - 26, name, 44 if main else 30, SKY, .95 if main else .6, center=True)
    save(I.over(ground(), .32, 14), "molecules")

# ---- biology
def dna():
    img = ground(b=(.040, .080, .150)); n = 150; r = np.random.default_rng(2); B = []; pair = ((SKY, GOLD), (GOLD, SKY), (MINT, PINK), (PINK, MINT)); ax = np.array((math.cos(-.36), math.sin(-.36))); nx = np.array((-ax[1], ax[0]))
    for i in range(n):
        s = (i / n - .5) * W * 1.35; t = i * .30; q = pair[r.integers(4)]; R = 330
        for k, ph in ((0, 0), (1, 2.35)): B.append((s, R * math.sin(t + ph), R * math.cos(t + ph), 47, (.17, .47, .90) if k == 0 else (.45, .40, .95)))
        for j in range(1, 10): f = j / 10; a = np.array((R * math.sin(t), R * math.cos(t))); b = np.array((R * math.sin(t + 2.35), R * math.cos(t + 2.35))); p = a + (b - a) * f; B.append((s, p[0], p[1], 25, q[0] if j < 5 else q[1]))
    B.sort(key=lambda b: b[2]); I = Ink(); c = I.c
    for s, u, z, rad, col in B:
        p = np.array((W / 2, H / 2)) + ax * s + nx * u; f = 1 + z / 1500; d = np.clip((z + 420) / 840, 0, 1); a = .16 + .84 * d ** 1.1; X, Y = p; rad *= f; g = cairo.RadialGradient(X - rad * .35, Y - rad * .4, rad * .05, X, Y, rad); C = np.array(col); bg = np.array((.035, .07, .13)); hi = bg * (1 - a) + np.minimum(1, C + .5) * a; mid = bg * (1 - a) + C * a; lo = bg * (1 - a) + C * .30 * a; g.add_color_stop_rgb(0, *hi); g.add_color_stop_rgb(.45, *mid); g.add_color_stop_rgb(1, *lo); c.set_source(g); c.arc(X, Y, rad, 0, 7); c.fill()
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); far = Ink(); 
    for _ in range(260): X, Y = r.random() * W, r.random() * H; far.c.set_source_rgba(*SKY, .05 + .12 * r.random()); far.c.arc(X, Y, 2 + 9 * r.random() ** 3, 0, 7); far.c.fill()
    save(I.over(far.over(img, .6, 12), .20, 22), "dna")
def neurons():
    r = np.random.default_rng(8); I = Ink(); c = I.c
    def branch(x, y, a, w, l, col, al, depth):
        while l > 0 and w > .7:
            s = 13; a += r.normal(0, .13); nx, ny = x + math.cos(a) * s, y + math.sin(a) * s; c.set_source_rgba(*col, al); c.set_line_width(w); c.move_to(x, y); c.line_to(nx, ny); c.stroke(); x, y = nx, ny; l -= s; w *= .9925
            if r.random() < .10 and w < 13: q = r.uniform(3, 8); t = a + r.choice((-1.5, 1.5)); c.set_line_width(max(1, w * .3)); c.move_to(x, y); c.line_to(x + math.cos(t) * (w / 2 + q), y + math.sin(t) * (w / 2 + q)); c.stroke()
            if depth and r.random() < .026: d = r.uniform(.35, .85) * r.choice((-1, 1)); branch(x, y, a + d, w * .72, l * r.uniform(.55, .95), col, al, depth - 1); a -= d * .45; w *= .86
        c.set_source_rgba(*col, al); c.arc(x, y, max(3.5, w * 1.7), 0, 7); c.fill()
    P = [(.30, .52, 1.0, SKY, .95), (.74, .34, .82, VIOLET, .85), (.60, .83, .66, MINT, .66), (.08, .15, .62, PINK, .50), (.93, .80, .6, GOLD, .5), (.47, .10, .5, BLUE, .6), (.12, .90, .5, VIOLET, .45)]
    for u, v, k, col, al in sorted(P, key=lambda p: p[4]):
        x, y = u * W, v * H; n = r.integers(6, 9); t0 = r.random() * 6
        for i in range(n): a = t0 + i * 2 * math.pi / n + r.normal(0, .2); branch(x + math.cos(a) * 34 * k, y + math.sin(a) * 34 * k, a, 25 * k, r.uniform(700, 1500) * k, col, al, 4)
        a = t0 + .4; branch(x, y, a, 9 * k, 2600 * k, col, al * .9, 2); g = cairo.RadialGradient(x - 14 * k, y - 16 * k, 4, x, y, 78 * k); g.add_color_stop_rgba(0, 1, 1, 1, al); g.add_color_stop_rgba(.4, *np.minimum(1, np.array(col) + .15), al); g.add_color_stop_rgba(1, *(np.array(col) * .55), al); c.set_source(g); c.new_path()
        for i in range(60): t = i / 60 * 2 * math.pi; R = 66 * k * (1 + .13 * math.sin(3 * t + u * 9) + .07 * math.sin(5 * t)); c.line_to(x + R * math.cos(t), y + R * math.sin(t))
        c.fill()
    save(I.over(ground(), .55, 16), "neurons")

# ---- geology and geophysics
def strata():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); u = x / W; f1 = x - (W * .635 + (y - H * .4) * .42); f2 = x - (W * .25 - (y - H * .4) * .30); warp = noise(H, W, 420, 4, 3) - .5
    d = y + 150 * np.sin(u * 7.2 + .6) * np.exp(-((u - .38) / .42) ** 2) + 70 * np.sin(u * 15 + 2) * np.clip(1 - np.abs(u - .45) * 1.6, 0, 1) + warp * 120 + np.where(f1 > 0, 175, 0) + np.where(f2 < 0, -120, 0); ridge = noise(8, W, 520, 7, 12)[3]; top = H * .30 - (ridge - .5) * 900 * (.45 + .55 * np.sin(np.linspace(.2, 2.9, W))) ; img = stars(ground((.012, .022, .050), (.045, .085, .160), cy=.15), 2600, 5, .8)
    r = np.random.default_rng(6); pal = [(.20, .33, .42), (.36, .30, .27), (.15, .24, .36), (.44, .36, .26), (.12, .20, .30), (.30, .22, .24), (.19, .36, .40), (.46, .30, .20), (.13, .18, .30), (.26, .28, .34), (.38, .24, .18), (.10, .15, .25)]; edge = [380.]; 
    while edge[-1] < H + 900: edge.append(edge[-1] + r.uniform(70, 230))
    k = np.clip(np.searchsorted(edge, d) - 1, 0, len(edge) - 2); E = np.array(edge); t = (d - E[k]) / (E[k + 1] - E[k]); col = np.array(pal, np.float32)[k % len(pal)]; fine = noise(H, W, 5, 2, 8); grain = noise(H, W, 60, 5, 9); lam = .5 + .5 * np.sin((d + grain * 26) / np.array([5., 9, 14, 7, 11])[k % 5]); typ = k % 4
    tex = np.where(typ == 0, .80 + .35 * lam, np.where(typ == 1, .74 + .55 * (fine > .56), np.where(typ == 2, .86 + .22 * grain, .78 + .38 * ((np.sin(x / 34 + k * 2.1 + np.floor(t * 4) * 1.57) > .93) | (np.abs((t * 4) % 1 - .5) > .46))))); rock = col * (tex * (.55 + .75 * grain) * (1.15 - .55 * y / H))[..., None]; line = np.exp(-(np.minimum(t, 1 - t) * (E[k + 1] - E[k]) / 2.6) ** 2); rock *= 1 - .65 * line[..., None]
    for f in (f1, f2): rock *= 1 - .85 * np.exp(-(f / 4.5) ** 2)[..., None]
    m = noise(H, W, 260, 5, 21); ch = np.hypot((x - W * .47) / 560, (y - H * 1.02) / 300) + (m - .5) * .7; dike = np.abs(x - W * .47 - (m - .5) * 260 - np.sin(y / 260) * 34) / (16 + 26 * np.clip((y - H * .45) / H, 0, 1) * 2); hot = np.maximum(np.clip(1.15 - ch, 0, 1), np.clip(1.2 - dike, 0, 1) * (y > H * .42)); q = ramp(np.clip(hot * 1.5, 0, 1), (0, (0, 0, 0)), (.2, (.42, .07, .02)), (.55, (1, .42, .08)), (1, (1, .90, .55))); rock = rock * (1 - np.clip(hot * 4, 0, 1)[..., None]) + q; rock += np.stack([gaussian_filter(q[..., i], 60) for i in range(3)], -1) * .55
    lit = np.clip((top[None] - y + 14) / 14, 0, 1)[..., None]; a = np.clip(y - top[None], 0, 1)[..., None]; skin = np.exp(-np.clip(y - top[None], 0, None) / 26)[..., None]; rock = rock * (1 - skin * .8) + np.array((.10, .24, .22)) * skin; save(img * (1 - a) + rock * a, "strata")
ERAS = [("Hadean", 4567, 4000, (.62, .20, .36)), ("Archean", 4000, 2500, (.78, .28, .42)), ("Proterozoic", 2500, 538.8, (.90, .42, .40)), ("Cambrian", 538.8, 486.9, (.45, .62, .42)), ("Ordovician", 486.9, 443.1, (.12, .60, .52)), ("Silurian", 443.1, 419.6, (.55, .80, .72)), ("Devonian", 419.6, 358.9, (.76, .56, .28)), ("Carboniferous", 358.9, 298.9, (.36, .62, .66)), ("Permian", 298.9, 251.9, (.88, .36, .24)), ("Triassic", 251.9, 201.4, (.56, .32, .66)), ("Jurassic", 201.4, 143.1, (.16, .62, .82)), ("Cretaceous", 143.1, 66, (.48, .74, .36)), ("Paleogene", 66, 23.04, (.95, .62, .38)), ("Neogene", 23.04, 2.58, (1, .82, .30)), ("Quaternary", 2.58, 0, (.98, .94, .62))]
def deeptime():
    I = Ink(); c = I.c; turns = 3.25; f = lambda ma: (ma / 4567) ** .42
    def at(ma, off=0): s = f(ma); th = s * turns * 2 * math.pi - 1.9; R = 130 + 800 * s ** .92 + off; return W / 2 + R * math.cos(th) * 1.42, H / 2 + R * math.sin(th) * .98, th, s
    for n, a, b, col in ERAS:
        N = 400; ms = [(f(a) + (f(b) - f(a)) * i / N) ** (1 / .42) * 4567 for i in range(N + 1)]; wd = lambda m: 34 + 78 * f(m); c.new_path()
        for m in ms: x, y, *_ = at(m, wd(m) / 2); c.line_to(x, y)
        for m in ms[::-1]: x, y, *_ = at(m, -wd(m) / 2); c.line_to(x, y)
        c.close_path(); c.set_source_rgba(*col, .82); c.fill_preserve(); c.set_source_rgb(.03, .05, .1); c.set_line_width(5); c.stroke(); sp = abs(f(a) - f(b)); mid = ((f(a) + f(b)) / 2) ** (1 / .42) * 4567; fs = min(46, 18 + 30 * f(mid)); c.select_font_face("Selawik", 0, 1); c.set_font_size(fs); s = f(mid); R = 130 + 800 * s ** .92; per = R * 1.2; tot = c.text_extents(n).x_advance; flip = math.sin(at(mid)[2]) > 0; ds = tot / per / (turns * 2 * math.pi)
        if ds > sp * .92: continue
        p = s - ds / 2 * (-1 if flip else 1)
        for ch in n:
            w = c.text_extents(ch).x_advance; dp = w / per / (turns * 2 * math.pi) * (-1 if flip else 1); m = max(.0001, (p + dp / 2)) ** (1 / .42) * 4567; x, y, th, _ = at(m); x2, y2, *_ = at(max(.0001, p + dp / 2 + (.0006 if not flip else -.0006)) ** (1 / .42) * 4567); ang = math.atan2(y2 - y, x2 - x); c.save(); c.translate(x, y); c.rotate(ang); c.set_source_rgba(.02, .04, .08, .92); c.move_to(-w / 2, fs * .34); c.show_text(ch); c.restore(); p += dp
    for ma, t in ((4540, "Earth forms"), (3700, "First life"), (2400, "Oxygen rises"), (1650, "Cells with a nucleus"), (375, "Fish step ashore"), (251.9, "The Great Dying"), (230, "First dinosaurs"), (150, "First birds"), (66, "The asteroid"), (.3, "Us")):
        s = f(ma); sg = -1 if ma in (1650, 230, 150) else 1; wd = (34 + 78 * s) * sg; x, y, th, _ = at(ma, wd / 2 + 4 * sg); x2, y2, *_ = at(ma, wd / 2 + 46 * sg); c.set_source_rgba(*WHITE, .8); c.set_line_width(3); c.move_to(x, y); c.line_to(x2, y2); c.stroke(); c.arc(x, y, 6, 0, 7); c.fill(); right = (math.cos(th) >= 0) == (sg > 0); c.select_font_face("Selawik", 0, 0); c.set_font_size(31); w = c.text_extents(t).x_advance; text(c, x2 + (10 if right else -w - 10), y2 + 10 + (16 if math.sin(th) > .6 else -8 if math.sin(th) < -.6 else 0), t, 31, WHITE, .92)
    save(I.over(ground(), .22, 16), "deep-time")
def seismic():
    r = np.random.default_rng(14); y, x = np.mgrid[0:H, 0:W].astype(np.float32); u = x / W; f1 = x - (W * .30 + (y - H * .5) * .34); f2 = x - (W * .44 + (y - H * .5) * .26); f3 = x - (W * .80 - (y - H * .5) * .30); dep = np.clip(y / H, 0, 1); w = (noise(H, W, 700, 4, 2) - .5) * 150
    dome = 520 * np.exp(-((u - .63) / .085) ** 2) * dep ** 1.3; d = y + dome + 90 * np.sin(u * 5 + .4) * dep + w * dep + np.where(f1 > 0, 95 * dep, 0) + np.where(f2 > 0, 120 * dep, 0) - np.where(f3 > 0, 110 * dep, 0); unc = H * .26 + 26 * np.sin(u * 9); d = np.where(y < unc, y + 14 * np.sin(u * 6), d)
    n = 4200; rc = r.normal(0, 1, n) * (r.random(n) < .10) * r.uniform(.4, 1.6, n); q = np.arange(-60, 61); wav = (1 - 2 * (math.pi * .031 * q) ** 2) * np.exp(-(math.pi * .031 * q) ** 2); tr = np.convolve(rc, wav, "same"); a = np.interp(d.ravel(), np.arange(n) - 600, tr).reshape(H, W).astype(np.float32); a *= .55 + 1.0 * noise(H, W, 340, 3, 5); a = np.where(y < unc, a * .8, a) + 1.5 * np.exp(-((y - unc) / 7) ** 2)
    salt = np.hypot((x - W * .63) / 330, (y - H * 1.06) / 700) + (noise(H, W, 240, 4, 9) - .5) * .5; s = np.clip((1 - salt) * 9, 0, 1); a = a * (1 - s) + s * (noise(H, W, 14, 3, 4) - .5) * .9 + 2.0 * np.exp(-(((1 - salt) * 9 - .3) / .32) ** 2); a += (noise(H, W, 7, 2, 11) - .5) * .5; a = gaussian_filter(a, (1.2, 2.6))
    for f in (f1, f2, f3): a *= 1 - .75 * np.exp(-(f / 9) ** 2) * (y > unc)
    c = ramp(np.clip(a / 3.4 + .5, 0, 1), (0, (1, .74, .36)), (.22, (.62, .30, .12)), (.42, (.045, .075, .14)), (.5, (.022, .040, .085)), (.58, (.045, .10, .20)), (.78, (.08, .46, .86)), (1, (.80, .95, 1))); save(c * (.62 + .5 * (1 - dep))[..., None] * (1 - .35 * np.abs(u - .5) * 2)[..., None], "seismic")
def rays():
    R = 6371.; X, Y, k = W * .5, H * .5, H * .455 / R
    def v(r, s):
        if r < 1221.5: return None if s else 11.26 - .30 * (r / 1221.5) ** 2
        if r < 3480: return None if s else 10.36 - 2.29 * ((r - 1221.5) / 2258.5) ** 1.35
        z = (R - r) / 2891; p = 8.0 + 2.75 * min(1, z / .232) + 2.95 * max(0, (z - .232) / .768) ** .8; return p * .545 if s else p
    def trace(a, s):
        r, th = R - 1, 0.; p = r * math.sin(a) / v(r, s); down = True; P = [(r, th)]
        for _ in range(9000):
            c = v(r, s)
            if c is None: return P, "core"
            q = p * c / r
            if q >= 1: down = False; q = .999999
            ds = 9.; dr = ds * math.sqrt(1 - q * q) * (-1 if down else 1); r2 = r + dr; th += ds * q / r
            if r2 >= R: P.append((R, th)); return P, "up"
            c2 = v(r2, s)
            if c2 is None: return P, "core"
            if p * c2 / r2 >= 1 and down: down = False
            else: r = r2
            P.append((r, th))
        return P, ""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); r = np.hypot(x - X, y - Y) / k; img = stars(ground(), 1800, 7, .6); T = noise(H, W, 130, 5, 3); cols = ramp(np.clip(r / R, 0, 1), (0, (1, .88, .60)), (.19, (.98, .70, .32)), (.1918, (.80, .40, .12)), (.545, (.48, .16, .08)), (.5465, (.26, .12, .16)), (.895, (.11, .11, .20)), (.9, (.09, .14, .24)), (.995, (.08, .16, .26)), (1, (.12, .30, .34))); a = np.clip((R - r) * k / 1.5, 0, 1)[..., None]; img = img * (1 - a) + cols * (.72 + .5 * T)[..., None] * .85 * a; rim = np.exp(-np.clip(r - R, 0, None) * k / 26)[..., None] * (1 - a); img += rim * np.array((.10, .34, .62)) * .8; I = Ink(); c = I.c
    for rr in (1221.5, 3480, 5701): c.arc(X, Y, rr * k, 0, 7); c.set_source_rgba(1, 1, 1, .30); c.set_line_width(2.4); c.stroke()
    q0 = -math.pi / 2
    for s, col, A in ((False, SKY, np.linspace(1.5, .012, 40)), (True, PINK, np.linspace(1.5, .012, 40))):
        for a in A:
            for sg in ((1,) if not s else (-1,)):
                P, e = trace(a, s); 
                c.set_source_rgba(*col, .85); c.set_line_width(3.4); c.new_path(); c.set_dash([] if not s else [22, 12])
                for rr, th in P[::4] + P[-1:]: c.line_to(X + rr * k * math.cos(q0 + sg * th), Y + rr * k * math.sin(q0 + sg * th))
                c.stroke()
    c.set_dash([]); c.set_source_rgb(*GOLD); c.arc(X, Y - R * k, 19, 0, 7); c.fill(); lab = [("Crust", 6371, 5.62), ("Upper mantle", 6030, 5.62), ("Lower mantle", 4600, 5.62), ("Outer core, liquid", 2350, 5.62), ("Inner core, solid", 620, 5.62)]
    for i, (t, rr, th) in enumerate(lab): yy = H * .30 + i * 200; lx = X + H * .60; px, py = X + rr * k * math.cos(math.asin(max(-1, min(1, (yy - Y) / max(rr * k, abs(yy - Y) + 1))))), yy; c.set_source_rgba(*WHITE, .55); c.set_line_width(2.4); c.move_to(px, py); c.line_to(lx - 20, yy); c.stroke(); c.arc(px, py, 6, 0, 7); c.fill(); text(c, lx, yy + 13, t, 40, WHITE, .92)
    for i, (t, col) in enumerate((("P waves pass through everything", SKY), ("S waves can't cross the liquid core", PINK), ("Earthquake", GOLD))): yy = H * .42 + i * 78; c.set_source_rgb(*col); c.arc(150, yy - 12, 11, 0, 7); c.fill(); text(c, 184, yy, t, 34, WHITE, .85)
    save(I.over(img, .35, 9), "earthquake")

# ---- astronomy
def starchart():
    D = json.load(open(HERE + "/data/sky.json", encoding="utf-8")); I = Ink(); c = I.c; R = 905; img = ground()
    for side, X in ((1, W * .2595), (-1, W * .7405)):
        Y = H / 2; 
        def pos(ra, de): q = (90 - side * de) / 95 * R; t = math.radians(ra) * side + math.pi / 2; return X - q * math.cos(t) * 1, Y + q * math.sin(t)
        c.save(); c.arc(X, Y, R, 0, 7); g = cairo.RadialGradient(X, Y, 0, X, Y, R); g.add_color_stop_rgb(0, .045, .095, .185); g.add_color_stop_rgb(1, .022, .045, .095); c.set_source(g); c.fill_preserve(); c.clip(); c.set_line_width(1.6); c.set_source_rgba(*SKY, .17)
        for de in (60, 30, 0): c.arc(X, Y, (90 - de) / 95 * R, 0, 7); c.stroke()
        for h in range(24): c.move_to(*pos(h * 15, side * (90 if h % 6 == 0 else 80))); c.line_to(*pos(h * 15, -side * 5)); c.stroke()
        c.set_source_rgba(*GOLD, .35); c.set_line_width(2.2); c.set_dash([14, 10]); e = [(math.degrees(math.atan2(math.sin(math.radians(l)) * .9175, math.cos(math.radians(l)))), math.degrees(math.asin(.3978 * math.sin(math.radians(l))))) for l in range(0, 361, 2)]; pen = False
        for ra, de in e:
            if side * de > -5: (c.line_to if pen else c.move_to)(*pos(ra, de)); pen = True
            else: pen = False
        c.stroke(); c.set_dash([]); c.set_source_rgba(*SKY, .62); c.set_line_width(2.6)
        for L in D["lines"]:
            for seg in L:
                for p, q in zip(seg, seg[1:]):
                    if side * p[1] > -8 and side * q[1] > -8: c.move_to(*pos(*p)); c.line_to(*pos(*q)); c.stroke()
        for ra, de, m, bv, n in D["stars"]:
            if side * de < -5: continue
            x, y = pos(ra, de); z = max(1.0, 9.6 * 10 ** (-.13 * (m + 1.4)) * 1.12); col = ramp(np.array([np.clip((bv + .3) / 1.9, 0, 1)]), (0, (.66, .80, 1)), (.35, (1, 1, 1)), (.65, (1, .88, .62)), (1, (1, .62, .36)))[0]; c.set_source_rgba(*col, 1 if m < 4.5 else .72); c.arc(x, y, z, 0, 7); c.fill()
        for n, ra, de in D["names"]:
            if side * de > 1: text(c, *pos(ra, de), n.upper(), 17.5, SKY, .62, center=True)
        for ra, de, m, bv, n in D["stars"]:
            if n and m < 1.9 and side * de > -2: x, y = pos(ra, de); text(c, x + 13, y - 9, n, 21, WHITE, .88)
        c.restore(); c.set_source_rgba(*SKY, .75); c.set_line_width(4); c.arc(X, Y, R, 0, 7); c.stroke(); c.set_line_width(1.6); c.arc(X, Y, R + 44, 0, 7); c.stroke()
        for h in range(24):
            x, y = pos(h * 15, side * 90 - side * 95 * (R + 22) / R); a = math.atan2(y - Y, x - X) + math.pi / 2; text(c, x - math.cos(a + math.pi / 2) * 8, y - math.sin(a + math.pi / 2) * 8 + 0, str(h) + "h", 22, SKY, .85, center=True, angle=a)
    save(I.over(img, .28, 9), "star-chart")

# ---- code
def source():
    from pygments import lex; from pygments.lexers import PythonLexer; from pygments.token import Token as T
    I = Ink(); c = I.c; c.translate(W / 2, H / 2); c.rotate(-.20); c.transform(cairo.Matrix(1, 0, -.12, 1, 0, 0)); c.translate(-W * .80, -H * .98); c.select_font_face("Cascadia Mono", 0, 0); fs = 27; c.set_font_size(fs); cw = c.text_extents("M").x_advance; lh = 41; col = 0; x0 = 0; row = 0; rows = int(H * 1.98 / lh); wide = 92; col_of = lambda t: PINK if t in T.Keyword or t in T.Operator.Word else (.45, .56, .68) if t in T.Comment or t in T.String.Doc else GOLD if t in T.String else MINT if t in T.Name.Function or t in T.Name.Class else VIOLET if t in T.Number or t in T.Name.Builtin else SKY if t in T.Name.Namespace or t in T.Name.Decorator else WHITE
    for f in ("menu", "gpu.py", "aptstore.py", "ui.py", "storecheck.py", "look.py"):
        q = HERE + "/../overlay/usr/lib/paneos/" + f; cx = 0; no = 1
        for tok, v in lex(open(q, encoding="utf-8").read(), PythonLexer()):
            for part in v.splitlines(True):
                body = part.rstrip("\n")
                while body:
                    room = wide - cx
                    if room <= 0: row += 1; cx = 4; room = wide - 4
                    if row >= rows: row = 0; col += 1; x0 = col * (wide + 7) * cw
                    c.set_source_rgba(*col_of(tok), .92 if tok not in T.Comment else .6); c.move_to(x0 + cx * cw, row * lh); c.show_text(body[:room]); cx += len(body[:room]); body = body[room:]
                if part.endswith("\n"):
                    row += 1; cx = 0; no += 1
                    if row >= rows: row = 0; col += 1; x0 = col * (wide + 7) * cw
            if x0 > W * 1.75: break
    a = I.over(np.zeros((H, W, 3), np.float32), .35, 9); y, x = np.mgrid[0:H, 0:W].astype(np.float32); m = np.clip(1.12 - np.hypot((x / W - .46) * 1.45, (y / H - .52) * 1.25) * 1.55, .05, 1)[..., None]; far = np.stack([gaussian_filter(a[..., i], 5) for i in range(3)], -1); k = np.clip((m - .12) / .3, 0, 1); save(ground() + (a * k + far * (1 - k)) * m, "source-code")
def circuit():
    g = 24; gw, gh = W // g + 1, H // g + 1; r = random.Random(5); used = np.zeros((gh + 2, gw + 2), bool); I = Ink(); c = I.c; D = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]; chips = [(gw // 2 - 14, gh // 2 - 14, 28, 28)]; T = []
    for _ in range(400):
        w, h = r.choice(((8, 5), (12, 6), (6, 6), (5, 10), (10, 10))); x, y = r.randrange(2, gw - w - 2), r.randrange(2, gh - h - 2)
        if all(x + w + 7 < a or x > a + p + 7 or y + h + 7 < b or y > b + q + 7 for a, b, p, q in chips) and len(chips) < 15: chips.append((x, y, w, h))
    for x, y, w, h in chips: used[y - 1:y + h + 2, x - 1:x + w + 2] = True
    pins = []
    for n, (x, y, w, h) in enumerate(chips):
        for i in range(1, w): pins += [(n, x + i, y - 2, 6), (n, x + i, y + h + 2, 2)]
        for i in range(1, h): pins += [(n, x - 2, y + i, 4), (n, x + w + 2, y + i, 0)]
    r.shuffle(pins); pins.sort(key=lambda p: p[0] != 0)
    for n, x, y, d in pins:
        if not (0 <= x < gw and 0 <= y < gh) or used[y, x] or (n and r.random() < .35): continue
        P = [(x - D[d][0] * 2, y - D[d][1] * 2), (x, y)]; used[y, x] = True; L = r.randrange(14, 90 if n == 0 else 44); home = d; run = 0
        for _ in range(L):
            opts = [d] * (9 if run < 9 else 3) + [(d + 1) % 8, (d - 1) % 8] * (1 if run > 2 else 0); r.shuffle(opts); ok = False
            for q in opts:
                if min((q - home) % 8, (home - q) % 8) > 2: continue
                nx, ny = x + D[q][0], y + D[q][1]
                if 0 <= nx < gw and 0 <= ny < gh and not used[ny, nx] and not (D[q][0] and D[q][1] and used[y, nx] and used[ny, x]): run = run + 1 if q == d else 0; d = q; x, y = nx, ny; used[y, x] = True; P.append((x, y)); ok = True; break
            if not ok: break
        T.append((n, P))
    for n, P in T:
        lit = r.random() < (.30 if n == 0 else .10); col = r.choice((SKY, SKY, GOLD)) if lit else (.10, .34, .55); c.set_source_rgba(*col, 1 if lit else .75); c.set_line_width(6.5); c.new_path(); [c.line_to(x * g, y * g) for x, y in P]; c.stroke(); x, y = P[-1]; c.arc(x * g, y * g, 9.5, 0, 7); c.fill(); c.set_source_rgb(.02, .04, .08); c.arc(x * g, y * g, 4.2, 0, 7); c.fill()
    for n, (x, y, w, h) in enumerate(chips):
        X, Y, w, h = x * g, y * g, w * g, h * g; c.set_source_rgba(.62, .74, .86, .85)
        for i in range(1, w // g): c.rectangle(X + i * g - 5, Y - 26, 10, 26); c.rectangle(X + i * g - 5, Y + h, 10, 26)
        for i in range(1, h // g): c.rectangle(X - 26, Y + i * g - 5, 26, 10); c.rectangle(X + w, Y + i * g - 5, 26, 10)
        c.fill(); p = cairo.LinearGradient(X, Y, X + w, Y + h); p.add_color_stop_rgb(0, .10, .135, .20); p.add_color_stop_rgb(1, .045, .062, .10); c.set_source(p); c.rectangle(X, Y, w, h); c.fill_preserve(); c.set_source_rgba(*SKY, .28); c.set_line_width(2.5); c.stroke(); c.set_source_rgba(*SKY, .5); c.arc(X + 24, Y + 24, 7, 0, 7); c.fill()
        if n == 0:
            c.set_source_rgba(*SKY, .16); c.set_line_width(2)
            for i in range(9): z = 60 + i * 9; c.rectangle(X + z, Y + z, w - 2 * z, h - 2 * z); c.stroke()
            s = 74; q = 13
            for i, j in ((0, 0), (1, 0), (0, 1), (1, 1)): a, b = X + w / 2 - s - q / 2 + i * (s + q), Y + h / 2 - s - q / 2 + j * (s + q) - 24; c.set_source_rgb(*SKY); (c.arc(a + s / 2, b + s / 2, s / 2, 0, 7) if (i, j) == (1, 0) else c.rectangle(a, b, s, s)); c.fill()
            text(c, X + w / 2, Y + h - 150, "PANE-64", 44, WHITE, .85, "Cascadia Mono", center=True)
        else: text(c, X + w / 2, Y + h / 2 + 8, r.choice(("RAM", "ROM", "CLK", "I/O", "ALU", "USB", "DMA", "PLL")) + str(r.randrange(10, 99)), 25, WHITE, .5, "Cascadia Mono", center=True)
    save(I.over(ground((.012, .028, .050), (.028, .070, .105)), .50, 13), "circuit")

# ---- spaceships: PaneOS's own designs
def _hull(c, pts, fill=None, line=WHITE, w=3.2, a=.95, close=True):
    """A path through points: (x, y) is a corner, (x1, y1, x2, y2, x, y) a curve"""
    c.new_path()
    for q in pts: c.line_to(*q) if len(q) == 2 else c.curve_to(*q)
    if close: c.close_path()
    if fill: c.set_source_rgba(*fill); c.fill_preserve()
    if w: c.set_source_rgba(*line, a); c.set_line_width(w); c.stroke()
    c.new_path()
def blueprint():
    I = Ink(); c = I.c; F = "Cascadia Mono"; c.set_line_width(1.2)
    for i in range(0, W, 40): c.set_source_rgba(*SKY, .11 if i % 200 == 0 else .045); c.move_to(i, 0); c.line_to(i, H); c.stroke()
    for i in range(0, H, 40): c.set_source_rgba(*SKY, .11 if i % 200 == 0 else .045); c.move_to(0, i); c.line_to(W, i); c.stroke()
    c.set_source_rgba(*WHITE, .7); c.set_line_width(4); c.rectangle(70, 70, W - 140, H - 140); c.stroke(); c.set_line_width(1.6); c.rectangle(88, 88, W - 176, H - 176); c.stroke(); L = lambda *p, w=2.2, a=.8, col=WHITE: _hull(c, p, None, col, w, a, False); fl = (.10, .32, .56, .20)
    def side(ox, oy, k):
        c.save(); c.translate(ox, oy); c.scale(k, k); w = 1 / k
        _hull(c, [(0, 0), (120, -58, 330, -96, 620, -104), (1180, -104), (1300, -150), (1660, -150), (1740, -104), (2060, -104), (2060, 92), (1720, 104), (1560, 168), (1010, 168), (880, 104), (520, 100), (300, 88, 110, 50, 0, 0)], fl, w=4.4 * w); L((0, 0), (2060, 0), w=1.6 * w, a=.4); L((620, -104), (620, 100), w=2 * w, a=.6); L((880, -104), (880, 104), w=2 * w, a=.6); L((1180, -104), (1180, 168), w=2 * w, a=.6); L((1740, -104), (1740, 104), w=2 * w, a=.6)
        _hull(c, [(330, -80), (400, -130, 520, -150, 640, -150), (820, -150), (860, -104), (620, -104), (430, -100, 380, -92, 330, -80)], (.30, .78, 1, .22), SKY, 3 * w)
        for i in range(7): L((640 + i * 28, -146), (650 + i * 28, -108), w=1.6 * w, a=.6, col=SKY)
        for i in range(11): c.arc(960 + i * 74, -62, 11, 0, 7); c.set_source_rgba(*SKY, .8); c.set_line_width(2.4 * w); c.stroke()
        for i in range(4): x = 1030 + i * 128; c.rectangle(x, 66, 104, 82); c.set_source_rgba(*WHITE, .65); c.set_line_width(2.2 * w); c.stroke(); L((x, 66), (x + 104, 148), w=1.2 * w, a=.35); L((x + 104, 66), (x, 148), w=1.2 * w, a=.35)
        _hull(c, [(2060, -86), (2150, -118), (2300, -118), (2300, 106), (2150, 106), (2060, 74)], (1, .72, .33, .12), WHITE, 3.6 * w)
        for i in range(5): L((2170 + i * 28, -118), (2170 + i * 28, 106), w=1.6 * w, a=.45)
        _hull(c, [(2300, -92), (2400, -130), (2400, 118), (2300, 80)], (1, .72, .33, .16), GOLD, 3.2 * w); _hull(c, [(1400, -150), (1520, -330), (1700, -330), (1660, -150)], fl, w=3.4 * w); L((1460, -240), (1682, -240), w=1.6 * w, a=.5); L((1610, -330), (1610, -400), w=2.4 * w); c.arc(1610, -408, 8, 0, 7); c.set_source_rgba(*PINK, .95); c.fill()
        c.arc(1420, 10, 74, 0, 7); c.set_source_rgba(*GOLD, .8); c.set_line_width(3 * w); c.stroke(); c.arc(1420, 10, 30, 0, 7); c.stroke()
        for i in range(8): t = i * math.pi / 4; L((1420 + 30 * math.cos(t), 10 + 30 * math.sin(t)), (1420 + 74 * math.cos(t), 10 + 74 * math.sin(t)), w=2 * w, col=GOLD)
        c.restore()
    side(420, 760, 1.18)
    def top(ox, oy, k):
        c.save(); c.translate(ox, oy); c.scale(k, k); w = 1 / k
        half = [(0, 0), (130, -40, 330, -86, 620, -96), (1040, -96), (1190, -300), (1840, -430), (1960, -430), (1900, -300), (1820, -110), (2060, -104), (2060, 0)]
        for m in (1, -1): c.save(); c.scale(1, m); _hull(c, half, fl, w=4.2 * w, close=False); _hull(c, [(1300, -278), (1640, -346), (1610, -240), (1330, -190)], None, SKY, 2.2 * w, .6); _hull(c, [(1846, -430), (1846, -478), (2120, -478), (2180, -452), (2120, -404), (1950, -404)], (1, .72, .33, .12), GOLD, 3 * w); _hull(c, [(2060, -86), (2150, -112), (2300, -112), (2300, 0)], (1, .72, .33, .12), WHITE, 3.4 * w, close=False); _hull(c, [(2300, -86), (2400, -120), (2400, 0)], (1, .72, .33, .16), GOLD, 3 * w, close=False); c.restore()
        L((-60, 0), (2480, 0), w=1.8 * w, a=.45, col=SKY); _hull(c, [(330, 0), (380, -50, 480, -62, 640, -62), (820, -56), (860, 0), (820, 56), (640, 62), (480, 62, 380, 50, 330, 0)], (.30, .78, 1, .20), SKY, 3 * w)
        for i in range(6): L((960 + i * 130, -88), (960 + i * 130, 88), w=1.6 * w, a=.4)
        c.restore()
    top(420, 1560, .98)
    def front(ox, oy, k):
        c.save(); c.translate(ox, oy); c.scale(k, k); w = 1 / k; _hull(c, [(-104, -40), (-60, -104), (60, -104), (104, -40), (104, 60), (56, 130), (-56, 130), (-104, 60)], fl, w=4.4 * w)
        for m in (1, -1): c.save(); c.scale(m, 1); _hull(c, [(104, -8), (430, 26), (430, 44), (104, 40)], fl, w=3.4 * w); c.arc(454, 34, 40, 0, 7); c.set_source_rgba(*GOLD, .9); c.set_line_width(3 * w); c.stroke(); c.arc(454, 34, 20, 0, 7); c.stroke(); c.restore()
        _hull(c, [(-50, -104), (-34, -150), (34, -150), (50, -104)], (.30, .78, 1, .22), SKY, 3 * w); _hull(c, [(-10, -150), (-6, -330), (6, -330), (10, -150)], fl, w=3 * w); c.arc(0, 0, 34, 0, 7); c.set_source_rgba(*SKY, .8); c.stroke(); c.restore()
    front(3310, 1660, .92)
    def dim(x1, x2, y, t): L((x1, y), (x2, y), w=2, col=SKY); [L((x, y - 16), (x, y + 16), w=2, col=SKY) for x in (x1, x2)]; w = len(t) * 17; c.set_source_rgb(.035, .065, .125); c.rectangle((x1 + x2) / 2 - w / 2 - 12, y - 18, w + 24, 36); c.fill(); text(c, (x1 + x2) / 2, y + 10, t, 28, SKY, 1, F, center=True)
    dim(420, 420 + 2400 * 1.18, 1035, "LENGTH 212.4 m"); dim(420, 420 + 2400 * .98, 2010, "TOP VIEW")
    for n, (x, y, tx, ty, t) in enumerate(((420 + 560 * 1.18, 760 - 140 * 1.18, 820, 400, "BRIDGE"), (420 + 1420 * 1.18, 760 + 10 * 1.18, 1810, 330, "FUSION RING"), (420 + 1610 * 1.18, 760 - 380 * 1.18, 2560, 250, "SENSOR MAST"), (420 + 2350 * 1.18, 760 - 100 * 1.18, 3190, 420, "MAIN DRIVE, 4 x 9.1 MN"), (420 + 1240 * 1.18, 760 + 120 * 1.18, 1500, 1110, "CARGO BAYS 1-4"), (420 + 2000 * 1.18, 760 - 62 * 1.18, 2640, 430, "HABITAT DECK")), 1):
        w = len(t) * 18.6; L((x, y), (tx, ty + 14 if ty < y else ty - 34), w=2, a=.75, col=GOLD); c.arc(x, y, 6, 0, 7); c.set_source_rgb(*GOLD); c.fill(); text(c, tx - 20, ty, f"{n} {t}", 31, GOLD, 1, F)
    text(c, 150, 200, "LONG-RANGE CARRIER  PSV-07 \u201cPANE\u201d", 58, WHITE, .96, F, True); text(c, 150, 252, "SIDE ELEVATION   SCALE 1:200", 30, SKY, .9, F); text(c, 3310, 2010, "FRONT VIEW", 28, SKY, 1, F, center=True)
    c.set_source_rgba(*WHITE, .7); c.set_line_width(2.4); c.rectangle(2960, 1840 - 30 - 710, 770, 190); c.stroke()
    for i, (a, b) in enumerate((("CREW", "24"), ("RANGE", "11.9 ly"), ("DRY MASS", "8,640 t"), ("DRAWN", "PaneOS yards"))): text(c, 2990, 1146 + i * 42, a, 28, SKY, .9, F); text(c, 3260, 1146 + i * 42, b, 28, WHITE, .92, F)
    save(I.over(ground((.016, .040, .088), (.034, .082, .165)), .28, 9), "blueprint")
def flyby():
    img = ground((.006, .010, .024), (.020, .034, .075), .25, .25); n1 = noise(H, W, 900, 6, 31); n2 = noise(H, W, 640, 6, 32); neb = np.clip((n1 - .46) * 2.6, 0, 1)[..., None] ** 1.5; img = img + neb * np.array((.16, .10, .34)) * .75 + np.clip((n2 - .50) * 2.8, 0, 1)[..., None] ** 1.6 * np.array((.03, .22, .38)) * .8; img = stars(img, 7000, 12, 1.15); y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    X, Y, R = W * .73, H * .62, 760; dx, dy = (x - X) / R, (y - Y) / R; r2 = dx * dx + dy * dy; ins = r2 < 1; z = np.sqrt(np.clip(1 - r2, 0, 1)); L = np.array((-.72, -.52, .46)); lam = np.clip(dx * L[0] + dy * L[1] + z * L[2], 0, 1); tl = -.38; v = (dy * math.cos(tl) - dx * math.sin(tl)); uu = (dx * math.cos(tl) + dy * math.sin(tl)); lat = np.arcsin(np.clip(v, -1, 1)); lon = np.arctan2(uu, z); tex = noise(H, W, 210, 5, 40); tb = map_coordinates(tex, [np.clip((lat + 1.6) / 3.2 * H, 0, H - 1), np.clip((lon + 1.6) / 3.2 * W * .5, 0, W - 1)], order=1); band = lat * 9 + (tb - .5) * 1.5 + .16 * np.sin(lon * 5 + tb * 9); col = ramp(.5 + .5 * np.sin(band * 1.7), (0, (.10, .28, .52)), (.35, (.22, .52, .78)), (.6, (.62, .82, .92)), (.8, (.92, .78, .60)), (1, (.40, .42, .66))); aa = np.clip((1 - np.sqrt(r2)) * R / 1.6, 0, 1)[..., None]; rho = np.sqrt((dx * math.cos(tl) + dy * math.sin(tl)) ** 2 + (v / .30) ** 2)
    sx, sy = dx - L[0] * 0, dy; pl = col * (.02 + 1.15 * lam ** .85)[..., None]; rs = np.abs(v + .13) ; pl *= 1 - .55 * np.exp(-(rs / .05) ** 2)[..., None] * (lam > 0)[..., None]; atm = np.exp(-np.clip(np.sqrt(r2) - 1, 0, None) * 17) * np.clip(.25 + (dx * L[0] + dy * L[1]), 0, 1); img = img * (1 - aa) + pl * aa + (atm * (1 - aa[..., 0]))[..., None] * np.array((.22, .58, 1)) * .9 + (np.clip(1 - z, 0, 1) ** 3 * lam * ins)[..., None] * np.array((.20, .46, .80))
    rg = np.clip((rho - 1.34) * 26, 0, 1) * np.clip((2.32 - rho) * 20, 0, 1); q = noise(4, 4000, 16, 5, 50)[1]; gaps = np.interp(rho, np.linspace(1.3, 2.4, 4000), q); dens = rg * np.clip((gaps - .30) * 2.2, .06, 1) * (1 - .92 * np.exp(-((rho - 1.95) / .022) ** 2)); front = v > 0; hid = ins & ~front; per = np.abs(dx * L[1] - dy * L[0]) / .888; shade = 1 - .80 * np.clip((1.02 - per) * 5, 0, 1) * np.clip((dx * -L[0] + dy * -L[1]) * 2.2, 0, 1); a = (dens * ~hid * .86)[..., None]; img = img * (1 - a) + a * np.array((.80, .82, .88)) * (shade * (.65 + .6 * gaps))[..., None]
    mx, my, mr = W * .40, H * .20, 92; mx2, my2 = (x - mx) / mr, (y - my) / mr; m2 = mx2 ** 2 + my2 ** 2; mz = np.sqrt(np.clip(1 - m2, 0, 1)); ml = np.clip(mx2 * L[0] + my2 * L[1] + mz * L[2], 0, 1); ma = np.clip((1 - np.sqrt(m2)) * mr / 1.5, 0, 1)[..., None]; img = img * (1 - ma) + ma * (np.array((.66, .60, .58)) * (.5 + .9 * noise(H, W, 26, 4, 60))[..., None] * (ml ** .8)[..., None]); I = Ink(); c = I.c
    def ship(x, y, k, a):
        c.save(); c.translate(x, y); c.rotate(a); c.scale(k, k); g = cairo.LinearGradient(0, -150, 0, 170); g.add_color_stop_rgb(0, .74, .80, .88); g.add_color_stop_rgb(.40, .34, .40, .50); g.add_color_stop_rgb(1, .05, .07, .12)
        def part(p, src=g): c.new_path(); [c.line_to(*q) if len(q) == 2 else c.curve_to(*q) for q in p]; c.close_path(); c.set_source(src); c.fill_preserve(); c.set_source_rgba(.02, .03, .06, .8); c.set_line_width(2.5); c.stroke()
        for yy in (-70, 45): e = cairo.LinearGradient(2380, 0, 3500, 0); e.add_color_stop_rgba(0, .75, .95, 1, .95); e.add_color_stop_rgba(.12, .30, .75, 1, .60); e.add_color_stop_rgba(1, .10, .35, 1, 0); c.set_source(e); c.new_path(); c.move_to(2380, yy - 42); c.curve_to(2700, yy - 36, 3100, yy - 8, 3500, yy); c.curve_to(3100, yy + 8, 2700, yy + 36, 2380, yy + 42); c.close_path(); c.fill()
        part([(1400, -150), (1520, -330), (1700, -330), (1660, -150)]); part([(2060, -86), (2150, -118), (2300, -118), (2300, 106), (2150, 106), (2060, 74)]); part([(2300, -92), (2400, -130), (2400, 118), (2300, 80)]); part([(0, 0), (120, -58, 330, -96, 620, -104), (1180, -104), (1300, -150), (1660, -150), (1740, -104), (2060, -104), (2060, 92), (1720, 104), (1560, 168), (1010, 168), (880, 104), (520, 100), (300, 88, 110, 50, 0, 0)]); b = cairo.LinearGradient(0, -150, 0, -100); b.add_color_stop_rgb(0, .85, .97, 1); b.add_color_stop_rgb(1, .16, .50, .78); part([(330, -80), (400, -130, 520, -150, 640, -150), (820, -150), (860, -104), (620, -104), (430, -100, 380, -92, 330, -80)], b)
        c.set_source_rgba(.03, .04, .08, .55); c.set_line_width(3)
        for q in (620, 880, 1180, 1430, 1740, 1900): c.move_to(q, -100); c.line_to(q, 96); c.stroke()
        c.move_to(300, 24); c.line_to(2060, 30); c.stroke(); r = random.Random(4)
        for q in range(660, 2030, 20):
            for w in (-58, -34, 52):
                if r.random() < .58: c.set_source_rgba(*(GOLD if r.random() < .75 else SKY), .95); c.rectangle(q, w, 9, 8); c.fill()
        c.set_source_rgb(*PINK); c.arc(1610, -338, 9, 0, 7); c.fill(); c.restore()
    ship(W * .085, H * .60, .66, -.10); ship(W * .30, H * .335, .235, -.10); ship(W * .055, H * .30, .155, -.10); save(I.over(img, .30, 13), "flyby")

# ---- anime: skies and silhouettes
def _cloud(img, seed, y0, tall, lit, mid, dark, sun, n=9):
    """Tall summer clouds: heaps of soft balls, each lit from the sun's side"""
    r = np.random.default_rng(seed); h2, w2 = H // 2, W // 2; A = np.zeros((h2, w2), np.float32); S = np.zeros((h2, w2), np.float32); y, x = np.mgrid[0:h2, 0:w2].astype(np.float32); balls = []
    for _ in range(n):
        cx = r.uniform(-.05, 1.05) * w2; s = r.uniform(.45, 1) ** 1.2 * tall / 2; wide = s * r.uniform(.7, 1.3)
        for _ in range(70): t = r.random() ** .8; R = s * (.10 + .15 * (1 - t)) * r.uniform(.7, 1.25); balls.append((cx + r.normal(0, .42) * wide * (1.15 - t * .85), y0 / 2 - t * s * r.uniform(.75, 1), R))
    balls.sort(key=lambda b: b[1])
    for cx, cy, R in balls:
        a0, a1, b0, b1 = max(0, int(cy - R - 2)), min(h2, int(cy + R + 3)), max(0, int(cx - R - 2)), min(w2, int(cx + R + 3))
        if a0 >= a1 or b0 >= b1: continue
        u, v = (x[a0:a1, b0:b1] - cx) / R, (y[a0:a1, b0:b1] - cy) / R; q = u * u + v * v; z = np.sqrt(np.clip(1 - q, 0, 1)); m = np.clip((1 - np.sqrt(q)) * R / 2.2, 0, 1); d = np.clip(.38 + .50 * (u * sun[0] + v * sun[1]) + .22 * z, 0, 1); A[a0:a1, b0:b1] = A[a0:a1, b0:b1] * (1 - m) + m; S[a0:a1, b0:b1] = S[a0:a1, b0:b1] * (1 - m) + d * m
    wob = noise(h2, w2, 60, 4, seed + 1) - .5; S = np.clip(S + wob * .20, 0, 1); S = S * .35 + .65 * (np.floor(S * 4.6) / 4.6 + .11); S = gaussian_filter(S, 1.0); A *= np.clip((y0 / 2 + 10 - y + wob * 60) / (tall * .10), 0, 1); up = lambda q: np.asarray(Image.fromarray(q).resize((W, H), Image.BICUBIC)); S, A = np.clip(up(S), 0, 1), np.clip(up(A), 0, 1)[..., None]; return img * (1 - A) + ramp(S, (0, dark), (.45, mid), (.8, lit), (1, tuple(min(1, q * 1.12) for q in lit))) * A
def _person(c, x, y, k, hair=1):
    """Someone standing, seen from behind, as a silhouette"""
    c.save(); c.translate(x, y); c.scale(k, k); c.new_path(); c.arc(0, -168, 15, 0, 7); c.fill(); c.move_to(-17, -176); c.curve_to(-20, -198, 20, -198, 17, -174); c.curve_to(24, -150, 34, -132, 52, -122); c.curve_to(34, -124, 24, -128, 18, -138); c.curve_to(14, -150, -14, -146, -16, -136); c.curve_to(-20, -150, -19, -164, -17, -176); c.fill(); c.move_to(-7, -156); c.line_to(7, -156); c.curve_to(20, -150, 24, -146, 25, -136); c.line_to(29, -92); c.line_to(23, -91); c.line_to(18, -122); c.line_to(17, -98); c.curve_to(26, -78, 34, -62, 38, -54); c.curve_to(14, -48, -14, -48, -30, -54); c.curve_to(-24, -70, -18, -84, -17, -98); c.line_to(-18, -122); c.line_to(-24, -92); c.line_to(-30, -93); c.line_to(-25, -136); c.curve_to(-24, -146, -20, -150, -7, -156); c.fill(); [(c.rectangle(q, -54, 9, 48), c.fill(), c.rectangle(q - 2, -8, 14, 8), c.fill()) for q in (-14, 5)]; c.restore()
def _cat(c, x, y, k):
    c.save(); c.translate(x, y); c.scale(k, k); c.new_path(); c.move_to(-14, 0); c.curve_to(-20, -22, -12, -40, -3, -44); c.curve_to(-12, -50, -12, -62, -9, -72); c.line_to(-2, -64); c.line_to(6, -64); c.line_to(13, -72); c.curve_to(17, -60, 14, -50, 8, -44); c.curve_to(18, -34, 20, -18, 17, 0); c.close_path(); c.fill(); c.move_to(14, -3); c.curve_to(40, -2, 44, -20, 34, -34); c.set_line_width(6); c.stroke(); c.restore()
def summer():
    y = np.linspace(0, 1, H); img = np.repeat(ramp(y, (0, (.055, .075, .23)), (.28, (.17, .17, .43)), (.50, (.50, .28, .52)), (.66, (.92, .45, .45)), (.80, (1, .68, .42)), (1, (1, .82, .55)))[:, None], W, 1); img = stars(img * 1., 1500, 21, .8); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); d = np.hypot(xx - W * .30, (yy - H * .80)) / H; img += np.exp(-(d / .33) ** 2)[..., None] * np.array((.55, .28, .10)) + np.clip((.052 - d) * H / 2.5, 0, 1)[..., None] * np.array((.5, .5, .4)); sun = (-.62, .62)
    img = _cloud(img, 3, H * .80, 1500, (1, .72, .60), (.66, .38, .55), (.30, .22, .45), sun, 5); img = _cloud(img, 8, H * .86, 640, (1, .80, .62), (.84, .48, .53), (.45, .28, .47), sun, 11); img = _cloud(img, 15, H * .90, 300, (1, .86, .64), (.94, .56, .50), (.56, .33, .46), sun, 16); I = Ink(); c = I.c; r = np.random.default_rng(3)
    for lvl, amp, col, sd in ((.835, 60, (.36, .20, .38), 5), (.875, 46, (.20, .12, .28), 6)): n = noise(4, W, 420, 6, sd)[1]; c.new_path(); c.move_to(0, H); [c.line_to(i, H * lvl - (n[i] - .5) * amp * 4) for i in range(0, W, 6)]; c.line_to(W, H); c.close_path(); c.set_source_rgb(*col); c.fill()
    ink = (.045, .035, .10); hill = lambda q: H * .985 - 330 * math.exp(-((q / W - .70) / .20) ** 2) - 24 * math.sin(q / 420); c.set_source_rgb(*ink); c.new_path(); c.move_to(0, H); [c.line_to(i, hill(i)) for i in range(0, W + 8, 8)]; c.line_to(W, H); c.close_path(); c.fill()
    for _ in range(5200): q = r.random() * W; h = r.uniform(10, 42); b = r.normal(6, 7); c.move_to(q, hill(q) + 5); c.curve_to(q, hill(q) - h * .5, q + b * .5, hill(q) - h * .8, q + b, hill(q) - h); c.set_line_width(2.6); c.stroke()
    top = []
    for q, h in ((.05, 900), (.29, 760), (.485, 640), (.915, 980)):
        X = q * W; Y = hill(X); c.rectangle(X - 11, Y - h, 22, h + 20); c.fill(); t = []
        for j, wd in ((40, 200), (120, 160)): c.rectangle(X - wd, Y - h + j, wd * 2, 13); c.fill(); [(c.rectangle(X + s * wd * .86 - 5, Y - h + j - 24, 10, 24), c.fill()) for s in (-1, -.5, .5, 1)]; t += [(X + s * wd * .86, Y - h + j - 22) for s in (-1, -.5, .5, 1)]
        c.rectangle(X + 16, Y - h + 190, 58, 96); c.fill(); top.append(t)
    c.set_line_width(3.4)
    for A, B in zip(top, top[1:]):
        for (a, b), (p, q) in zip(A, B): sag = abs(p - a) * .085; c.move_to(a, b); c.curve_to(a + (p - a) / 3, b + (q - b) / 3 + sag * 1.33, a + (p - a) * 2 / 3, b + (q - b) * 2 / 3 + sag * 1.33, p, q); c.stroke()
    for i in range(3): t = .25 + i * .06; (a, b), (p, q) = top[1][0], top[2][0]; X = a + (p - a) * t; Y = b + (q - b) * t + abs(p - a) * .085 * 4 * t * (1 - t) * .98; c.new_path(); c.arc(X, Y - 13, 9, 0, 7); c.fill(); c.move_to(X - 7, Y - 14); c.line_to(X + 20, Y - 3); c.line_to(X, Y - 4); c.fill()
    _person(c, W * .685, hill(W * .685) + 6, 1.72); _cat(c, W * .727, hill(W * .727) + 5, 1.35); save(I.over(img), "summer-evening")
def nightcity():
    y = np.linspace(0, 1, H); img = np.repeat(ramp(y, (0, (.018, .024, .085)), (.45, (.06, .07, .22)), (.75, (.20, .13, .38)), (1, (.42, .20, .46)))[:, None], W, 1); img = stars(img * 1., 3000, 33, 1); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); X, Y, R = W * .66, H * .34, 330; d = np.hypot(xx - X, yy - Y); m = np.clip((R - d) / 2, 0, 1)[..., None]; cr = noise(H, W, 150, 5, 44); moon = np.array((1, .94, .82)) * (.86 + .22 * (cr > .53) * -1 + .10 * cr)[..., None]; img = img * (1 - m) + moon * m + (np.exp(-np.clip(d - R, 0, None) / 330) * .30)[..., None] * np.array((.75, .70, 1)) * (1 - m); img = _cloud(img, 26, H * .74, 420, (.52, .44, .74), (.27, .23, .50), (.12, .11, .29), (.35, -.80), 9); I = Ink(); c = I.c; r = random.Random(9)
    for base, col, lo, hi, wn, al, cell in ((.72, (.105, .085, .255), 200, 620, GOLD, .50, 15), (.82, (.060, .052, .175), 240, 760, GOLD, .75, 20), (.94, (.030, .028, .105), 200, 820, GOLD, .95, 27)):
        q = -40
        while q < W + 40:
            w = r.randrange(130, 330); h = r.randrange(lo, hi) * (1 - .45 * math.exp(-(((q + w / 2) / W - .30) / .16) ** 2)); T = H * base - h; c.set_source_rgb(*col); c.rectangle(q, T, w, H - T); c.fill()
            if r.random() < .5: c.rectangle(q + w * .3, T - 34, w * .3, 34); c.fill()
            if r.random() < .4: c.rectangle(q + w * .55, T - 130, 5, 130); c.fill(); c.set_source_rgb(*PINK); c.arc(q + w * .55 + 2.5, T - 132, 6, 0, 7); c.fill()
            tone = r.choice((wn, wn, (1, .86, .62), SKY)); on = r.uniform(.12, .5)
            for a in range(int(q + cell * .8), int(q + w - cell), int(cell * 1.55)):
                for b in range(int(T + cell), int(min(H, T + 900)), int(cell * 1.75)):
                    if r.random() < on: c.set_source_rgba(*tone, al * r.uniform(.45, 1)); c.rectangle(a, b, cell * .72, cell * .85); c.fill()
            q += w + r.choice((0, 0, 14, 30))
    c.select_font_face("Noto Sans CJK JP", 0, 1)
    for t, sx, sy, fs, col in (("\u30e9\u30fc\u30e1\u30f3", .238, .66, 92, PINK), ("\u55ab\u8336", .505, .70, 84, MINT), ("\u661f\u7a7a", .885, .56, 98, SKY)):
        a, b = sx * W, sy * H; h = len(t) * fs * 1.12 + 44; c.new_path(); c.rectangle(a - fs * .5 - 24, b - 20, fs + 48, h); c.set_source_rgb(.04, .03, .11); c.fill_preserve(); c.set_source_rgb(*col); c.set_line_width(7); c.stroke()
        for i, ch in enumerate(t): c.save(); c.set_font_size(fs); e = c.text_extents(ch); c.set_source_rgb(*np.minimum(1, np.array(col) * .55 + .5)); yy0 = b + fs * .92 + i * fs * 1.12; (c.translate(a, yy0 - fs * .36), c.rotate(math.pi / 2), c.move_to(-e.x_bearing - e.width / 2, -e.y_bearing - e.height / 2)) if ch == "\u30fc" else c.move_to(a - e.x_bearing - e.width / 2, yy0); c.show_text(ch); c.restore(); c.new_path()
    fog = cairo.LinearGradient(0, H * .70, 0, H * .91); fog.add_color_stop_rgba(0, .42, .30, .66, 0); fog.add_color_stop_rgba(1, .46, .32, .66, .62); c.set_source(fog); c.rectangle(0, H * .70, W, H * .22); c.fill()
    ink = (.012, .012, .045); c.set_source_rgb(*ink); T = H * .905; c.rectangle(0, T, W, H - T); c.fill(); c.rectangle(0, T - 64, W, 10); c.fill(); c.rectangle(0, T - 118, W, 10); c.fill()
    for a in range(0, W, 76): c.rectangle(a, T - 118, 7, 120); c.fill()
    a = W * .075; [(c.rectangle(a + i * 150, T - 330, 14, 330), c.fill()) for i in range(3)]; c.rectangle(a - 24, T - 640, 362, 320); c.fill(); c.move_to(a - 44, T - 640); c.line_to(a + 157, T - 730); c.line_to(a + 358, T - 640); c.close_path(); c.fill(); c.rectangle(W * .93, T - 420, 9, 420); c.fill(); [(c.rectangle(W * .93 - 90 + i * 14, T - 400 + i * 44, 190 - i * 28, 7), c.fill()) for i in range(5)]
    _person(c, W * .628, T + 4, 2.0); _cat(c, W * .672, T - 116, 1.45); save(I.over(img, .34, 15), "night-city")
def robot():
    """A quiet giant asleep in the grass"""
    y = np.linspace(0, 1, H); img = np.repeat(ramp(y, (0, (.020, .055, .125)), (.5, (.045, .19, .30)), (.8, (.20, .46, .50)), (1, (.55, .70, .56)))[:, None], W, 1); img = stars(img * 1., 4200, 51, 1.1); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); mw = np.exp(-(((yy - H * .30) + (xx - W * .5) * .38) / 330) ** 2) * np.clip((noise(H, W, 300, 6, 52) - .34) * 2.1, 0, 1); img += mw[..., None] * np.array((.22, .36, .48)) * (1 - yy / H)[..., None]; img = _cloud(img, 57, H * .84, 520, (.62, .80, .76), (.28, .50, .56), (.12, .28, .38), (.5, -.62), 7); I = Ink(); c = I.c; r = random.Random(2)
    for lvl, amp, col, sd in ((.80, 70, (.075, .20, .26), 5), (.86, 60, (.040, .125, .175), 6)): n = noise(4, W, 300, 6, sd + 50)[1]; c.new_path(); c.move_to(0, H); [c.line_to(i, H * lvl - (n[i] - .5) * amp * 5) for i in range(0, W, 6)]; c.line_to(W, H); c.close_path(); c.set_source_rgb(*col); c.fill()
    ink = (.012, .040, .062); hi = (.10, .30, .36); G = H * .93; X = W * .37; c.set_line_join(cairo.LINE_JOIN_ROUND)
    def slab(p, a=0, col=ink): _hull(c, p, (*col, 1), hi, 5, .9)
    slab([(X - 330, G - 60), (X - 300, G - 560), (X - 190, G - 650), (X + 210, G - 650), (X + 320, G - 560), (X + 350, G - 60)]); slab([(X - 160, G - 660), (X - 180, G - 900), (X - 120, G - 960), (X + 130, G - 960), (X + 190, G - 900), (X + 170, G - 660)]); slab([(X - 180, G - 850), (X - 226, G - 850), (X - 226, G - 760), (X - 180, G - 760)]); slab([(X + 190, G - 850), (X + 236, G - 850), (X + 236, G - 760), (X + 190, G - 760)]); L = lambda *p, w=5: _hull(c, p, None, hi, w, .9, False); L((X + 80, G - 960), (X + 104, G - 1080)); c.set_source_rgb(*GOLD); c.arc(X + 104, G - 1088, 11, 0, 7); c.fill()
    for s in (-1, 1): c.set_source_rgba(*SKY, .95); c.set_line_width(13); c.new_path(); c.arc(X + 5 + s * 78, G - 834, 34, .15 * math.pi, .85 * math.pi); c.stroke()
    slab([(X - 330, G - 540), (X - 470, G - 500), (X - 520, G - 260), (X - 430, G - 30), (X - 320, G - 30), (X - 360, G - 260), (X - 300, G - 400)]); slab([(X + 340, G - 540), (X + 470, G - 510), (X + 560, G - 280), (X + 700, G - 90), (X + 760, G + 20), (X + 560, G + 20), (X + 430, G - 210), (X + 330, G - 390)]); slab([(X + 100, G - 330), (X + 330, G - 430), (X + 640, G - 190), (X + 1000, G - 60), (X + 1010, G + 40), (X + 560, G + 40), (X + 180, G - 90)]); slab([(X - 220, G + 40), (X - 200, G - 260), (X + 40, G - 310), (X + 170, G - 160), (X + 190, G + 40)]); slab([(X + 960, G - 190), (X + 1090, G - 210), (X + 1130, G + 40), (X + 960, G + 40)]); c.set_source_rgba(*hi, .9); c.set_line_width(5); c.arc(X + 10, G - 470, 88, 0, 7); c.stroke(); c.arc(X + 10, G - 470, 46, 0, 7); c.set_source_rgba(*GOLD, .55); c.fill()
    for i in range(6): L((X - 250 + i * 18, G - 120), (X - 250 + i * 18, G - 210), w=4)
    c.set_source_rgb(*ink); c.new_path(); c.move_to(0, H); [c.line_to(i, G - 14 - 26 * math.sin(i / 500 + 1)) for i in range(0, W + 8, 8)]; c.line_to(W, H); c.close_path(); c.fill()
    for _ in range(6500): q = r.random() * W; g = G - 10 - 26 * math.sin(q / 500 + 1); h = r.uniform(16, 74); b = r.gauss(9, 11); c.set_source_rgb(*((.018, .066, .082) if r.random() < .5 else ink)); c.move_to(q, g + 10); c.curve_to(q, g - h * .5, q + b * .5, g - h * .8, q + b, g - h); c.set_line_width(3.4); c.stroke()
    for _ in range(90): q = r.random() * W; g = G - 30 - 26 * math.sin(q / 500 + 1) - r.uniform(0, 46); c.set_source_rgb(*r.choice(((.93, .95, .98), (1, .80, .45), (.98, .62, .72)))); [(c.arc(q + 6 * math.cos(t), g + 6 * math.sin(t), 4.4, 0, 7), c.fill()) for t in np.arange(5) * 1.2566]
    c.set_source_rgb(*ink); _person(c, W * .745, G - 16, 1.55); _cat(c, X + 120, G - 957, 1.15)
    for _ in range(150): q, g = r.random() * W, H * .55 + r.random() ** .7 * H * .40; z = r.uniform(2.5, 6.5); c.set_source_rgba(.86, 1, .62, r.uniform(.5, 1)); c.arc(q, g, z, 0, 7); c.fill()
    save(I.over(img, .26, 14), "sleeping-giant")

if __name__ == "__main__":
    ALL = [mandelbrot, formulas, lorenz, primes, blackhole, fields, elements, molecules, dna, neurons, strata, deeptime, seismic, rays, starchart, source, circuit, blueprint, flyby, summer, nightcity, robot]
    for f in ALL:
        if len(sys.argv) < 2 or f.__name__ in sys.argv[1:]: f()
