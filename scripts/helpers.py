# -*- coding: utf-8 -*-
"""Warm-cabin procedural modeling helpers (standalone, no project paths).

Coordinate convention (same as the scenes this was distilled from):
Y up, front faces +Z, units are meters. Geometry is collected into
buckets keyed by (group, material) and converted to Blender objects in
one pass by to_blender(), which keeps draw calls low.

This module imports cleanly under plain CPython (geometry math only);
bpy is imported lazily inside the Blender-side functions.

Typical use inside a Blender headless script:
    import helpers as H
    H.reset()
    H.box("Room", "wood_a", (0, 0.5, 0), (2, 1, 0.6))
    H.to_blender()
    H.setup_interior()
    H.render_to("out.png", samples=48)

Run `python3 helpers.py` for a tiny self-test that prints bucket stats.
"""
import math
import random

rng = random.Random(7)
UP = (0.0, 1.0, 0.0)

# ---------------------------------------------------------------- palette
# Warm palette distilled from finished scenes. Register your own with
# register_material(); EMIT = glowing, UNLIT = backdrop (no lighting).
COL = {
    "wall_a": "#e6b583", "wall_b": "#dfab78", "wall_c": "#ebbd8d",
    "wood_a": "#b97c4c", "wood_b": "#c78a57", "wood_c": "#a96e43",
    "wood_dark": "#7e4a2c", "furniture": "#d29055", "deep_wood": "#a96b3c",
    "trim": "#f7e8cf", "cream": "#f4ddbb", "floor": "#b98050",
    "rose": "#e99a98", "blue_grey": "#7d98c4", "sage": "#97a878",
    "leaf_a": "#98ae5a", "leaf_b": "#acba64", "leaf_c": "#829e54",
    "pot": "#c9684a", "iron": "#3d3540", "black": "#2a2228",
    "white": "#fff3e6", "coral": "#f2715a", "yellow": "#f8cd52",
    "violet": "#9b7fd4", "pink": "#f39ab2", "stone": "#a29aaa",
    "bread": "#d99a55", "bread_dark": "#b97c4c", "crust": "#a96e43",
    "glass": "#cfe4e2",
}
EMIT = {"glow": ("#ffc466", 1.35), "glow_hot": ("#ffdc94", 2.2)}
UNLIT = {}


def register_material(name, hex_color, kind="diffuse", strength=1.0):
    """kind: 'diffuse' | 'emit' | 'unlit'."""
    if kind == "emit":
        EMIT[name] = (hex_color, strength)
    elif kind == "unlit":
        UNLIT[name] = hex_color
    else:
        COL[name] = hex_color


