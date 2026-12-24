"""Vibe42 Sans Rounded：由 Sans 的轮廓推出圆体。先把每个字的重叠笔画合并成外轮廓，再按转角的性质处理：
笔画端头收成整圆，外角倒圆，圆点画成正圆，弧线接竖笔的缺口换成一段凹弧。各母版的转角逐一对应，结果仍可插值。"""
import math
import numpy as np
import pathops
from glyphs import Master, Shape, T, XH, bez, reverse, signed_area, unit

CORNER = .52                 # 外角半径，相对笔画粗细
FULL = 1.02                  # 圆弧比正圆略饱满
TIGHT = .95                  # 相邻两个外角放得下的圆不超过这个大小时，连成一段弧（尖顶、折角）
REACH, LIMIT = .22, 11       # 圆头看着会短，向外补的长度：半径的比例和上限（与 o 的出头相同）
DOT = 1.10                   # 圆点的直径，相对原来方点的边长
FINE = {"®": .72, "™": .60, "©": .72}    # 小号字母的笔画比正文细，外角跟着减小
MIDDLE = "vwxAVWXYÀÁÂÃÄÅÝŸ.,:;·•…!?¡¿‘’“”‚„"    # 按 Sans 的字面居中，其余的字左边对齐
BALANCE = .25                # 两侧缩进不一样时，挪动差值的多少
JOINT, CREVICE = .11, -125  # 弧线接竖笔处的凹弧半径，相对笔画粗细；转角比这更尖的缺口才换成凹弧
KEEP = "_"                   # 下划线要能连成一条线

class Soft(Master):
    """圆体的底稿。字宽、字距和行高都与 Sans 相同，两款互换不会重新换行；plain 是对应的 Sans，done 是倒好圆的正体。"""
    def __init__(s, wdth, stem): super().__init__(wdth, stem, soft=True); s.plain = Master(wdth, stem); s.done = dict(s.g)
def place(masters):
    """定左右位置，需要全部母版一起算：左边和 Sans 对齐，只有一侧缩进的字往那一侧挪一点。"""
    stems = [m.v for m in masters]
    for ch in masters[0].g:
        if not masters[0].g[ch][0]: continue
        for m, r in zip(masters, soften([m.g[ch][0] for m in masters], stems, ch)):
            p, (q, w) = m.g[ch][0], m.plain.g[ch]; a, b = r.bounds, q.bounds
            e = 0 if ch in "ijQ_" else (b[0]+b[2]-a[0]-a[2])/2 if w == m.fw or ch in MIDDLE else (b[2]+m.spread(14, 26)/2-p.bounds[2]) if ch in "yýÿ" else BALANCE*(max(b[2]-a[2], 0)-max(a[0]-b[0], 0))
            m.g[ch] = T(p, e=e), w; m.done[ch] = T(r, e=e), w
    return masters

def merge(shape):
    """合并重叠，返回 [[线段]]，线段为 (起点, 终点) 或 (起点, 控制点, 控制点, 终点)；墨在前进方向左侧。"""
    path = pathops.Path(); pen = path.getPen(glyphSet=None)
    for a, segs, hole in shape:
        if (signed_area(a, segs) > 0) == hole: a, segs = reverse(a, segs)
        pen.moveTo(tuple(map(float, a)))
        for g in segs: q = [tuple(map(float, p)) for p in g]; pen.curveTo(*q) if len(q) == 3 else pen.lineTo(*q)
        pen.closePath()
    path.simplify(fix_winding=True, keep_starting_points=False, clockwise=False); out = []
    for op, pts in path.segments:
        if op == "moveTo": cur = first = pts[0]; segs = []
        elif op == "lineTo": segs.append((cur, pts[0])); cur = pts[0]
        elif op == "curveTo": segs.append((cur, *pts)); cur = pts[-1]
        elif op == "closePath": segs.append((cur, first)); out.append(tidy([tuple(np.array(p, float) for p in s) for s in segs]))
        else: raise ValueError(f"合并后出现了意外的线段 {op}")
    return out
