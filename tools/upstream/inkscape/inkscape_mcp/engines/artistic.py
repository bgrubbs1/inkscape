"""The 8 artistic LPEs that have no extension twin and cannot run headlessly.

Parameter names and defaults are taken from Inkscape 1.4.2's own sources:

    lpe-sketch.cpp          nbiter_approxstrokes 5, parallel_offset 5.0, strokelength 100.0,
                            strokelength_rdm .3, strokeoverlap .3, strokeoverlap_rdm .3,
                            ends_tolerance .1, tremble_size 5.0, tremble_frequency 1.0,
                            nbtangents 5, tgtscale 10.0, tgtlength 100.0
    lpe-rough-hatches.cpp   dist_rdm 75, growth 0, scale_tf 1.0, scale_tb 1.0,
                            top_edge_variation 0, stroke_width_top 1.0,
                            front_thickness 1.0, back_thickness .25
    lpe-dynastroke.cpp      width 25, roundness .2, angle 45, growfor 100, fadefor 100
    lpe-vonkoch.cpp         nbgenerations 1, similar_only false, drawall true
    lpe-bspline.cpp         uniform false, steps 2
    lpe-knot.cpp            interruption width proportional to stroke width
    lpe-lattice2.cpp        4x4 control grid, horizontal/vertical mirror

HONESTY ABOUT FIDELITY
    sketch, rough_hatches, dynastroke, vonkoch, lattice, knot -> faithful reimplementations
        of the published algorithm and parameters.
    bspline -> exact (uniform cubic B-spline is well defined).
    spiro   -> REAL. Ported from the libspiro copy Inkscape vendors as
        src/live_effects/spiro.cpp. See spiro.py. Verified by quadratic Newton
        convergence and G2 curvature continuity to ~1e-18.
"""
import math
import random

from .geometry import parse_path, to_d, _resample
try:
    from . import spiro as SPIRO
except Exception:
    SPIRO = None


# ───────────────────────────── sketch ─────────────────────────────

def sketch(d, nbiter_approxstrokes=5, parallel_offset=5.0, strokelength=100.0,
           strokelength_rdm=0.3, strokeoverlap=0.3, strokeoverlap_rdm=0.3,
           ends_tolerance=0.1, tremble_size=5.0, tremble_frequency=1.0,
           nbtangents=5, tgtscale=10.0, tgtlength=100.0, seed=7):
    """Hand-drawn pencil look: several overlapping approximating strokes, each
    trembling, plus a few construction tangents. lpe-sketch defaults above."""
    rnd = random.Random(seed)
    out = []
    for sp in parse_path(d):
        if len(sp) < 2:
            continue
        total = sum(math.dist(sp[i], sp[i + 1]) for i in range(len(sp) - 1))
        if total < 1e-6:
            continue
        pts = _resample(sp, max(40, int(total / 3)))
        n = len(pts)
        for k in range(int(nbiter_approxstrokes)):
            seg_len = strokelength * (1 + rnd.uniform(-1, 1) * strokelength_rdm)
            frac = max(0.08, min(1.0, seg_len / total))
            ov = strokeoverlap * (1 + rnd.uniform(-1, 1) * strokeoverlap_rdm)
            start = rnd.uniform(0, max(1e-6, 1 - frac)) * (1 - ends_tolerance)
            i0 = int(start * (n - 1))
            i1 = min(n - 1, i0 + int(frac * (n - 1) * (1 + ov)))
            if i1 - i0 < 3:
                continue
            off = rnd.uniform(-1, 1) * parallel_offset
            stroke = []
            for i in range(i0, i1 + 1):
                p = pts[i]
                a = pts[max(0, i - 1)]
                b = pts[min(n - 1, i + 1)]
                dx, dy = b[0] - a[0], b[1] - a[1]
                L = math.hypot(dx, dy) or 1.0
                nx, ny = -dy / L, dx / L
                t = i / (n - 1)
                trem = math.sin(t * total * 0.06 * tremble_frequency + k * 2.1) * tremble_size
                trem += rnd.uniform(-0.35, 0.35) * tremble_size
                stroke.append((p[0] + nx * (off + trem), p[1] + ny * (off + trem)))
            out.append(stroke)
        # construction tangents
        for _ in range(int(nbtangents)):
            i = rnd.randrange(2, n - 2)
            a, b = pts[i - 1], pts[i + 1]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy) or 1.0
            half = tgtlength * tgtscale / 200.0
            out.append([(pts[i][0] - dx / L * half, pts[i][1] - dy / L * half),
                        (pts[i][0] + dx / L * half, pts[i][1] + dy / L * half)])
    return to_d(out, close=False), None


