"""A small illustration studio: clay pieces are drawn on a page, then photographed under soft studio light.

No picture is loaded and no image model is used. A page keeps, for every pixel, how far the clay stands out, which way
it faces and its colour. Pieces are added one by one (`put`); at the end `develop` lights the whole page at once, with a
large softbox, light bounced off the table and the clay itself, soft shadows between pieces and a little light passing
through the clay. That is what makes the result read as one photographed figure and not as shapes with a bevel.

Units: a 900 x 900 page, x to the right, y down, z towards the viewer.
"""
import math

import numpy as np
from numba import njit, prange
from PIL import Image
from scipy import ndimage as nd

PAGE = 900.0
EMPTY = -1e4
F = np.float32


# ---------- small helpers ----------
def lin(code):
    """'#rrggbb' to linear light."""
    c = np.array([int(code[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(F)


def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def curve(points, n=14):
    """A smooth line through points of any dimension (centripetal Catmull-Rom)."""
    p = np.asarray(points, float)
    if len(p) < 3:
        t = np.linspace(0, 1, n * (len(p) - 1) + 1)[:, None]
        return p[0] * (1 - t) + p[-1] * t
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1:i + 3]
        ka = 0.0
        kb = ka + max(np.linalg.norm(b - a), 1e-6) ** 0.5
        kc = kb + max(np.linalg.norm(c - b), 1e-6) ** 0.5
        kd = kc + max(np.linalg.norm(d - c), 1e-6) ** 0.5
        for t in np.linspace(kb, kc, n, endpoint=False):
            a1 = (kb - t) / (kb - ka) * a + (t - ka) / (kb - ka) * b
            a2 = (kc - t) / (kc - kb) * b + (t - kb) / (kc - kb) * c
            a3 = (kd - t) / (kd - kc) * c + (t - kc) / (kd - kc) * d
            b1 = (kc - t) / (kc - ka) * a1 + (t - ka) / (kc - ka) * a2
            b2 = (kd - t) / (kd - kb) * a2 + (t - kb) / (kd - kb) * a3
            out.append((kc - t) / (kc - kb) * b1 + (t - kb) / (kc - kb) * b2)
    return np.array(out + [p[-1]])


def along(n, *stops):
    """n values going smoothly through the given stops."""
    if len(stops) < 3:
        return np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(stops)), stops)
    c = curve(np.c_[np.linspace(0, 1, len(stops)), stops], 30)
    return np.interp(np.linspace(0, 1, n), c[:, 0], c[:, 1])


def turned(points, degrees, centre):
    a = math.radians(degrees)
    p = np.asarray(points, float)
    d = p[:, :2] - centre
    out = p.copy()
    out[:, 0] = d[:, 0] * math.cos(a) - d[:, 1] * math.sin(a) + centre[0]
    out[:, 1] = d[:, 0] * math.sin(a) + d[:, 1] * math.cos(a) + centre[1]
    return out


def spin(rz=0.0, rx=0.0, ry=0.0):
    """Rotation matrix: first ry, then rx, then rz (in the page), in degrees."""
    a, b, c = (math.radians(v) for v in (rz, rx, ry))
    Rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    Ry = np.array([[math.cos(c), 0, math.sin(c)], [0, 1, 0], [-math.sin(c), 0, math.cos(c)]])
    return Rz @ Rx @ Ry


# ---------- noise ----------
_angles = np.random.default_rng(5).uniform(0, 2 * np.pi, 1024)
_GX, _GY = np.cos(_angles).astype(F), np.sin(_angles).astype(F)


@njit(cache=True, fastmath=True, parallel=True)
def _perlin(x, y, inv, seed, GX, GY):
    out = np.empty(x.shape, np.float32)
    for j in prange(x.shape[0]):
        for i in range(x.shape[1]):
            px, py = x[j, i] * inv + 311.7, y[j, i] * inv + 173.3
            X, Y = math.floor(px), math.floor(py)
            u, v = px - X, py - Y
            total = 0.0
            for b in range(2):
                for a in range(2):
                    h = (int(X + a) * 374761393 + int(Y + b) * 668265263 + seed * 2246822519) & 0xffffffff
                    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
                    h = (h ^ (h >> 16)) & 1023
                    fu, fv = u - a, v - b
                    wu = 1 - abs(fu)
                    wv = 1 - abs(fv)
                    wu = wu * wu * wu * (wu * (wu * 6 - 15) + 10)
                    wv = wv * wv * wv * (wv * (wv * 6 - 15) + 10)
                    total += (GX[h] * fu + GY[h] * fv) * wu * wv
            out[j, i] = total * 1.5
    return out


def noise(x, y, size, seed):
    """Smooth random field, about -1..1; `size` is the width of a lump."""
    return _perlin(np.asarray(x, F), np.asarray(y, F), 1.0 / size, seed, _GX, _GY)


# ---------- marks pressed into the clay and dabs of colour ----------
@njit(cache=True, fastmath=True, parallel=True)
def _marks(u, v, wob, P):
    """Presses, nicks and scratches. Each: x, y, cos, sin, half length, half width, depth (below 0 it is a crumb that stands
    out). `wob` makes the outlines waver: a perfect oval looks like a drop of water, not like a nick."""
    out = np.zeros(u.shape, np.float32)
    for j in prange(u.shape[0]):
        for i in range(u.shape[1]):
            t = 0.0
            for m in range(P.shape[0]):
                dx, dy = u[j, i] - P[m, 0], v[j, i] - P[m, 1]
                reach = 2.6 * P[m, 4]
                if abs(dx) > reach or abs(dy) > reach:
                    continue
                a = (dx * P[m, 2] + dy * P[m, 3]) / P[m, 4]
                b = (dy * P[m, 2] - dx * P[m, 3]) / P[m, 5]
                q = math.sqrt(a * a + b * b) * (1 + wob[j, i])
                if q < 1.7:
                    h = min(1.0, max(0.0, (1.0 - q) / 0.6))
                    t += P[m, 6] * (0.10 * math.exp(-((q - 1.16) / 0.22) ** 2) - h * h * (3 - 2 * h))
            out[j, i] = t
    return out


@njit(cache=True, fastmath=True, parallel=True)
def _dabs(u, v, wob, D, col):
    """Lays dabs of coloured clay over `col` and returns how much they stand out.
    Each: x, y, cos, sin, rx, ry, softness, strength, r, g, b, thickness."""
    high = np.zeros(u.shape, np.float32)
    for j in prange(u.shape[0]):
        for i in range(u.shape[1]):
            for m in range(D.shape[0]):
                dx, dy = u[j, i] - D[m, 0], v[j, i] - D[m, 1]
                reach = 1.35 * max(D[m, 4], D[m, 5])
                if abs(dx) > reach or abs(dy) > reach:
                    continue
                a = (dx * D[m, 2] + dy * D[m, 3]) / D[m, 4]
                b = (dy * D[m, 2] - dx * D[m, 3]) / D[m, 5]
                q = math.sqrt(a * a + b * b) + wob[j, i]
                t = (1.0 - q) / D[m, 6]
                if t <= 0:
                    continue
                t = min(t, 1.0)
                t = t * t * (3 - 2 * t)
                high[j, i] += t * D[m, 11]
                t *= D[m, 7]
                for c in range(3):
                    col[j, i, c] += (D[m, 8 + c] - col[j, i, c]) * t
    return high


# ---------- rolled and pressed solids ----------
@njit(cache=True, fastmath=True, inline='always')
def _solid(P, x, y, z, floor):
    d = 1e9
    for i in range(P.shape[0]):
        if P[i, 0] == 0:  # a roll between two balls
            ax, ay, az = x - P[i, 2], y - P[i, 3], z - P[i, 4]
            bx, by, bz = P[i, 6] - P[i, 2], P[i, 7] - P[i, 3], P[i, 8] - P[i, 4]
            t = (ax * bx + ay * by + az * bz) / (bx * bx + by * by + bz * bz + 1e-9)
            t = min(1.0, max(0.0, t))
            e = math.sqrt((ax - bx * t) ** 2 + (ay - by * t) ** 2 + (az - bz * t) ** 2) - (P[i, 5] + (P[i, 9] - P[i, 5]) * t)
        else:  # a turned ellipsoid
            ax, ay, az = x - P[i, 2], y - P[i, 3], z - P[i, 4]
            qx = (P[i, 8] * ax + P[i, 9] * ay + P[i, 10] * az)
            qy = (P[i, 11] * ax + P[i, 12] * ay + P[i, 13] * az)
            qz = (P[i, 14] * ax + P[i, 15] * ay + P[i, 16] * az)
            rx, ry, rz = P[i, 5], P[i, 6], P[i, 7]
            k0 = math.sqrt((qx / rx) ** 2 + (qy / ry) ** 2 + (qz / rz) ** 2)
            k1 = math.sqrt((qx / rx ** 2) ** 2 + (qy / ry ** 2) ** 2 + (qz / rz ** 2) ** 2) + 1e-9
            e = k0 * (k0 - 1) / k1 if k0 > 1e-4 else -min(rx, ry, rz)
        k = P[i, 1]
        if k > 0:
            h = max(k - abs(d - e), 0.0) / k
            d = min(d, e) - h * h * k * 0.25
        else:
            d = min(d, e)
    if floor < 1e8:  # flat sole
        e = y - floor
        h = max(9.0 - abs(d - e), 0.0) / 9.0
        d = max(d, e) + h * h * 9.0 * 0.25
    return d


@njit(cache=True, fastmath=True, parallel=True)
def _look(P, X, Y, top, low, floor):
    """Looks straight at a solid: where each line of sight meets it and which way it faces there."""
    H, W = X.shape
    Z = np.full((H, W), np.float32(-1e4))
    N = np.zeros((H, W, 3), np.float32)
    for j in prange(H):
        for i in range(W):
            x, y, z = X[j, i], Y[j, i], top
            hit = False
            for _ in range(90):
                d = _solid(P, x, y, z, floor)
                if d < 0.02:
                    hit = True
                    break
                z -= max(d * 0.92, 0.03)
                if z < low:
                    break
            if not hit:
                continue
            e = 0.25
            nx = _solid(P, x + e, y, z, floor) - _solid(P, x - e, y, z, floor)
            ny = _solid(P, x, y + e, z, floor) - _solid(P, x, y - e, z, floor)
            nz = _solid(P, x, y, z + e, floor) - _solid(P, x, y, z - e, floor)
            s = 1.0 / (math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9)
            Z[j, i] = z
            N[j, i, 0], N[j, i, 1], N[j, i, 2] = nx * s, ny * s, max(nz * s, 0.02)
    return Z, N


def roll(points, radii, k=0.0):
    """Clay rolled along a line of (x, y, z) points."""
    p, r = np.asarray(points, float), np.asarray(radii, float)
    out = np.zeros((len(p) - 1, 17))
    out[:, 2:5], out[:, 5], out[:, 6:9], out[:, 9] = p[:-1], r[:-1], p[1:], r[1:]
    out[0, 1] = k
    return out


def ball(centre, radii, k=0.0, R=None):
    out = np.zeros((1, 17))
    out[0, 0], out[0, 1], out[0, 2:5] = 1, k, centre
    out[0, 5:8] = np.broadcast_to(radii, 3)
    out[0, 8:17] = (np.eye(3) if R is None else R).T.reshape(-1)
    return out


@njit(cache=True, fastmath=True, parallel=True)
def _outline(X, Y, P):
    """Signed distance to a closed outline (negative inside)."""
    out = np.empty(X.shape, np.float32)
    n = P.shape[0]
    for j in prange(X.shape[0]):
        for i in range(X.shape[1]):
            x, y = X[j, i], Y[j, i]
            best, s = 1e18, 1.0
            k = n - 1
            for m in range(n):
                ex, ey = P[k, 0] - P[m, 0], P[k, 1] - P[m, 1]
                wx, wy = x - P[m, 0], y - P[m, 1]
                t = min(1.0, max(0.0, (wx * ex + wy * ey) / (ex * ex + ey * ey + 1e-12)))
                bx, by = wx - ex * t, wy - ey * t
                best = min(best, bx * bx + by * by)
                c1, c2, c3 = y >= P[m, 1], y < P[k, 1], ex * wy > ey * wx
                if (c1 and c2 and c3) or (not c1 and not c2 and not c3):
                    s = -s
                k = m
            out[j, i] = s * math.sqrt(best)
    return out


@njit(cache=True, fastmath=True, parallel=True)
def _path(X, Y, P):
    """Distance to an open line, and how far along it (0..1) and on which side the nearest point is."""
    D = np.empty(X.shape, np.float32)
    T = np.empty(X.shape, np.float32)
    n = P.shape[0]
    for j in prange(X.shape[0]):
        for i in range(X.shape[1]):
            x, y = X[j, i], Y[j, i]
            best, bt, bs = 1e18, 0.0, 1.0
            for m in range(n - 1):
                ex, ey = P[m + 1, 0] - P[m, 0], P[m + 1, 1] - P[m, 1]
                wx, wy = x - P[m, 0], y - P[m, 1]
                t = min(1.0, max(0.0, (wx * ex + wy * ey) / (ex * ex + ey * ey + 1e-12)))
                bx, by = wx - ex * t, wy - ey * t
                d = bx * bx + by * by
                if d < best:
                    best, bt = d, (m + t) / (n - 1)
                    bs = 1.0 if ex * wy - ey * wx >= 0 else -1.0
            D[j, i] = math.sqrt(best) * bs
            T[j, i] = bt
    return D, T


@njit(cache=True, fastmath=True)
def _raster(V, N, C, T, Z, NN, CC):
    """Draws a mesh: V in pixels (z in page units), N normals, C colours, T triangles."""
    H, W = Z.shape
    for f in range(T.shape[0]):
        a, b, c = T[f, 0], T[f, 1], T[f, 2]
        x0, y0, x1, y1, x2, y2 = V[a, 0], V[a, 1], V[b, 0], V[b, 1], V[c, 0], V[c, 1]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        lo_x, hi_x = max(0, int(math.floor(min(x0, x1, x2)))), min(W - 1, int(math.ceil(max(x0, x1, x2))))
        lo_y, hi_y = max(0, int(math.floor(min(y0, y1, y2)))), min(H - 1, int(math.ceil(max(y0, y1, y2))))
        for y in range(lo_y, hi_y + 1):
            for x in range(lo_x, hi_x + 1):
                px, py = x + 0.5, y + 0.5
                w0 = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) / area
                w1 = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) / area
                w2 = 1 - w0 - w1
                if w0 < -1e-6 or w1 < -1e-6 or w2 < -1e-6:
                    continue
                z = w0 * V[a, 2] + w1 * V[b, 2] + w2 * V[c, 2]
                if z <= Z[y, x]:
                    continue
                nx = w0 * N[a, 0] + w1 * N[b, 0] + w2 * N[c, 0]
                ny = w0 * N[a, 1] + w1 * N[b, 1] + w2 * N[c, 1]
                nz = w0 * N[a, 2] + w1 * N[b, 2] + w2 * N[c, 2]
                if nz < 0:
                    nx, ny, nz = -nx, -ny, -nz
                s = 1.0 / (math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9)
                Z[y, x] = z
                NN[y, x, 0], NN[y, x, 1], NN[y, x, 2] = nx * s, ny * s, max(nz * s, 0.03)
                for q in range(3):
                    CC[y, x, q] = w0 * C[a, q] + w1 * C[b, q] + w2 * C[c, q]


