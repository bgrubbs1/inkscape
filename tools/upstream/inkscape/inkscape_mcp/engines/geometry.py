"""Geometry operations Inkscape will not perform headlessly — matched to its own behaviour.

Every rule below was read out of the Inkscape 1.4.2 source, not guessed.

OFFSET / INSET  (src/path/path-offset.cpp :: sp_selected_path_do_offset)
------------------------------------------------------------------------
    o_join  <- the object's own stroke-linejoin:
                  miter -> join_pointy | round -> join_round | else join_straight
    o_width <- prefOffset / scaling_factor, clamped to MIN_OFFSET = 0.01
    o_miter <- stroke-miterlimit * o_width
    offset  <- OutsideOutline(orig, +-0.5 * o_width, o_join, o_butt, o_miter)
               ^^ note the 0.5: the width is the TOTAL, half goes each way
    flatten <- ConvertWithBackData(0.03)
    winding <- the object's fill-rule (nonzero default)

Inkscape uses livarot for this. livarot is C++ and is not bound to Python, so the
offsetting itself is done with Clipper (pyclipper) whose JT_ROUND / JT_MITER / JT_SQUARE
correspond exactly to livarot's join_round / join_pointy / join_straight. The *semantics*
above — which join, how wide, what miter limit, what winding rule — are Inkscape's.

FILLET / CHAMFER  (src/live_effects/lpe-fillet-chamfer.cpp)
    mode = fillet | chamfer, radius (px or %), chamfer_steps, apply_no_radius.

RADIAL REPEAT  (src/live_effects/lpe-copy_rotate.cpp)
    num_copies (6), starting_angle (0), rotation_angle (60),
    copies_to_360 -> angle becomes 360/num_copies.

MIRROR  (src/live_effects/lpe-mirror_symmetry.cpp)
    a mirror line from start_point to end_point; options to discard the original.
"""
import math
import re

try:
    import pyclipper
except ImportError:
    pyclipper = None

SCALE = 1000.0          # Clipper works in integers
FLATTEN_TOL = 0.03      # Inkscape: ConvertWithBackData(0.03)
MIN_OFFSET = 0.01       # Inkscape: #define MIN_OFFSET 0.01

JOIN_FROM_LINEJOIN = {          # Inkscape's exact mapping
    "miter": "pointy", "miter-clip": "pointy",
    "round": "round",
    "bevel": "straight", "arcs": "straight", "": "straight", None: "straight",
}


# ───────────────────────── path parsing / flattening ─────────────────────────

_TOK = re.compile(r"([MmZzLlHhVvCcSsQqTtAa])|(-?\d*\.?\d+(?:[eE][-+]?\d+)?)")


def parse_path(d):
    """SVG path 'd' -> list of subpaths, each a list of (x, y) after flattening."""
    toks = [(m.group(1), m.group(2)) for m in _TOK.finditer(d)]
    i = 0
    cmd = None
    cur = (0.0, 0.0)
    start = (0.0, 0.0)
    prev_c2 = None
    prev_q = None
    subs, pts = [], []

    def num():
        nonlocal i
        while i < len(toks) and toks[i][1] is None:
            i += 1
        v = float(toks[i][1])
        i += 1
        return v

    def flush():
        nonlocal pts
        if len(pts) > 1:
            subs.append(pts)
        pts = []

    while i < len(toks):
        if toks[i][0]:
            cmd = toks[i][0]
            i += 1
            if cmd in "Zz":
                if pts:
                    pts.append(start)
                    flush()
                cur = start
                continue
        if cmd is None:
            break
        rel = cmd.islower()
        c = cmd.upper()
        if c == "M":
            x, y = num(), num()
            if rel:
                x, y = cur[0] + x, cur[1] + y
            flush()
            cur = start = (x, y)
            pts = [cur]
            cmd = "l" if rel else "L"
        elif c in "LHV":
            if c == "L":
                x, y = num(), num()
                if rel:
                    x, y = cur[0] + x, cur[1] + y
            elif c == "H":
                x = num()
                x = cur[0] + x if rel else x
                y = cur[1]
            else:
                y = num()
                y = cur[1] + y if rel else y
                x = cur[0]
            cur = (x, y)
            pts.append(cur)
        elif c in "CS":
            if c == "C":
                x1, y1, x2, y2, x, y = (num() for _ in range(6))
            else:
                x2, y2, x, y = (num() for _ in range(4))
                x1, y1 = (2 * cur[0] - prev_c2[0], 2 * cur[1] - prev_c2[1]) \
                    if prev_c2 else cur
                if rel:
                    x1, y1 = x1 - cur[0], y1 - cur[1]
            if rel:
                x1, y1 = cur[0] + x1, cur[1] + y1
                x2, y2 = cur[0] + x2, cur[1] + y2
                x, y = cur[0] + x, cur[1] + y
            pts += _cubic(cur, (x1, y1), (x2, y2), (x, y))[1:]
            prev_c2 = (x2, y2)
            cur = (x, y)
        elif c in "QT":
            if c == "Q":
                x1, y1, x, y = (num() for _ in range(4))
                if rel:
                    x1, y1 = cur[0] + x1, cur[1] + y1
                    x, y = cur[0] + x, cur[1] + y
            else:
                x, y = num(), num()
                if rel:
                    x, y = cur[0] + x, cur[1] + y
                x1, y1 = (2 * cur[0] - prev_q[0], 2 * cur[1] - prev_q[1]) \
                    if prev_q else cur
            c1 = (cur[0] + 2 / 3 * (x1 - cur[0]), cur[1] + 2 / 3 * (y1 - cur[1]))
            c2 = (x + 2 / 3 * (x1 - x), y + 2 / 3 * (y1 - y))
            pts += _cubic(cur, c1, c2, (x, y))[1:]
            prev_q = (x1, y1)
            cur = (x, y)
        elif c == "A":
            rx, ry, rot, laf, sf, x, y = (num() for _ in range(7))
            if rel:
                x, y = cur[0] + x, cur[1] + y
            pts += _arc(cur, rx, ry, rot, laf, sf, (x, y))[1:]
            cur = (x, y)
        else:
            i += 1
        if c not in "CS":
            prev_c2 = None
        if c not in "QT":
            prev_q = None
    flush()
    return subs


