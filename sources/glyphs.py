"""Vibe42 Sans 的字形：所有轮廓由参数直接画出，不做布尔运算，保证各母版点数一致。"""
import math, unicodedata
import numpy as np
from fontTools.misc.bezierTools import calcCubicBounds

# 大写的中线（352）对着中日韩文字的字面中线：苹方 355、OPPO Sans 350、雅黑 347，其余 368–391，西文居中或略低，不高过汉字
XH, CAP, ASC, DESC, DOT, OV, OC = 508, 704, 740, -200, 709, 11, 12
# ws 字宽; vf/vb 常规与 Bold 笔画系数; ng n/m/u 内白随粗度收缩; wg 圆字母与数字随粗度放宽; sp 字距; kvo 两侧拉直; k 圆弧方度
WIDTHS = {
    100: dict(ws=.970, vf=1, vb=1, ng=-.80, wg=.0009, sp=(0, 0), kvo=0, k=.605),
    87.5: dict(ws=.823, vf=.975, vb=.92, ng=-1.08, wg=.0015, sp=(-7, -5), kvo=.045, k=.595),
    75: dict(ws=.681, vf=.945, vb=.835, ng=-1.44, wg=.0026, sp=(-15, -11), kvo=.09, k=.585),
}
FLOW, ARCH, HOLLOW = 1.52, .50, (.90, .73, .83)     # 圆体的弧线：外圈的横向半径（相对弧顶到竖笔的距离）；弧顶在内圈的位置；内圈靠竖笔一侧的高度（相对 o 的内圈）和两个方向的方度
KVO, TIP = 0., 1.        # TIP：圆体里弧线端头的粗细系数

def unit(v): v = np.array(v, float); return v/np.hypot(*v)
def bez(c, t): t = np.asarray(t, float)[:, None]; return (1-t)**3*c[0]+3*(1-t)**2*t*c[1]+3*(1-t)*t*t*c[2]+t**3*c[3]

class Shape(list):
    """[(起点, [线段 (p,) 或曲线 (a, b, p)], 是否镂空)]"""
    def map(s, f): return Shape((f(p), [tuple(f(q) for q in g) for g in segs], hole) for p, segs, hole in s)
    def hole(s): return Shape((p, segs, True) for p, segs, _ in s)
    @property
    def bounds(s):
        xs, ys = [], []
        for p, segs, hole in s:
            cur = p; xs.append(p[0]); ys.append(p[1])
            for g in segs:
                if len(g) == 3: b = calcCubicBounds(tuple(cur), *[tuple(q) for q in g]); xs += [b[0], b[2]]; ys += [b[1], b[3]]
                else: xs.append(g[0][0]); ys.append(g[0][1])
                cur = g[-1]
        return min(xs), min(ys), max(xs), max(ys)

def contour(start, *segs): return Shape([(tuple(start), [tuple(tuple(q) for q in g) if isinstance(g[0], (tuple, list, np.ndarray)) else (tuple(g),) for g in segs], False)])
def poly(*pts): return contour(pts[0], *pts[1:])
def rect(x0, y0, x1, y1): return poly((x0, y0), (x1, y0), (x1, y1), (x0, y1))
def U(*ps): return Shape(c for p in ps for c in p)
def T(p, a=1, b=0, c=0, d=1, e=0, f=0): return p.map(lambda q: (a*q[0]+c*q[1]+e, b*q[0]+d*q[1]+f))
def rot(p, cx, cy): return T(p, -1, 0, 0, -1, 2*cx, 2*cy)
def flipx(p, cx): return T(p, -1, 0, 0, 1, 2*cx, 0)
def flipy(p, cy): return T(p, 1, 0, 0, -1, 0, 2*cy)

def blob(x0, y0, x1, y1, k):
    kv = min(k+KVO, .80); cx, cy = (x0+x1)/2, (y0+y1)/2; rx, ry = (x1-x0)/2, (y1-y0)/2
    return contour((x1, cy), ((x1, cy+kv*ry), (cx+k*rx, y1), (cx, y1)), ((cx-k*rx, y1), (x0, cy+kv*ry), (x0, cy)), ((x0, cy-kv*ry), (cx-k*rx, y0), (cx, y0)), ((cx+k*rx, y0), (x1, cy-kv*ry), (x1, cy)))
def ring(x0, y0, x1, y1, v, h, k): return U(blob(x0, y0, x1, y1, k), blob(x0+v, y0+h, x1-v, y1-h, min(k+.015, .7)).hole())

def seg(A, ta, B, tb, k, ka=None, kb=None):
    A, B, ta, tb = np.array(A, float), np.array(B, float), unit(ta), unit(tb); den = ta[0]*tb[1]-ta[1]*tb[0]
    if abs(den) > .02:
        d = B-A; s = (d[0]*tb[1]-d[1]*tb[0])/den; I = A+s*ta; u = np.dot(B-I, tb)
        if s > 0 and u > 0:
            kk = lambda q: min(k+KVO, .80) if abs(q[1]) > .94 else k
            return A, A+(ka or kk(ta))*(I-A), B-(kb or kk(tb))*(B-I), B
    n = np.hypot(*(B-A)); return A, A+n*(ka or k*.62)*ta, B-n*(kb or k*.62)*tb, B
def stroke(nodes, v, h, k=.58, cut0=None, cut1=None, ext0=0, ext1=0):
    """内外两条边各自成曲线：只在节点处按粗细分开，节点之间独立画弧，粗体内圈不会挤出尖角。
    nodes: (x, y, 切线x, 切线y[, 粗细系数[, 弧线张力]])；cut: 端线绝对角度，None 为垂直于笔画。"""
    ns = [tuple(n)+(1., None)[len(n)-4:] for n in nodes]; last = len(ns)-1; left, right, tans = [], [], []
    for i, n in enumerate(ns):
        P, q = np.array(n[:2], float), unit(n[2:4]); hw = n[4]*math.hypot(v*q[1], h*q[0])/2; cut = cut0 if i == 0 else cut1 if i == last else None
        if cut is None: d = np.array([-q[1], q[0]])*hw
        else:
            hw *= TIP if abs(float(q@unit(ns[1 if i == 0 else i-1][2:4]))) < .999 else 1; d = np.array([math.cos(math.radians(cut)), math.sin(math.radians(cut))]); c = q[0]*d[1]-q[1]*d[0]; d = d*hw/c
        left.append(P+d); right.append(P-d); tans.append(q)
    for pts in (left, right):
        for i in range(1, last):
            a, b, m = pts[i-1], pts[i+1], pts[i]
            if abs(tans[i][1]) < .05 and min(abs(tans[i-1][1]), abs(tans[i+1][1])) > .9 and (a[1]-m[1])*(b[1]-m[1]) > 0:
                lo, hi = sorted((a[0], b[0])); m[0] = min(max(m[0], lo+.40*(hi-lo)), lo+.60*(hi-lo))
    edge = lambda pts: [seg(pts[i], tans[i], pts[i+1], tans[i+1], k, ns[i][5], ns[i+1][5]) for i in range(last)]
    a, b = edge(left), edge(right); segs = [tuple(c[1:]) for c in a]
    if ext1: segs += [(left[-1]+tans[-1]*ext1,), (right[-1]+tans[-1]*ext1,)]
    segs += [(right[-1],)]+[(c[2], c[1], c[0]) for c in reversed(b)]
    if ext0: segs += [(right[0]-tans[0]*ext0,), (left[0]-tans[0]*ext0,)]
    return contour(left[0], *segs)

def band(a, b, k=.60):
    """直接给出两条边的节点 (x, y, 切线x, 切线y)，端线为两边端点的连线。"""
    edge = lambda ns: [seg(p[:2], p[2:4], q[:2], q[2:4], k) for p, q in zip(ns, ns[1:])]
    return contour(a[0][:2], *[tuple(c[1:]) for c in edge(a)], b[-1][:2], *[(c[2], c[1], c[0]) for c in reversed(edge(b))])
def parallel(edge, far, start, slope, width):
    """给斜脊的一条边 edge（三次曲线，自上而下），求等宽的另一条边：起点 far 竖直向下，落到 start 高度。返回 (落点 x, 两个控制点)。"""
    t = np.linspace(.12, .90, 27); q = bez([np.array(e, float) for e in edge], t); g = np.gradient(q, axis=0); g /= np.hypot(*g.T)[:, None]; aim = q+np.stack([-g[:, 1], g[:, 0]], 1)*width; u = np.linspace(0, 1, 61); H = far[1]-start[1]
    def curve(v): x, a, b = v; return [np.array(far, float), np.array((far[0], far[1]-a)), np.array((x+slope*b, start[1]+b)), np.array((x, start[1]), float)]
    def cost(v): z = bez(curve(v), u); return np.mean(np.min(np.hypot(aim[:, None, 0]-z[None, :, 0], aim[:, None, 1]-z[None, :, 1]), 1)**2)+(0 if v[1] > .12*H and v[2] > .10*H else 1e6)
    best = np.array([start[0], .45*H, .30*H]); step = np.array([start[0]*.25, .20*H, .16*H]); val = cost(best)
    for _ in range(60):
        moved = False
        for i in range(3):
            for sg in (1, -1):
                v = best.copy(); v[i] += sg*step[i]; e = cost(v)
                if e < val: best, val, moved = v, e, True
        if not moved: step *= .6
    z = curve(best); return best[0], tuple(z[2]), tuple(z[1])