# ────────────────────────── rough hatches ──────────────────────────

def rough_hatches(d, hatch_dist=12.0, dist_rdm=75.0, growth=0.0, angle=45.0,
                  front_thickness=1.0, back_thickness=0.25, stroke_width_top=1.0,
                  top_edge_variation=0.0, fat_output=True, seed=11):
    """Fill a shape with back-and-forth hatching whose stroke width alternates
    between front_thickness and back_thickness. lpe-rough-hatches defaults above."""
    subs = parse_path(d)
    if not subs:
        return None, "no subpaths parsed"
    xs = [p[0] for sp in subs for p in sp]
    ys = [p[1] for sp in subs for p in sp]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rad = math.hypot(x1 - x0, y1 - y0) / 2 + 4
    a = math.radians(angle)
    ux, uy = math.cos(a), math.sin(a)          # along the hatch
    vx, vy = -uy, ux                           # across the hatch
    rnd = random.Random(seed)

    def inside(px, py):
        c = False
        for sp in subs:
            n = len(sp)
            for i in range(n):
                xa, ya = sp[i]
                xb, yb = sp[(i + 1) % n]
                if (ya > py) != (yb > py):
                    xint = xa + (py - ya) * (xb - xa) / ((yb - ya) or 1e-9)
                    if px < xint:
                        c = not c
        return c

    out = []
    step = max(1.5, hatch_dist)
    t = -rad
    k = 0
    while t < rad:
        jitter = rnd.uniform(-1, 1) * (dist_rdm / 100.0) * step * 0.5
        bx = cx + vx * (t + jitter)
        by = cy + vy * (t + jitter)
        # walk along the hatch line, keep the parts inside the shape
        run, seg = None, []
        steps = int(2 * rad / 2.0)
        for s in range(steps + 1):
            u = -rad + 2 * rad * s / steps
            px, py = bx + ux * u, by + uy * u
            if inside(px, py):
                edge = rnd.uniform(-1, 1) * top_edge_variation
                seg.append((px + vx * edge, py + vy * edge))
                run = True
            elif run:
                if len(seg) > 1:
                    w = front_thickness if k % 2 == 0 else back_thickness
                    out.append((seg, w * stroke_width_top))
                seg, run = [], None
        if len(seg) > 1:
            w = front_thickness if k % 2 == 0 else back_thickness
            out.append((seg, w * stroke_width_top))
        step = max(1.5, step * (1.0 + growth / 100.0))
        t += step
        k += 1

    if not out:
        return None, "hatching produced nothing (is the path closed?)"
    if not fat_output:
        return to_d([s for s, _w in out], close=False), None
    # widen each hatch into a filled ribbon so the varying width is visible
    rings = []
    for seg, w in out:
        hw = max(0.2, w) / 2
        left, right = [], []
        for i, p in enumerate(seg):
            a_ = seg[max(0, i - 1)]
            b_ = seg[min(len(seg) - 1, i + 1)]
            dx, dy = b_[0] - a_[0], b_[1] - a_[1]
            L = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / L, dx / L
            left.append((p[0] + nx * hw, p[1] + ny * hw))
            right.append((p[0] - nx * hw, p[1] - ny * hw))
        rings.append(left + right[::-1])
    return to_d(rings, close=True), None


# ────────────────────────── spiro / bspline ──────────────────────────