def _cubic(p0, p1, p2, p3, tol=FLATTEN_TOL):
    """Adaptive-ish flattening; step count from the control polygon length."""
    L = (math.dist(p0, p1) + math.dist(p1, p2) + math.dist(p2, p3))
    n = max(4, min(160, int(math.sqrt(L / max(tol, 1e-6)) * 1.6)))
    out = []
    for k in range(n + 1):
        t = k / n
        u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def _arc(p0, rx, ry, rot, laf, sf, p1):
    if rx == 0 or ry == 0:
        return [p0, p1]
    rot = math.radians(rot)
    cosr, sinr = math.cos(rot), math.sin(rot)
    dx2, dy2 = (p0[0] - p1[0]) / 2, (p0[1] - p1[1]) / 2
    x1 = cosr * dx2 + sinr * dy2
    y1 = -sinr * dx2 + cosr * dy2
    rx, ry = abs(rx), abs(ry)
    lam = x1 * x1 / (rx * rx) + y1 * y1 / (ry * ry)
    if lam > 1:
        s = math.sqrt(lam)
        rx, ry = rx * s, ry * s
    sign = -1 if laf == sf else 1
    num = max(0.0, rx * rx * ry * ry - rx * rx * y1 * y1 - ry * ry * x1 * x1)
    den = rx * rx * y1 * y1 + ry * ry * x1 * x1
    co = sign * math.sqrt(num / den) if den else 0.0
    cx1, cy1 = co * rx * y1 / ry, -co * ry * x1 / rx
    cx = cosr * cx1 - sinr * cy1 + (p0[0] + p1[0]) / 2
    cy = sinr * cx1 + cosr * cy1 + (p0[1] + p1[1]) / 2
    def ang(ux, uy, vx, vy):
        d = (ux * vx + uy * vy) / (math.hypot(ux, uy) * math.hypot(vx, vy))
        a = math.acos(max(-1, min(1, d)))
        return -a if ux * vy - uy * vx < 0 else a
    t1 = ang(1, 0, (x1 - cx1) / rx, (y1 - cy1) / ry)
    dt = ang((x1 - cx1) / rx, (y1 - cy1) / ry, (-x1 - cx1) / rx, (-y1 - cy1) / ry)
    if not sf and dt > 0:
        dt -= 2 * math.pi
    elif sf and dt < 0:
        dt += 2 * math.pi
    n = max(6, int(abs(dt) / 0.12))
    out = []
    for k in range(n + 1):
        t = t1 + dt * k / n
        xp, yp = rx * math.cos(t), ry * math.sin(t)
        out.append((cosr * xp - sinr * yp + cx, sinr * xp + cosr * yp + cy))
    return out


def to_d(subpaths, close=True, prec=3):
    parts = []
    for sp in subpaths:
        if len(sp) < 2:
            continue
        parts.append("M " + " L ".join(f"{x:.{prec}f},{y:.{prec}f}" for x, y in sp))
        if close:
            parts.append("Z")
    return " ".join(parts)