def wye(W, c, yo, V, DV):
    xc, x0 = W/2, W/2-V/2; m = x0/(c-yo); t = DV*math.hypot(x0, c-yo)/(c-yo); return poly((0, c), (t, c), (xc, c-(xc-t)/m), (W-t, c), (W, c), (xc+V/2, yo), (xc+V/2, 0), (x0, 0), (x0, yo))

def diag(xa, ya, xb, yb, w):
    W = w*math.hypot(xb-xa, yb-ya)/abs(yb-ya)/2; return poly((xa-W, ya), (xa+W, ya), (xb+W, yb), (xb-W, yb))
def leg(xa, ya, xb, yb, wa, wb): return poly((xa-wa, ya), (xa+wa, ya), (xb+wb, yb), (xb-wb, yb))
def half_width(dx, dy, w): return w*math.hypot(dx, dy)/abs(dy)/2

# 单字左右留白修正（常规左、常规右、粗体左、粗体右），按 8 款成熟字体的留白规律校准；窄体按比例减小
SPACING = {'a': (3, 20, 9, 2), 'c': (4, 3, -1, 4), 'e': (2, 1, -2, 1), 'f': (17, 60, -4, 22), 'g': (15, 21, 12, 24), 'k': (-2, 16, 1, -1), 'l': (-5, 23, -10, 0), 'r': (0, 13, 0, -7), 's': (-1, 3, 3, 6), 't': (9, 60, -13, 35), 'v': (11, 12, -1, -2), 'w': (14, 15, 4, 4), 'x': (9, 20, -13, -3), 'y': (14, 11, 6, -6), 'z': (10, 12, 9, 10),
           'A': (9, 9, 6, 7), 'B': (0, 8, 0, 6), 'C': (2, 9, 1, -6), 'D': (0, 2, 0, 3), 'E': (0, 34, 0, 26), 'F': (0, 16, 0, 12), 'G': (1, -49, 1, -48), 'J': (12, -4, 7, -7), 'K': (0, 7, 0, 0), 'L': (0, 11, 0, 7), 'O': (0, -7, 0, -8), 'P': (0, 10, 0, 3), 'Q': (1, -41, 0, -60), 'R': (0, -4, 0, -20), 'S': (-1, 1, -2, 1), 'T': (1, 1, -5, -5), 'V': (8, 8, 4, 4), 'W': (9, 8, 7, 7), 'X': (9, 10, 4, 7), 'Z': (9, 10, 9, 3)}

def polygons(shape):
    out = []
    for p, segs, hole in shape:
        pts = [np.array(p, float)]
        for g in segs: pts += list(bez([pts[-1]]+[np.array(q, float) for q in g], np.linspace(0, 1, 13)[1:])) if len(g) == 3 else [np.array(g[0], float)]
        out.append(np.array(pts))
    return out

