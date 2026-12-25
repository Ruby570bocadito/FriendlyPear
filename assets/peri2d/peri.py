"""Peri, drawn from scratch. See studio.py for how a page of clay is built and lit."""
import argparse
import math
import os

import numpy as np

from scipy.ndimage import gaussian_filter1d as blur

from studio import (EMPTY, F, Page, _dabs, _marks, _outline, _path, along, ball, curve, lin, noise, roll, sheet, smooth, spin, turned)

D = 0.82  # how deep the pear is, front to back, against how wide


def tint(c, colour, t):
    return c + (np.asarray(colour, F) - c) * np.asarray(t, F)[..., None]


# ---------- colours of the clay ----------
SKIN, LIGHT, YELLOW, DEEP, TEAL = (lin(c) for c in ('#9bb955', '#bcce76', '#c6c763', '#6f9c42', '#66ab70'))
LIMB = lin('#90b351')
BLUSH, BLUSH_HI = lin('#df7569'), lin('#ec9184')
EYE, GLINT, LASH = lin('#36271f'), lin('#fff7ec'), lin('#27331a')
LEAF, LEAF_HI, LEAF_LO = lin('#559a41'), lin('#97b94f'), lin('#2f7340')
STEM, STEM_HI = lin('#735e30'), lin('#96803f')

# ---------- the pear ----------
SIDE = [(0, 170), (34, 171), (66, 176), (99, 191), (128, 216), (148, 250), (161, 290), (172, 330), (187, 375), (207, 425), (226, 475),
        (237, 525), (238, 570), (226, 620), (198, 664), (152, 701), (92, 724), (42, 731), (0, 732)]


def _turn_on_wheel():
    """Half width squared, its slope and the length along the skin, for every height of the pear."""
    s = curve(SIDE, 40)
    y = np.linspace(170, 732, 6000)
    r2 = np.interp(y, np.maximum.accumulate(s[:, 1]), np.maximum(s[:, 0], 0)) ** 2
    r2[0] = r2[-1] = 0
    r2 = blur(r2, 14, mode='nearest')
    r2 = np.maximum(r2 - np.interp(y, [170, 172, 730, 732], [r2[0], 0, 0, r2[-1]]), 0)
    slope = np.gradient(r2, y) / 2
    run = np.cumsum(np.sqrt(1 + (D * slope) ** 2 / np.maximum(r2, 30))) * (y[1] - y[0])
    return y, r2, slope, run - np.interp(450, y, run) + 450


_y, _r2, _slope, _run = _turn_on_wheel()

FACE = dict(eyes=(91, 404, 35.0), cheeks=(129, 464, 34, 30.5), mouth=(1, 464))
GROOVES = dict(  # mouths drawn with a tool: points from the middle of the mouth
    smile=[(-33, -10), (-25, 4), (-13, 12), (0, 14.5), (13, 12), (25, 4), (33, -10)],
    small=[(-17, -2), (-9, 5), (0, 7.5), (9, 5), (17, -2)],
    frown=[(-27, 13), (-15, 2), (0, -2), (15, 2), (27, 13)],
    firm=[(-28, -5), (-16, 5), (0, 8.5), (16, 5), (28, -5)],
    sleepy=[(-22, -5), (-12, 5), (0, 8), (12, 5), (22, -5)])
ROUND = 6.0


def _open_mouths():
    a = np.linspace(0, math.pi, 40)
    top = np.linspace(1, -1, 16)[1:-1]
    # drawn a little small: `pear` grows them back by ROUND, which rounds the corners
    bowl = lambda w, up, down, dip, p=0.86: np.r_[np.c_[-(w - ROUND) * np.cos(a), up + ROUND + (down - up - 2 * ROUND) * np.sin(a) ** p],
                                                  np.c_[(w - ROUND) * top, up + ROUND + dip * (1 - top ** 2)]]
    o = np.linspace(0, 2 * math.pi, 48, endpoint=False)
    return dict(grin=(bowl(43, -13, 38, 7), 25, True), talk=(bowl(31, -9, 21, 5), 20, True), talkwide=(bowl(38, -13, 33, 6), 24, True),
                talko=(np.c_[(13.5 - ROUND) * np.cos(o), 4 + (15.5 - ROUND) * np.sin(o)], 20, False))


HOLES = _open_mouths()
TONGUE, THROAT = lin('#e67a78'), lin('#3a1613')
on_face = lambda u, v: np.exp(-(u / 175) ** 2 - ((v - 432) / 80) ** 2)


def _patches():
    """Greens of slightly different clays, pressed one over another along the curve of the belly."""
    rows = []

    def dab(u, v, rx, ry, soft, strength, colour, turn, thick=0.0):
        a = math.radians(turn)
        rows.append([u, v, math.cos(a), math.sin(a), rx, ry, soft, strength, *colour, thick])

    # First the broad, soft changes of green, placed by eye.
    for d in [(80, 290, 110, 150, 1, .50, LIGHT, 8), (-70, 240, 110, 60, 1, .34, LIGHT, -20), (-195, 330, 50, 130, .95, .55, DEEP, 14),
              (-265, 520, 70, 140, .95, .55, DEEP, 8), (40, 550, 170, 80, 1, .42, LIGHT, 0), (-30, 705, 230, 46, 1, .55, DEEP, 3),
              (230, 660, 120, 60, 1, .45, DEEP, -34), (280, 500, 60, 120, 1, .35, YELLOW, -14)]:
        dab(*d)
    # Then the patches one can see were pressed on: they have an edge.
    for d in [(82, 592, 76, 46, .30, .62, LIGHT, -16), (-38, 540, 62, 32, .36, .46, YELLOW, 12), (196, 632, 66, 27, .45, .50, TEAL, -38),
              (262, 560, 24, 70, .60, .42, TEAL, -8), (70, 694, 100, 18, .60, .46, TEAL, -5), (-150, 640, 80, 24, .60, .44, TEAL, 27),
              (-232, 560, 34, 78, .42, .40, YELLOW, 8), (-128, 688, 70, 17, .42, .45, YELLOW, 14), (-60, 212, 84, 22, .45, .46, DEEP, -14),
              (-86, 322, 32, 24, .60, .28, TEAL, -10), (118, 236, 46, 28, .36, .36, YELLOW, 24), (-168, 432, 30, 52, .40, .36, YELLOW, 14),
              (10, 640, 66, 26, .36, .30, YELLOW, 4), (176, 372, 28, 60, .42, .34, YELLOW, -12), (-196, 610, 40, 24, .34, .42, DEEP, 32),
              (140, 660, 50, 18, .36, .42, DEEP, -24), (24, 268, 60, 30, .40, .26, LIGHT, 6)]:
        dab(*d, 0.55)
    rng = np.random.default_rng(21)
    for _ in range(84):  # the small ones fall where they fall, faint on her face
        v = rng.uniform(185, 735)
        u = rng.uniform(-1, 1) * np.interp(v, [165, 260, 420, 560, 745], [150, 215, 300, 345, 230])
        low = abs(u) / 330 + max(0, v - 470) / 420
        colour = [TEAL, DEEP, DEEP][rng.integers(3)] if low > 0.5 and rng.random() < 0.5 else [LIGHT, YELLOW, SKIN][rng.integers(3)]
        k = rng.uniform(0.55, 1.4)
        quiet = 1 - 0.75 * on_face(u, v)
        turn = math.degrees(math.atan2((v - 520) * 0.8, u)) + 90 + rng.normal(0, 24)
        dab(u, v, 38 * k, 16 * k, rng.uniform(0.3, 0.7), rng.uniform(0.16, 0.38) * quiet, colour, turn, 0.35 * quiet)
    return np.array(rows, F)