def lin(hexs):
    """sRGB hex -> linear RGB tuple (Blender base color)."""
    def f(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(f(int(hexs[i:i + 2], 16) / 255) for i in (1, 3, 5))


# ---------------------------------------------------------------- vectors
def _v(p):
    return (float(p[0]), float(p[1]), float(p[2]))


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _len(a):
    return math.sqrt(_dot(a, a))


def _norm(a):
    n = _len(a) or 1.0
    return (a[0] / n, a[1] / n, a[2] / n)


def _rot(p, rx=0.0, ry=0.0, rz=0.0):
    """Rotate point by Euler angles (radians), order Ry @ Rx @ Rz."""
    x, y, z = p
    c, s = math.cos(rz), math.sin(rz)
    x, y = c * x - s * y, s * x + c * y
    c, s = math.cos(rx), math.sin(rx)
    y, z = c * y - s * z, s * y + c * z
    c, s = math.cos(ry), math.sin(ry)
    x, z = c * x + s * z, -s * x + c * z
    return (x, y, z)


# ---------------------------------------------------------------- buckets
buckets = {}
origins = {}


def reset(seed=7):
    buckets.clear()
    origins.clear()
    rng.seed(seed)


def set_origin(group, origin):
    """Group pivot (meters, Y-up). Vertices are stored relative to it."""
    origins[group] = _v(origin)


def add(group, mat, verts, faces):
    vs, fs = buckets.setdefault((group, mat), ([], []))
    n = len(vs)
    vs.extend(_v(v) for v in verts)
    fs.extend([[i + n for i in f] for f in faces])


def stats():
    tris = sum(len(f) - 2 for _, fs in buckets.values() for f in fs)
    verts = sum(len(vs) for vs, _ in buckets.values())
    return {"buckets": len(buckets), "verts": verts, "tris": tris}


# ---------------------------------------------------------------- primitives
_CUBE_F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
           (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def box(group, mat, c, size, rx=0.0, ry=0.0, rz=0.0):
    hx, hy, hz = (s / 2 for s in size)
    pts = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
           (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
    add(group, mat, [_add(_v(c), _rot(p, rx, ry, rz)) for p in pts], _CUBE_F)


def beam(group, mat, p0, p1, w, h):
    """Rectangular beam from p0 to p1 (table legs, frames, rails)."""
    p0, p1 = _v(p0), _v(p1)
    z = _norm(_sub(p1, p0))
    x = _cross(UP, z)
    x = _norm(x) if _len(x) > 1e-4 else (1.0, 0.0, 0.0)
    y = _cross(z, x)
    pts = []
    for p in (p0, p1):
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            pts.append(_add(p, _add(_mul(x, a * w / 2), _mul(y, b * h / 2))))
    add(group, mat, pts, _CUBE_F)


def cyl(group, mat, p0, p1, r0, r1=None, n=10):
    """Tapered cylinder/cone between two points, capped both ends."""
    if r1 is None:
        r1 = r0
    p0, p1 = _v(p0), _v(p1)
    z = _norm(_sub(p1, p0))
    seed = (1.0, 0.0, 0.0) if abs(z[0]) < 0.9 else (0.0, 1.0, 0.0)
    x = _norm(_cross(seed, z))
    y = _cross(z, x)
    pts = []
    for p, r in ((p0, r0), (p1, r1)):
        for i in range(n):
            a = 2 * math.pi * i / n
            pts.append(_add(p, _mul(_add(_mul(x, math.cos(a)),
                                          _mul(y, math.sin(a))), r)))
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    faces += [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    add(group, mat, pts, faces)


def _icosphere(sub):
    t = (1 + 5 ** 0.5) / 2
    v = [_norm(p) for p in [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0),
                            (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
                            (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
         (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
         (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(sub - 1):
        cache, nf = {}, []

        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in cache:
                cache[k] = len(v)
                v.append(_norm(_mul(_add(v[a], v[b]), 0.5)))
            return cache[k]

        for a, b, c in f:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        f = nf
    return v, f


_ICO = {s: _icosphere(s) for s in (1, 2, 3)}


def ball(group, mat, c, radii, sub=2, jit=0.0, rx=0.0, ry=0.0, rz=0.0):
    """Ellipsoid (bulb, berry, loaf, foliage puff). radii scalar or xyz.
    jit>0 adds per-vertex noise for organic blobs; keep sub low for props."""
    if not hasattr(radii, "__len__"):
        radii = (radii, radii, radii)
    v, f = _ICO[sub]
    pts = []
    for p in v:
        k = 1 + rng.uniform(-jit, jit)
        pts.append(_add(_v(c), _rot((p[0] * radii[0] * k,
                                     p[1] * radii[1] * k,
                                     p[2] * radii[2] * k), rx, ry, rz)))
    add(group, mat, pts, f)


def rbox(group, mat, c, size, r=0.03, seg=4, rx=0.0, ry=0.0, rz=0.0):
    """Rounded box (furniture, cushions, wall boards): superellipsoid grid.
    r is the corner softness as a fraction of the smallest half-size."""
    hx, hy, hz = (s / 2 for s in size)
    e = max(0.12, 1.0 - min(0.85, r / max(min(hx, hy, hz), 1e-6)))

    def spow(x):
        return math.copysign(abs(x) ** e, x)

    # single pole vertices + fans, so no degenerate pole triangles
    nu, nv = seg * 4, seg * 2
    pts = [_add(_v(c), _rot((0, -hy, 0), rx, ry, rz))]
    for j in range(1, nv):
        phi = -math.pi / 2 + math.pi * j / nv
        for i in range(nu):
            th = 2 * math.pi * i / nu
            p = (hx * spow(math.cos(phi)) * spow(math.cos(th)),
                 hy * spow(math.sin(phi)),
                 hz * spow(math.cos(phi)) * spow(math.sin(th)))
            pts.append(_add(_v(c), _rot(p, rx, ry, rz)))
    top = len(pts)
    pts.append(_add(_v(c), _rot((0, hy, 0), rx, ry, rz)))
    faces = []
    for i in range(nu):  # bottom fan, then rings, then top fan
        faces.append((0, 1 + i, 1 + (i + 1) % nu))
    for j in range(nv - 2):
        a0 = 1 + j * nu
        for i in range(nu):
            faces.append((a0 + i, a0 + nu + i,
                          a0 + nu + (i + 1) % nu, a0 + (i + 1) % nu))
    a0 = 1 + (nv - 2) * nu
    for i in range(nu):
        faces.append((top, a0 + (i + 1) % nu, a0 + i))
    add(group, mat, pts, faces)


def grid(group, mat, fn, nu, nv, flip=False):
    """Parametric surface fn(u, v) -> (x, y, z), u/v in [0, 1].
    Cloth, capes, curved shades. Build two layers with opposite flip
    for cloth, otherwise vertex-color baking goes black on one side."""
    pts = [fn(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)]
    faces = []
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            q = (a, a + 1, a + nu + 2, a + nu + 1)
            faces.append(q[::-1] if flip else q)
    add(group, mat, pts, faces)


def tube(group, mat, pts, radius, n=7):
    """Sweep a round profile along a polyline (vine, rope, chair legs).
    radius may be a callable t->r for tapering."""
    pts = [_v(p) for p in pts]
    rings, prev_x = [], None
    for i, p in enumerate(pts):
        d = _norm(_sub(pts[min(i + 1, len(pts) - 1)], pts[max(i - 1, 0)]))
        if prev_x is None:
            seed = (1.0, 0.0, 0.0) if abs(d[0]) < 0.9 else (0.0, 1.0, 0.0)
            x = _norm(_cross(seed, d))
        else:
            x = _norm(_sub(prev_x, _mul(d, _dot(prev_x, d))))
        prev_x = x
        y = _cross(d, x)
        r = radius(i / (len(pts) - 1)) if callable(radius) else radius
        rings.append([_add(p, _mul(_add(_mul(x, math.cos(2 * math.pi * k / n)),
                                         _mul(y, math.sin(2 * math.pi * k / n))), r))
                      for k in range(n)])
    verts = [p for ring in rings for p in ring]
    faces = []
    for a in range(len(rings) - 1):
        for k in range(n):
            faces.append((a * n + k, a * n + (k + 1) % n,
                          (a + 1) * n + (k + 1) % n, (a + 1) * n + k))
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    add(group, mat, verts, faces)


def extrude(group, mat, poly, d):
    """Extrude a planar polygon along vector d (gable, sign board)."""
    n = len(poly)
    pts = [_v(p) for p in poly] + [_add(_v(p), _v(d)) for p in poly]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    faces += [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    add(group, mat, pts, faces)


# ---------------------------------------------------------------- composites
_WALL_MATS = ["wall_a", "wall_b", "wall_a", "wall_c", "wall_b"]


def plank_wall(group, p0, p1, normal, height, holes=(), thickness=0.16,
               row_h=0.2, mats=None):
    """Horizontal plank wall from p0 to p1 (bottom outer edge), rising
    `height`. holes: (u0, u1, v0, v1) in meters along/up the wall.
    Alternate rows bulge 18mm so the wall catches light unevenly."""
    p0, p1, n = _v(p0), _v(p1), _norm(_v(normal))
    length = _len(_sub(p1, p0))
    u = _mul(_sub(p1, p0), 1.0 / length)
    mats = mats or _WALL_MATS
    cuts = sorted({0.0, height, *[h[2] for h in holes], *[h[3] for h in holes]})
    k = 0
    for lo, hi in zip(cuts, cuts[1:]):
        if hi - lo < 1e-3:
            continue
        rows = max(1, round((hi - lo) / row_h))
        rh = (hi - lo) / rows
        for r in range(rows):
            vm = lo + (r + 0.5) * rh
            segs = [(0.0, length)]
            for h0, h1, hv0, hv1 in holes:
                if hv0 < vm < hv1:
                    segs = [s for a, b in segs
                            for s in ((a, min(b, h0)), (max(a, h1), b))
                            if s[1] - s[0] > 0.01]
            bulge = 0.018 if k % 2 else 0.0
            mat = mats[k % len(mats)]
            ry = math.atan2(-u[2], u[0])
            for a, b in segs:
                c = _add(p0, _add(_mul(u, (a + b) / 2),
                                  _add(_mul(UP, vm),
                                       _mul(n, -(thickness / 2 - bulge / 2)))))
                box(group, mat, c, (b - a, rh + 0.002, thickness + bulge), ry=ry)
            k += 1
    return u


def picture_frame(group, center, w, h, ry=0.0, frame_mat="deep_wood",
                  art_mat="cream", depth=0.035):
    """Frame with non-overlapping rails (overlap = coplanar black blocks)
    plus a recessed art panel. Faces +Z before ry rotation."""
    c = _v(center)
    R = lambda p: _add(c, _rot(p, ry=ry))  # noqa: E731
    t = 0.045
    box(group, frame_mat, R((0, h / 2 - t / 2, 0)), (w, t, depth), ry=ry)
    box(group, frame_mat, R((0, -h / 2 + t / 2, 0)), (w, t, depth), ry=ry)
    box(group, frame_mat, R((-w / 2 + t / 2, 0, 0)), (t, h - 2 * t, depth), ry=ry)
    box(group, frame_mat, R((w / 2 - t / 2, 0, 0)), (t, h - 2 * t, depth), ry=ry)
    box(group, art_mat, R((0, 0, -depth * 0.3)),
        (w - 1.4 * t, h - 1.4 * t, 0.012), ry=ry)


def string_lights(group, p0, p1, sag=0.16, bulbs=7, wire_mat="iron",
                  bulb_mat="glow_hot"):
    """Catenary-ish festoon between two points: sine sag + hanging bulbs."""
    p0, p1 = _v(p0), _v(p1)
    pts = []
    for i in range(25):
        t = i / 24
        p = _add(_mul(p0, 1 - t), _mul(p1, t))
        pts.append(_add(p, (0, -sag * math.sin(math.pi * t), 0)))
    tube(group, wire_mat, pts, 0.006, n=5)
    for i in range(bulbs):
        t = (i + 0.5) / bulbs
        p = _add(_mul(p0, 1 - t), _mul(p1, t))
        p = _add(p, (0, -sag * math.sin(math.pi * t), 0))
        cyl(group, wire_mat, p, _add(p, (0, -0.035, 0)), 0.008, n=6)
        ball(group, bulb_mat, _add(p, (0, -0.065, 0)), (0.026, 0.032, 0.026), sub=2)


def leaf_cluster(group, center, radius=0.16, count=26, mats=("leaf_a", "leaf_b", "leaf_c")):
    """Gaussian puff of small flattened leaf blobs (potted plant crown)."""
    c = _v(center)
    for _ in range(count):
        p = (c[0] + rng.gauss(0, radius * 0.55),
             c[1] + rng.gauss(0, radius * 0.45),
             c[2] + rng.gauss(0, radius * 0.55))
        r = radius * rng.uniform(0.28, 0.45)
        ball(group, rng.choice(mats), p, (r, r * 0.55, r), sub=1, jit=0.25,
             ry=rng.uniform(0, 3.14))


def vine(group, pts, leaf_every=0.14, stem_mat="leaf_c",
         mats=("leaf_a", "leaf_b", "leaf_c")):
    """Stem tube along pts with leaf blobs scattered along it."""
    tube(group, stem_mat, pts, 0.012, n=5)
    pts = [_v(p) for p in pts]
    total = sum(_len(_sub(b, a)) for a, b in zip(pts, pts[1:]))
    steps = max(2, int(total / leaf_every))
    for i in range(steps + 1):
        t = i / steps * (len(pts) - 1)
        j = min(int(t), len(pts) - 2)
        p = _add(_mul(pts[j], 1 - (t - j)), _mul(pts[j + 1], t - j))
        p = _add(p, (rng.uniform(-0.05, 0.05), rng.uniform(-0.03, 0.03),
                     rng.uniform(-0.05, 0.05)))
        r = rng.uniform(0.035, 0.06)
        ball(group, rng.choice(mats), p, (r, r * 0.5, r), sub=1, jit=0.2,
             ry=rng.uniform(0, 3.14))


def potted_plant(group, base, pot_h=0.26, crown_r=0.2, pot_mat="pot"):
    x, y, z = _v(base)
    cyl(group, pot_mat, (x, y, z), (x, y + pot_h, z), 0.11, 0.15, n=12)
    cyl(group, "deep_wood", (x, y + pot_h - 0.02, z),
        (x, y + pot_h + 0.01, z), 0.135, n=12)
    cyl(group, "leaf_c", (x, y + pot_h, z), (x, y + pot_h + crown_r, z),
        0.018, 0.012, n=6)
    leaf_cluster(group, (x, y + pot_h + crown_r * 1.5, z), crown_r)


# ---------------------------------------------------------------- Blender side
def _blender_material(bpy, name):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def put(keys, val):
        for k in keys:
            if k in bsdf.inputs:
                bsdf.inputs[k].default_value = val
                return

    if name in UNLIT:
        put(["Base Color"], (0, 0, 0, 1))
        put(["Specular IOR Level", "Specular"], 0.0)
        put(["Emission Color", "Emission"], (*lin(UNLIT[name]), 1))
        put(["Emission Strength"], 1.0)
    elif name in EMIT:
        hx, s = EMIT[name]
        put(["Base Color"], (0, 0, 0, 1))
        put(["Emission Color", "Emission"], (*lin(hx), 1))
        put(["Emission Strength"], s)
    elif name == "glass":
        put(["Base Color"], (*lin(COL[name]), 1))
        put(["Roughness"], 0.06)
        put(["Transmission Weight", "Transmission"], 1.0)
        put(["IOR"], 1.45)
    else:
        put(["Roughness"], 0.92)
        put(["Specular IOR Level", "Specular"], 0.08)
        put(["Base Color"], (*lin(COL.get(name, "#cccccc")), 1))
    return m


def to_blender(clear=True):
    """Convert buckets to Blender objects. Y-up -> Blender Z-up.
    Returns {group: parent_empty}. Emissive/unlit cast no shadow."""
    import bpy
    if clear:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    B = lambda v: (v[0], -v[2], v[1])  # noqa: E731
    mats, parents = {}, {}
    scn = bpy.context.scene
    for (grp, mat), (vs, fs) in buckets.items():
        if grp not in parents:
            e = bpy.data.objects.new(grp, None)
            e.location = B(origins.get(grp, (0, 0, 0)))
            scn.collection.objects.link(e)
            parents[grp] = e
        o0 = origins.get(grp, (0, 0, 0))
        me = bpy.data.meshes.new(f"{grp}_{mat}")
        me.from_pydata([B(_sub(v, o0)) for v in vs], [], fs)
        me.update()
        if mat not in mats:
            mats[mat] = _blender_material(bpy, mat)
        me.materials.append(mats[mat])
        ob = bpy.data.objects.new(f"{grp}_{mat}", me)
        scn.collection.objects.link(ob)
        ob.parent = parents[grp]
        if mat in UNLIT or mat in EMIT:
            ob.visible_shadow = False
    return parents


def _add_light(bpy, name, kind, loc_yup, color_hex, energy, size=0.1):
    B = lambda v: (v[0], -v[2], v[1])  # noqa: E731
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = lin(color_hex)
    if kind == "POINT":
        data.shadow_soft_size = size
    if kind == "AREA":
        data.shape = "RECTANGLE"
        data.size, data.size_y = 1.6, 1.1
    ob = bpy.data.objects.new(name, data)
    ob.location = B(loc_yup)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def setup_interior(camera_pos=(0, 1.6, 4.2), target=(0, 1.35, 0),
                   vfov_deg=42.0, shift_y=0.0):
    """Warm interior rig from the finished rooms: pinkish ambient,
    big soft key upper-left-front, warm fill right, top glow near wall.
    Camera stays level (verticals vertical); use shift_y for horizon."""
    import bpy
    scn = bpy.context.scene
    w = bpy.data.worlds.new("warm")
    scn.world = w
    if w.node_tree is None:
        w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*lin("#e9cdc6"), 1)
    bg.inputs["Strength"].default_value = 0.95
    key = _add_light(bpy, "key", "AREA", (-1.5, 2.5, 2.6), "#fff0e2", 40)
    fill = _add_light(bpy, "fill", "POINT", (1.9, 1.9, 2.2), "#ffc4b4", 14, 0.4)
    top = _add_light(bpy, "top", "POINT", (0, 2.55, 0.7), "#ffc680", 9, 0.3)
    from mathutils import Vector
    for ob in (key,):
        d = Vector((target[0], -target[2], target[1])) - ob.location
        ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    _setup_camera(bpy, camera_pos, target, vfov_deg, shift_y)
    return {"key": key, "fill": fill, "top": top}


def setup_exterior(camera_pos=(4.6, 1.6, 11.4), target=(0, 1.6, -0.6),
                   vfov_deg=38.0, shift_y=0.05):
    """Sunset exterior: warm low sun + lavender ambient (shadows keep hue)."""
    import bpy
    from mathutils import Vector
    scn = bpy.context.scene
    w = bpy.data.worlds.new("sunset")
    scn.world = w
    if w.node_tree is None:
        w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*lin("#c4b4e4"), 1)
    bg.inputs["Strength"].default_value = 0.8
    sun = _add_light(bpy, "sun", "SUN", (-13, 8, 12), "#ffc293", 3.3)
    sun.data.angle = math.radians(2.5)
    d = Vector((0, 0, 0)) - sun.location
    sun.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    _setup_camera(bpy, camera_pos, target, vfov_deg, shift_y)
    return {"sun": sun}


def _setup_camera(bpy, pos, target, vfov_deg, shift_y):
    from mathutils import Vector
    cam = bpy.data.cameras.new("eye")
    cam.sensor_fit = "HORIZONTAL"
    cam.angle = 2 * math.atan(math.tan(math.radians(vfov_deg / 2)) * 16 / 9)
    cam.shift_y = shift_y
    cam.clip_end = 500
    ob = bpy.data.objects.new("Camera", cam)
    ob.location = (pos[0], -pos[2], pos[1])
    d = Vector((target[0] - pos[0], -(target[2] - pos[2]), target[1] - pos[1]))
    # level camera: zero the vertical component so verticals stay vertical,
    # unless the caller deliberately pitched via a big height difference
    if abs(target[1] - pos[1]) < 0.6:
        d.z = 0
    ob.rotation_euler = d.normalized().to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.scene.camera = ob
    return ob


def render_to(path, samples=48, width=1280, height=720):
    """Cycles CPU, Standard view transform (no tone mapping: the warm
    palette was tuned under Standard; AgX/Filmic greys it out)."""
    import bpy
    scn = bpy.context.scene
    scn.render.engine = "CYCLES"
    scn.cycles.device = "CPU"
    scn.cycles.samples = samples
    scn.cycles.use_denoising = True
    scn.render.resolution_x, scn.render.resolution_y = width, height
    scn.render.resolution_percentage = 100
    scn.render.image_settings.file_format = "PNG"
    scn.view_settings.view_transform = "Standard"
    scn.view_settings.look = "None"
    scn.view_settings.exposure = 0.0
    scn.view_settings.gamma = 1.0
    scn.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def export_glb(path, normals=False, texcoords=False):
    import bpy
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB",
                              export_yup=True, export_normals=normals,
                              export_texcoords=texcoords, export_apply=True)
    return path


if __name__ == "__main__":
    reset()
    box("Demo", "wood_a", (0, 0.5, 0), (2, 1, 0.6))
    rbox("Demo", "cream", (0, 1.15, 0), (0.8, 0.3, 0.5), r=0.08)
    ball("Demo", "glow_hot", (0.6, 1.5, 0.2), 0.09)
    tube("Demo", "leaf_c", [(-0.8, 0, 0.3), (-0.7, 0.8, 0.35), (-0.85, 1.4, 0.3)], 0.02)
    plank_wall("Demo", (-1.5, 0, -0.6), (1.5, 0, -0.6), (0, 0, 1), 2.4,
               holes=[(1.1, 1.9, 0.9, 1.8)])
    string_lights("Demo", (-1.4, 2.2, -0.3), (1.4, 2.2, -0.3))
    potted_plant("Demo", (1.1, 0, 0.4))
    print("helpers self-test:", stats())


def text_label(text, center, size=0.09, mat="cream", name="label"):
    """Real readable text (menu boards, signs) as a flat mesh facing +Z.
    Call AFTER to_blender(). center is Y-up (x, y, z) like everything else.
    Abstract chalk lines read as 'unfinished' — use this instead."""
    import bpy
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = text
    cu.size = size
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.extrude = 0.002
    ob = bpy.data.objects.new(name, cu)
    ob.location = (center[0], -center[2], center[1])
    ob.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.scene.collection.objects.link(ob)
    # convert to mesh so GLB export and vertex-color baking see it
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    mesh_ob = bpy.data.objects.new(name, me)
    mesh_ob.matrix_world = ob.matrix_world
    bpy.context.scene.collection.objects.link(mesh_ob)
    bpy.data.objects.remove(ob)
    me.materials.append(_blender_material(bpy, mat))
    return mesh_ob