def tidy(segs):
    """去掉长度不到 2 个单位的碎边，把同一直线上的几段并成一段。"""
    segs = [s for s in segs if math.dist(s[0], s[-1]) > 1e-3]; i = 0
    while i < len(segs):
        if math.dist(segs[i][0], segs[i][-1]) < 2: m = segs[i][0]; j = (i+1) % len(segs); segs[j] = (m, *segs[j][1:]); segs.pop(i); continue
        i += 1
    i = 0
    while i < len(segs) and len(segs) > 3:
        a, b = segs[i-1], segs[i]
        if len(a) == len(b) == 2 and abs(turning(a, b)) < 1.2: segs[i] = (a[0], b[1]); segs.pop(i-1); i = max(i-1, 0); continue
        joined = rejoin(a, b) if len(a) == len(b) == 4 else None
        if joined: segs[i] = joined; segs.pop(i-1); i = max(i-1, 0); continue
        i += 1
    return segs
def rejoin(a, b):
    """a、b 如果是同一条曲线切开的两段，拼回原来的曲线。"""
    m, n = math.dist(a[3], a[2]), math.dist(b[1], b[0])
    if m+n < 1e-6: return None
    t = m/(m+n)
    if not .02 < t < .98: return None
    c = (a[0], a[0]+(a[1]-a[0])/t, b[3]+(b[2]-b[3])/(1-t), b[3]); fit = [(blossom(c, (0, t, t)), a[2]), (blossom(c, (t, t, 1)), b[1]), (blossom(c, (t, t, t)), a[3])]
    return c if all(math.dist(p, q) < .6 for p, q in fit) else None
def head(s): return next((unit(p-s[0]) for p in s[1:] if math.dist(p, s[0]) > 1), None)
def tail(s): return next((unit(s[-1]-p) for p in s[-2::-1] if math.dist(p, s[-1]) > 1), None)
def turning(a, b): p, q = tail(a), head(b); return 0. if p is None or q is None else math.degrees(math.atan2(p[0]*q[1]-p[1]*q[0], float(p@q)))

def match(outlines, name):
    """各母版的轮廓逐条、逐点对应，返回 [[母版的线段列表]]。粗细变化时个别母版会少一条边，在对应的角上补一条长度为零的边。"""
    kind = lambda c: "".join("LC"[len(s) == 4] for s in c); nodes = lambda c: np.array([s[0] for s in c]); lead = max(range(len(outlines)), key=lambda m: sum(map(len, outlines[m]))); out = [[] for _ in outlines[lead]]
    span = [(lambda p: (p.min(0), np.maximum(np.ptp(p, axis=0), 1)))(np.vstack([nodes(c) for c in o])) for o in outlines]; norm = lambda c, m: (nodes(c)-span[m][0])/span[m][1]
    def forms(c, long):
        for r in range(len(c)):
            t = c[r:]+c[:r]
            if len(c) == len(long): yield t
            elif len(c) == len(long)-1:
                for p in range(len(long)): at = t[p % len(t)][0]; yield t[:p]+[(at,)*len(long[p])]+t[p:]
    for m, o in enumerate(outlines):
        if len(o) != len(out): raise ValueError(f"{name}: 合并后的轮廓数不一致 {len(out)} {len(o)}")
        free = list(o)
        for k, long in enumerate(outlines[lead]):
            ref = norm(long, lead); fits = [(float(np.sum((norm(t, m)-ref)**2)), i, t) for i, c in enumerate(free) for t in forms(c, long) if kind(t) == kind(long)]
            if not fits: raise ValueError(f"{name}: 母版 {m} 的轮廓和基准对不上 {kind(long)} {[kind(q) for q in free]}")
            _, i, t = min(fits, key=lambda f: f[0]); free.pop(i); out[k].append(t)
    return out