def _dents(seed, n, box, small=(1.0, 3.2), scratches=0, crumbs=0):
    """Nicks, scratches and crumbs scattered over a box."""
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = box
    rows = []
    for _ in range(n):
        r, a = small[0] + (small[1] - small[0]) * rng.random() ** 2.6, rng.uniform(0, math.pi)
        rows.append([rng.uniform(x0, x1), rng.uniform(y0, y1), math.cos(a), math.sin(a), r * rng.uniform(1, 1.9), r, r * rng.uniform(0.28, 0.55)])
    for _ in range(scratches):
        a = rng.normal(-0.6, 0.6)
        rows.append([rng.uniform(x0, x1), rng.uniform(y0, y1), math.cos(a), math.sin(a), rng.uniform(8, 24), rng.uniform(0.6, 1.0), rng.uniform(0.18, 0.42)])
    for _ in range(crumbs):
        r = rng.uniform(0.9, 1.8)
        rows.append([rng.uniform(x0, x1), rng.uniform(y0, y1), 1, 0, r * rng.uniform(1, 1.4), r, -r * rng.uniform(0.3, 0.55)])
    return np.array(rows, F)


def _presses(seed, n, box, size=(20, 48), deep=(0.5, 1.25)):
    """Where a thumb flattened the clay."""
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = box
    a, r = rng.uniform(0, math.pi, n), rng.uniform(*size, n)
    return np.stack([rng.uniform(x0, x1, n), rng.uniform(y0, y1, n), np.cos(a), np.sin(a), r * rng.uniform(1, 1.5, n), r, rng.uniform(*deep, n)], -1).astype(F)


PATCHES = _patches()
DENTS = _dents(4, 150, (-330, 170, 330, 740), scratches=44, crumbs=24)
DENTS[:, 6] *= 1 - 0.8 * on_face(DENTS[:, 0], DENTS[:, 1])
PRESSES = _presses(12, 74, (-340, 175, 340, 740))
PRESSES[:, 6] *= 1 - 0.7 * on_face(PRESSES[:, 0], PRESSES[:, 1])
nick = lambda x, y, marks: _marks(x, y, 0.42 * noise(x, y, 4.4, 37) + 0.20 * noise(x, y, 2.1, 38), marks)
press = lambda x, y, marks: _marks(x, y, 0.30 * noise(x, y, 24, 36) + 0.06 * noise(x, y, 7, 35), marks)


def handmade(x, y, seed, amount=1.0):
    """What hands leave on clay: it is never even, and it is grainy where no finger has rubbed it."""
    raw = 0.35 + 0.9 * smooth(-0.25, 0.55, noise(x, y, 66, seed + 5))
    return amount * (1.5 * noise(x, y, 74, seed) + 0.75 * noise(x, y, 31, seed + 1) + 0.24 * noise(x, y, 12, seed + 2)
                     + raw * (0.085 * noise(x, y, 5.2, seed + 3) + 0.034 * noise(x, y, 2.4, seed + 4)))


def fingerprint(x, y, cx, cy, r, turn, deep=0.075):
    a = math.radians(turn)
    u, v = (x - cx) * math.cos(a) + (y - cy) * math.sin(a), (y - cy) * math.cos(a) - (x - cx) * math.sin(a)
    q = np.hypot(u / r, v / (r * 1.35)) + 0.2 * noise(x, y, 12, 48)
    ridge = np.sin(2 * math.pi * (np.hypot(u, (v - 0.5 * r) * 0.72) + 2.2 * noise(x, y, 15, 46)) / 3.5)
    return deep * ridge * smooth(1.0, 0.55, q) * smooth(-0.5, 0.2, noise(x, y, 9, 47)) - 0.5 * smooth(1.05, 0.6, q)