def sheet(P, closed_u=False):
    """Normals and triangles of a grid of points P[i, j] = (x, y, z)."""
    n, m = P.shape[:2]
    if closed_u:
        du = np.roll(P, -1, 0) - np.roll(P, 1, 0)
        du[0] = du[-1] = P[1] - P[-2]
    else:
        du = np.gradient(P, axis=0)
    dv = np.gradient(P, axis=1)
    N = np.cross(du, dv)
    N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-12
    a = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)).reshape(-1)
    T = np.concatenate([np.c_[a, a + m, a + m + 1], np.c_[a, a + m + 1, a + 1]])
    return N, T


# ---------- light ----------
def studio_light(spins=32, around=28, up=13):
    """The room, seen from the clay: radiance for each direction, and which part of it is the softbox."""
    theta = np.radians(np.linspace(-64, 85, up))
    step = theta[1] - theta[0]
    phi = (np.arange(around)[None] + (np.arange(spins)[:, None] + 0.5) / spins) * 2 * np.pi / around
    cp, sp, ct, st = np.cos(phi), np.sin(phi), np.cos(theta), np.sin(theta)
    x, y, z = cp[..., None] * ct, sp[..., None] * ct, np.broadcast_to(st, cp.shape + (up,))
    unit = lambda *v: np.array(v) / np.linalg.norm(v)
    facing = lambda d: x * d[0] + y * d[1] + z * d[2]
    box = lambda d, outer, inner: smooth(math.cos(math.radians(outer)), math.cos(math.radians(inner)), facing(unit(*d)))
    key = box(KEY, 30, 12)
    room = 0.17 + 0.17 * np.clip(-y, 0, 1)
    env = room[..., None] * np.array([1.0, 0.985, 0.95])
    env = env + (0.16 * np.clip(facing(unit(-0.80, -0.20, 0.56)), 0, 1) ** 3)[..., None] * np.array([0.95, 0.98, 1.0])
    env = env + (0.18 * np.clip(y, 0, 1))[..., None] * np.array([1.0, 0.92, 0.76])   # off the cream table
    env = env + (0.10 * smooth(0.12, -0.35, z))[..., None] * np.array([1.0, 0.95, 0.86])  # and the cream backdrop
    env = env + (4.3 * key)[..., None] * np.array([1.0, 0.958, 0.87])
    solid = ct * step * 2 * np.pi / around
    n = np.array(unit(*KEY))
    dot = np.clip(x * n[0] + y * n[1] + z * n[2], 0, None)
    env = 1.17 * env / float((env[..., 1] * dot * solid).sum((1, 2)).mean())
    return (cp.astype(F), sp.astype(F), st.astype(F), ct.astype(F), np.tan(theta).astype(F), (np.cos(theta) ** 2 / step).astype(F),
            solid.astype(F), env.astype(F), key.astype(F))