def arc(s): p = bez(s, np.linspace(0, 1, 65)); return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
def size(s): return math.dist(*s) if len(s) == 2 else float(arc(s)[-1])
def cut(s, a, b):
    """从两头各截去 a、b 的长度；负数表示直线向外延长。"""
    if math.dist(s[0], s[-1]) < 1e-6 and len(s) == 2: return s
    if len(s) == 2: u = unit(s[1]-s[0]); return s[0]+u*a, s[1]-u*b
    d = arc(s); t0, t1 = np.interp([max(a, 0), d[-1]-max(b, 0)], d, np.linspace(0, 1, 65)); p = lambda *t: (lambda c: c[0])([np.array(q, float) for q in [blossom(s, t)]])
    return p(t0, t0, t0), p(t0, t0, t1), p(t0, t1, t1), p(t1, t1, t1)
def blossom(s, t):
    q = list(s)
    for u in t: q = [a+(b-a)*u for a, b in zip(q, q[1:])]
    return q[0]
def bend(a, ta, b, tb):
    """从 a（方向 ta）到 b（方向 tb）的圆角。"""
    den = ta[0]*tb[1]-ta[1]*tb[0]; d = b-a; phi = math.atan2(den, float(ta@tb)); s = (d[0]*tb[1]-d[1]*tb[0])/den; x = a+ta*s
    k = min(4/3*math.tan(phi/4)/math.tan(phi/2)*FULL, .95); return a+k*(x-a), b+k*(x-b), b
def halves(a, ta, b, tb):
    """端头和折角：从 a 向左转到 b，分成两段弧。a、b 到圆心等距时就是圆。"""
    spin = math.atan2(ta[0]*tb[1]-ta[1]*tb[0], float(ta@tb)) % (2*math.pi); c, d = math.cos(spin/2), math.sin(spin/2); m = np.array((c*ta[0]-d*ta[1], d*ta[0]+c*ta[1])); left = lambda v: np.array((-v[1], v[0]))
    r = float((b-a)@m)/(2*d); o = (a+left(ta)*r+b+left(tb)*r)/2; top = o-left(m)*r; return [bend(a, ta, top, m), bend(top, m, b, tb)]
def absorb(curve, line):
    """弧线末尾接的一小段直线并进弧线，圆头才有地方收。curve 的终点是 line 的起点。"""
    end, u, w = line[1], head(curve), tail(line); want = np.vstack([bez(curve, np.linspace(0, 1, 40)), line[0]+(line[1]-line[0])*np.linspace(.1, 1, 8)[:, None]]); t = np.linspace(0, 1, 160)
    make = lambda q: (curve[0], curve[0]+u*q[0], end-w*q[1], end); cost = lambda q: float(np.mean(np.min(np.hypot(*(want[:, None]-bez(make(q), t)[None]).transpose(2, 0, 1)), 1)**2)) if min(q) > 1 else 1e9
    q = np.array((math.dist(curve[0], curve[1]), math.dist(curve[2], curve[3])+math.dist(*line))); step = q*.2; val = cost(q)
    for _ in range(40):
        moved = False
        for i in (0, 1):
            for sg in (1, -1):
                n = q.copy(); n[i] += sg*step[i]; e = cost(n)
                if e < val: q, val, moved = n, e, True
        if not moved: step *= .5
    return make(q)