def pear(pg, face):
    w, x, y = pg.window(205, 164, 695, 738)
    u = x - 450 - 1.6 * noise(np.zeros_like(y), y, 95, 7) - 0.8 * noise(x * 0.02, y, 34, 8)
    r2 = np.interp(y, _y, _r2, 0, 0).astype(F)
    on = u * u < r2
    r = np.sqrt(np.maximum(r2, 1))
    z = D * np.sqrt(np.maximum(r2 - u * u, 0))
    N = np.stack([u, -np.interp(y, _y, _slope).astype(F), z / D ** 2], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-6
    N[..., 2] = np.maximum(N[..., 2], 0.02)
    U, V = r * np.arcsin(np.clip(u / r, -1, 1)), np.interp(y, _y, _run).astype(F)  # as if painted round her, not on glass
    b = handmade(U, V, 20) + press(U, V, PRESSES) + nick(U, V, DENTS)
    b = b + fingerprint(U, V, 128, 640, 25, 24) + fingerprint(U, V, -112, 292, 22, -30) + fingerprint(U, V, -170, 560, 23, 12)
    c = np.broadcast_to(SKIN, x.shape + (3,)).astype(F).copy()
    b = b + _dabs(U, V, 0.26 * noise(U, V, 44, 31) + 0.15 * noise(U, V, 17, 32) + 0.05 * noise(U, V, 6, 33), PATCHES, c)
    c = c * (1 + 0.05 * noise(U * 0.5, V, 9, 34) + 0.03 * noise(U, V, 3.4, 39))[..., None]  # clay is never one flat ink
    fx = 450 + face['turn']
    foot = lambda s: 1 - 0.0016 * s * face['turn']  # the far side of her face is a little narrower

    ex, ey, er = FACE['eyes']
    cx, cy, crx, cry = FACE['cheeks']
    shut = lambda s: face['eyes'] in ('joy', 'shut') or (face['eyes'] == 'wink' and s > 0)
    for s in (-1, 1):
        q = np.hypot((x - fx - s * cx * foot(s)) / crx, (y - cy) / cry) + 0.05 * noise(x, y, 22, 40 + s) + 0.02 * noise(x, y, 7, 42 + s)
        c = tint(c, BLUSH, 0.62 * smooth(1.90, 0.8, q) ** 1.7)
        c = tint(c, BLUSH + (BLUSH_HI - BLUSH) * (0.5 + 0.5 * noise(0.8 * x + 0.6 * y, 0.8 * y - 0.6 * x, 30, 43))[..., None], 0.88 * smooth(1.12, 0.74, q))
        b = b + 3.6 * np.clip(1 - np.clip(q / 1.04, 0, 1) ** 3, 0, 1) + 0.55 * noise(0.8 * x + 0.6 * y, 0.8 * y - 0.6 * x, 19, 44) * smooth(1, 0.8, q)
        q = np.hypot(x - fx - s * ex * foot(s), y - ey) / er
        if shut(s):  # the eye still shows as a soft swelling
            b = b + 7.0 * np.exp(-(q / 0.95) ** 3)
        else:
            b = b + 1.1 * np.exp(-((q - 1.26) / 0.22) ** 2) - 6 * smooth(1.10, 0.96, q)
    mx, my = fx + FACE['mouth'][0], FACE['mouth'][1]
    if face['mouth'] in GROOVES:
        d, t = _path(x, y, curve([(mx + a, my + h) for a, h in GROOVES[face['mouth']]]))
        wide = 2.7 + 1.0 * np.sin(np.pi * t) + 0.35 * noise(x, y, 8, 45)
        d = np.abs(d) - wide
        b = b - 15 * smooth(0.9, -2.0, d) + 1.7 * np.exp(-((d - 4.4) / 4.0) ** 2)
        c = tint(c, lin('#37431c'), 0.90 * smooth(0.8, -0.8, d))
    else:
        rim, deep, tongue = HOLES[face['mouth']]
        d = _outline(x, y, rim + [mx, my]) - ROUND + 0.3 * noise(x, y, 9, 45)
        b = b - deep * smooth(0.6, -3.4, d) + 2.2 * np.exp(-((d - 5.0) / 4.8) ** 2)
        c = tint(c, THROAT, 0.97 * smooth(0.8, -1.6, d))
        if tongue:
            low = rim[:, 1].max() + ROUND
            wide = np.ptp(rim[:, 0]) / 2 + ROUND
            q = ((x - mx) / (wide * 0.60)) ** 2 + ((y - my - low + 1) / (low * 0.50)) ** 2
            t = np.sqrt(np.clip(1 - q, 0, 1))
            b = b + (15 * t - 2.2 * np.exp(-((x - mx) / 3.0) ** 2) * smooth(0, 0.5, t)) * smooth(-0.5, -4, d)
            c = tint(c, TONGUE, smooth(0.0, 0.22, t) * smooth(-0.8, -2.6, d))
    Z = np.where(on, z * pg.scale, EMPTY).astype(F)
    Z, N = pg.relief(Z, pg.to_page(N), b.astype(F) * pg.scale)
    pg.put(w, Z, N, c, 'clay')


def on_skin(pg, x, y, cx, cy):
    """The skin around a point as a flat plane, to press things onto it."""
    g = pg.slope(cx, cy)
    return pg.height(cx, cy) + g[0] * (x - cx) + g[1] * (y - cy), g


def dome(pg, cx, cy, rx, ry, high, sunk, colour, stuff, bump=None, keep=None, fuse=0.0, lean=1.0, over=False):
    """A ball of clay flattened onto the skin."""
    w, x, y = pg.window(cx - rx - 2, cy - ry - 2, cx + rx + 2, cy + ry + 2)
    plane, g = on_skin(pg, x, y, cx, cy)
    g = g * lean
    q2 = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
    h = high * np.sqrt(np.clip(1 - q2, 1e-5, None))
    N = np.stack([-g[0] + high ** 2 * (x - cx) / rx ** 2 / h, -g[1] + high ** 2 * (y - cy) / ry ** 2 / h, np.ones_like(h)], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    N[..., 2] = np.maximum(N[..., 2], 0.05)
    on = q2 < 1
    if keep is not None:
        on = on & keep(x, y)
    Z = np.where(on, (plane + h - sunk) * pg.scale, EMPTY).astype(F)
    N = pg.to_page(N)
    if bump is not None:
        Z, N = pg.relief(Z, N, bump(x, y).astype(F))
    pg.put(w, Z, N, colour(x, y) if callable(colour) else colour, stuff, fuse, over)


def line(pg, points, radii, colour, stuff='clay', sink=0.15):
    """A thin roll of clay pressed onto her skin."""
    c = curve(points, 8)
    r = along(len(c), *radii)
    z = np.array([pg.height(px, py) for px, py in c])
    pg.solid([roll(np.c_[c, blur(z, 2, mode='nearest') + r * (1 - 2 * sink)], r)], colour, lambda x, y: 0.5 * noise(x, y, 11, 69) + 0.12 * noise(x, y, 4, 70), stuff, fuse=1.2)


def eyes(pg, face):
    fx = 450 + face['turn']
    ex, ey, r0 = FACE['eyes']
    lx, ly = face['look']
    lid = lambda x, y: tint(np.broadcast_to(SKIN, x.shape + (3,)), DEEP, 0.30 + 0.3 * noise(x, y, 30, 67))
    iris = lambda x, y: tint(np.broadcast_to(EYE, x.shape + (3,)), EYE * 2.4, 0.5 * smooth(0.40, 1.0, ((y - ey) * 0.86 - (x - cx) * 0.5) / er))
    for s in (-1, 1):
        cx = fx + s * ex * (1 - 0.0016 * s * face['turn'])
        state = face['eyes']
        if state == 'joy' or (state == 'wink' and s > 0):  # a happy arch, rolled thin
            line(pg, [(cx - 28, ey + 10), (cx - 17, ey - 5), (cx, ey - 11), (cx + 17, ey - 5), (cx + 28, ey + 10)], (3.4, 5.8, 6.4, 5.8, 3.4), LASH, 'satin')
            continue
        if state == 'shut':
            line(pg, [(cx - 31, ey + 2), (cx - 18, ey + 12), (cx, ey + 16), (cx + 18, ey + 12), (cx + 31, ey + 2)], (3.2, 5.6, 6.2, 5.6, 3.2), LASH, 'satin')
            continue
        big = face['big'] if s > 0 else 1.0
        er = r0 * big
        dome(pg, cx, ey, er, er * 1.03, er * 0.62, 6.5, iris, 'eye', lean=0.35, over=True,
             bump=lambda x, y: 0.7 * noise(x, y, 25, 62 + s) + 0.22 * noise(x, y, 9, 65) + 0.05 * noise(x, y, 3, 66) + nick(x, y, _dents(60 + s, 5, (cx - 25, ey - 25, cx + 25, ey + 25), (0.8, 1.6))))
        gx, gy = cx + 13.5 + 7 * lx, ey + (9 if state == 'half' else -15.5 + 7 * ly)
        dome(pg, gx, gy, 9.2 * big, 9.0 * big, 5.2, 1.2, GLINT, 'porcelain', lean=0.5, over=True)
        if state in ('half', 'soft'):  # a lid with a thick edge: half way down, or only resting
            edge = lambda x: ey + (1 if state == 'half' else -11) - 8.0 * (1 - ((x - cx) / er) ** 2)
            dome(pg, cx, ey, er * 1.10, er * 1.12, er * 0.62 + 5.0, 6.5, lid, 'clay', keep=lambda x, y: y < edge(x), lean=0.45, over=True,
                 bump=lambda x, y: 0.6 * noise(x, y, 22, 68 + s) + 2.6 * np.exp(-((edge(x) - y - 4.0) / 3.4) ** 2) - 1.6 * np.exp(-((edge(x) - y - 10.5) / 2.2) ** 2))
    if face['brow'] is not None:  # brows: + is worried (inner ends up), - is firm
        up = ey - 61 if face['brow'] > 0 else ey - 55
        for s in (-1, 1):
            cx = fx + s * (ex - 2) * (1 - 0.0016 * s * face['turn'])
            p = turned([(cx - 23, up + 6), (cx - 9, up - 2), (cx + 9, up - 2), (cx + 23, up + 6)], face['brow'] * s, (cx, up))
            line(pg, p, (4.0, 7.0, 7.0, 4.0), DEEP * 0.55, 'clay', sink=0.35)


# ---------- arms, hands and legs ----------
def limb_colour(seed):
    def paint(x, y):
        c = np.broadcast_to(LIMB, x.shape + (3,)).astype(F)
        wob = 0.35 * noise(x, y, 14, seed + 6)
        c = tint(c, LIGHT, 0.40 * smooth(0.0, 0.35, noise(x, y, 60, seed) + wob * 0.5))
        c = tint(c, DEEP, 0.55 * smooth(0.05, 0.40, noise(x, y, 54, seed + 1) + wob * 0.5))
        c = tint(c, TEAL, 0.24 * smooth(0.25, 0.50, noise(x, y, 46, seed + 2) + wob * 0.5))
        return c * (1 + 0.05 * noise(x, y, 8, seed + 7) + 0.03 * noise(x, y, 3.4, seed + 8))[..., None]
    return paint


def limb_bump(seed, box, creases=()):
    """The same clay as the body; `creases` are the folds at the joints: (points, depth, half width)."""
    marks, thumbs = _dents(seed, 26, box, (0.8, 2.4), 10, 5), _presses(seed + 9, 14, box, (13, 30), (0.4, 0.95))

    def bump(x, y):
        b = handmade(x, y, seed, 0.70) + press(x, y, thumbs) + nick(x, y, marks)
        for points, deep, wide in creases:
            d, t = _path(x, y, curve(points, 8))
            fade = np.clip(np.sin(np.pi * t), 0, 1) ** 0.6  # a fold dies away at both ends
            d = np.abs(d) / (wide * np.maximum(fade, 0.12)) + 0.25 * noise(x, y, 7, seed + 11)
            b = b - deep * fade * np.exp(-d ** 2) + 0.35 * deep * fade * np.exp(-((d - 2.3) / 0.9) ** 2)
        return b
    return bump


def hand(kind, at, deg, thumb, fat=1.0):
    """The parts of a hand. `deg` is where the forearm points, `thumb` where the thumb does (0 right, 90 up)."""
    at, R = np.asarray(at, float), spin(deg)
    t = math.radians(-thumb - deg) if thumb is not None else 0.0
    side = 1.0 if math.sin(t) >= 0 else -1.0  # which side of the hand the thumb is on
    P = lambda x, y, z: at + R @ np.array([x, side * y, z]) * fat
    r = lambda *v: [q * fat for q in v]
    if kind == 'mitten':
        parts = [ball(P(3, 0, 0), np.array([45, 37, 33]) * fat, 14, R)]
        if thumb is not None:
            c, s = math.cos(t), abs(math.sin(t))
            x0 = -36 + 26 * smooth(50, 95, abs(math.degrees(t)))  # beside the wrist when it lies along the hand, further out when it stands up
            parts.append(roll([P(x0, 12, 11), P(x0 + 13 * c, 13 + 12 * s, 15), P(x0 + 27 * c, 13 + 24 * s, 14)], r(17, 18.5, 17.5), 1.6))
        return parts
    if kind == 'open':  # three fat fingers and a thumb
        parts = [ball(P(6, 0, 0), np.array([33, 33, 21]) * fat, 12, R)]
        for a, long, w in ((-37, 55, 14.0), (-3, 63, 15.0), (31, 56, 14.0)):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            parts.append(roll([P(6 + 14 * c, 17 * s - 1, 3), P(6 + 38 * c, 40 * s - 1, 6), P(6 + long * c, (long + 1) * s - 1, 5)], r(w, w, w - 1.2), 2.2))
        parts.append(roll([P(-14, 16, 6), P(-6, 34, 9), P(5, 50, 9)], r(14, 14.5, 13), 2.2))
        return parts
    if kind == 'point':  # one finger out, the others folded, the thumb over them
        return [ball(P(2, 0, 0), np.array([33, 31, 27]) * fat, 12, R), roll([P(18, 13, 6), P(46, 16, 10), P(70, 17, 10)], r(13.5, 12.8, 11.5), 2.2),
                roll([P(14, -4, 20), P(29, -4, 14)], r(12.5, 12), 1.6), roll([P(10, -21, 16), P(23, -21, 11)], r(11.5, 11), 1.6),
                roll([P(-16, 18, 18), P(-2, 13, 29), P(13, 6, 31)], r(12.5, 12.5, 11.5), 1.6)]
    raise ValueError(kind)


def grip(pg, at, stick, seed=84, fat=1.0, n=3):
    """Fingers closed round a stick that crosses the hand; `stick` is its direction in degrees, `at` a point on it."""
    a = math.radians(stick)
    s, w = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
    at = np.asarray(at, float)
    P = lambda i, across, z: at + s * i * 21.5 * fat + w * across * fat + [0, 0, z * fat]
    for i in np.arange(n) - (n - 1) / 2:
        c = curve([P(i, 27, -12), P(i, 23, 8), P(i, 4, 17), P(i, -15, 9), P(i, -21, -5)], 5)
        box = (at[0] - 40, at[1] - 40, at[0] + 40, at[1] + 40)
        pg.solid([roll(c, along(len(c), 12.5, 13, 12.5, 11) * fat)], limb_colour(seed), limb_bump(seed + int(i * 3), box))


def arm(pg, points, thumb, lift=0.70, rest=22.0, fat=1.0, seed=80, fuse=1.4, turn=None, behind=False, raise_hand=0.0, z=None, kind='mitten'):
    """From the shoulder to the hand. Over the body it lies on the skin; past it, at height `rest`."""
    c = curve(points, 7)
    n = len(c)
    r = (along(n, 38, 34.5, 31, 29) if behind or z is not None else along(n, 34, 36.5, 33, 30)) * fat
    t = np.linspace(0, 1, n)
    if z is not None:
        z = along(n, *z)
    elif behind:
        z = -20 + 40 * smooth(0, 1, t)
    else:
        skin = np.array([pg.height(px, py, -1) for px, py in c])
        over = np.where(skin > 0, skin + r * np.interp(t, [0, 0.2, 0.5, 1], [-1.75, -0.6, lift, lift]), rest)
        z = blur(np.maximum(over, rest * 0.6), n / 9, mode='nearest')
    p3 = np.c_[c, z]
    d = p3[-1] - p3[-6]
    deg = math.degrees(math.atan2(d[1], d[0])) if turn is None else turn
    at = p3[-1] + [0, 0, 2 + raise_hand]
    box = (c[:, 0].min() - 60, c[:, 1].min() - 60, c[:, 0].max() + 60, c[:, 1].max() + 60)
    e = np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))])
    f = np.array([-e[1], e[0]])
    wrist = at[:2] - e * 34 * fat
    folds = [([wrist - f * 24 * fat, wrist - e * 4, wrist + f * 6 * fat], 1.0, 1.7), ([wrist - e * 9 - f * 4 * fat, wrist - e * 11 + f * 12 * fat, wrist - e * 8 + f * 25 * fat], 0.8, 1.5)]
    pg.solid([roll(p3, r)] + hand(kind, at, deg, thumb, fat), limb_colour(seed), limb_bump(seed, box, folds), fuse=fuse)
    return at