class Master:
    def __init__(s, wdth, stem, P=None, fixed=False, soft=False):
        """soft：圆体用的底稿，端头收细一点，小脚放长一点，给圆头留位置。"""
        global KVO, TIP
        P = P or WIDTHS[wdth]; s.fixed = fixed; KVO = P["kvo"]; s.P = P; v = stem*(P["vf"]+(P["vb"]-P["vf"])*(stem-84)/64); s.v = v; s.dw = v-84
        s.h = v*.92*(1-s.dw*(.0018 if s.dw > 0 else .0006)); s.soft = soft; TIP = s.taper = s.h/v if soft else 1.; s.V, s.H, s.k = v*1.07, s.h*1.03, P["k"]; s.ws = P["ws"]*(1+s.dw*P["wg"]); s.g = {}; s.thin = P.get("thin", 1.)
        s.ss = 78-s.dw*.26+P["sp"][0]; s.sr = 47-s.dw*.19+P["sp"][1]; s.sd = 13; s.tx = (.36-s.dw*.0032)*P["ws"]/.985; s.lower(); s.upper(); s.figures(); s.marks(); s.extra(); s.accents()
    def add(s, ch, p, l, r):
        q = SPACING.get(ch); t = min(max(s.dw, 0)/64, 1); z = s.P["ws"]**1.3
        if q: l, r = l+(q[0]+(q[2]-q[0])*t)*z, r+(q[1]+(q[3]-q[1])*t)*z
        b = p.bounds; s.g[ch] = (T(p, e=l-b[0]), b[2]-b[0]+l+r)
    def center(s, ch, p, w):
        b = p.bounds; s.g[ch] = (T(p, e=(w-(b[2]-b[0]))/2-b[0]), w)
    def spread(s, regular, bold):
        """圆体的斜笔和弧线倒圆后两侧会缩进，字面放宽一些补回来，字宽不用变。"""
        return s.soft*(regular+(bold-regular)*min(max(s.dw, 0)/64, 1))*min(max((s.P["ws"]-.36)/.61, 0), 1)*min(s.v/84, 1)
    # 圆体里弧线接竖笔：外圈就是 o 的弧线，从内圈正上方的弧顶一直走进竖笔；内圈左右对称，靠竖笔的一侧略方，接缝不积墨
    def ease(s, xm, xl, y, up, tuck=14):
        """从弧顶 (xm, y) 到竖笔里 (xl-tuck) 的外侧弧线：取四分之一个 o 的前一段。"""
        a, b, k = (xm-xl)*FLOW, XH/2+OV, s.k+.012; q = [np.array(e, float) for e in ((xm, y), (xm-k*a, y), (xm-a, y-up*b*(1-k)), (xm-a, y-up*b))]; lo, hi = 0., 1.
        for _ in range(40): t = (lo+hi)/2; lo, hi = (t, hi) if bez(q, [t])[0, 0] > xl-tuck else (lo, t)
        out = []
        while q: out.append(q[0]); q = [m+(n-m)*t for m, n in zip(q, q[1:])]
        return tuple(map(tuple, out[1:]))
    def shoulder(s, xm, xl, y, up, tuck=14): return [s.ease(xm, xl, y, up, tuck), (xl-tuck, y-up*.60*XH), (xl, y-up*.60*XH)]
    def under(s, xi, xl, y, up, h):
        """内圈：从弧顶 (xi, y-h) 贴到竖笔边上，返回两个控制点和终点。"""
        q = (XH/2+OV-h)*HOLLOW[0]; b = xi-xl; return (xi-HOLLOW[1]*b, y-up*h), (xl, y-up*(h+q*(1-HOLLOW[2]))), (xl, y-up*(h+q))
    def arch(s, xl, xr, top, v, h, tuck=14):
        k = .60; ry = .3035*XH; ri = max(ry-h, .145*XH); xm = xl+(xr-xl)*.5865; xi = min(xm-v*.06, xl+(xr-v-xl)*.68); a, b = xm-xl, xi-xl
        if s.soft:
            ry = .385*XH; ri = max(ry-h, .17*XH); xi = xl+(xr-v-xl)*(ARCH+.02); xm = xi+max(s.dw, 0)*.38; c1, c2, end = s.under(xi, xl, top, 1, h)
            return contour((xr, 0), (xr, top-ry), ((xr, top-ry+k*ry), (xm+k*(xr-xm), top), (xm, top)), *s.shoulder(xm, xl, top, 1, tuck), end, (c2, c1, (xi, top-h)), ((xi+k*(xr-v-xi), top-h), (xr-v, top-h-ri+k*ri), (xr-v, top-h-ri)), (xr-v, 0))
        return contour((xr, 0), (xr, top-ry), ((xr, top-ry+k*ry), (xm+k*(xr-xm), top), (xm, top)), ((xm-.46*a, top), (xl+.24*a, top-.055*XH), (xl-14, top-.235*XH)), (xl-14, top-.46*XH), (xl, top-.46*XH), (xl, top-h-.185*XH),
            ((xl+.22*b, top-h-.075*XH), (xi-.42*b, top-h), (xi, top-h)), ((xi+k*(xr-v-xi), top-h), (xr-v, top-h-ri+k*ri), (xr-v, top-h-ri)), (xr-v, 0))
    def bowl(s, xs, xr, top, bot, v, h):
        k = s.k+.012; kv = min(k+KVO, .80); yc = (top+bot)/2; ry = (top-bot)/2; xm = xs+(xr-xs)*.53; r2 = ry-h; xo = xr-v; xi = min(xm-v*.08, xs+(xo-xs)*.62); a, b = xm-xs, xi-xs; J, Q, e1, e2 = .245*XH, .195*XH, .055*XH, .078*XH
        out = contour((xr, yc), ((xr, yc+kv*ry), (xm+k*(xr-xm), top), (xm, top)), ((xm-.46*a, top), (xs+.24*a, top-e1), (xs-14, top-J)), (xs-14, bot+J), ((xs+.24*a, bot+e1), (xm-.46*a, bot), (xm, bot)), ((xm+k*(xr-xm), bot), (xr, yc-kv*ry), (xr, yc)))
        inn = contour((xo, yc), ((xo, yc+kv*r2), (xi+k*(xo-xi), top-h), (xi, top-h)), ((xi-.42*b, top-h), (xs+.22*b, top-h-e2), (xs, top-h-Q)), (xs, bot+h+Q), ((xs+.22*b, bot+h+e2), (xi-.42*b, bot+h), (xi, bot+h)), ((xi+k*(xo-xi), bot+h), (xo, yc-kv*r2), (xo, yc)))
        if s.soft:
            xm = xi = xs+(xo-xs)*ARCH; t1, t2, te = s.under(xi, xs, top, 1, h); b1, b2, be = s.under(xi, xs, bot, -1, h); low = s.ease(xm, xs, bot, -1)
            out = contour((xr, yc), ((xr, yc+kv*ry), (xm+k*(xr-xm), top), (xm, top)), s.ease(xm, xs, top, 1), low[2], (low[1], low[0], (xm, bot)), ((xm+k*(xr-xm), bot), (xr, yc-kv*ry), (xr, yc)))
            inn = contour((xo, yc), ((xo, yc+kv*r2), (xi+k*(xo-xi), top-h), (xi, top-h)), (t1, t2, te), be, (b2, b1, (xi, bot+h)), ((xi+k*(xo-xi), bot+h), (xo, yc-kv*r2), (xo, yc)))
        return U(out, inn.hole())
    def dbowl(s, x0, y0, x1, y1, v, h):
        k = s.k; kv = min(k+KVO, .8); r = min((y1-y0)/2, (x1-x0)*.62)*.985; xc = x1-r; yc = (y0+y1)/2; ys = (y1-y0)/2-r
        f = lambda a, b, c, d, xc, ys: contour((a, b), (xc, b), ((xc+k*(c-xc), b), (c, yc-ys-kv*(yc-ys-b)), (c, yc-ys)), (c, yc+ys), ((c, yc+ys+kv*(d-yc-ys)), (xc+k*(c-xc), d), (xc, d)), (a, d))
        return U(f(x0, y0, x1, y1, xc, ys), f(x0, y0+h, x1-v, y1-h, min(xc-v*.06, x1-v-(r-h)*.80), ys).hole())
    def tip(s, Ht, o, h, arm): return Ht+o-h-arm*Ht
    def open_round(s, W, Ht, v, h, o, arm, parts=(1, 1), tuck=(0, 0, 0)):
        y = s.tip(Ht, o, h, arm); x = W-v*.55; up = [(x, y, -s.tx, 1), (W*.515, Ht+o-h/2, -1, 0), (v/2, Ht*.5, 0, -1)]; lo = [(v/2, Ht*.5, 0, -1), (W*.515, -o+h/2, 1, 0), (x-tuck[0]*W, Ht-y+tuck[1]*Ht, s.tx-tuck[2], 1)]
        return stroke(up+lo[1:] if parts == (1, 1) else up if parts[0] else lo, v, h, s.k+.01, cut0=0 if parts[0] else None, cut1=0 if parts[1] else None)
    def ess(s, W, Ht, v, h, o, arm, tuck=(0, 0, 0)):
        # 上半圆比下半窄一圈、两端走得比 c 更竖，重心才落在正中；否则整个字会向左倒
        t = min(max(s.dw, 0)/64, 1); y = s.tip(Ht, o, h, arm*(1-.08*t)); f = 1.04+max(s.dw, 0)*.0009; sp = .215+KVO*1.4; ks, kn = .84, .66+KVO*.6; tx = s.tx*.45
        return stroke([(W*.978-v*.53, y, -tx, 1), (W*.500, Ht+o-h/2, -1, 0), (W*.065+v*.5, Ht*.738, 0, -1, 1., kn), (W*.5, Ht*.503, 1, -sp, f, ks), (W-v*.5, Ht*.265, 0, -1, 1., kn), (W*.490, -o+h/2, -1, 0), (v*.53+tuck[0]*W, Ht-y+Ht*(.006+tuck[1]), tuck[2]-tx, 1)], v, h, .60, cut0=0, cut1=0)
    def kay(s, stem, v0, xt, Ht, y0, tj, xl, dv):
        m0 = (xt-v0)/(Ht-y0); hw = half_width(xt-v0, Ht-y0, dv); y0 = max(y0, (hw+2)/m0+4); m = (xt-v0)/(Ht-y0); hw = half_width(xt-v0, Ht-y0, dv); x0 = v0-2
        arm = poly((x0, y0+(x0-hw-v0)/m), (xt+hw, Ht), (xt-hw, Ht), (x0, y0+(x0+hw-v0)/m)); yj = y0+(Ht-y0)*tj; xj = v0+m*(yj-y0); n = (xj-xl)/yj; wl = half_width(xj-xl, yj, dv*1.02)
        yy = [(xl+q*wl-v0+m*y0)/(m-n) for q in (1, -1)]; return U(stem, arm, poly((xl-wl, 0), (xl+wl, 0), (v0+m*(yy[0]-y0), yy[0]), (v0+m*(yy[1]-y0), yy[1])))

    def lower(s):
        v, h, k, dw = s.v, s.h, s.k, s.dw; w, rd = s.ws*.968, .982; add = s.add; ss, sr, sd = s.ss, s.sr, s.sd; top, bot = XH+OV, -OV; stem = lambda t, b=0: rect(0, b, v, t); fx = v/2
        # 统一的「脚」：同一内圆角、同一臂厚、垂直切断，只有臂长不同
        ri = 29+max(dw, 0)*.08; rx, ry, rk = v/2+ri, h/2+ri, .565; aw_ = min(1, s.ws/.95); arm = lambda n: ri+n*aw_+dw*.10
        def foot(n, more=0):
            """脚的转弯和伸出长度。圆体的脚只比 Sans 长一点，内角半径让出圆头的位置。"""
            if not s.soft: return rx, ry, arm(n)
            r = min(max(arm(n)+4+more-h*.5, 12), 36); return v/2+r, h/2+r, arm(n)+4+more
        base, tail = h/2, DESC+h/2
        bd = max(dw, 0); hn = h*(1+bd*.0008); n = 2*v+262*w+dw*s.P["ng"]; N = U(stem(XH), s.arch(v, n, top, v, hn)); add("n", N, ss, ss-4); add("h", U(stem(ASC), s.arch(v, n, top, v, hn)), ss, ss-4); add("u", rot(N, n/2, XH/2), ss-4, ss)
        mw = 2*v+224*w+dw*s.P["ng"]; add("m", U(stem(XH), s.arch(v, mw, top, v*.97, hn), T(s.arch(v, mw, top, v*.97, hn, v*.80), e=mw-v)), ss, ss-4)
        rr = v+184*w+dw*.2-s.soft*(4+bd*.08); hr = h*1.05; a, b = rr-v, rr-v; arm_r = contour((rr, top-hr), (rr, top), ((rr-.46*a, top), (v+.24*a, top-.055*XH), (v-14, top-.235*XH)), (v-14, top-.46*XH), (v, top-.46*XH), (v, top-hr-.185*XH), ((v+.22*b, top-hr-.075*XH), (rr-.42*b, top-hr), (rr, top-hr)))
        if s.soft: c1, c2, end = s.under(rr, v, top, 1, hr); arm_r = contour((rr, top-hr), (rr, top), *s.shoulder(rr, v, top, 1), end, (c2, c1, (rr, top-hr)))
        add("r", U(stem(XH), arm_r), ss, 14)
        ob = 500*w*rd+dw*.75; add("o", ring(0, bot, ob, top, v, h, k), sr, sr); bw = 494*w*rd+dw*.8; bt = bd*s.thin; B = s.bowl(v, bw, top, bot, v*(1-bt*.0008), h*(1+bd*.0001))
        add("b", U(stem(ASC), B), ss, sr); add("p", U(stem(XH, DESC), B), ss, sr); add("q", flipx(U(stem(XH, DESC), B), bw/2), sr, ss); add("d", flipx(U(stem(ASC), B), bw/2), sr, ss)
        gx = bw-v/2; hg, gb = h*(1-bt*.0012), DESC-6-max(dw, 0)*.10; add("g", U(flipx(U(stem(XH), B), bw/2), stroke([(gx, 60, 0, -1), (gx, -.045*XH, 0, -1), (bw*.49, gb+hg/2, -1, 0), (v*.66+bw*.04, gb+hg+XH*.112, .20-s.tx*.95, 1)], v, hg, .60, cut1=0)), sr, ss)
        cw = 458*w*rd+dw*.6+bd*.25+s.spread(8, 12); add("c", s.open_round(cw, XH, v, h, OV, .122, tuck=(.04, .03, .20)), sr, 18)
        # e：粗体减薄横笔、下移横杠，收尾平放到脚线上
        he, hb = h*(1-bt*.0016), h*(.93-bt*.0026); ew = 488*w*rd+dw*.9; eb = XH*(.474-max(dw, 0)*.00040)
        add("e", U(stroke([(ew-v/2, XH*.5, 0, 1), (ew*.5, top-he/2, -1, 0), (v/2, XH*.5, 0, -1), (ew*.51, bot+he/2, 1, 0), (ew-v*.52-.04*ew, bot+he+XH*(.088-max(dw, 0)*.0005+.032), s.tx-.12, 1)], v, he, k+.01, cut1=-10, ext0=XH*.5-eb), rect(v*.5, eb, ew-v*.4, eb+hb)), sr, sr-8)
        aw = 444*w*.991+dw*.7-bd*.02; ax = aw-v/2; bh = h*(.93-bt*.0024); vl = v*(1-bt*.0014); ha = h*(1-bt*.0009); yb = XH*(.588+max(dw, 0)*.0002)
        slim = s.soft*(12+bd*.10); aw -= slim; ax -= slim; ux, uy, reach = foot(12, slim); add("a", U(stroke([(v*.58, s.tip(XH, OV, ha, .118), s.tx*.85, 1), (aw*.50, top-ha/2, 1, 0), (ax, top-ha/2-.273*XH, 0, -1), (ax, base+uy, 0, -1), (ax+ux, base, 1, 0), (aw+reach, base, 1, 0)], v, ha, .60, cut0=0),
            stroke([(ax, yb-bh/2, -1, 0), (aw*.50, yb-bh/2, -1, 0), (vl/2, XH*.272, 0, -1), (aw*.40, bot+bh/2, 1, 0), (ax-(v-vl)/2, XH*.300, 0, 1) if s.soft else (ax, XH*.215, .72, 1)], vl, bh, k)), sr-6, 16)
        sw = 420*w+dw*.7+bd*.25; add("s", s.ess(sw, XH, v*(.97+bd*.0003), h*(.98-bt*.0011), OV, .140, (.01, .02, .14)), sr-10, sr-10)
        bar = lambda x0, x1: rect(x0, XH-h*.94, x1, XH); ux, uy, te = foot(52); te += v; add("t", U(stroke([(fx, XH+132, 0, -1), (fx, base+uy, 0, -1), (fx+ux, base, 1, 0), (te, base, 1, 0)], v, h, rk), bar(-80*w, te-6)), 20, 18)
        ux, uy, fe = foot(56); fe += v; fy = ASC-h/2; add("f", U(stroke([(fx, 0, 0, 1), (fx, fy-uy, 0, 1), (fx+ux, fy, 1, 0), (fe, fy, 1, 0)], v, h, rk), bar(-80*w, fe-8)), 20, 10)
        ux, uy, reach = foot(30); add("l", stroke([(fx, ASC, 0, -1), (fx, base+uy, 0, -1), (fx+ux, base, 1, 0), (v+reach, base, 1, 0)], v, h, rk), ss, 20)
        dot = v*1.14; tittle = rect((v-dot)/2, DOT-dot*.98, (v+dot)/2, DOT); jay = stroke([(fx, XH, 0, -1), (fx, tail+uy, 0, -1), (fx-ux, tail, -1, 0), (-reach, tail, -1, 0)], v, h, rk)
        for ch, p in (("i", U(stem(XH), tittle)), ("\u0131", stem(XH))): s.g[ch] = (T(p, e=ss), v+2*ss)
        s.g["j"] = (T(U(jay, tittle), e=ss), v+2*ss)
        dv = v*(.985-bd*.0005); W2 = dv*.53; kk = 452*w+dw*.7-bd*.2+s.spread(16, 27); add("k", s.kay(stem(ASC), v, kk-62, XH, XH*(.31+s.soft*bd*.0007), .34, kk-50, dv*.96), ss, sd)
        vw = 480*w+dw*.7+s.spread(14, 26); add("v", U(diag(W2, XH, vw/2, 0, dv), diag(vw-W2, XH, vw/2, 0, dv)), sd, sd); ww = 728*w+dw*1.2+s.spread(10, 16); a1, a2, dz = ww*.268, ww*.732, dv*(.93-bd*.0006)
        wo, wi = half_width(a1-W2, XH, dz), half_width(ww/2-a1, XH, dz); wm = (wo+wi)/2; add("w", U(leg(W2, XH, a1, 0, wo, wm), leg(ww/2, XH, a1, 0, wi, wm), leg(ww/2, XH, a2, 0, wi, wm), leg(ww-W2, XH, a2, 0, wo, wm)), sd+2, sd+2); xw = 462*w+dw*.8+s.spread(30, 57); add("x", U(diag(W2+6, XH, xw-W2, 0, dv), diag(xw-W2-6, XH, W2, 0, dv)), sd, sd)
        sl = (vw/2-W2)/XH; yq = tail+ry*1.05; xi = vw/2+sl*tail
        wy = half_width(vw/2-W2, XH, dv); ys = XH-(vw-2*W2)/(2*sl)+2; ex = lambda y: W2+sl*(XH-y); add("y", U(poly((W2-wy, XH), (W2+wy, XH), (ex(ys+30)+wy, ys+30), (ex(ys-16)-wy, ys-16)), stroke([(vw-W2, XH, -sl, -1), (vw/2+sl*yq, yq, -sl, -1), (xi-rx*.80, tail, -1, 0), (xi-v/2-arm(34), tail, -1, 0)], dv, h, rk, cut0=0)), sd, sd)
        s.zed = lambda W, Ht, h, dv: (lambda q: U(rect(8, Ht-h, W-6, Ht), rect(0, 0, W, h), poly((0, h*.5), (0, h), (W-6-q, Ht-h), (W-6-q, Ht-h*.5), (W-6, Ht-h*.5), (W-6, Ht-h), (q, h), (q, h*.5))))(math.hypot(W-6-dv*1.24, Ht)/Ht*dv if s.fixed else dv*1.24)
        add("z", s.zed(428*w+dw*.5, XH, h, dv), 34, 34)

    def upper(s):
        v, V, H, k, w, dw = s.v, s.V, s.H, s.k, s.ws, s.dw; bd = max(dw, 0); add = s.add; c = CAP; SS, sr, sd = s.ss+6, s.sr, s.sd; cs = lambda t=c: rect(0, 0, V, t); ho = 548*w+dw*.6
        add("H", U(cs(), T(cs(), e=ho-V), rect(V*.5, c*.515-H/2, ho-V*.5, c*.515+H/2)), SS, SS); add("I", cs(), SS, SS); ee = 443*w+dw*.6
        s.E = lambda ee: U(cs(), rect(0, c-H, ee, c), rect(0, c*.52-H/2, ee-24, c*.52+H/2), rect(0, 0, ee+6, H)); add("E", s.E(ee), SS, 34); add("F", U(cs(), rect(0, c-H, ee-6, c), rect(0, c*.485-H/2, ee-36, c*.485+H/2)), SS, 20); add("L", U(cs(), rect(0, 0, ee-16, H)), SS, 18)
        tw = 536*w+dw*.6; add("T", U(rect(0, c-H, tw, c), rect(tw/2-V/2, 0, tw/2+V/2, c)), 20, 20); ow = 668*w+dw*.6-bd*.47; O = ring(0, -OC, ow, c+OC, V, H, k); add("O", O, sr+2, sr+2); s.ow, s.Oring = ow, O
        qx, qs = (.66, .20) if s.fixed else (.64, .30); qa = np.array((ow/2+qx*(ow-V)/2, c/2-.80*(c/2+OC-H/2))); qb = qa+np.array((ow*qs, -c*.30)); qd = qb-qa; qe = qa+qd*((qa[1]+c*.085)/-qd[1]); add("Q", U(O, stroke([(*qa, *qd), (*qe, *qd)], V*.95, V*.95, .5, cut1=0)), sr+2, sr+2)
        cc = 604*w+dw*.6-bd*.15+s.spread(8, 13); C = s.open_round(cc, c, V, H, OC, .150); add("C", C, sr+2, 24); s.cc, s.C = cc, C; gw = 624*w+dw*.6-bd*.32; gy = c*.455
        add("G", U(s.open_round(gw-8, c, V, H, OC, .140, (1, 0)), stroke([(V/2, c*.5, 0, -1), (gw*.49, -OC+H/2, 1, 0), (gw-V*.5, c*.300, 0, 1), (gw-V*.5, gy, 0, 1)], V, H, .60), rect(gw*.545, gy-H, gw-V*.5, gy)), sr+2, SS-14)
        dd = 606*w+dw*.6-bd*.44; add("D", U(cs(), s.dbowl(V*.5, 0, dd, c, V, H)), SS, sr+2); pw = 516*w+dw*.6; add("P", U(cs(), s.dbowl(V*.5, c*.405, pw, c, V, H)), SS, 28)
        rb = c*.435; hB = H*(1-bd*.0011); add("R", U(cs(), s.dbowl(V*.5, rb, pw, c, V, H), diag(pw*.52, rb+H*.4, pw*.96-bd*.38+s.spread(15, 22), 0, V*(1-bd*.0005))), SS, 18); add("B", U(cs(), s.dbowl(V*.5, c*.515-hB*.5, pw-20, c, V*(1-bd*.0005), hB), s.dbowl(V*.5, 0, pw+14, c*.515+hB*.5, V*(1-bd*.0005), hB)), SS, sr-2)
        jw = 384*w+80*max(0, 1-w)+dw*.3+max(dw, 0)*.35; jr = (jw-V*1.03)/2; add("J", stroke([(jw-V/2, c, 0, -1), (jw-V/2, -OC+H/2+c*.205, 0, -1), (jw-V/2-jr, -OC+H/2, -1, 0), (V*.53, c-s.tip(c, OC, H, .125), -s.tx*.7, 1)], V, H, .60, cut1=0), 22, SS)
        uw = 534*w+dw*.6; add("U", stroke([(V/2, c, 0, -1), (V/2, c*.315, 0, -1), (uw/2, -OC+H/2, 1, 0), (uw-V/2, c*.315, 0, 1), (uw-V/2, c, 0, 1)], V, H, .60), SS-4, SS-4); add("S", s.ess(526*w+dw*.75, c, V*.98, H*(1-max(dw, 0)*.0006), OC, .160), sr-4, sr-4)
        DV = V*(.985-bd*.0008); A2 = DV*.53; av = 626*w+dw*.8+s.spread(15, 29); ay = c*.245; sA = (av/2-A2)/c; add("A", U(diag(A2, 0, av/2, c, DV), diag(av-A2, 0, av/2, c, DV), rect(A2+sA*ay, ay, av-A2-sA*ay, ay+H*.92)), sd-3, sd-3); s.A = (A2, av, ay, DV)
        add("V", U(diag(A2, c, av/2, 0, DV), diag(av-A2, c, av/2, 0, DV)), sd-3, sd-3); WW = 930*w+dw*1.2-bd*.7+s.spread(10, 16); b1, b2, DW = WW*.263, WW*.737, DV*.94; wo, wi = half_width(b1-A2, c, DW), half_width(WW/2-b1, c, DW); wm = (wo+wi)/2; add("W", U(leg(A2, c, b1, 0, wo, wm), leg(WW/2, c, b1, 0, wi, wm), leg(WW/2, c, b2, 0, wi, wm), leg(WW-A2, c, b2, 0, wo, wm)), sd+2, sd+2)
        mm = 668*w+dw*.9+bd*.5; MV = V*.97; ma = max(MV*.60, half_width(mm/2-MV*.6, c, DV*(.92-bd*.0003))); add("M", U(rect(0, 0, MV, c), rect(mm-MV, 0, mm, c), diag(ma, c, mm/2, 0, DV*(.92-bd*.0003)), diag(mm-ma, c, mm/2, 0, DV*(.92-bd*.0003))), SS, SS)
        nn = 566*w+dw*.6+bd*.15; na = max(V*.62, half_width(nn-V*1.24, c, DV*(1-bd*.0009))); add("N", U(cs(), T(cs(), e=nn-V), diag(na, c, nn-na, 0, DV*(1-bd*.0009))), SS, SS); KW = 562*w+dw*.7-bd*.4+s.spread(19, 32); add("K", s.kay(cs(), V, KW-66, c, c*.315, .30, KW-52, DV*.97), SS, sd-4)
        XW = 590*w+dw*.8+s.spread(32, 58); add("X", U(diag(A2+12, c, XW-A2, 0, DV), diag(XW-A2-12, c, A2, 0, DV)), sd, sd); s.Y = wye(XW, c, c*.40, V, DV); s.XW = XW; add("Y", s.Y, sd-3, sd-3); add("Z", s.zed(540*w+dw*.5-bd*.3, c, H, DV), 34, 34)

    def figures(s):
        v, h, k, w, dw = s.v, s.h, s.k, s.ws, s.dw; c = CAP; fw = 600*w+dw*.3; bd = max(dw, 0); nv, nh = v*1.03, h*(1+bd*.0007); nw = fw-84; fw += (24-bd*.16)*w; s.fw, s.nw = fw, nw; cn = lambda ch, p: s.center(ch, p, fw)
        kv = min(.665+KVO, .83); oval = lambda x0, y0, x1, y1, kh, kw: contour((x1, (y0+y1)/2), *[tuple(g[1:]) for g in (seg((x1, (y0+y1)/2), (0, 1), ((x0+x1)/2, y1), (-1, 0), kh, kw, kh), seg(((x0+x1)/2, y1), (-1, 0), (x0, (y0+y1)/2), (0, -1), kh, kh, kw), seg((x0, (y0+y1)/2), (0, -1), ((x0+x1)/2, y0), (1, 0), kh, kw, kh), seg(((x0+x1)/2, y0), (1, 0), (x1, (y0+y1)/2), (0, 1), kh, kh, kw))])
        cn("0", U(oval(0, -OC, nw, c+OC, k, kv), oval(nv, -OC+nh, nw-nv, c+OC-nh, k, min(kv+.02, .84)).hole()));
        # 1：小旗上下两边平行，角度不随粗细变，上沿正好收在竖画左上角
        ux = 172*w; m1 = .74*(.985/s.P["ws"])**.6; tv = nh*(1.03-bd*.0017)*math.hypot(1, m1); yt1 = c-m1*ux
        one = contour((0, yt1-tv), (ux, c-tv), (ux, 0), (ux+nv, 0), (ux+nv, c), (ux, c), (0, yt1))
        s.g["1"] = (T(one, e=42), 42+ux+nv+84); s.g["1.tnum"] = (T(one, e=(fw-ux-nv)/2-28*w), fw); hw = math.hypot(nv*.714, nh*.70)/2
        # 2：上弧左右等高，两头都走到竖直；斜脊两条边等距，底部竖直收到左下角
        W2 = nw*.955; xl, xr, yr, yt2 = W2*.012, W2*.985, c*.706, c*.668; xa, xi = (xl+xr)/2, xr-nv; rise = ((xi, yr), (xi, yr-c*.31), (0, c*(.455+bd*.0004)), (0, 0)); x0, p2, p1 = parallel(rise, (xr, yr), (nv*1.16, nh), .20+bd*.009, nv*(.965-bd*.0005))
        nt = nv*s.taper; hood = [(p2, p1, (xr, yr)), seg((xr, yr), (0, 1), (xa, c+OC), (-1, 0), k)[1:], seg((xa, c+OC), (-1, 0), (xl, yr), (0, -1), k)[1:]]; roof = [seg((xl+nt, yr), (0, 1), (xa, c+OC-nh), (1, 0), k)[1:], seg((xa, c+OC-nh), (1, 0), (xi, yr), (0, -1), k)[1:], rise[1:]]
        cn("2", contour((0, 0), (W2, 0), (W2, nh), (x0, nh), *[tuple(g) for g in hood], (xl, yt2), (xl+nt, yt2), (xl+nt, yr), *[tuple(g) for g in roof]))
        cn("3", U(stroke([(nv*.5, c*.676, 0, 1, s.taper), (nv*.5, c*.712, 0, 1, s.taper), (nw*.485, c+OC-nh/2, 1, 0), (nw-nv*.68, c*.738, 0, -1), (nw*.52, c*.522, -1, 0), (nw*.34, c*.522, -1, 0)], nv, nh, .60, cut0=0), stroke([(nw*.34, c*.522, 1, 0), (nw*.52, c*.522, 1, 0), (nw-nv*.5, c*.284, 0, -1), (nw*.485, -OC+nh/2, -1, 0), (nv*.5, c*.268, 0, 1, s.taper), (nv*.5, c*.304, 0, 1, s.taper)], nv, nh, .60, cut1=0)))
        fy = c*.215; sx = nw+4-nv-46*w; xt = sx+nv*.34; W4 = half_width(xt*.8, c-fy-nh, nv*(.93-bd*.0013))
        cn("4", U(rect(sx, 0, sx+nv, c), rect(0, fy, nw+4, fy+nh), poly((0, fy+nh*.5), (0, fy+nh), (xt-W4, c), (xt+W4, c), (2*W4, fy+nh), (2*W4, fy+nh*.5))))
        x0, x1, yb = nw*.130, nw*.080, c*.440; cx5 = x1+nv*.92; xm, tm = max(nw*.51, cx5+nw*.05), c*.636+4; ux, uy = x1+nv*.45, yb+nh*1.05; yt = c-s.tip(c, OC, nh, .115); t5 = s.tx*.8; hx = nv*.5
        cn("5", U(rect(x0, c-nh, nw-22, c), poly((x0, c), (x0+nv*.92, c), (cx5, yb), (x1, yb)), band([(ux, uy, xm-ux, 1.7*(tm-uy)), (xm, tm, 1, 0), (nw, c*.312, 0, -1), (nw*.485, -OC, -1, 0), (0, c*.268, 0, 1), (0, c*.304, 0, 1)], [(cx5, yb, xm-cx5, 2.1*(tm-nh-yb)), (xm, tm-nh, 1, 0), (nw-nv, c*.312, 0, -1), (nw*.485, -OC+nh, -1, 0), (nt, c*.268, 0, 1), (nt, c*.304, 0, 1)])))
        n6, h6 = nv*(1-bd*.0003), nh*(1-bd*.0004)
        # 6：背部有一段竖直边，上弧在正中，钩走到竖直才收口，圈左右对称
        b6, xc, yA, yB, yo, yh, yt6 = c*.640, nw*.5, c*.375, c*.515, c*.314, c*.748, c*.722; xe = nw*.955; xq = xe-n6*s.taper; xm = (n6+xq)/2
        shell = contour((xe, yt6), (xe, yh), *[tuple(g[1:]) for g in (seg((xe, yh), (0, 1), (xc, c+OC), (-1, 0), k), seg((xc, c+OC), (-1, 0), (0, yB), (0, -1), k, k, kv-.02))], (0, yA), *[tuple(g[1:]) for g in (seg((0, yA), (0, -1), (xc, -OC), (1, 0), k, kv-.03, k), seg((xc, -OC), (1, 0), (nw, yo), (0, 1), k, k, kv-.03), seg((nw, yo), (0, 1), (xc*1.03, b6), (-1, 0), k), seg((xc*1.03, b6), (-1, 0), (n6*.62, c*.405), (0, -1), .54))],
            (n6, c*.44), (n6, yB), *[tuple(g[1:]) for g in (seg((n6, yB), (0, 1), (xm, c+OC-h6), (1, 0), k, kv-.02, k), seg((xm, c+OC-h6), (1, 0), (xq, yh), (0, -1), k))], (xq, yt6))
        ym = (b6-OC)/2; xR, y0_, y1_ = nw-n6, -OC+h6, b6-h6*.97; eye = contour((xR, ym), *[tuple(g[1:]) for g in (seg((xR, ym), (0, 1), (xc, y1_), (-1, 0), k), seg((xc, y1_), (-1, 0), (n6, ym), (0, -1), k, k, k+.03), seg((n6, ym), (0, -1), (xc, y0_), (1, 0), k, kv-.03, k), seg((xc, y0_), (1, 0), (xR, ym), (0, 1), k, k, kv-.03))]).hole()
        six = U(shell, eye); cn("6", six); cn("9", rot(six, nw/2, c/2))
        xr7 = nw-6; t7 = nv*(1.10-bd*.0013); w7 = nv*(1.02-bd*.0012); xb7 = nw*.40-nv*.5; edge7 = lambda dx: seg((xr7-dx, c-nh), (-.60*w, -1), (xb7+w7-dx*w7/t7, 0), (-.20*w, -1), .60); r7, l7 = edge7(0), edge7(t7)
        cn("7", U(rect(0, c-nh, xr7, c), contour((xr7, c-nh*.5), (xr7, c-nh), tuple(r7[1:]), l7[3], (l7[2], l7[1], l7[0]), (xr7-t7, c-nh*.5)))); m8 = c*.528; cn("8", U(ring(16, m8-h6*.5, nw-16, c+OC, n6*.97, h6+1.5, k), ring(0, -OC, nw, m8+h6*.5, n6, h6+1.5, k)))
        for d in "023456789": s.g[d+".tnum"] = s.g[d]

    def marks(s):
        v, h, w, dw, k, add = s.v, s.h, s.ws, s.dw, s.k, s.add; c = CAP; d = v*1.16; nw, fw = s.nw, s.fw; cn = lambda ch, p: s.center(ch, p, fw); dotp = lambda x=0, y=0: rect(x, y, x+d, y+d)
        com = lambda y=0: poly((0, y), (0, y+d), (d, y+d), (d, y+4), (d*.62, y-d*.95), (d*.12, y-d*.95), (d*.44, y)); lift = s.soft*(c*.022+max(dw, 0)*.38)
        if s.soft:
            def com(y=0):
                r = d*.55; x, z = d*.5, y+d*.5; q = .5523*r; tw, tx, ty = d*.56, d*.02, y-d*.90
                return contour((x-r, z), ((x-r, z+q), (x-q, z+r), (x, z+r)), ((x+q, z+r), (x+r, z+q), (x+r, z)), ((x+r, z-r*.80), (tx+tw+d*.20, ty+d*.42), (tx+tw, ty)), (tx, ty), ((tx+d*.10, ty+d*.26), (x-d*.06, z-r-d*.10), (x-d*.05, z-r+d*.02)), ((x-q, z-r+d*.03), (x-r, z-q), (x-r, z)))
        add(".", dotp(), 56, 56); add(",", com(), 56, 56); add(":", U(dotp(), dotp(0, XH-d-10)), 62, 62); add(";", U(com(), dotp(0, XH-d-10)), 62, 62)
        ex = U(dotp(), poly((d*.10, c), (d*.90, c), (d*.80, c*.27+lift), (d*.20, c*.27+lift))); add("!", ex, 72, 72); add("\u00a1", rot(ex, d/2, XH/2), 72, 72); qq = 404*w+max(dw, 0)*.70; vq_ = v*(1-max(dw, 0)*.0006)
        qm = U(stroke([(vq_*.54, s.tip(c, OC, h, .120), s.tx*.6, 1), (qq*.48, c+OC-h/2, 1, 0), (qq-vq_*.58, c*.742, 0, -1, 1., .46), (qq*.47, c*.265+lift, 0, -1, 1., .52)], vq_, h, .60, cut0=0), rect(qq*.47-d/2, 0, qq*.47+d/2, d)); add("?", qm, 34, 34); add("\u00bf", rot(qm, qq/2, XH/2), 34, 34)
        qv = v*.86; add("'", rect(0, c*.66, qv, c), 58, 58); add('"', U(rect(0, c*.66, qv, c), rect(qv*2.05, c*.66, qv*3.05, c)), 58, 58); cm = com(c-d); ql = rot(cm, d/2, c-d/2-d*.475)
        for ch, p in (("\u2019", cm), ("\u2018", ql), ("\u201d", U(cm, T(cm, e=d*1.5))), ("\u201c", U(ql, T(ql, e=d*1.5))), ("\u201a", com()), ("\u201e", U(com(), T(com(), e=d*1.5)))): add(ch, p, 36, 36)
        lp = stroke([(196, c+46, -.62, -1), (v*.5, c*.42, 0, -1, 1., .80), (196, -148, .62, -1)], v*.94, h*.94, .56, cut0=0, cut1=0); add("(", lp, 54, 22); add(")", flipx(lp, 100), 22, 54); kw = v*.94+98*min(1, .5+.5*w); bk = U(rect(0, -140, v*.94, c+40), rect(0, c+40-h*.92, kw, c+40), rect(0, -140, kw, -140+h*.92)); add("[", bk, 74, 26); add("]", flipx(bk, kw/2), 26, 74)
        br = stroke([(236, c+44-h*.46, -1, 0), (126, c*.868, 0, -1), (126, c*.59, 0, -1), (10, c*.43, -1, 0)], v*.94, h*.92, .6); br = U(br, flipy(br, c*.43)); add("{", br, 22, 26); add("}", flipx(br, 118), 26, 22); sh = 316*w
        add("/", diag(v*.5, -92, sh, c+40, v*.9), 12, 12); add("\\", diag(sh, -92, v*.5, c+40, v*.9), 12, 12); add("|", rect(0, -160, v*.84, c+60), 96, 96); my = XH*.5
        for ch, n, b in (("-", 262, 50), ("\u2013", 470, 40), ("\u2014", 860, 40)): add(ch, rect(0, my-h*.5, n*w, my+h*.5), b, b)
        add("_", rect(0, -92-h*.9, 500, -92), 0, 0); mo = c*.46; pl = nw*.94; ph = h*.96; bar = lambda y: rect(0, y-ph/2, pl, y+ph/2); cross = U(bar(mo), rect(pl/2-ph*.52, mo-pl/2, pl/2+ph*.52, mo+pl/2))
        cn("+", cross); cn("=", U(bar(mo+98), bar(mo-98))); cn("\u2212", bar(mo)); cn("\u00d7", T(cross, .64, .64, -.64, .64, 0, mo*.36-pl*.32)); lt = U(poly((0, mo-ph*.40), (0, mo+ph*.40), (pl, mo+pl*.42), (pl, mo+pl*.42-ph*1.12)), poly((0, mo-ph*.40), (0, mo+ph*.40), (pl, mo-pl*.42+ph*1.12), (pl, mo-pl*.42))); cn("<", lt); cn(">", flipx(lt, pl/2))
        g2 = 170*w; gv = v*(.80-max(dw, 0)*.0022); gt = gv*math.hypot(g2, 150)/150; ar = poly((0, my+150), (gt, my+150), (gt+g2, my), (gt, my-150), (0, my-150), (g2, my)); g3 = U(ar, T(ar, e=gt+40+52*w)); gb = g3.bounds
        for ch, p in (("\u203a", ar), ("\u2039", flipx(ar, (g2+gt)/2)), ("\u00bb", g3), ("\u00ab", flipx(g3, (gb[0]+gb[2])/2))): add(ch, p, 40, 40)
        star = U(*[T(rect(-qv*.44, 0, qv*.44, 168), math.cos(a), math.sin(a), -math.sin(a), math.cos(a)) for a in [i*2*math.pi/5 for i in range(5)]]); add("*", T(star, f=c-160), 40, 40)
        cn("#", U(diag(nw*.22, 0, nw*.38, c, v*.80), diag(nw*.62, 0, nw*.78, c, v*.80), rect(0, c*.31-h*.42, nw-8, c*.31+h*.42), rect(8, c*.69-h*.42, nw, c*.69+h*.42))); cn("$", U(s.ess(nw, c, v*.99, h*.96, OC, .148), rect(nw/2-v*.38, c-20, nw/2+v*.38, c+92), rect(nw/2-v*.38, -92, nw/2+v*.38, 20)))
        vp = v*(.86-max(dw, 0)*.0034); pr = max(262*w+dw*.5, 2*vp+44+40*w); rg = ring(0, 0, pr, c*.47, vp, h*(.84-max(dw, 0)*.0018), k); PW = 2*pr+206*w; add("%", U(T(rg, f=c*.53+6), T(rg, e=PW-pr, f=-6), diag(PW*.27, 0, PW*.73, c, v*(.82-max(dw, 0)*.002))), 40, 40)
        gd = max(dw, 0); x0, xl, xh, yA, yl = 612*w-31, v*.5+92*w-gd*.25, 408*w+gd*.35, c*.50, c*.785; ts = (x0-xl)/(yA+(yl-yA)/1.7)
        add("&", stroke([(x0, 0, -ts, 1), (x0-ts*yA, yA, -ts, 1), (xl, yl, 0, 1), ((xl+xh)/2, c+OC-h/2, 1, 0), (xh, c*.795, 0, -1), (262*w, c*.520, -1.48*w, -1), (v*.5, c*.225, 0, -1), (222*w+gd*.3, -OC+h/2, 1, 0), (552*w+gd*.3, c*.42, .10, 1)], v, h, .58, cut0=0, cut1=0), s.sr, 14)
        AW = 812*w+max(dw, 0)*.5; va, hq = v*(.84-max(dw, 0)*.0026), h*(.80-max(dw, 0)*.0022); ah = s.P.get("at", 420)*w; ax = AW*.5+ah*.36; add("@", U(ring(AW*.5-ah*.44, 118, ax, 118+XH*.80, va, hq, k), stroke([(AW*.735, -78, -1, -.38), (AW*.5, -138+hq/2, -1, 0), (va/2, c*.39, 0, 1), (AW*.5, c+34-hq/2, 1, 0), (AW-va/2, c*.45, 0, -1), (AW*.80, 118+hq/2, -1, 0), (ax-va/2, 268, 0, 1), (ax-va/2, 118+XH*.40, 0, 1)], va, hq, .58)), 44, 44)
        cn("^", U(diag(0, c*.60, 150*w, c, v*.82), diag(300*w, c*.60, 150*w, c, v*.82))); pt = pl-v*.22; cn("~", stroke([(0, mo-44, .30, 1), (pt*.27, mo+52, 1, 0), (pt*.73, mo-52, 1, 0), (pt, mo+44, .30, 1)], v*.92, h*.92, .52)); add("`", poly((0, ASC), (v*1.05, ASC), (v*1.75, ASC*.86), (v, ASC*.86)), 60, 90)
        add("\u00b7", rect(0, my-d/2+20, d, my+d/2+20), 70, 70); add("\u2026", U(dotp(), dotp(d+118), dotp(2*d+236)), 60, 60); bu = s.soft*max(dw, 0)*.45; add("\u2022", blob(-bu, my-68-bu, 176+bu, my+108+bu, .56), 70, 70); ay, aL = c*.42, 620
        hx, hy = 196, 206; av = v*(.90-max(dw, 0)*.0014); at = av*math.hypot(hx, hy)/hy; hs = h*.46
        arrow = U(poly((aL-hx-at, ay+hy), (aL-hx, ay+hy), (aL, ay), (aL-hx, ay-hy), (aL-hx-at, ay-hy), (aL-at, ay)), rect(0, ay-hs, aL-hx*hs/hy-2, ay+hs)); add("\u2192", arrow, 50, 50); add("\u2190", flipx(arrow, aL/2), 50, 50)
        for ch in " \u00a0": s.g[ch] = (Shape(), 260*(.5+.5*w))

    def extra(s):
        v, h, V, H, w, dw, k, add = s.v, s.h, s.V, s.H, s.ws, s.dw, s.k, s.add; c = CAP; lw = w*.968; top = XH+OV
        ob = 500*lw*.982+dw*.75; add("ø", U(ring(0, -OV, ob, top, v, h, k), diag(ob*.10, -44, ob*.90, XH+44, v*.62)), s.sr, s.sr); add("Ø", U(s.Oring, diag(s.ow*.12, -44, s.ow*.88, c+44, V*.64)), s.sr+2, s.sr+2)
        e, _ = s.g["e"]; eb = e.bounds; ox = ob-v*.98; add("œ", U(ring(0, -OV, ob, top, v, h, k), T(e, e=ox-eb[0])), s.sr, s.sr-8); aw = 444*lw*.991+dw*.7; ax = aw-v/2; bh = h*.93
        add("æ", U(stroke([(v*.58, s.tip(XH, OV, h, .118), s.tx*.85, 1), (aw*.50, top-h/2, 1, 0), (ax, top-h/2-.273*XH, 0, -1), (ax, XH*.50, 0, -1)], v, h, .60, cut0=0), stroke([(ax, XH*.588-bh/2, -1, 0), (aw*.50, XH*.588-bh/2, -1, 0), (v/2, XH*.272, 0, -1), (aw*.42, -OV+bh/2, 1, 0), (ax+v*.20, XH*.27, .60, 1)], v, bh, k), T(e, e=aw-v-eb[0])), s.sr-6, s.sr-8)
        ee = 420*w+dw*.6; A2, av, ay, DV = s.A; ex = av*.56; add("Æ", U(diag(A2, 0, ex, c, DV), T(s.E(ee), e=ex-V*.2), rect(A2+(ex-A2)*ay/c, ay, ex, ay+H*.92)), s.sd-3, 34); add("Œ", U(s.Oring, T(s.E(ee), e=s.ow-V)), s.sr+2, 34)
        zw = 500*lw+dw*.8; add("ß", stroke([(v/2, 0, 0, 1), (v/2, ASC*.74, 0, 1), (zw*.49, ASC+OV-h/2, 1, 0), (zw*.86-v/2, ASC*.775, 0, -1), (zw*.60, ASC*.500, .10, -1), (zw-v/2, XH*.262, 0, -1), (zw*.62, -OV+h/2, -1, 0), (zw*.42, h/2+2, -1, .10)], v, h, .58, cut1=90), s.ss, s.sr-6)
        fw, nw = s.fw, s.nw; he = h*(.80-max(dw, 0)*.0036); cn = lambda ch, p: s.center(ch, p, fw); cn("€", U(T(s.open_round(nw-22, c, v*(1-max(dw, 0)*.0013), h*.96, OC, .140), e=36), rect(0, c*.578-he/2, nw*.76, c*.578+he/2), rect(0, c*.422-he/2, nw*.72, c*.422+he/2)))
        vl = v*(1-max(dw, 0)*.0012); xs, xe = nw*.10+vl*.5, nw-vl*.58; cn("£", U(stroke([(xe, s.tip(c, OC, h, .110), s.tx*.8*-1, 1), ((xs+xe)/2, c+OC-h/2, -1, 0), (xs, c*.70, 0, -1), (xs, 0, 0, -1)], vl, h, .60, cut0=0), rect(0, 0, nw-6, h), rect(0, c*.43-he/2, nw*.76, c*.43+he/2)))
        cn("¥", U(wye(nw+6, c, c*.42, v, v*.97), rect(nw*.10, c*.345-he/2, nw*.90+6, c*.345+he/2), rect(nw*.10, c*.180-he/2, nw*.90+6, c*.180+he/2)))
        R0 = c+2*OC; CW = R0*min(1, .55+.46*w); vq = .76-max(dw, 0)*.0030; circ = ring(0, -OC, CW, c+OC, v*(vq-.06), h*(vq-.06), .56); sc = s.open_round(CW*.44, c*.50, v*vq, h*vq, 8, .10); add("©", U(circ, T(sc, e=CW*.29, f=c*.25)), 44, 44)
        rp = CW*.36; add("®", U(circ, T(U(rect(0, 0, v*vq, c*.50), s.dbowl(v*vq*.5, c*.20, rp, c*.50, v*vq, h*vq), diag(rp*.52, c*.20+h*.3, rp*.94, 0, v*vq)), e=CW*.33, f=c*.25)), 44, 44); q5 = v*(.62-max(dw, 0)*.0024); m5 = max(280*w, 2*q5+130)+dw*.3; t5 = 220*w+dw*.2; tmx = t5+44*w
        add("™", U(rect(0, c-h*.62, t5, c), rect(t5/2-q5/2, c*.55, t5/2+q5/2, c), rect(tmx, c*.55, tmx+q5, c), rect(tmx+m5-q5, c*.55, tmx+m5, c), diag(tmx+q5*.75, c, tmx+m5/2, c*.55, q5*.9), diag(tmx+m5-q5*.75, c, tmx+m5/2, c*.55, q5*.9)), 40, 40); vd = .74-max(dw, 0)*.0032; dg = max(236*w+dw*.4, 2*v*vd+72); add("°", ring(0, c-250, dg, c+OC, v*vd, h*vd, .56), 44, 44)

    def middle(s, b, bb): return bb[0]+(444*s.ws*.968*.991+s.dw*.7)*.52 if b == "a" else (bb[0]+bb[2])/2
    def accents(s):
        v, h, w, dw, k, add = s.v, s.h, s.ws, s.dw, s.k, s.add; c = CAP
        # 附加符号，原点在水平中心，底边 y=0
        gv, gh = v*.90, 118; d = v*1.02; gap = d*.5+max(38*w, 22); cx = 104*w+dw*.2; tx = 118*w+dw*.25; tw_ = 132*w+30*max(0, 1-w)+max(dw, 0)*.15; th = h*(.86-max(dw, 0)*.0028); wave = lambda o: [(-tw_, 22+o, .75, 1), (-tw_*.46, 84+o, 1, 0), (tw_*.46, 38+o, 1, 0), (tw_, 100+o, .75, 1)]; vr = .66-max(dw, 0)*.0030; rr_ = max(92*w+dw*.3, v*vr+30)
        M = {"\u0300": poly((-gv*.5-70*w, gh), (gv*.5-70*w+8, gh), (gv*.5+34*w, 0), (-gv*.5+42*w, 0)), "\u0302": U(diag(-cx, 0, 0, gh, v*.72), diag(cx, 0, 0, gh, v*.72)), "\u0308": U(rect(-gap-d/2, 8, -gap+d/2, 8+d), rect(gap-d/2, 8, gap+d/2, 8+d)),
             "\u0303": band(wave(th/2), wave(-th/2), .58), "\u030a": ring(-rr_, -6, rr_, 162+max(dw, 0)*.45, v*vr, h*vr, .56)}
        M["\u0301"] = flipx(M["\u0300"], 0); vc, hc = v*(.66-max(dw, 0)*.0022), h*(.64-max(dw, 0)*.0026); yt, yb = -66, -203+hc/2; ced = U(rect(-vc/2, yt-hc/2, vc/2, 14), stroke([(-vc/2, yt, 1, 0), (8*w, yt, 1, 0), (70*w+v*.2, (yt+yb)/2, 0, -1), (0, yb, -1, 0), (-74*w, yb, -1, 0)], vc, hc, .58))
        for ch in "ÀÁÂÃÄÅÇÈÉÊËÌÍÎÏÑÒÓÔÕÖÙÚÛÜÝŸàáâãäåçèéêëìíîïñòóôõöùúûüýÿŠšŽž":
            b, m = unicodedata.normalize("NFD", ch); 
            if m == "\u030c": M[m] = flipy(M["\u0302"], gh/2)
            p, a = s.g["\u0131" if b == "i" else b]; bb = p.bounds; mid = s.middle(b, bb)
            if b in 'iI' and not s.fixed:
                q = M[m].bounds; grow = max(0, q[2]-q[0]+36-a)/2; p, a, mid = T(p, e=grow), a+2*grow, mid+grow
            s.g[ch] = (U(p, T(ced, e=mid+10, f=-OV+4)) if m == "\u0327" else U(p, T(M[m], e=mid, f=(c+44 if b.isupper() else XH+72))), a)
        for ch, m, y in (("\u00b4", "\u0301", XH+72), ("\u00a8", "\u0308", XH+72)): add(ch, T(M[m], f=y), 60, 60)

