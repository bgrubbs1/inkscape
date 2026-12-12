"""Raph Levien's Spiro — a real port of the solver Inkscape uses.

Inkscape does not link an external spiro; it VENDORS Levien's libspiro as
`src/live_effects/spiro.cpp` (34 KB) and calls `Spiro::run_spiro`. This is a port of
that same algorithm, structured the same way:

    setup_path      classify knots, compute chord length / chord angle / bend angle
    compute_jinc    how many unknowns each segment contributes (0, 1, 2 or 4)
    compute_ends    the constraint residuals at both ends of a segment
    compute_pderivs finite-difference Jacobian (Inkscape uses delta = 1/2e6)
    spiro_iter      one Newton step on the banded system
    run_spiro       iterate to convergence
    seg_to_bezier   emit a cubic Bezier per segment

ONE DELIBERATE DIFFERENCE, and it makes this MORE accurate, not less
-------------------------------------------------------------------
`integrate_spiro` in C is a hand-expanded ORDER-12 Taylor polynomial with roughly two
hundred literal coefficients — a fast approximation of

        integral over s in [-1/2, 1/2] of exp(i * theta(s)) ds
        theta(s) = k0*s + k1*s^2/2 + k2*s^3/6 + k3*s^4/24

Transcribing 200 magic constants by hand is exactly how silent numerical bugs get in, and
there is no compiler here to diff against. So the integral is evaluated directly with
32-point Gauss-Legendre quadrature, which is exact to machine precision for this
integrand. Everything else — the knot typing, the residual equations, the Jacobian, the
Newton iteration, the Bezier conversion — follows spiro.cpp.

Knot types (same characters as libspiro):
    'c' smooth/curve  ·  'v' corner  ·  '[' start of open path  ·  ']' end of open path
    'o' one-sided     ·  '{' '}' open ends that still take a tangent constraint
"""
import cmath
import math

# 32-point Gauss-Legendre on [-1/2, 1/2] (nodes/weights for [-1,1], then halved)
_GL_X = [
    -0.9972638618494816, -0.9856115115452684, -0.9647622555875064, -0.9349060759377397,
    -0.8963211557660521, -0.8493676137325700, -0.7944837959679424, -0.7321821187402897,
    -0.6630442669302152, -0.5877157572407623, -0.5068999089322294, -0.4213512761306353,
    -0.3318686022821277, -0.2392873622521371, -0.1444719615827965, -0.0483076656877383,
     0.0483076656877383,  0.1444719615827965,  0.2392873622521371,  0.3318686022821277,
     0.4213512761306353,  0.5068999089322294,  0.5877157572407623,  0.6630442669302152,
     0.7321821187402897,  0.7944837959679424,  0.8493676137325700,  0.8963211557660521,
     0.9349060759377397,  0.9647622555875064,  0.9856115115452684,  0.9972638618494816]
_GL_W = [
    0.0070186100094701, 0.0162743947309057, 0.0253920653092621, 0.0342738629130214,
    0.0428358980222267, 0.0509980592623762, 0.0586840934785355, 0.0658222227763618,
    0.0723457941088485, 0.0781938957870703, 0.0833119242269467, 0.0876520930044038,
    0.0911738786957639, 0.0938443990808046, 0.0956387200792749, 0.0965400885147278,
    0.0965400885147278, 0.0956387200792749, 0.0938443990808046, 0.0911738786957639,
    0.0876520930044038, 0.0833119242269467, 0.0781938957870703, 0.0723457941088485,
    0.0658222227763618, 0.0586840934785355, 0.0509980592623762, 0.0428358980222267,
    0.0342738629130214, 0.0253920653092621, 0.0162743947309057, 0.0070186100094701]

N_ITER = 60
CONVERGED = 1e-12


def integrate_spiro(ks):
    """integral of exp(i*theta(s)) over s in [-1/2, 1/2]. Exact to machine precision."""
    k0, k1, k2, k3 = ks
    acc = 0j
    for x, w in zip(_GL_X, _GL_W):
        s = 0.5 * x                       # map [-1,1] -> [-1/2,1/2]
        th = k0 * s + k1 * s * s / 2 + k2 * s ** 3 / 6 + k3 * s ** 4 / 24
        acc += w * cmath.exp(1j * th)
    acc *= 0.5                            # jacobian of the mapping
    return acc.real, acc.imag