back = lambda s: tuple(reversed(s))
def nose(a, b, edge, grow):
    """端头：同时贴住两侧边线 a、b 和端线（外移 grow）的内切圆。a 走向端头，b 离开端头。返回两侧各截去多少（负数为延长）、圆心和半径。"""
    out = np.array((edge[1], -edge[0])); level = max(float(a[-1]@out), float(b[0]@out))+grow; u0, w0 = tail(a), head(b); reach = 60.
    def spread(s, start, way):                           # 从端头往回数的一串点、切向和到端头的距离，前面垫一段延长线
        if len(s) == 2: d = np.linspace(-reach, math.dist(*s)+reach, 400); return start+way*d[:, None], np.broadcast_to(way, (400, 2)), d
        t = np.linspace(0, 1, 400); p = bez(s, t); d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))]); g = np.gradient(p, axis=0); g /= np.maximum(np.hypot(*g.T), 1e-9)[:, None]; e = np.linspace(-reach, -1, 40)
        return np.vstack([start+way*e[:, None], p]), np.vstack([np.broadcast_to(way, (40, 2)), g]), np.concatenate([e, d])
    pa, ga, da = spread(a if len(a) == 2 else back(a), a[-1], -u0); pb, _, db = spread(b, b[0], w0); na = np.stack([ga[:, 1], -ga[:, 0]], 1)
    d = pb[None]-pa[:, None]; dot = np.einsum("ijk,ik->ij", d, na); r = np.where(dot > 1e-6, (d**2).sum(2)/np.maximum(2*dot, 1e-6), np.inf); k = r.argmin(1); r = r[np.arange(len(k)), k]; top = (pa+na*r[:, None])@out+r-level
    i = next(q for q in range(1, len(top)) if top[q] <= 0 < top[q-1]); f = top[i-1]/(top[i-1]-top[i]); mix = lambda v: v[i-1]+(v[i]-v[i-1])*f; size_ = float(mix(r)); return float(mix(da)), float(mix(db[k])), mix(pa)+mix(na)*size_, size_
def trail(s, start):
    """从 start 那头数起的一串点、指向空白一侧的法线和位置参数。"""
    t = np.linspace(0, 1, 300); p = bez(s, t) if len(s) == 4 else s[0]+(s[1]-s[0])*t[:, None]; g = np.gradient(p, axis=0); g /= np.maximum(np.hypot(*g.T), 1e-9)[:, None]; n = np.stack([g[:, 1], -g[:, 0]], 1); d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    return (p, n, d) if start else (p[::-1], n[::-1], d[-1]-d[::-1])
def valley(a, b, r):
    """凹弧：与两条边都相切、半径为 r 的圆。a、b 是从缺口往外走的 (点, 法线, 位置)。返回两边切点的下标，放不下时为 None。"""
    p, q = a[0]+a[1]*r, b[0]+b[1]*r; u, v = np.diff(p, axis=0), np.diff(q, axis=0); w = q[None, :-1]-p[:-1, None]; den = u[:, None, 0]*v[None, :, 1]-u[:, None, 1]*v[None, :, 0]
    with np.errstate(divide="ignore", invalid="ignore"): x = (w[..., 0]*v[None, :, 1]-w[..., 1]*v[None, :, 0])/den; y = (w[..., 0]*u[:, None, 1]-w[..., 1]*u[:, None, 0])/den
    hits = np.argwhere((x >= 0) & (x <= 1) & (y >= 0) & (y <= 1))
    if not len(hits): return None
    i, j = hits[np.argmin(hits.sum(1))]; return i+float(x[i, j]), j+float(y[i, j])

def soften(shapes, stems, name):
    """shapes 与 stems 按母版排列；返回结构一致的圆体轮廓。"""
    if name in KEEP or not shapes[0]: return shapes
    out = [Shape() for _ in shapes]
    for contour in match([merge(p) for p in shapes], name):
        for shape, (start, segs) in zip(out, round_contour(contour, stems, FINE.get(name, 1.))): area = signed_area(start, segs); shape.append((start, segs, area < 0))
    return out