def leg(pg, s, hip=(0, 0), foot=(0, 0), out=9, floor=833.0, seed=90, kick=0.0):
    x0, y0 = 450 + s * 76 + hip[0], 690 + hip[1]
    x1, y1 = 450 + s * 76 + foot[0], 800 + foot[1]
    parts = [roll([(x0, y0, -14), (x1, y1 - 10, -6)], [47, 45]), ball((x1 + s * out, y1 + 4, 14), (53, 31, 58), 3.5, spin(kick))]
    t = lambda q: turned(q, kick, (x1, y1))
    folds = [(t([(x1 + s * 44, y1 - 24), (x1 + s * 14, y1 - 30), (x1 - s * 20, y1 - 25)]), 2.0, 2.2), (t([(x1 - s * 6, y1 - 40), (x1 - s * 24, y1 - 43), (x1 - s * 40, y1 - 38)]), 1.0, 1.8)]
    pg.solid(parts, limb_colour(seed + s), limb_bump(seed + s, (x1 - 70, y0, x1 + 70, y1 + 40), folds), floor=floor)


# ---------- leaf and stem ----------
def stem(pg, tip=(500, 92)):
    p = curve([(466, 196, 8), (469, 156, 12), (479, 122, 16), (tip[0], tip[1], 20)], 8)
    marks = _dents(71, 16, (440, 70, 530, 200), (0.8, 1.8), 6)

    def paint(x, y):
        c = np.broadcast_to(STEM, x.shape + (3,)).astype(F)
        s = x + (y - 190) * 0.28
        c = tint(c, STEM_HI, 0.6 * smooth(-0.1, 0.6, noise(s * 3.2, y, 30, 72)))
        return tint(c, STEM * 0.62, 0.55 * smooth(0.1, 0.7, noise(s * 3.0, y, 26, 73)))

    pg.solid([roll(p, along(len(p), 24, 18.5, 17, 20))], paint,
             lambda x, y: 0.7 * noise((x + (y - 190) * 0.28) * 2.6, y, 34, 74) + 0.35 * noise(x, y, 9, 75) + nick(x, y, marks), fuse=3)
    top = turned([(tip[0] + 17.5 * math.cos(a), tip[1] - 11 + 9.5 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)], 32, tip)
    pg.cut(top, 39, lambda x, y: tint(np.broadcast_to(STEM_HI, x.shape + (3,)), STEM, 0.5 + 0.5 * noise(x, y, 8, 76)), edge=5, thick=3.2, tilt=(0.1, -0.5), bump=lambda x, y: 0.5 * noise(x, y, 7, 77))