KEY = (0.56, -0.50, 0.66)  # the softbox: up, to the right, in front


@njit(cache=True, fastmath=True, parallel=True)
def _light(Z, N, C, k, dist, cp, sp, st, ct, tt, slope, solid, env, key):
    """For every pixel: the light that reaches it past the clay around it, and how much of the softbox it sees."""
    H, W = Z.shape
    E = np.zeros((H, W, 3), np.float32)
    K = np.zeros((H, W), np.float32)
    J, A = cp.shape
    U = st.shape[0]
    for y in prange(H):
        for x in range(W):
            z = Z[y, x]
            if z <= -9e3:
                continue
            nx, ny, nz = N[y, x, 0], N[y, x, 1], N[y, x, 2]
            grain = 52.9829189 * ((0.06711056 * x + 0.00583715 * y) % 1.0)
            grain -= math.floor(grain)
            j = int(grain * J) % J
            stretch = 0.8 + 0.45 * ((grain * 7.31) % 1.0)
            er = eg = eb = shut = seen = full = 0.0
            for a in range(A):
                dx, dy = cp[j, a], sp[j, a]
                hor = -1e9
                for s in range(dist.shape[0]):
                    d = dist[s] * stretch
                    xi, yi = int(x + 0.5 + dx * d * k), int(y + 0.5 + dy * d * k)
                    if xi < 0 or yi < 0 or xi >= W or yi >= H:
                        break
                    rise = (Z[yi, xi] - z) / d
                    if rise > hor:
                        hor = rise
                side = dx * nx + dy * ny
                for e in range(U):
                    dot = ct[e] * side + st[e] * nz
                    if dot <= 0:
                        continue
                    v = (tt[e] - hor) * slope[e] + 0.5
                    v = 0.0 if v < 0 else (1.0 if v > 1 else v)
                    w = dot * solid[e]
                    shut += w * (1 - v)
                    f = w * v
                    er += env[j, a, e, 0] * f
                    eg += env[j, a, e, 1] * f
                    eb += env[j, a, e, 2] * f
                    seen += key[j, a, e] * f
                    full += key[j, a, e] * w
            # Where the view is closed by more clay, that clay glows with its own colour.
            glow = 0.115 * shut
            E[y, x, 0] = er + glow * (0.25 + C[y, x, 0])
            E[y, x, 1] = eg + glow * (0.25 + C[y, x, 1])
            E[y, x, 2] = eb + glow * (0.25 + C[y, x, 2])
            K[y, x] = seen / full if full > 1e-5 else 0.0
    return E, K