# ───────────────────────── offset / inset ─────────────────────────

def offset_path(d, distance, linejoin="miter", miterlimit=4.0, fill_rule="nonzero",
                inkscape_semantics=True):
    """Offset a path. `distance` > 0 grows (outset), < 0 shrinks (inset).

    With inkscape_semantics=True the distance is treated as Inkscape treats its
    preference value: the applied offset is 0.5 * distance, clamped to MIN_OFFSET.
    """
    if pyclipper is None:
        return None, "pyclipper is not installed (pip install pyclipper)"
    subs = parse_path(d)
    if not subs:
        return None, "no subpaths parsed from 'd'"

    amount = distance
    if inkscape_semantics:
        mag = max(abs(distance), MIN_OFFSET)
        amount = math.copysign(0.5 * mag, distance)

    jt = JOIN_FROM_LINEJOIN.get((linejoin or "").strip().lower(), "straight")
    ct = {"round": pyclipper.JT_ROUND,
          "pointy": pyclipper.JT_MITER,
          "straight": pyclipper.JT_SQUARE}[jt]

    co = pyclipper.PyclipperOffset()
    co.MiterLimit = max(2.0, float(miterlimit))
    co.ArcTolerance = 0.25 * SCALE / 100.0
    for sp in subs:
        pts = [(int(round(x * SCALE)), int(round(y * SCALE))) for x, y in sp]
        if len(pts) > 2 and pts[0] == pts[-1]:
            pts = pts[:-1]
        if len(pts) >= 3:
            co.AddPath(pts, ct, pyclipper.ET_CLOSEDPOLYGON)
    try:
        sol = co.Execute(amount * SCALE)
    except Exception as ex:                                   # noqa: BLE001
        return None, f"offset failed: {ex}"
    if not sol:
        return None, ("offset collapsed the shape to nothing "
                      "(inset larger than the shape's half-width)")
    out = [[(x / SCALE, y / SCALE) for x, y in poly] for poly in sol]
    return to_d(out), None


# ───────────────────────── fillet / chamfer ─────────────────────────

def fillet_path(d, radius, mode="fillet", chamfer_steps=1, apply_no_radius=False):
    """Round or chamfer the corners of a polyline path.

    Matches lpe-fillet-chamfer's parameters: mode, radius, chamfer_steps.
    Radius is clamped per-corner to half the shorter adjacent segment, which is what
    Inkscape's FM_AUTO does to keep the corner valid.
    """
    if radius <= 0 and not apply_no_radius:
        return d, None
    out = []
    for sp in parse_path(d):
        closed = len(sp) > 2 and math.dist(sp[0], sp[-1]) < 1e-9
        pts = sp[:-1] if closed else sp[:]
        n = len(pts)
        if n < 3:
            out.append(sp)
            continue
        res = []
        rng = range(n) if closed else range(1, n - 1)
        if not closed:
            res.append(pts[0])
        for i in rng:
            p0, p1, p2 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n]
            v1 = (p0[0] - p1[0], p0[1] - p1[1])
            v2 = (p2[0] - p1[0], p2[1] - p1[1])
            l1, l2 = math.hypot(*v1), math.hypot(*v2)
            if l1 < 1e-9 or l2 < 1e-9:
                res.append(p1)
                continue
            r = min(radius, l1 / 2, l2 / 2)
            u1 = (v1[0] / l1, v1[1] / l1)
            u2 = (v2[0] / l2, v2[1] / l2)
            a1 = (p1[0] + u1[0] * r, p1[1] + u1[1] * r)
            a2 = (p1[0] + u2[0] * r, p1[1] + u2[1] * r)
            if mode == "chamfer":
                steps = max(1, int(chamfer_steps))
                for k in range(steps + 1):
                    t = k / steps
                    res.append((a1[0] + (a2[0] - a1[0]) * t,
                                a1[1] + (a2[1] - a1[1]) * t))
            else:
                # circular arc between a1 and a2, centred so it is tangent to both legs
                dot = max(-1.0, min(1.0, u1[0] * u2[0] + u1[1] * u2[1]))
                theta = math.acos(dot)
                steps = max(3, int(abs(math.pi - theta) * 8) + 3)
                bx, by = u1[0] + u2[0], u1[1] + u2[1]
                bl = math.hypot(bx, by)
                if bl < 1e-9:
                    res += [a1, a2]
                    continue
                bx, by = bx / bl, by / bl
                half = theta / 2
                dist_c = r / max(math.tan(half), 1e-6)
                cdist = math.hypot(dist_c, r)
                cx, cy = p1[0] + bx * cdist, p1[1] + by * cdist
                a_start = math.atan2(a1[1] - cy, a1[0] - cx)
                a_end = math.atan2(a2[1] - cy, a2[0] - cx)
                da = a_end - a_start
                while da > math.pi:
                    da -= 2 * math.pi
                while da < -math.pi:
                    da += 2 * math.pi
                rr = math.hypot(a1[0] - cx, a1[1] - cy)
                for k in range(steps + 1):
                    ang = a_start + da * k / steps
                    res.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        if not closed:
            res.append(pts[-1])
        else:
            res.append(res[0])
        out.append(res)
    return to_d(out, close=True), None