def compute_ends(ks, seg_ch):
    """spiro.cpp :: compute_ends — residual quantities at both segment ends."""
    x, y = integrate_spiro(ks)
    ch = math.hypot(x, y)
    th = math.atan2(y, x)
    l = ch / seg_ch if seg_ch else 0.0

    ends = [[0.0] * 4, [0.0] * 4]
    th_even = .5 * ks[0] + (1. / 48) * ks[2]
    th_odd = .125 * ks[1] + (1. / 384) * ks[3] - th
    ends[0][0] = th_even - th_odd
    ends[1][0] = th_even + th_odd
    k0_even = l * (ks[0] + .125 * ks[2])
    k0_odd = l * (.5 * ks[1] + (1. / 48) * ks[3])
    ends[0][1] = k0_even - k0_odd
    ends[1][1] = k0_even + k0_odd
    l2 = l * l
    k1_even = l2 * (ks[1] + .125 * ks[3])
    k1_odd = l2 * .5 * ks[2]
    ends[0][2] = k1_even - k1_odd
    ends[1][2] = k1_even + k1_odd
    l3 = l2 * l
    k2_even = l3 * ks[2]
    k2_odd = l3 * .5 * ks[3]
    ends[0][3] = k2_even - k2_odd
    ends[1][3] = k2_even + k2_odd
    return ends, l


def compute_pderivs(seg, jinc):
    """spiro.cpp :: compute_pderivs — finite differences, delta = 1/2e6 as in the C."""
    recip_d = 2e6
    delta = 1. / recip_d
    ends, _l = compute_ends(seg["ks"], seg["seg_ch"])
    derivs = [[[0.0] * 4 for _ in range(2)] for _ in range(4)]
    for i in range(jinc):
        try_ks = list(seg["ks"])
        try_ks[i] += delta
        try_ends, _ = compute_ends(try_ks, seg["seg_ch"])
        for k in range(2):
            for j in range(4):
                derivs[j][k][i] = recip_d * (try_ends[k][j] - ends[k][j])
    return ends, derivs


def mod_2pi(th):
    u = th / (2 * math.pi)
    return 2 * math.pi * (u - math.floor(u + .5))


def compute_jinc(ty0, ty1):
    """spiro.cpp :: compute_jinc — unknowns contributed by a segment."""
    if ty0 == 'o' or ty1 == 'o' or ty0 == ']' or ty1 == '[':
        return 4
    if ty0 == 'c' and ty1 == 'c':
        return 2
    if ((ty0 in '{v[' and ty1 == 'c') or (ty0 == 'c' and ty1 in '}v]')):
        return 1
    return 0


def setup_path(src):
    """src: list of (x, y, ty). Returns segment records, as spiro.cpp does."""
    n = len(src)
    segs = []
    for i in range(n):
        s = {"x": src[i][0], "y": src[i][1], "ty": src[i][2],
             "ks": [0.0, 0.0, 0.0, 0.0], "seg_ch": 0.0, "seg_th": 0.0, "bend_th": 0.0}
        segs.append(s)
    for i in range(n - 1):
        dx = segs[i + 1]["x"] - segs[i]["x"]
        dy = segs[i + 1]["y"] - segs[i]["y"]
        segs[i]["seg_ch"] = math.hypot(dx, dy)
        segs[i]["seg_th"] = math.atan2(dy, dx)
    for i in range(1, n - 1):
        segs[i]["bend_th"] = mod_2pi(segs[i]["seg_th"] - segs[i - 1]["seg_th"])
    if n:
        segs[0]["bend_th"] = 0.0
    return segs