@njit(cache=True, fastmath=True, parallel=True)
def _calm(E, K, Z, N, reach):
    """Evens out the grain of the light without crossing from one piece to another."""
    H, W = Z.shape
    OE, OK = np.zeros_like(E), np.zeros_like(K)
    for y in prange(H):
        for x in range(W):
            z = Z[y, x]
            if z <= -9e3:
                continue
            a = b = c = k = t = 0.0
            for j in range(-3, 4):
                for i in range(-3, 4):
                    yy, xx = y + j, x + i
                    if yy < 0 or xx < 0 or yy >= H or xx >= W:
                        continue
                    dz = Z[yy, xx] - z
                    if abs(dz) > reach:
                        continue
                    n = N[yy, xx, 0] * N[y, x, 0] + N[yy, xx, 1] * N[y, x, 1] + N[yy, xx, 2] * N[y, x, 2]
                    if n < 0.8:
                        continue
                    w = (n - 0.8) ** 2 * math.exp(-(i * i + j * j) * 0.16)
                    a += E[yy, xx, 0] * w
                    b += E[yy, xx, 1] * w
                    c += E[yy, xx, 2] * w
                    k += K[yy, xx] * w
                    t += w
            OE[y, x, 0], OE[y, x, 1], OE[y, x, 2], OK[y, x] = a / t, b / t, c / t, k / t
    return OE, OK