def round_contour(masters, stems, fine):
    masters = [list(c) for c in masters]; i = 0
    while i < len(masters[0]):                          # 外角前后的短直线如果顺着弧线，并进弧线
        n = len(masters[0]); turn = [np.mean([turning(c[k-1], c[k]) for c in masters]) for k in range(n)]; j, h = (i+1) % n, i-1
        if n > 4 and len(masters[0][i]) == 2 and np.mean([size(c[i])/s for c, s in zip(masters, stems)]) < .36:
            if turn[j] > 20 and abs(turn[i]) < 4 and len(masters[0][h]) == 4:
                for c in masters: c[h] = absorb(c[h], c[i]); c.pop(i)
                continue
            if turn[i] > 20 and abs(turn[j]) < 4 and len(masters[0][j]) == 4:
                for c in masters: c[j] = back(absorb(back(c[j]), back(c[i]))); c.pop(i)
                continue
        i += 1
    n, M = len(masters[0]), range(len(masters)); turn = np.array([[turning(c[i-1], c[i]) for i in range(n)] for c in masters]); long = np.array([[size(s) for s in c] for c in masters])
    phi, line = turn.mean(0), [len(s) == 2 for s in masters[0]]; convex = phi > 20; nxt = lambda i: (i+1) % n; rel = (long/np.array(stems)[:, None]).mean(0)
    if n == 4 and all(line) and all(convex) and abs(rel[0]-rel[1]) < .14*rel[0]: return [disc(c) for c in masters]
    both = [i for i in range(n) if line[i] and convex[i] and convex[nxt(i)] and rel[i] < 1.7]; role = {}                 # 两端都是外角的短边：端头、尖顶或折角
    for i in sorted(both, key=lambda i: (abs(phi[i]+phi[nxt(i)]-180) > 16, rel[i])):
        j = nxt(i); total = phi[i]+phi[j]
        if i in role or j in role: continue
        if abs(total-180) <= 16: role[i], role[j] = ("cap", i), ("cap", i)
        elif total > 100 and np.mean([long[m][i]/sum(math.tan(math.radians(turn[m][q])/2) for q in (i, j))/stems[m] for m in M]) < TIGHT*fine: role[i], role[j] = ("cap", i), ("cap", i)
    for i in range(n):
        if convex[i] and i not in role: role[i] = ("corner", i)
        elif phi[i] < CREVICE and not (line[i-1] and line[i]): role[i] = ("valley", i)
    return [emit(masters[m], turn[m], long[m], role, stems[m], fine) for m in M]
def disc(c):
    p = np.array([s[0] for s in c]); o = p.mean(0); r = math.sqrt(math.dist(p[0], p[1])*math.dist(p[1], p[2]))/2*DOT; o[1] += r*(1-1/DOT)*(1.5 if o[1] > XH else 0); k = .5523*r; at = lambda x, y: tuple(o+(x, y))
    return at(r, 0), [(at(r, k), at(k, r), at(0, r)), (at(-k, r), at(-r, k), at(-r, 0)), (at(-r, -k), at(-k, -r), at(0, -r)), (at(k, -r), at(r, -k), at(r, 0))]