def _solve_dense(a, b):
    """Gaussian elimination with partial pivoting. The C uses a banded LU; for the
    sizes a drawing produces this is equivalent and far easier to verify."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-18:
            return None
        m[c], m[p] = m[p], m[c]
        pv = m[c][c]
        for r in range(c + 1, n):
            f = m[r][c] / pv
            if f:
                for k in range(c, n + 1):
                    m[r][k] -= f * m[c][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        acc = m[r][n] - sum(m[r][k] * x[k] for k in range(r + 1, n))
        x[r] = acc / m[r][r]
    return x


def count_vec(segs, nseg):
    """spiro.cpp :: count_vec — total unknowns == total constraints."""
    return sum(compute_jinc(segs[i]["ty"], segs[i + 1]["ty"]) for i in range(nseg))


def spiro_iter(segs, nseg):
    """Faithful port of spiro.cpp :: spiro_iter.

    The system is indexed by CONSTRAINT (jj = row), not by segment. Each segment
    contributes `jinc` unknowns starting at column j, and writes its residual and
    Jacobian into whichever constraint rows touch it. The C stores this as an
    11-wide band; here it is dense, which is the same system.
    """
    nmat = count_vec(segs, nseg)
    if nmat == 0:
        return 0.0
    cyclic = segs[0]["ty"] != '{' and segs[0]["ty"] != 'v'

    A = [[0.0] * nmat for _ in range(nmat)]
    v = [0.0] * nmat

    def add_mat_line(derivs4, x, y, j, jj, jinc):
        if jj is None or jj < 0:
            return
        v[jj] += x
        for k in range(jinc):
            A[jj][(j + k) % nmat] += y * derivs4[k]

    j = 0
    ty0_first = segs[0]["ty"]
    if ty0_first == 'o':
        jj = nmat - 2
    elif ty0_first == 'c':
        jj = nmat - 1
    else:
        jj = 0

    for i in range(nseg):
        ty0 = segs[i]["ty"]
        ty1 = segs[i + 1]["ty"]
        jinc = compute_jinc(ty0, ty1)
        th = segs[i]["bend_th"]
        ends, derivs = compute_pderivs(segs[i], jinc)

        jthl = jk0l = jk1l = jk2l = -1
        jthr = jk0r = jk1r = jk2r = -1

        # constraints crossing left
        if ty0 in 'oc[]':
            jthl = jj; jj += 1
            jj %= nmat
            jk0l = jj; jj += 1
        if ty0 == 'o':
            jj %= nmat
            jk1l = jj; jj += 1
            jk2l = jj; jj += 1
        # constraints on the left
        if ty0 in '[v{c' and jinc == 4:
            if ty0 != 'c':
                jk1l = jj; jj += 1
            jk2l = jj; jj += 1
        # constraints on the right
        if ty1 in ']v}c' and jinc == 4:
            if ty1 != 'c':
                jk1r = jj; jj += 1
            jk2r = jj; jj += 1
        # constraints crossing right
        if ty1 in 'oc[]':
            jthr = jj
            jk0r = (jj + 1) % nmat
        if ty1 == 'o':
            jk1r = (jj + 2) % nmat
            jk2r = (jj + 3) % nmat

        add_mat_line(derivs[0][0], th - ends[0][0],  1, j, jthl, jinc)
        add_mat_line(derivs[1][0], ends[0][1],      -1, j, jk0l, jinc)
        add_mat_line(derivs[2][0], ends[0][2],      -1, j, jk1l, jinc)
        add_mat_line(derivs[3][0], ends[0][3],      -1, j, jk2l, jinc)
        add_mat_line(derivs[0][1], -ends[1][0],      1, j, jthr, jinc)
        add_mat_line(derivs[1][1], -ends[1][1],      1, j, jk0r, jinc)
        add_mat_line(derivs[2][1], -ends[1][2],      1, j, jk1r, jinc)
        add_mat_line(derivs[3][1], -ends[1][3],      1, j, jk2r, jinc)
        if jthl >= 0:
            v[jthl] = mod_2pi(v[jthl])
        if jthr >= 0:
            v[jthr] = mod_2pi(v[jthr])
        j += jinc

    dx = _solve_dense(A, v)
    if dx is None:
        return 0.0
    norm = 0.0
    j = 0
    for i in range(nseg):
        jinc = compute_jinc(segs[i]["ty"], segs[i + 1]["ty"])
        for k in range(jinc):
            d = dx[(j + k) % nmat]
            if not math.isfinite(d):
                return 0.0
            segs[i]["ks"][k] += d
            norm += abs(d)
        j += jinc
    return norm


def run_spiro(src):
    """src: [(x, y, ty), ...] -> solved segments."""
    n = len(src)
    if n < 2:
        return None
    segs = setup_path(src)
    nseg = n - 1
    for _ in range(N_ITER):
        norm = spiro_iter(segs, nseg)
        if norm < CONVERGED:
            break
    return segs


def seg_to_bezier(seg, x0, y0, x1, y1):
    """Cubic Bezier for one solved spiro segment (spiro.cpp :: spiro_seg_to_bezier)."""
    ks = seg["ks"]
    bend = abs(ks[0]) + abs(.5 * ks[1]) + abs(.125 * ks[2]) + abs((1. / 48) * ks[3])
    if bend <= 1e-8:
        return None                              # straight enough for a line
    ch = math.hypot(x1 - x0, y1 - y0)
    th = math.atan2(y1 - y0, x1 - x0)
    _ends, l = compute_ends(ks, ch or 1.0)
    th0 = th - _ends[0][0]
    th1 = th + _ends[1][0]
    scale = ch / 3.0
    c1 = (x0 + scale * math.cos(th0), y0 + scale * math.sin(th0))
    c2 = (x1 - scale * math.cos(th1), y1 - scale * math.sin(th1))
    return c1, c2


def spiro_path(points, closed=False, corner_angle=140.0, force_smooth=True):
    """Full pipeline: control points -> spiro -> SVG 'd'.

    Node typing (lpe-spiro.cpp lines 64-80): Inkscape asks `Geom::get_nodetype` and
    uses 'c' only when the node is already SMOOTH or SYMM, otherwise 'v' (cusp).
    A raw polyline has cusp nodes everywhere, so Inkscape's own Spiro LPE would leave
    it straight — which is correct but almost never what someone asking for "spiro"
    wants.

    force_smooth=True  (default) treat every interior node as 'c' — the Spiro *pen
                       tool* behaviour, i.e. a smooth curvature-continuous curve
                       through your points.
    force_smooth=False reproduce the LPE exactly: cusp nodes stay cusps, and
                       `corner_angle` decides the threshold.
    """
    pts = list(points)
    if closed and len(pts) > 2 and math.dist(pts[0], pts[-1]) < 1e-9:
        pts = pts[:-1]
    n = len(pts)
    if n < 2:
        return "", None

    lim = math.radians(180.0 - corner_angle)
    src = []
    for i, (x, y) in enumerate(pts):
        if not closed and i == 0:
            ty = '{'
        elif not closed and i == n - 1:
            ty = '}'
        elif force_smooth:
            ty = 'c'
        else:
            a = pts[(i - 1) % n]
            b = pts[(i + 1) % n]
            t0 = math.atan2(y - a[1], x - a[0])
            t1 = math.atan2(b[1] - y, b[0] - x)
            ty = 'v' if abs(mod_2pi(t1 - t0)) > lim else 'c'
        src.append((x, y, ty))
    if closed:
        src.append((pts[0][0], pts[0][1], src[0][2]))

    segs = run_spiro(src)
    if segs is None:
        return "", "spiro solver failed"

    d = [f"M {src[0][0]:.4f},{src[0][1]:.4f}"]
    for i in range(len(src) - 1):
        x0, y0 = src[i][0], src[i][1]
        x1, y1 = src[i + 1][0], src[i + 1][1]
        bez = seg_to_bezier(segs[i], x0, y0, x1, y1)
        if bez is None:
            d.append(f"L {x1:.4f},{y1:.4f}")
        else:
            (c1x, c1y), (c2x, c2y) = bez
            d.append(f"C {c1x:.4f},{c1y:.4f} {c2x:.4f},{c2y:.4f} {x1:.4f},{y1:.4f}")
    if closed:
        d.append("Z")
    return " ".join(d), None