def signed_area(start, segs):
    pts = [start]
    for g in segs: pts += [tuple(q) for q in (bez([np.array(pts[-1]), *[np.array(q) for q in g]], [.25, .5, .75, 1]) if len(g) == 3 else [g[0]])]
    a = np.array(pts); return .5*float(np.sum(a[:, 0]*np.roll(a[:, 1], -1)-np.roll(a[:, 0], -1)*a[:, 1]))
def reverse(start, segs):
    pts = [start]+[g[-1] for g in segs]; out = [((g[1], g[0], pts[i]) if len(g) == 3 else (pts[i],)) for i, g in reversed(list(enumerate(segs)))]; return pts[-1], out

def slanted(shape, v, h, angle, soft=.0):
    """右倾，并按方向补回粗细：推斜会让「/」方向的笔画变细、「\\」方向变粗，每条边沿法线挪回一半的差。以 x 高中线为轴，字与字之间的空隙不变。
    几个轮廓共用的端点（v 的尖、z 的转角）取同一个位移，合并后不错位。"""
    m = math.tan(math.radians(angle)); lean = lambda q: np.array((q[0]+(q[1]-XH/2)*m, q[1])); out = Shape(); work = []; shared = {}; spot = lambda q: (round(q[0]*2), round(q[1]*2))
    for start, segs, hole in shape:
        pts = [np.array(start, float)]+[np.array(q, float) for g in segs for q in g]; closed = np.allclose(pts[0], pts[-1], atol=.01); ring_ = pts[:-1] if closed else pts; n = len(ring_)
        side = 1 if (signed_area(start, segs) > 0) != hole else -1
        def edge(i, step):
            j = i
            for _ in range(n):
                j = (j+step) % n; d = (ring_[j]-ring_[i])*step
                if np.hypot(*d) > .05: break
            d = unit(d); e = np.array((d[0]+m*d[1], d[1])); g = np.hypot(*e); e = e/g; return np.array((e[1], -e[0]))*side, .5*math.hypot(v*d[1], h*d[0])*(1-1/g)
        move = []
        for i in range(n):
            (n1, d1), (n2, d2) = edge(i, -1), edge(i, 1); det = n1[0]*n2[1]-n1[1]*n2[0]
            if abs(det) < .12: q = unit(n1+n2)*(d1+d2)/2 if np.hypot(*(n1+n2)) > .1 else np.zeros(2)
            else: q = np.array((d1*n2[1]-d2*n1[1], d2*n1[0]-d1*n2[0]))/det
            lim = 2.5*max(abs(d1), abs(d2)); L = np.hypot(*q); move.append(q*lim/L if L > lim > 0 else q)
        ends = {0}; at = 0
        for g in segs: at += len(g); ends.add(at % n)
        work.append((ring_, move, closed, segs, hole, ends))
        for i in ends: shared.setdefault((hole, spot(ring_[i])), {}).setdefault(len(work), move[i])
    for ring_, move, closed, segs, hole, ends in work:
        new = [lean(p)+(np.mean(list(shared[hole, spot(p)].values()), 0) if i in ends else m_) for i, (p, m_) in enumerate(zip(ring_, move))]
        if closed: new.append(new[0])
        it = iter(new[1:]); out.append((tuple(new[0]), [tuple(tuple(next(it)) for _ in g) for g in segs], hole))
    return out