def emit(c, turn, long, role, stem, fine):
    """before、after：每个转角在前一条、后一条边上占的长度。ends：端头圆弧的两个切点和切向。dips：凹弧两头的点和切向。"""
    n = len(c); c = list(c); before, after = np.zeros(n), np.zeros(n); R = CORNER*stem*fine; ends, dips, caps = {}, {}, {}
    for i, (kind, e) in role.items():
        if kind == "corner": before[i] = after[i] = R*math.tan(math.radians(turn[i])/2)
        elif kind == "cap" and i == e: ends[i] = [None, None]
    for i in ends:
        j = (i+1) % n; r = long[i]/sum(math.tan(math.radians(turn[q])/2) for q in (i, j)); ta, tb, o, r = nose(c[i-1], c[j], unit(c[i][1]-c[i][0]), min(r*REACH, LIMIT)); caps[(i-1) % n, 1] = i, 0, ta, o, r; caps[j, 0] = i, 1, tb, o, r
        push = max([0]+[t-size(c[near])+1 for t, near, far in ((ta, (i-1) % n, (i-1) % n), (tb, j, (j+1) % n)) if role.get(far, ("",))[0] != "valley"]); before[i], after[j] = ta-push, tb-push     # 边太短时圆头整个往外挪；那头是凹弧就由凹弧直接接上圆头
    def side(k, start):
        """缺口一侧的边：直边走到端头就接上圆头的弧。"""
        p, m, d = trail(c[k], start); cap = caps.get((k, int(start)))
        if cap is None: return p, m, d, None
        i, w, t, o, r = cap; room = size(c[k])-t; keep = d <= room; f = p[-1]+unit(p[0]-p[-1])*t if len(c[k]) == 2 else p[min(int(np.searchsorted(d, room)), len(p)-1)]
        z = math.atan2(*(f-o)[::-1])+np.linspace(0, math.pi/2, 160)*(1 if start else -1); u = np.stack([np.cos(z), np.sin(z)], 1); return np.vstack([p[keep], o+u*r]), np.vstack([m[keep], u]), np.concatenate([d[keep], np.full(160, np.inf)]), cap
    for i in [q for q, (kind, _) in role.items() if kind == "valley"]:
        a, b = side((i-1) % n, False), side(i, True); hit = None; r = stem*fine*JOINT
        while hit is None and r > 1: hit = valley(a, b, r); r *= 1 if hit else .8
        if hit is None: continue
        pick = []
        for (p, m, d, cap), x, way, seat in ((a, hit[0], 1, before), (b, hit[1], -1, after)):
            k = min(int(x), len(p)-2); f = x-k; q = p[k]+(p[k+1]-p[k])*f; w = unit(m[k]+(m[k+1]-m[k])*f); w = np.array((-w[1], w[0])); near = (i-1) % n if way == 1 else i
            if np.isinf(d[k+1]):                         # 切点落在圆头上：直边缩成一点，圆头从这里开始
                e = cap[0]; ends[e][cap[1]] = q, w; c[near] = (q,)*len(c[near])
                if cap[1] == 0: before[e] = 0
                else: after[(e+1) % n] = 0
            else: seat[i] = d[k]+(d[k+1]-d[k])*f
            pick.append((q, w))
        dips[i] = pick
    for i in set(range(n))-set(ends):                   # 一条边放不下两头的圆角时按比例缩小
        j = (i+1) % n; need = after[i]+before[j]
        if need > long[i]-.5 > 0:
            k = (long[i]-.5)/need
            for q, seat in ((i, after), (j, before)):
                if role.get(q, ("",))[0] == "corner": seat[q] *= k
    kept = {i: cut(c[i], after[i], before[(i+1) % n]) for i in range(n) if i not in ends}; segs = []
    leave = lambda i: (kept[i][-1], tail(c[i]) if len(c[i]) == 2 or tail(kept[i]) is None else tail(kept[i])); enter = lambda i: (kept[i][0], head(c[i]) if len(c[i]) == 2 or head(kept[i]) is None else head(kept[i]))
    for i in range(n):
        if i in ends: segs += halves(*(ends[i][0] or leave((i-1) % n)), *(ends[i][1] or enter((i+1) % n))); continue
        kind = role.get(i, ("",))[0]
        if kind == "corner": segs.append(bend(*leave((i-1) % n), *enter(i)))
        elif kind == "valley": segs.append(bend(*dips[i][0], *dips[i][1]) if i in dips else (kept[i][0],)*3)
        segs.append(tuple(kept[i][1:]))
    curved = [len(g) == 3 for g in segs]; first = next((k for k in range(len(segs)) if curved[k] and curved[k-1]), 0)     # 从两段弧之间起笔，首尾不会有重合的点
    return tuple(map(float, segs[first-1][-1])), [tuple(tuple(map(float, p)) for p in g) for g in segs[first:]+segs[:first]]