@njit(cache=True, fastmath=True, parallel=True)
def _sunk(Z, reach, deep):
    """How much of the clay close around each point stands higher than it, from 0 to about 1. Points are taken in opposite
    pairs, so a plain slope counts for nothing, nor does the edge of the figure."""
    H, W = Z.shape
    out = np.zeros((H, W), np.float32)
    n = 7
    dx = np.array([math.cos(math.pi * (a + 0.3 * r) / n) * reach * q for r, q in enumerate((0.3, 0.62, 1.0)) for a in range(n)])
    dy = np.array([math.sin(math.pi * (a + 0.3 * r) / n) * reach * q for r, q in enumerate((0.3, 0.62, 1.0)) for a in range(n)])
    for y in prange(H):
        for x in range(W):
            z = Z[y, x]
            if z <= -9e3:
                continue
            t = 0.0
            for m in range(dx.shape[0]):
                ax, ay = int(x + dx[m] + 0.5), int(y + dy[m] + 0.5)
                bx, by = int(x - dx[m] + 0.5), int(y - dy[m] + 0.5)
                if min(ax, ay, bx, by) < 0 or max(ax, bx) >= W or max(ay, by) >= H:
                    continue
                a, b = Z[ay, ax], Z[by, bx]
                if a <= -9e3 or b <= -9e3:
                    continue
                t += min(1.0, max(-1.0, (a - z) / deep)) + min(1.0, max(-1.0, (b - z) / deep))
            out[y, x] = max(0.0, t / dx.shape[0])
    return out


# name: (sheen, how rough the sheen is, a tighter highlight, light passing through)
STUFF = {'clay': (0.135, 0.60, 0.085, 0.50), 'satin': (0.10, 0.50, 0.10, 0.25), 'eye': (0.075, 0.56, 0.16, 0.0),
         'dry': (0.03, 0.75, 0.0, 0.35), 'metal': (0.35, 0.42, 0.55, 0.0), 'porcelain': (0.10, 0.45, 0.12, 0.6)}
_names = list(STUFF)