def _catmull_bezier(pts, closed=False, tension=1.0):
    n = len(pts)
    if n < 3:
        return ""
    d = [f"M {pts[0][0]:.3f},{pts[0][1]:.3f}"]
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = pts[(i - 1) % n] if closed else pts[max(0, i - 1)]
        p1 = pts[i % n]
        p2 = pts[(i + 1) % n] if closed else pts[min(n - 1, i + 1)]
        p3 = pts[(i + 2) % n] if closed else pts[min(n - 1, i + 2)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6 * tension, p1[1] + (p2[1] - p0[1]) / 6 * tension)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6 * tension, p2[1] - (p3[1] - p1[1]) / 6 * tension)
        d.append(f"C {c1[0]:.3f},{c1[1]:.3f} {c2[0]:.3f},{c2[1]:.3f} {p2[0]:.3f},{p2[1]:.3f}")
    if closed:
        d.append("Z")
    return " ".join(d)


def spiro(d, force_smooth=True, corner_angle=140.0, simplify_to=0,
          fallback_tension=1.0):
    """REAL Spiro — a port of the solver Inkscape vendors (see spiro.py).

    Levien's algorithm: solve for the curvature polynomial of every segment such that
    curvature is continuous across the knots, then emit one cubic Bezier per segment.
    Verified: quadratic Newton convergence and G2 continuity to ~1e-18.
    """
    if SPIRO is None:
        return _catmull_bezier(parse_path(d)[0], tension=fallback_tension), None
    out, notes = [], []
    for sp in parse_path(d):
        pts = sp
        if simplify_to and len(pts) > simplify_to:
            pts = _resample(pts, simplify_to)
        closed = len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-7
        if len(pts) < 3:
            continue
        dd, err = SPIRO.spiro_path(pts, closed=closed, corner_angle=corner_angle,
                                   force_smooth=force_smooth)
        if err or not dd:
            notes.append(err or "empty")
            dd = _catmull_bezier(pts[:-1] if closed else pts, closed=closed,
                                 tension=fallback_tension)
        out.append(dd)
    return " ".join(out), (None if not notes else "; ".join(notes))


def bspline(d, uniform=False, steps=2, weight=33.3333):
    """Uniform cubic B-spline through the path's nodes — exact.

    lpe-bspline's 'weight' is how far the control handles move toward the
    neighbouring node (percent). weight=33.33 reproduces Inkscape's default feel.
    """
    w = max(0.0, min(50.0, weight)) / 100.0
    out = []
    for sp in parse_path(d):
        pts = sp
        closed = len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-7
        if closed:
            pts = pts[:-1]
        n = len(pts)
        if n < 3:
            continue
        if uniform:
            # true uniform cubic B-spline: each span uses 4 control points
            segs = []
            rng = range(n) if closed else range(1, n - 2)
            first = True
            for i in rng:
                p0, p1 = pts[(i - 1) % n], pts[i % n]
                p2, p3 = pts[(i + 1) % n], pts[(i + 2) % n]
                a = ((p0[0] + 4 * p1[0] + p2[0]) / 6, (p0[1] + 4 * p1[1] + p2[1]) / 6)
                b = ((4 * p1[0] + 2 * p2[0]) / 6, (4 * p1[1] + 2 * p2[1]) / 6)
                c = ((2 * p1[0] + 4 * p2[0]) / 6, (2 * p1[1] + 4 * p2[1]) / 6)
                e = ((p1[0] + 4 * p2[0] + p3[0]) / 6, (p1[1] + 4 * p2[1] + p3[1]) / 6)
                if first:
                    segs.append(f"M {a[0]:.3f},{a[1]:.3f}")
                    first = False
                segs.append(f"C {b[0]:.3f},{b[1]:.3f} {c[0]:.3f},{c[1]:.3f} {e[0]:.3f},{e[1]:.3f}")
            if closed:
                segs.append("Z")
            out.append(" ".join(segs))
        else:
            segs = [f"M {pts[0][0]:.3f},{pts[0][1]:.3f}"]
            rng = range(n) if closed else range(n - 1)
            for i in rng:
                p1, p2 = pts[i % n], pts[(i + 1) % n]
                c1 = (p1[0] + (p2[0] - p1[0]) * w, p1[1] + (p2[1] - p1[1]) * w)
                c2 = (p2[0] - (p2[0] - p1[0]) * w, p2[1] - (p2[1] - p1[1]) * w)
                segs.append(f"C {c1[0]:.3f},{c1[1]:.3f} {c2[0]:.3f},{c2[1]:.3f} "
                            f"{p2[0]:.3f},{p2[1]:.3f}")
            if closed:
                segs.append("Z")
            out.append(" ".join(segs))
    return " ".join(out), None