def leaf(pg, sway=0.0, z=0.0):
    """A thick leaf pressed out of clay: a midrib, pinched side veins with plump clay between them, a nibbled edge."""
    n, m = 260, 150
    t, s = np.linspace(0, 1, n), np.linspace(-1, 1, m)
    rib = curve([(450, 160, 92), (414, 146, 110), (370, 146, 118), (320, 172, 108), (270, 220, 92)], 60)
    rib = turned(rib, sway, (462, 170))
    k = np.linspace(0, 1, len(rib))
    rib = np.stack([np.interp(t, k, rib[:, i]) for i in range(3)], -1)
    d = np.gradient(rib[:, :2], axis=0)
    across = np.c_[-d[:, 1], d[:, 0]] / (np.hypot(*d.T)[:, None] + 1e-9)
    if across[n // 2, 1] > 0:
        across = -across  # s > 0 is the upper half
    T, Sx = np.meshgrid(t, s, indexing='ij')
    a = np.abs(Sx)
    veins = 5.6
    phase = T * veins * (1 + 0.12 * T) - a * 1.25 + 0.15 * np.sign(Sx)
    saw = phase - np.floor(phase)
    rimsaw = (T * veins * (1 + 0.12 * T) - 1.25 + 0.15 * np.sign(Sx)) % 1
    nibble = 1 + 0.055 * (1 - 2 * np.abs(rimsaw - 0.5)) + 0.014 * np.sin(T * 57 + Sx * 2)
    half = np.where(Sx > 0, 58 * np.sin(np.pi * T ** 0.80) ** 0.70, 49 * np.sin(np.pi * T ** 0.90) ** 0.80) * nibble
    half = np.where(T > 0.8, np.maximum(half, 26 * np.sqrt(np.clip(1 - ((T - 0.885) / 0.115) ** 2, 0, 1)) * smooth(0.77, 0.86, T)), half)
    half = np.maximum(half, 0.6)
    groove = np.exp(-((np.minimum(saw, 1 - saw)) / 0.085) ** 2) * smooth(0.04, 0.2, a) * smooth(1.02, 0.82, a)
    midrib = np.exp(-(a * half / 4.2) ** 2)
    plump = np.sin(np.pi * saw) ** 0.8 * smooth(0.0, 0.25, a) * smooth(1.0, 0.7, a) * np.sin(np.pi * np.clip(T, 0, 1)) ** 0.5
    edge = np.sqrt(np.clip(1 - np.clip((a - 0.86) / 0.14, 0, 1) ** 2, 0, 1))
    x = rib[:, None, 0] + across[:, None, 0] * Sx * half
    y = rib[:, None, 1] + across[:, None, 1] * Sx * half
    fold = -0.20 * a * half - 0.0035 * (a * half) ** 2 + 0.05 * Sx * half
    lower = z
    high = rib[:, None, 2] + fold + 6.5 * plump - 4.6 * groove - 5.5 * midrib + 9.0 * edge
    high = high + 2.4 * noise(x, y, 38, 86) + 1.1 * noise(x, y, 15, 87) + 0.3 * noise(x, y, 6, 88)
    P = np.stack([x, y, high + lower], -1)
    N, tri = sheet(P)
    N = np.where(N[..., 2:3] < 0, -N, N)
    c = np.broadcast_to(LEAF, x.shape + (3,)).astype(F)
    c = tint(c, LEAF_LO, 0.75 * smooth(-0.1, 0.6, noise(x, y, 34, 81)))
    c = tint(c, LEAF_HI, 0.62 * smooth(0.0, 0.6, noise(x * 0.8, y * 1.3, 30, 82)) + 0.16 * plump)
    c = tint(c, TEAL * 0.8, 0.4 * smooth(0.2, 0.7, noise(x, y, 28, 83)))
    c = tint(c, LEAF_LO * 0.8, 0.6 * np.maximum(groove, midrib))
    c = tint(c, LEAF_HI, 0.30 * smooth(0.90, 1.0, a))
    pg.mesh(P, N, c, tri)


# ---------- things she holds ----------
CORAL, CORAL_IN, WOOD, WOOD_HI, CREAM = lin('#ee7560'), lin('#cf5747'), lin('#83503a'), lin('#a56a4c'), lin('#fbe9cb')
BLUE, NAVY, SKY, GOLD, LILAC, SUN = lin('#5b93d6'), lin('#33619f'), lin('#86b8ec'), lin('#dda743'), lin('#b9a0e6'), lin('#f4c44e')
KNIT, WOOL, MOSS, INK = lin('#3c8f73'), lin('#fbefd8'), lin('#6aa84a'), lin('#4a3226')
flat = lambda colour, seed, spread=0.12, size=26: (lambda x, y: np.clip(np.broadcast_to(colour, x.shape + (3,)) * (1 + spread * noise(x, y, size, seed))[..., None], 0, 1))
rough = lambda seed, amount=1.0: (lambda x, y: amount * (0.8 * noise(x, y, 40, seed) + 0.32 * noise(x, y, 14, seed + 1) + 0.05 * noise(x, y, 3.6, seed + 2)))


def worked(seed, box, amount=1.0, marks=None):
    """The surface of a made thing: pressed, nicked and scratched like the rest."""
    w, h = box[2] - box[0], box[3] - box[1]
    n = marks if marks is not None else max(3, int(w * h / 2600))
    nicks, thumbs = _dents(seed, n, box, (0.7, 2.0), n // 2, n // 5), _presses(seed + 1, max(2, int(w * h / 1500)), box, (12, 34), (0.35, 0.9))
    return lambda x, y: amount * (handmade(x, y, seed, 0.75) + press(x, y, thumbs)) + nick(x, y, nicks)


def slab(cx, cy, w, h, r, deg=0):
    q = []
    for sx, sy, a in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        t = np.radians(np.linspace(a, a + 90, 10))
        q += list(np.c_[cx + sx * (w / 2 - r) + r * np.cos(t), cy + sy * (h / 2 - r) + r * np.sin(t)])
    return turned(q, deg, (cx, cy))


def disc(cx, cy, r, n=90):
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.c_[cx + r * np.cos(a), cy + r * np.sin(a)]


def heart(pg, cx, cy, r, deg, seed):
    t = np.linspace(0, 2 * math.pi, 90, endpoint=False)
    q = np.c_[cx + r * 1.02 * np.sin(t) ** 3, cy - r / 16 * (13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))]
    pg.cut(turned(q, deg, (cx, cy)), 0, flat(LILAC, seed), edge=r * 0.62, thick=r * 0.50, soften=r * 0.085, bump=worked(seed, (cx - r, cy - r, cx + r, cy + r), 0.55, 3), stuff='satin')


def dash(pg, points, radii, colour, seed=0, z=0):
    c = curve(points, 8)
    pg.solid([roll(np.c_[c, np.full(len(c), float(z))], along(len(c), *radii))], flat(colour, seed), rough(seed, 0.4), 'satin')


def zed(pg, cx, cy, r, deg, seed):
    p = turned([(cx - r, cy - r), (cx + r, cy - r), (cx - r, cy + r), (cx + r, cy + r)], deg, (cx, cy))
    pg.solid([roll(np.c_[p, np.zeros(4)], np.full(4, r * 0.25))], flat(MOSS, seed), rough(seed, 0.4), 'satin')


def bubble(pg, cx, cy, deg):
    """The doubtful message: a speech bubble with its lines of text."""
    body = slab(cx, cy, 148, 104, 27)
    k = np.argmin(np.hypot(body[:, 0] - (cx - 47), body[:, 1] - (cy + 52)))
    tail = np.array([(cx - 8, cy + 52), (cx - 22, cy + 62), (cx - 42, cy + 74), (cx - 60, cy + 81), (cx - 52, cy + 67), (cx - 46, cy + 52)])
    q = turned(np.vstack([body[:k], tail, body[k + 1:]]), deg, (cx, cy))  # the tail goes in where the lower left corner begins
    pg.cut(q, 0, flat(CORAL, 141), edge=15, thick=13, soften=1.2, bump=worked(141, (cx - 90, cy - 70, cx + 90, cy + 90)), stuff='satin')
    for dy, w in ((-22, 44), (0, 44), (22, 22)):
        p = turned([(cx - 44, cy + dy), (cx - 44 + 2 * w, cy + dy)], deg, (cx, cy))
        pg.solid([roll(np.c_[p, [13, 13]], [6.6, 6.6])], CREAM, rough(143, 0.3), 'satin')


def magnifier(pg, cx, cy, R, deg, z):
    a = math.radians(deg)
    ux, uy = -math.sin(a), math.cos(a)  # along the handle
    at = lambda s: (cx + ux * s, cy + uy * s)
    grain = lambda x, y: 0.7 * noise((x * ux + y * uy) * 0.25, (x * uy - y * ux), 7, 151) + 0.5 * noise(x, y, 30, 152)
    wood = lambda x, y: tint(np.broadcast_to(WOOD, x.shape + (3,)), WOOD_HI, 0.5 + 0.5 * noise((x * ux + y * uy) * 0.25, (x * uy - y * ux), 9, 153))
    pg.solid([roll([(*at(R + 40), z - 4), (*at(R + 92), z - 8), (*at(R + 150), z - 12)], [12.5, 15.5, 17.5])], wood, grain, 'satin')
    pg.solid([roll([(*at(R + 9), z - 3), (*at(R + 36), z - 4)], [11.5, 12.5])], GOLD, None, 'metal')
    pg.tube(np.c_[disc(cx, cy, R), np.full(90, float(z))], 11.5, WOOD, 'satin', grain, closed=True, sides=26)
    pg.tube(np.c_[disc(cx, cy, R - 10.5), np.full(90, z + 3.0)], 2.6, GOLD, 'metal', closed=True, sides=12)
    centre, s = pg.on_page([(cx, cy)])[0], pg.scale
    pg.after.append(lambda page, light, alpha: glass(page, light, alpha, centre, (R - 10) * s, z * s, 1.22))


def glass(pg, light, alpha, c, R, z, power):
    """A lens: what is behind it grows, its rim darkens and the softbox shows in it."""
    from scipy import ndimage as nd
    k = pg.k
    lo, hi = np.clip(((c - R) * k).astype(int) - 2, 0, pg.S - 2), np.clip(((c + R) * k).astype(int) + 3, 2, pg.S)
    w = (slice(lo[1], hi[1]), slice(lo[0], hi[0]))
    X, Y = np.meshgrid((np.arange(lo[0], hi[0]) + 0.5) / k - c[0], (np.arange(lo[1], hi[1]) + 0.5) / k - c[1])
    q = np.hypot(X, Y) / R
    inside = (q < 1) & (pg.Z[w] < z)
    m = 1 / (1 + (power - 1) * (1 - 0.35 * q ** 2))
    src = [(Y * m + c[1]) * k - 0.5, (X * m + c[0]) * k - 0.5]
    big = np.stack([nd.map_coordinates(light[..., i], src, order=1, mode='nearest') for i in range(3)], -1)
    a = nd.map_coordinates(alpha, src, order=1, mode='nearest')
    big = big * (1 - 0.30 * smooth(0.72, 1.0, q))[..., None]
    clear = 0.30 + 0.16 * smooth(0.7, 1.0, q)  # where there is only air behind, a breath of glass
    big = big + (np.array([0.86, 0.93, 0.90]) * (clear * (1 - a))[..., None])
    a = a + clear * (1 - a)
    shine = 0.34 * smooth(0.60, 0.66, q) * smooth(0.90, 0.82, q) * smooth(0.55, 0.80, (X * 0.66 - Y * 0.75) / (np.hypot(X, Y) + 1e-6))
    shine = shine + 0.16 * smooth(0.66, 0.70, q) * smooth(0.86, 0.80, q) * smooth(0.90, 0.97, (Y * 0.75 - X * 0.66) / (np.hypot(X, Y) + 1e-6))
    veil = 0.05 * smooth(0.25, -0.75, (Y * 0.75 - X * 0.66) / R)
    big = big + (shine + veil)[..., None] * (a + 0.4)[..., None]
    light[w] = np.where(inside[..., None], big, light[w])
    alpha[w] = np.where(inside, np.clip(a + shine, 0, 1), alpha[w])
    return light, alpha


def phone(pg, cx, cy, deg, z):
    T = lambda q: turned(q, deg, (cx, cy))
    t = (0.10, 0.02)
    pg.tube([(*T([(cx + 24, cy - 78)])[0], z + 6), (*T([(cx + 24, cy - 122)])[0], z + 6)], [8.5, 7], NAVY, 'satin')
    pg.cut(slab(cx, cy, 92, 184, 27, deg), z, flat(BLUE, 161), edge=20, thick=25, tilt=t, soften=1.4, bump=worked(161, (cx - 70, cy - 110, cx + 70, cy + 110), 0.8), stuff='satin')
    pg.cut(slab(*T([(cx, cy - 40)])[0], 64, 62, 13, deg), z + 21, flat(NAVY, 163), edge=6, thick=5, tilt=t, bump=rough(163, 0.4), stuff='satin')
    pg.cut(slab(*T([(cx, cy - 40)])[0], 50, 48, 9, deg), z + 25.5, flat(SKY, 164), edge=3, thick=1.5, tilt=t, stuff='porcelain')
    for i in range(9):
        q = T([(cx - 19 + 19 * (i % 3), cy + 14 + 21 * (i // 3))])[0]
        pg.solid([ball((*q, z + 24 + t[0] * (q[0] - cx)), (6.8, 6.2, 4.6))], CREAM, None, 'satin')


def watch(pg, cx, cy, R, z):
    """An old pocket watch: gold case, cream face, a softbox in its glass."""
    pg.tube(np.c_[disc(cx, cy - R - 33, 14.5, 40), np.full(40, z + 6.0)], 4.4, GOLD, 'metal', closed=True, sides=14)
    pg.solid([roll([(cx, cy - R - 20, z + 6), (cx, cy - R - 4, z + 6)], [9.5, 8])], GOLD, None, 'metal')
    pg.cut(disc(cx, cy, R), z - 2, flat(GOLD, 171, 0.05), edge=17, thick=19, soften=0.7, stuff='metal', bump=rough(171, 0.25))
    w, x, y = pg.window(cx - R, cy - R, cx + R, cy + R)
    d = np.hypot(x - cx, y - cy)
    dial = R - 15
    c = tint(np.broadcast_to(CREAM, x.shape + (3,)), CREAM * 0.80, smooth(dial * 0.55, dial, d))
    a = np.arctan2(x - cx, cy - y)
    for i in range(60):
        t = i * math.pi / 30
        off = np.abs((x - cx) * math.cos(t) + (y - cy) * math.sin(t))
        ahead = (x - cx) * math.sin(t) - (y - cy) * math.cos(t)
        long, wide = (11, 1.7) if i % 5 == 0 else (4, 0.55)
        c = tint(c, INK, 0.9 * smooth(wide + 0.4, wide - 0.4, off) * smooth(dial - 5 - long - 0.5, dial - 5 - long + 0.5, ahead) * smooth(dial - 4.5, dial - 5.5, ahead))
    Z = np.where(d < dial, (z + 13) * pg.scale, EMPTY).astype(F)
    N = np.zeros(x.shape + (3,), F)
    N[..., 2] = 1
    pg.put(w, Z, N, c, 'satin', over=True)
    for long, deg, r in ((dial * 0.74, 12, 2.0), (dial * 0.50, 306, 2.7)):
        t = math.radians(deg)
        tip = (cx + long * math.sin(t), cy - long * math.cos(t))
        tail = (cx - 8 * math.sin(t), cy + 8 * math.cos(t))
        pg.tube([(*tail, z + 16), (*tip, z + 16)], [r, r * 0.6], INK, 'satin', sides=10)
    pg.solid([ball((cx, cy, z + 16.5), (4.4, 4.4, 3.4))], GOLD, None, 'metal')
    centre, s = pg.on_page([(cx, cy)])[0], pg.scale

    def shine(page, light, alpha):
        X, Y = np.meshgrid((np.arange(w[1].start, w[1].stop) + 0.5) / page.k - centre[0], (np.arange(w[0].start, w[0].stop) + 0.5) / page.k - centre[1])
        q = np.hypot(X, Y) / (dial * s)
        g = 0.30 * smooth(0.98, 0.90, q) * smooth(0.10, 0.22, (X * 0.60 - Y * 0.80) / (dial * s) - 0.30 * ((X * 0.80 + Y * 0.60) / (dial * s)) ** 2 - 0.25)
        g = g * (page.Z[w] < (z + 24) * s)
        light[w] = light[w] + (np.array([1.0, 0.98, 0.94]) - light[w]) * g[..., None]
        return light, alpha
    pg.after.append(shine)


def umbrella(pg, hand, apex, W, foot=78):
    """hand and apex are (x, y, z). Drawn as cloth over eight ribs, so it hangs and turns like one."""
    hand, apex = np.array(hand, float), np.array(apex, float)
    A = apex - hand
    A /= np.linalg.norm(A)
    Ux = np.cross(A, [0, 0, 1.0])
    Ux /= np.linalg.norm(Ux)
    Uy = np.cross(A, Ux)
    n, H, bend = 8, W * 0.50, 1.32

    def cloth(phi, t, out=0.0):
        seg = np.abs(np.sin(phi * n / 2))
        rho = (W + out) * np.sin(t * bend) / math.sin(bend) * (1 - 0.085 * seg * t ** 1.5)
        h = -H * (1 - np.cos(t * bend)) / (1 - math.cos(bend)) + 0.085 * W * seg * t ** 3 + out
        return apex + rho[..., None] * (np.cos(phi)[..., None] * Ux + np.sin(phi)[..., None] * Uy) + h[..., None] * A

    phi, t = np.meshgrid(np.linspace(0, 2 * math.pi, 8 * 24 + 1), np.linspace(0.004, 1, 60), indexing='ij')
    for out, colour, seed in ((2.4, CORAL, 181), (-2.4, CORAL_IN, 184)):
        P = cloth(phi, t, out)
        N, T = sheet(P, closed_u=True)
        shade = 1 + 0.09 * noise(P[..., 0], P[..., 1], 60, seed) + 0.05 * noise(P[..., 0], P[..., 1], 16, seed + 1) + (0.05 * np.cos(np.floor(phi / (math.pi / 4)) * 2.4) if out > 0 else 0)
        pg.mesh(P, N, np.clip(colour * shade[..., None], 0, 1), T, 'clay', worked(seed, (apex[0] - W, apex[1] - 30, apex[0] + W, apex[1] + W * 0.8), 1.15) if out > 0 else rough(seed, 1.2))
    ring = np.linspace(0, 2 * math.pi, 8 * 14, endpoint=False)
    pg.tube(cloth(ring, np.ones_like(ring)), 5.4, CORAL, 'clay', rough(188, 0.5), closed=True, sides=16)
    for i in range(n):
        a = i * 2 * math.pi / n
        s = np.linspace(0.03, 1.0, 30)
        pg.tube(cloth(np.full(30, a), s, 4.4), along(30, 4.6, 6.2, 5.6), CORAL * 0.95, 'clay', rough(189, 0.5), sides=16)  # over the cloth
        pg.tube(cloth(np.full(30, a), s * 0.965, -4.6), along(30, 3.4, 3.8, 3.2), CORAL_IN * 1.12, 'satin', sides=12)  # and under it
        pg.solid([ball(cloth(np.array(a), np.array(1.0), 3.0), 8.4)], CORAL, None, 'satin')
    pg.tube([apex - A * 4, apex + A * 26], [9.5, 6.0], CORAL_IN, 'satin')
    end = hand - A * foot
    side = np.array([A[1], -A[0], 0]) * -1
    hook = curve([end + A * 30, end, end - A * 20 + side * 9, end - A * 25 + side * 30, end - A * 8 + side * 45], 8)
    pg.tube(np.vstack([[apex - A * 8], hook]), 8.6, CORAL_IN, 'satin', rough(187, 0.4), sides=20)


def nightcap(pg):
    """Knitted, stitch by stitch, with a fleece band and a pompon."""
    axis = curve([(451, 236, 0), (456, 162, 10), (486, 112, 18), (540, 96, 26), (590, 126, 34)], 26)
    n = len(axis)
    d = np.gradient(axis, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    W = np.cross(d, [0, 0, 1.0])
    W /= np.linalg.norm(W, axis=1, keepdims=True)
    B = np.cross(W, d)
    r = along(n, 140, 108, 77, 45, 18)
    th = np.linspace(0, 2 * math.pi, 121)
    out = W[:, None] * np.cos(th)[None, :, None] + B[:, None] * np.sin(th)[None, :, None] * 0.86
    P = axis[:, None] + out * r[:, None, None]
    N, T = sheet(P)
    N = np.where((N * out).sum(-1, keepdims=True) < 0, -N, N)
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(axis, axis=0), axis=1))]
    uv = np.stack([np.broadcast_to(th[None] / (2 * math.pi), P.shape[:2]), np.broadcast_to(length[:, None], P.shape[:2]), np.zeros(P.shape[:2])], -1)

    def stitches(u, v, x, y):
        col = u * 46
        c = np.abs(col - np.floor(col) - 0.5)
        row = v / 8.6 + c * 1.25
        row = row - np.floor(row)
        strand = np.sqrt(np.clip(1 - ((c - 0.25) / 0.25) ** 2, 0, 1)) * (0.45 + 0.55 * np.sin(np.pi * row) ** 0.6)
        colour = tint(np.broadcast_to(KNIT, x.shape + (3,)) * 0.62, KNIT * 1.08, smooth(0.1, 0.85, strand))
        return colour, 2.3 * strand + 1.5 * noise(x, y, 44, 191)
    pg.mesh(P, N, uv, T, 'dry', skin=stitches)
    fleece = lambda seed, k=1.0: (lambda x, y: k * (2.6 * np.abs(noise(x, y, 10, seed)) ** 0.8 + 1.5 * np.abs(noise(x, y, 5.4, seed + 1)) ** 0.8 + 0.3 * noise(x, y, 2.6, seed + 2)))
    a = np.linspace(0, 2 * math.pi, 80, endpoint=False)
    band = np.c_[451 + 130 * np.cos(a), 222 + 20 * np.sin(a), 112 * np.sin(a)]
    pg.tube(band, 20, WOOL, 'dry', fleece(193), closed=True, sides=30)
    pg.solid([ball((598, 143, 40), 27)], WOOL, fleece(196, 1.35), 'dry')


def confetti(pg):
    rng = np.random.default_rng(17)
    inks = [SUN, MOSS, CORAL, LILAC, SKY, KNIT]
    spots = []
    near = [(0, 0)] + [(q * math.cos(a), q * math.sin(a)) for q in (16, 32) for a in np.linspace(0, 6.28, 9)]
    clear = lambda x, y: all(pg.height(x + i, y + j, EMPTY) < EMPTY / 2 for i, j in near)
    for i in range(400):
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(300, 430)
        x, y = 450 + r * math.cos(a), 430 + r * 0.98 * math.sin(a)
        if 28 < x < 872 and 28 < y < 850 and all(math.hypot(x - p, y - q) > 62 for p, q in spots) and clear(x, y):
            spots.append((x, y))
    for i, (x, y) in enumerate(spots[:44]):
        c, deg, k = inks[i % 6], rng.uniform(0, 360), rng.uniform(0.85, 1.25)
        kind = i % 4
        if kind == 0:
            pg.solid([ball((x, y, 0), (8.5 * k, 8.5 * k, 6.5 * k))], c, None, 'satin')
        elif kind == 1:
            pg.cut(slab(x, y, 25 * k, 14 * k, 4, deg), 0, c, edge=5, thick=5, tilt=(rng.uniform(-.4, .4), rng.uniform(-.4, .4)), stuff='satin')
        elif kind == 2:
            a = np.linspace(0, 2 * math.pi, 10, endpoint=False) + math.radians(deg)
            q = np.c_[np.cos(a), np.sin(a)] * np.where(np.arange(10) % 2, 6.6, 14.5)[:, None] * k + [x, y]
            pg.cut(q, 0, c, edge=6, thick=6.5, soften=0.8, stuff='satin')
        else:
            p = turned([(x - 17 * k, y + 3), (x - 9 * k, y - 7 * k), (x, y + 2), (x + 9 * k, y + 8 * k), (x + 17 * k, y - 3)], deg, (x, y))
            p3 = curve(np.c_[p, [0, 5, 0, -5, 0]], 7)
            pg.tube(p3, along(len(p3), 2.6, 4.4, 2.6), c, 'satin', sides=14)


# ---------- moods ----------
LOOK = dict(turn=0, look=(0, 0), eyes='open', mouth='smile', brow=None, big=1.0)
rest_left = lambda pg: arm(pg, [(262, 474), (206, 508), (147, 553)], 168, behind=True)
rest_right = lambda pg: arm(pg, [(638, 474), (694, 508), (753, 553)], 12, seed=84, behind=True)


def legs(pg):
    leg(pg, -1), leg(pg, 1)


def head(pg, face, sway=0.0):
    pear(pg, face), eyes(pg, face), stem(pg), leaf(pg, sway)


def calm(pg, face):
    legs(pg), head(pg, face), rest_left(pg), rest_right(pg)


def hello(pg, face):
    legs(pg)
    pg.M = pg.placed(deg=-2.5)
    head(pg, face, -2), rest_left(pg)
    arm(pg, [(636, 480), (716, 452), (744, 366)], 150, behind=True, seed=84, kind='open')


def listening(pg, face):
    legs(pg)
    pg.M = pg.placed(deg=5)
    head(pg, face, 3)
    arm(pg, [(238, 474), (228, 566), (300, 612), (424, 590)], 82, turn=-24)
    arm(pg, [(662, 474), (672, 566), (600, 610), (482, 582)], 98, seed=84, turn=204, raise_hand=8)
    pg.M = np.eye(3)
    for deg, a, b in ((-62, 52, 108), (-30, 62, 124), (2, 58, 110)):
        t = math.radians(deg)
        dash(pg, [(672 + r * math.cos(t) + q * math.sin(t), 262 + r * math.sin(t) - q * math.cos(t)) for r, q in ((a, 0), ((a + b) / 2, 6), (b, 0))], (6, 9, 6.5), MOSS, 131)


def thinking(pg, face):
    legs(pg)
    pg.M = pg.placed(deg=-3)
    head(pg, face, -3)
    magnifier(pg, 556, 398, 78, -20, 205)
    arm(pg, [(262, 484), (166, 540), (226, 610)], None, behind=True)
    arm(pg, [(628, 488), (704, 552), (690, 606), (608, 548)], None, seed=84, z=(-24, 26, 110, 176), turn=215)
    grip(pg, (603, 527, 198), 70)


def worried(pg, face):
    legs(pg)
    pg.M = pg.placed(deg=-4)
    head(pg, face, -4)
    arm(pg, [(258, 478), (204, 540), (182, 622)], -58, behind=True)
    arm(pg, [(634, 484), (708, 484), (762, 440)], 122, behind=True, seed=84, kind='point')
    pg.M = np.eye(3)
    bubble(pg, 756, 268, 7)


def protective(pg, face):
    home = pg.placed(dx=-18, scale=0.80, about=(450, 833))
    umbrella(pg, (642, 510, 62), (452, 74, -46), 318)
    pg.M = home
    legs(pg), head(pg, face)
    arm(pg, [(262, 484), (166, 540), (226, 610)], 52, behind=True)
    at = np.linalg.inv(home) @ [642, 510, 1]
    arm(pg, [(632, 492), (706, 548), (740, 520), (at[0] + 4, at[1] + 6)], None, seed=84, z=(-20, 14, 34, 44), turn=-110)
    grip(pg, (at[0], at[1], 78), 66)


def calling(pg, face):
    legs(pg)
    rest_left(pg)
    pg.M = pg.placed(deg=3)
    head(pg, face, 2)
    phone(pg, 680, 372, 13, 92)
    arm(pg, [(634, 494), (722, 520), (708, 434)], 150, seed=84, rest=34, behind=True)
    pg.solid([roll(curve([(752, 446, 84), (747, 420, 116), (728, 406, 130), (704, 405, 131)], 6), along(19, 18, 16.5, 14.5))], limb_colour(84), limb_bump(84, (680, 380, 760, 450)))
    pg.M = np.eye(3)
    for r in (34, 66, 98):
        a = np.radians(np.linspace(-34, 34, 7) - 30)
        dash(pg, np.c_[770 + r * np.cos(a), 236 + r * np.sin(a)], (5, 8, 5), SKY, 133)


def waiting(pg, face):
    for i, h in enumerate(((138, 340, 40, -14), (232, 190, 26, 12), (706, 214, 40, 13), (790, 356, 25, -9), (112, 470, 22, 12), (636, 96, 21, -10))):
        heart(pg, *h, 201 + i)
    legs(pg), head(pg, face)
    watch(pg, 450, 606, 74, 196)
    arm(pg, [(238, 476), (226, 572), (276, 626), (356, 626)], 50, raise_hand=14)
    arm(pg, [(662, 476), (674, 572), (624, 626), (544, 626)], 130, seed=84, raise_hand=14)


def happy(pg, face):
    pg.M = pg.placed(dy=-34, deg=-4, scale=0.90, about=(450, 460))
    leg(pg, -1, (6, 0), (-52, -14), out=-8, floor=1e9, kick=26)
    leg(pg, 1, (-2, 0), (58, -34), out=12, floor=1e9, kick=-34)
    head(pg, face, -6)
    arm(pg, [(264, 482), (176, 440), (152, 346)], 20, behind=True, kind='open')
    arm(pg, [(636, 482), (724, 440), (748, 346)], 160, behind=True, seed=84, kind='open')
    pg.M = np.eye(3)
    confetti(pg)


def sleeping(pg, face):
    legs(pg)
    pg.M = pg.placed(deg=4)
    pear(pg, face), eyes(pg, face), leaf(pg, -4, -95), nightcap(pg)
    arm(pg, [(238, 480), (226, 574), (296, 626), (420, 618)], None)
    arm(pg, [(662, 480), (674, 574), (604, 626), (492, 602)], 118, seed=84, raise_hand=10)
    pg.M = np.eye(3)
    for i, z in enumerate(((700, 232, 19, -10), (764, 158, 26, 6), (836, 74, 33, -7))):
        zed(pg, *z, 211 + i)


MOODS = dict(
    calm=(calm, {}),
    hello=(hello, dict(mouth='grin', look=(0.2, 0))),
    listening=(listening, dict(turn=16, look=(0.6, -0.35))),
    thinking=(thinking, dict(mouth='small', brow=7, look=(0.35, 0.05))),
    worried=(worried, dict(turn=14, mouth='frown', brow=17, look=(0.8, -0.5))),
    protective=(protective, dict(mouth='firm', brow=-13, look=(0.1, 0.05))),
    calling=(calling, dict(turn=5, look=(0.35, 0))),
    waiting=(waiting, dict(look=(-0.5, 0.9), brow=9, mouth='small')),
    happy=(happy, dict(mouth='grin')),
    sleeping=(sleeping, dict(eyes='shut', mouth='sleepy')))


# The frames that bring a pose to life, with the names the app already uses: peri_<mood>_<frame>.
FRAMES = dict(
    blinkhalf=dict(eyes='half'), blink=dict(eyes='shut'), wink=dict(eyes='wink'), joy=dict(eyes='joy'),
    talk=dict(mouth='talk'), talkwide=dict(mouth='talkwide'), talko=dict(mouth='talko'), smile=dict(mouth='smile'),
    glanceleft=dict(look=(-1.6, 0)), glanceright=dict(look=(1.0, 0)))


def build(mood, px=1600, fine=2, **face):
    """Lays all the clay of a pose on a page, still without light."""
    pose, own = MOODS[mood]
    pg = Page(px, fine)
    pose(pg, {**LOOK, **own, **face})
    return pg


def draw(mood, px=1600, fine=2, **face):
    return build(mood, px, fine, **face).develop()


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Paints Peri. Names are a mood (calm) or a mood and a frame (calm_blink); none means every mood.')
    ap.add_argument('names', nargs='*')
    ap.add_argument('-s', type=int, default=1600, help='size in pixels')
    ap.add_argument('-f', type=int, default=2, help='samples per pixel side: 1 is a quick look, 2 is final')
    ap.add_argument('-o', default='out', help='folder for the pictures')
    ap.add_argument('--webp', action='store_true', help='save as WebP, not as PNG')
    a = ap.parse_args()
    os.makedirs(a.o, exist_ok=True)
    for name in a.names or MOODS:
        mood, _, frame = name.partition('_')
        im = draw(mood, a.s, a.f, **(FRAMES[frame] if frame else {}))
        path = os.path.join(a.o, 'peri_' + name)
        # below 95 the compression itself changes the clay a little from one frame to the next
        im.save(path + '.webp', quality=95, method=6) if a.webp else im.save(path + '.png')