class Page:
    def __init__(self, px, fine=2):
        self.px, self.fine = px, fine
        self.S = S = px * fine
        self.k = S / PAGE
        self.Z = np.full((S, S), EMPTY, F)
        self.N = np.zeros((S, S, 3), F)
        self.C = np.zeros((S, S, 3), F)
        self.stuff = np.zeros((S, S), np.uint8)
        self.M = np.eye(3)
        self.lift = 0.0  # added to the height of everything laid down
        self.after = []  # glass and glows, painted over the finished picture

    # -- placing a group: turn, size and shift, about a point --
    def placed(self, dx=0, dy=0, deg=0, scale=1.0, about=(450, 731)):
        a = math.radians(deg)
        c, s = math.cos(a) * scale, math.sin(a) * scale
        ox, oy = about
        return np.array([[c, -s, ox + dx - c * ox + s * oy], [s, c, oy + dy - s * ox - c * oy], [0, 0, 1]])

    @property
    def scale(self):
        return math.sqrt(abs(np.linalg.det(self.M[:2, :2])))

    def on_page(self, points):
        p = np.atleast_2d(np.asarray(points, float))
        return (self.M @ np.c_[p[:, :2], np.ones(len(p))].T)[:2].T

    def window(self, x0, y0, x1, y1):
        q = self.on_page([(x0, y0), (x1, y0), (x0, y1), (x1, y1)]) * self.k
        lo = np.clip(np.floor(q.min(0)) - 2, 0, self.S - 2).astype(int)
        hi = np.maximum(np.clip(np.ceil(q.max(0)) + 2, 2, self.S).astype(int), lo + 2)
        w = (slice(lo[1], hi[1]), slice(lo[0], hi[0]))
        X, Y = np.meshgrid((np.arange(lo[0], hi[0]) + 0.5) / self.k, (np.arange(lo[1], hi[1]) + 0.5) / self.k)
        I = np.linalg.inv(self.M)
        return w, (I[0, 0] * X + I[0, 1] * Y + I[0, 2]).astype(F), (I[1, 0] * X + I[1, 1] * Y + I[1, 2]).astype(F)

    def to_page(self, N):
        """Turns directions from the group to the page."""
        s = self.scale
        a, b, c, d = self.M[0, 0] / s, self.M[0, 1] / s, self.M[1, 0] / s, self.M[1, 1] / s
        return np.stack([a * N[..., 0] + b * N[..., 1], c * N[..., 0] + d * N[..., 1], N[..., 2]], -1).astype(F)

    def relief(self, Z, N, bump):
        """Adds fine relief (in page units) to a piece whose normals are already turned to the page."""
        gy, gx = np.gradient(bump, 1 / self.k)
        N = N.copy()
        N[..., 0] -= gx * N[..., 2]
        N[..., 1] -= gy * N[..., 2]
        N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-9
        N[..., 2] = np.maximum(N[..., 2], 0.02)
        return np.where(Z > EMPTY, Z + bump, Z), N

    # -- putting a piece on the page --
    def put(self, w, Z, N, C, stuff='clay', fuse=0.0, over=False):
        """Lays a piece down. It hides what is behind it; with `fuse` the seam is smoothed over with a thumb."""
        have, new = self.Z[w], Z > EMPTY / 2
        C = np.broadcast_to(C, Z.shape + (3,))
        Zp = Z + self.lift
        sid = _names.index(stuff)
        if fuse:
            both = new & (have > EMPTY / 2)
            h = np.clip(0.5 + 0.5 * (Zp - have) / fuse, 0, 1)
            h = np.where(both, h, new.astype(F)).astype(F)
            blended = have + (Zp - have) * h + fuse * h * (1 - h)
            n = self.N[w] + (N - self.N[w]) * h[..., None]
            n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
            sel = h > 0
            self.Z[w] = np.where(both & sel, blended, np.where(new & sel, Zp, have))
            self.N[w] = np.where(sel[..., None], n, self.N[w])
            hc = smooth(0.25, 0.75, h)[..., None]
            self.C[w] = np.where(sel[..., None], self.C[w] + (C - self.C[w]) * hc, self.C[w])
            self.stuff[w] = np.where(h > 0.5, sid, self.stuff[w])
        else:
            sel = new if over else new & (Zp > have)
            self.Z[w] = np.where(sel, Zp, have)
            self.N[w] = np.where(sel[..., None], N, self.N[w])
            self.C[w] = np.where(sel[..., None], C, self.C[w])
            self.stuff[w] = np.where(sel, sid, self.stuff[w])
        return sel

    def height(self, x, y, default=0.0):
        """How far the clay already there stands out at a point of the group."""
        q = np.clip((self.on_page([(x, y)])[0] * self.k).astype(int), 0, self.S - 1)
        z = float(self.Z[q[1], q[0]])
        return default if z < EMPTY / 2 else (z - self.lift) / self.scale

    def slope(self, x, y):
        q = np.clip((self.on_page([(x, y)])[0] * self.k).astype(int), 0, self.S - 1)
        n = self.N[q[1], q[0]]
        g = np.array([-n[0] / max(n[2], 0.2), -n[1] / max(n[2], 0.2)])
        s = self.scale
        return np.linalg.inv(self.M[:2, :2] / s) @ g

    # -- kinds of piece --
    def solid(self, parts, colour, bump=None, stuff='clay', fuse=0.0, floor=1e9, margin=4):
        """Rolls and balls pressed together."""
        P = np.vstack(parts)
        r = np.where(P[:, 0] == 0, np.maximum(P[:, 5], P[:, 9]), P[:, 5:8].max(1)) + P[:, 1] * 0.25 + margin
        ends = np.where((P[:, 0] == 0)[:, None], P[:, 6:9], P[:, 2:5])
        x0, y0 = np.minimum(P[:, 2] - r, ends[:, 0] - r).min(), np.minimum(P[:, 3] - r, ends[:, 1] - r).min()
        x1, y1 = np.maximum(P[:, 2] + r, ends[:, 0] + r).max(), np.maximum(P[:, 3] + r, ends[:, 1] + r).max()
        top, low = np.maximum(P[:, 4] + r, ends[:, 2] + r).max(), np.minimum(P[:, 4] - r, ends[:, 2] - r).min()
        w, x, y = self.window(x0, y0, x1, y1)
        Z, N = _look(P, x, y, float(top), float(low), float(floor))
        Z = np.where(Z > EMPTY / 2, Z * self.scale, Z)
        N = self.to_page(N)
        if bump is not None:
            Z, N = self.relief(Z, N, bump(x, y).astype(F))
        self.put(w, Z, N, colour(x, y) if callable(colour) else colour, stuff, fuse)
        return w, x, y

    def cut(self, outline, z, colour, edge=6.0, thick=None, tilt=(0, 0), bump=None, stuff='clay', soften=0.0, fuse=0.0):
        """A piece cut from a rolled slab, its edges rounded with a finger. z is the height of its base."""
        p = np.asarray(outline, float)
        w, x, y = self.window(p[:, 0].min() - 3, p[:, 1].min() - 3, p[:, 0].max() + 3, p[:, 1].max() + 3)
        d = _outline(x, y, p)
        t = np.clip(-d / edge, 0, 1)
        h = (thick if thick is not None else edge) * np.sqrt(np.clip(1 - (1 - t) ** 2, 0, None))
        if soften:
            h = nd.gaussian_filter(h, soften * self.k * self.scale)
        cx, cy = p.mean(0)
        h = h + tilt[0] * (x - cx) + tilt[1] * (y - cy)
        h = h * self.scale
        gy, gx = np.gradient(h, 1 / self.k)
        N = np.stack([-gx, -gy, np.ones_like(gx)], -1)
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
        Z = np.where(d <= 0, z * self.scale + h, EMPTY).astype(F)
        if bump is not None:
            Z, N = self.relief(Z, N.astype(F), bump(x, y).astype(F))
        self.put(w, Z, N.astype(F), colour(x, y) if callable(colour) else colour, stuff, fuse)
        return w, x, y, d

    def mesh(self, V, N, C, T, stuff='clay', bump=None, fuse=0.0, skin=None):
        """A surface given by points (x, y, z) of the group. With `skin`, C holds (u, v, 0) and skin(u, v, x, y) gives colour and relief."""
        V, N = np.asarray(V, float).reshape(-1, 3), np.asarray(N, float).reshape(-1, 3)
        C = np.broadcast_to(np.asarray(C, float), V.shape if np.ndim(C) == 1 else np.shape(C)).reshape(-1, 3)
        w, x, y = self.window(V[:, 0].min() - 1, V[:, 1].min() - 1, V[:, 0].max() + 1, V[:, 1].max() + 1)
        q = np.c_[self.on_page(V) * self.k - [w[1].start, w[0].start], V[:, 2] * self.scale]
        Z, NN, CC = np.full(x.shape, EMPTY, F), np.zeros(x.shape + (3,), F), np.zeros(x.shape + (3,), F)
        _raster(q, np.asarray(self.to_page(N), float), C, np.asarray(T, np.int64), Z, NN, CC)
        if skin is not None:
            CC, b = skin(CC[..., 0], CC[..., 1], x, y)
            Z, NN = self.relief(Z, NN, b.astype(F))
        if bump is not None:
            Z, NN = self.relief(Z, NN, bump(x, y).astype(F))
        self.put(w, Z, NN, CC, stuff, fuse)
        return w, x, y

    def tube(self, points, radii, colour, stuff='clay', bump=None, sides=22, closed=False, squash=1.0, fuse=0.0):
        """A thin rod or wire, with round ends. Cheaper than `solid` when it is long."""
        p = np.asarray(points, float)
        r = np.broadcast_to(np.asarray(radii, float), len(p)).copy()
        if closed:
            p, r = np.vstack([p, p[:1]]), np.r_[r, r[0]]
            d = np.gradient(np.vstack([p[-2:-1], p, p[1:2]]), axis=0)[1:-1]
        else:
            d = np.gradient(p, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-12
        if not closed:
            q = np.sin(np.linspace(0, np.pi / 2, 6))[:-1]
            head = [(p[0] - d[0] * r[0] * math.sqrt(1 - v * v), r[0] * v, d[0]) for v in q]
            tail = [(p[-1] + d[-1] * r[-1] * math.sqrt(1 - v * v), r[-1] * v, d[-1]) for v in q[::-1]]
            p = np.vstack([[h[0] for h in head], p, [h[0] for h in tail]])
            r = np.r_[[h[1] for h in head], r, [h[1] for h in tail]]
            d = np.vstack([[h[2] for h in head], d, [h[2] for h in tail]])
        a = np.array([0, 0, 1.0]) if abs(d[0][2]) < 0.9 else np.array([1.0, 0, 0])
        U, W = [], []
        for v in d:
            a = a - v * (a @ v)
            a /= np.linalg.norm(a) + 1e-12
            U.append(a)
            W.append(np.cross(v, a))
        th = np.linspace(0, 2 * np.pi, sides + 1)
        out = np.array(U)[:, None] * np.cos(th)[None, :, None] * squash + np.array(W)[:, None] * np.sin(th)[None, :, None]
        P = p[:, None] + out * r[:, None, None]
        n, _ = sheet(P)
        n = np.where((n * out).sum(-1, keepdims=True) < 0, -n, n)
        n[:, 0] = n[:, -1] = (lambda m: m / (np.linalg.norm(m, axis=-1, keepdims=True) + 1e-12))(n[:, 0] + n[:, -1])
        _, T = sheet(P)
        return self.mesh(P, n, colour, T, stuff, bump, fuse)

    # -- the photograph --
    def develop(self):
        k, Z, N, C = self.k, self.Z, self.N, self.C
        on = Z > EMPTY / 2
        dist = np.array([1.1, 1.8, 2.8, 4.2, 6.2, 9, 13, 18, 25, 35, 48, 66, 90, 124, 170], F)
        E, K = _light(Z, N, C, k, dist, *studio_light())
        E, K = _calm(E, K, Z, N, 5.0)
        # A little of the light spreads inside the clay before it comes out again, the red most.
        half = 2 if self.S > 1400 else 1
        a = on[::half, ::half].astype(F)
        table = np.array([STUFF[n] for n in _names], F)[self.stuff]
        spread = np.empty_like(E)
        for c, reach in enumerate((5.2, 3.9, 2.2)):
            s = reach * k / half
            soft = nd.gaussian_filter(E[::half, ::half, c] * a, s, truncate=2.6) / np.maximum(nd.gaussian_filter(a, s, truncate=2.6), 1e-3)
            spread[..., c] = soft if half == 1 else nd.zoom(soft, 2, order=1, grid_mode=True, mode='nearest')[:self.S, :self.S]
        E = E + (spread - E) * table[..., 3:4]
        L = np.array(KEY) / np.linalg.norm(KEY)
        H = (L + [0, 0, 1]) / np.linalg.norm(L + [0, 0, 1])
        nh = np.clip(N @ H.astype(F), 0, 1)
        a2 = table[..., 1] ** 4
        wide = (a2 / (nh * nh * (a2 - 1) + 1)) ** 2
        b2 = (table[..., 1] * 0.55) ** 4
        tight = (b2 / (nh * nh * (b2 - 1) + 1)) ** 2
        shine = (table[..., 0] * wide + table[..., 2] * tight) * K
        rim = 0.035 * (1 - N[..., 2]) ** 4 * np.clip(E[..., 1], 0, 1)
        deep = np.maximum(C, 1e-5) ** (1 + 0.16 * np.clip(1 - E, 0, 1))  # shaded clay keeps its colour, it does not go grey
        light = deep * E + shine[..., None] * np.array([1.0, 0.975, 0.93], F) + rim[..., None] * np.array([1.0, 0.96, 0.88], F)
        if 'metal' in _names and (self.stuff == _names.index('metal')).any():
            m = self.stuff == _names.index('metal')
            n = N[m]
            R = 2 * n[:, 2:3] * n - np.array([0, 0, 1], F)
            box = smooth(0.70, 0.93, R @ L.astype(F))
            room = 0.16 + 0.50 * smooth(-0.15, 0.95, -R[:, 1]) + 0.22 * smooth(0.25, 1.0, R[:, 1]) + 0.20 * smooth(0.3, 1.0, -R[:, 0]) + 1.7 * box
            light[m] = C[m] * (0.30 * E[m] + (room * np.sqrt(np.clip(E[m][:, 1], 0, 1.1)))[:, None]) + (0.35 * box)[:, None] * np.array([1.0, 0.95, 0.84], F)
        # Seams, folds and nicks gather shade: anything that lies below the clay close around it.
        for reach, deep, much in ((2.2, 0.8, 0.30), (6.5, 8.0, 0.40)):
            light *= (1 - much * smooth(0.03, 0.52, _sunk(Z, reach * k, deep)))[..., None]
        light *= on[..., None]
        alpha = on.astype(F)
        for paint in self.after:
            light, alpha = paint(self, light, alpha)
        f = self.fine
        if f > 1:
            light = light.reshape(self.px, f, self.px, f, 3).mean((1, 3))
            alpha = alpha.reshape(self.px, f, self.px, f).mean((1, 3))
        c = light / np.maximum(alpha, 1e-4)[..., None]
        c = np.where(c > 0.78, 0.78 + 0.24 * np.tanh((c - 0.78) / 0.24), np.maximum(c, 0))
        s = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-9), 1 / 2.4) - 0.055)
        grain = np.random.default_rng(1).uniform(-0.5, 0.5, s.shape)
        return Image.fromarray(np.dstack([s * 255 + 0.5 + grain * 0.8, alpha * 255 + 0.5]).clip(0, 255).astype(np.uint8), 'RGBA')