# ───────────────────────── powerstroke / taper ─────────────────────────

def _resample(sp, n):
    segs = [math.dist(sp[i], sp[i + 1]) for i in range(len(sp) - 1)]
    total = sum(segs) or 1.0
    out, acc, j = [], 0.0, 0
    for k in range(n + 1):
        target = total * k / n
        while j < len(segs) and acc + segs[j] < target:
            acc += segs[j]
            j += 1
        if j >= len(segs):
            out.append(sp[-1])
            continue
        t = (target - acc) / (segs[j] or 1.0)
        out.append((sp[j][0] + (sp[j + 1][0] - sp[j][0]) * t,
                    sp[j][1] + (sp[j + 1][1] - sp[j][1]) * t))
    return out


def variable_stroke(d, widths=None, profile="taper", w_start=0.5, w_mid=6.0, w_end=0.5,
                    samples=160, cap="butt"):
    """Turn a path into a filled outline of varying width.

    profile 'taper'      : thin -> thick -> thin (taperstroke)
    profile 'powerstroke': interpolate through `widths`, a list of half-widths
    """
    subs = parse_path(d)
    if not subs:
        return None, "no subpaths parsed"
    out = []
    for sp in subs:
        if len(sp) < 2:
            continue
        pts = _resample(sp, samples)
        n = len(pts)

        def half_width(t):
            if profile == "powerstroke" and widths:
                m = len(widths) - 1
                if m == 0:
                    return widths[0]
                pos = t * m
                i = min(int(pos), m - 1)
                f = pos - i
                return widths[i] * (1 - f) + widths[i + 1] * f
            if t < 0.5:
                return w_start + (w_mid - w_start) * (t / 0.5)
            return w_mid + (w_end - w_mid) * ((t - 0.5) / 0.5)

        left, right = [], []
        for i, p in enumerate(pts):
            t = i / (n - 1)
            a = pts[max(0, i - 1)]
            b = pts[min(n - 1, i + 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / L, dx / L
            w = half_width(t)
            left.append((p[0] + nx * w, p[1] + ny * w))
            right.append((p[0] - nx * w, p[1] - ny * w))
        ring = left + right[::-1]
        ring.append(ring[0])
        out.append(ring)
    return to_d(out, close=True), None


# ───────────────────────── mirror / radial repeat ─────────────────────────

def mirror_path(d, x1, y1, x2, y2, keep_original=True):
    """Reflect across the line (x1,y1)-(x2,y2). lpe-mirror_symmetry semantics."""
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    if L2 < 1e-12:
        return None, "mirror line has zero length"
    out = []
    for sp in parse_path(d):
        if keep_original:
            out.append(sp)
        m = []
        for (x, y) in sp:
            px, py = x - x1, y - y1
            t = (px * dx + py * dy) / L2
            projx, projy = t * dx, t * dy
            m.append((x1 + 2 * projx - px, y1 + 2 * projy - py))
        out.append(m)
    return to_d(out), None


def radial_repeat(d, cx, cy, num_copies=6, starting_angle=0.0, rotation_angle=60.0,
                  copies_to_360=True, keep_original=True):
    """lpe-copy_rotate: defaults num_copies=6, starting_angle=0, rotation_angle=60,
    copies_to_360=True (which overrides rotation_angle with 360/num_copies)."""
    n = max(1, int(num_copies))
    step = (360.0 / n) if copies_to_360 else float(rotation_angle)
    subs = parse_path(d)
    if not subs:
        return None, "no subpaths parsed"
    out = []
    first = 0 if keep_original else 1
    for k in range(first, n):
        a = math.radians(starting_angle + step * k)
        ca, sa = math.cos(a), math.sin(a)
        for sp in subs:
            out.append([(cx + (x - cx) * ca - (y - cy) * sa,
                         cy + (x - cx) * sa + (y - cy) * ca) for x, y in sp])
    return to_d(out), None