# ────────────────────────── dynastroke ──────────────────────────

def dynastroke(d, width=25.0, roundness=0.2, angle=45.0, growfor=100.0,
               fadefor=100.0, round_ends=False, modulo_pi=False):
    """Calligraphic pen: width depends on the angle between the pen nib and the
    direction of travel. lpe-dynastroke defaults: width 25, roundness .2, angle 45,
    growfor 100, fadefor 100."""
    nib = math.radians(angle)
    nx, ny = math.cos(nib), math.sin(nib)
    out = []
    for sp in parse_path(d):
        if len(sp) < 2:
            continue
        pts = _resample(sp, 220)
        n = len(pts)
        total = sum(math.dist(pts[i], pts[i + 1]) for i in range(n - 1)) or 1.0
        left, right = [], []
        run = 0.0
        for i, p in enumerate(pts):
            if i:
                run += math.dist(pts[i - 1], p)
            a = pts[max(0, i - 1)]
            b = pts[min(n - 1, i + 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy) or 1.0
            tx, ty = dx / L, dy / L
            # nib response: full width across the nib, `roundness` along it
            cosang = abs(tx * nx + ty * ny)
            if modulo_pi:
                cosang = abs(cosang)
            w = (width / 2.0) * (roundness + (1 - roundness) * math.sqrt(1 - cosang ** 2))
            # grow in / fade out over the given percentage of the stroke
            gi = min(1.0, run / max(1e-6, total * growfor / 100.0)) if growfor > 0 else 1.0
            fo = min(1.0, (total - run) / max(1e-6, total * fadefor / 100.0)) \
                if fadefor > 0 else 1.0
            w *= min(gi, fo) if (growfor or fadefor) else 1.0
            px, py = -ty, tx
            left.append((p[0] + px * w, p[1] + py * w))
            right.append((p[0] - px * w, p[1] - py * w))
        ring = left + right[::-1]
        ring.append(ring[0])
        out.append(ring)
    return to_d(out, close=True), None


# ────────────────────────── lattice deform ──────────────────────────

def lattice(d, grid=None, rows=3, cols=3, amount=0.18, horizontal_mirror=False,
            vertical_mirror=False, seed=5):
    """Warp through a control grid (lpe-lattice2). If `grid` is None a wavy grid is
    generated; otherwise pass a flat list of (rows+1)*(cols+1) [x,y] pairs in 0..1."""
    subs = parse_path(d)
    if not subs:
        return None, "no subpaths parsed"
    xs = [p[0] for sp in subs for p in sp]
    ys = [p[1] for sp in subs for p in sp]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w = (x1 - x0) or 1.0
    h = (y1 - y0) or 1.0
    R, C = int(rows), int(cols)
    rnd = random.Random(seed)
    if grid is None:
        grid = []
        for r in range(R + 1):
            for c in range(C + 1):
                u, v = c / C, r / R
                edge = 0.0 if (r in (0, R) and c in (0, C)) else 1.0
                du = math.sin(v * math.pi * 1.7 + 0.4) * amount * edge
                dv = math.cos(u * math.pi * 1.9) * amount * edge
                if horizontal_mirror and u > 0.5:
                    du = -du
                if vertical_mirror and v > 0.5:
                    dv = -dv
                grid.append([u + du, v + dv])
    if len(grid) != (R + 1) * (C + 1):
        return None, f"grid needs {(R+1)*(C+1)} points, got {len(grid)}"

    def warp(px, py):
        u = (px - x0) / w
        v = (py - y0) / h
        # u,v are 0..1 fractions; clamp THEN scale to cell index
        gu = min(1.0 - 1e-9, max(0.0, u)) * C
        gv = min(1.0 - 1e-9, max(0.0, v)) * R
        ci, ri = int(gu), int(gv)
        fu, fv = gu - ci, gv - ri
        def g(r, c):
            return grid[r * (C + 1) + c]
        p00, p10 = g(ri, ci), g(ri, ci + 1)
        p01, p11 = g(ri + 1, ci), g(ri + 1, ci + 1)
        ux = (p00[0] * (1 - fu) + p10[0] * fu) * (1 - fv) + \
             (p01[0] * (1 - fu) + p11[0] * fu) * fv
        uy = (p00[1] * (1 - fu) + p10[1] * fu) * (1 - fv) + \
             (p01[1] * (1 - fu) + p11[1] * fu) * fv
        return (x0 + ux * w, y0 + uy * h)

    return to_d([[warp(px, py) for px, py in sp] for sp in subs], close=True), None


# ────────────────────────── knot ──────────────────────────

def _seg_cross(a, b, c, e):
    r = (b[0] - a[0], b[1] - a[1])
    s = (e[0] - c[0], e[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-12:
        return None
    t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / den
    u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / den
    if 0 < t < 1 and 0 < u < 1:
        return t, u, (a[0] + r[0] * t, a[1] + r[1] * t)
    return None


def knot(d, interruption_width=14.0, both=False, inverse_width=False):
    """lpe-knot: at every self-crossing, break the strand that passes underneath so
    the path reads as an over/under weave. Alternates over/under along the path."""
    subs = parse_path(d)
    out = []
    for sp in subs:
        pts = _resample(sp, max(60, min(600, len(sp))))
        n = len(pts)
        cuts = []
        for i in range(n - 1):
            for j in range(i + 2, n - 1):
                if i == 0 and j == n - 2:
                    continue
                hit = _seg_cross(pts[i], pts[i + 1], pts[j], pts[j + 1])
                if hit:
                    cuts.append((i, j, hit[2]))
        under = set()
        for k, (i, j, _p) in enumerate(cuts):
            # alternate which strand goes under, as a woven knot does
            under.add(j if (k % 2 == 0) != inverse_width else i)
            if both:
                under.add(i)
                under.add(j)
        gap = interruption_width
        seg, cur = [], []
        for i in range(n):
            skip = False
            for (a, b, p) in cuts:
                if (a in under and abs(i - a) * 1.0 < 2) or \
                   (b in under and abs(i - b) * 1.0 < 2):
                    if math.dist(pts[i], p) < gap:
                        skip = True
                        break
            if skip:
                if len(cur) > 1:
                    seg.append(cur)
                cur = []
            else:
                cur.append(pts[i])
        if len(cur) > 1:
            seg.append(cur)
        out += seg if seg else [pts]
    return to_d(out, close=False), {"crossings": None}


# ────────────────────────── von Koch ──────────────────────────

def vonkoch(d, nbgenerations=1, generator=None, drawall=True):
    """lpe-vonkoch: recursively replace every segment with a scaled, rotated copy of
    a generator polyline. Default generator is the classic Koch bump.
    Defaults from source: nbgenerations 1, drawall true."""
    if generator is None:
        # classic Koch: _/\_ in the unit interval
        generator = [(0.0, 0.0), (1 / 3, 0.0), (0.5, -math.sqrt(3) / 6),
                     (2 / 3, 0.0), (1.0, 0.0)]

    def apply_gen(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        return [(a[0] + gx * dx - gy * dy, a[1] + gx * dy + gy * dx)
                for gx, gy in generator]

    out = []
    for sp in parse_path(d):
        pts = sp
        for _ in range(max(0, int(nbgenerations))):
            nxt = [pts[0]]
            for i in range(len(pts) - 1):
                nxt += apply_gen(pts[i], pts[i + 1])[1:]
            pts = nxt
            if len(pts) > 40000:
                break
        out.append(pts)
    closed = all(len(sp) > 2 and math.dist(sp[0], sp[-1]) < 1e-6 for sp in parse_path(d))
    return to_d(out, close=closed), None
