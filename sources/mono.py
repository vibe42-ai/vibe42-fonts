"""Vibe42 Mono 的字形：每个字 600 宽。大多数字直接用 Sans 的画法，解出合适的字宽系数让字面落到目标宽度；i l r f t j 1 0 I M 等单独画。"""
import numpy as np
import optical
from glyphs import ASC, CAP, DESC, DOT, OV, WIDTHS, XH, Master, T, U, contour, diag, flipx, half_width, flipy, poly, polygons, rect, stroke

CELL, LINE = 600, (1002, 298)                          # 总高和 Geist Mono 相同（1300），终端换字体后行列数不变；上下的分法让大写落在格子正中
STEMS = {300: 60, 400: 80, 450: 89, 500: 98, 600: 115, 700: 134}
AXIS = 303                                             # 运算符、箭头、连字符共用的中线
# 目标字面宽度（常规, 粗体）和笔画系数（常规, 粗体）。系数让各字量出来的粗细一致，只有三根竖笔以上的 m w W 和 @ % 在粗体里略减
FIT = {
    "a": (440, 478, 1, 1.03), "b": (446, 476), "c": (436, 466), "d": (446, 476), "e": (456, 490), "g": (446, 476), "h": (432, 462), "k": (470, 512), "m": (522, 562, .95, .87), "n": (432, 462), "o": (464, 496), "p": (446, 476), "q": (446, 476), "s": (424, 460, 1.03, 1.04),
    "u": (432, 462), "v": (500, 540), "w": (582, 600, .98, .90), "x": (500, 544), "y": (500, 540, 1.02, 1.02), "z": (424, 454, 1, 1.03), "A": (548, 584), "B": (440, 476), "C": (484, 512), "D": (456, 486), "E": (400, 426), "F": (400, 426), "G": (482, 512), "H": (450, 480),
    "J": (400, 436), "K": (480, 528), "L": (390, 420), "N": (450, 484), "O": (496, 522), "P": (440, 472), "R": (456, 494), "S": (466, 498), "T": (500, 526), "U": (450, 480), "V": (548, 584), "W": (594, 600, .94, .86), "X": (530, 574),
    "Y": (540, 580), "Z": (456, 484), "@": (566, 594, 1.14, 1.16), "%": (572, 598, 1.08, 1.24), "&": (510, 548, 1.06, 1.06), "æ": (572, 594, 1, .86), "œ": (580, 596, 1, .86), "Æ": (576, 594, .96, .84), "Œ": (580, 596, .96, .84), "ß": (440, 472), "ø": (464, 496), "Ø": (496, 522),
    "©": (572, 588, 1.1, 1.05), "®": (572, 588, 1.1, .92), "™": (540, 572, 1.2, 1.2), "“": (300, 360), "”": (300, 360), "„": (300, 360), '"': (250, 330, 1.10, 1.14), "'": (80, 130, 1.16, 1.14), "«": (440, 480, 1.1, 1.1), "»": (440, 480, 1.1, 1.1), "‹": (240, 280, 1.1, 1.1), "›": (240, 280, 1.1, 1.1),
    "?": (400, 444, 1.04, 1.06), "¿": (400, 444, 1.04, 1.06), "—": (600, 600), "_": (600, 600), "…": (460, 500), "/": (380, 420, 1.08, 1.05), "\\": (380, 420, 1.08, 1.05), "^": (360, 420, 1.16, 1.12), "~": (470, 500, 1.10, 1.18), "<": (440, 464, 1.14, 1.18), ">": (440, 464, 1.14, 1.18),
    "$": (468, 494, 1.03, 1.03), "€": (490, 520, 1.03, 1.03), "£": (476, 504, 1, 1.04), "¥": (490, 524, 1, 1), "#": (506, 552, 1.18, 1.18), "(": (190, 230, 1.10, 1.06), ")": (190, 230, 1.10, 1.06), "[": (150, 184, .94, .92), "]": (150, 184, .94, .92), "{": (200, 230, .98, .94), "}": (200, 230, .98, .94),
}
CAPS = .95                                             # Sans 的大写比小写粗 7%，等宽里拉平
# 字在格子里的左右位置按“两侧看上去一样空”解出来；这里是成熟等宽字体共有的偏移，正数偏右
LEAN = {"b": -5, "p": -5, "h": -7, "d": 5, "q": 5, "f": 9, "r": 6, "j": -16, "l": -4, "t": -4, "y": -5, "L": -10}
SEAT = dict(soft=80., power=3., slope=.6)
FIGURES = (468, 494)

class Mono(Master):

    def __init__(s, stem):
        s.stem, s.cache, s.sized = stem, {}, {}; s.t = t = max(0, (stem-STEMS[400])/(STEMS[700]-STEMS[400])); base = s.at(.95); s.__dict__.update({a: b for a, b in base.__dict__.items() if a not in ("g", "cache", "stem", "t")}); s.g = {}
        ws = (FIGURES[0]+(FIGURES[1]-FIGURES[0])*t+84-base.dw*.3)/600; figs = s.at(round(ws, 3)); s.fw, s.nw = figs.fw, figs.nw
        for ch in base.g:
            if len(ch) > 1 or ch in "ÀÁÂÃÄÅÇÈÉÊËÌÍÎÏÑÒÓÔÕÖÙÚÛÜÝŸàáâãäåçèéêëìíîïñòóôõöùúûüýÿŠšŽž": continue
            if ch in FIT: s.put(ch, s.fit(ch, *FIT[ch]))
            else: p = (figs if ch.isdigit() else base).g[ch][0]; s.put(ch, p) if p else s.g.__setitem__(ch, (p, CELL))
        o = s.at(*s.sized["O"]).g; b = o["O"][0].bounds; s.g["Q"] = (T(o["Q"][0], e=(CELL-b[0]-b[2])/2), CELL)     # Q 的圆身和 O 重合
        s.special(); s.symbols(); s.seat(); s.accents(); [s.put(ch, s.g[ch][0]) for ch in "´¨"]; s.boxes()
        odd = [ch for ch, (_, w) in s.g.items() if w != CELL]
        if odd: raise ValueError(f"等宽字体里字宽不是 {CELL}: {odd}")
    def at(s, ws, f=1.):
        key = round(ws, 3), round(f, 3)
        if key not in s.cache:
            a, b, c = WIDTHS[100], WIDTHS[87.5], WIDTHS[75]; mix = lambda n: float(np.interp(ws, (c["ws"], b["ws"], a["ws"]), (c[n], b[n], a[n]))); s.cache[key] = Master(None, s.stem*f, dict(ws=ws, vf=1, vb=1, ng=0, wg=0, sp=(0, 0), kvo=mix("kvo"), k=mix("k"), thin=.15, at=520), True)
        return s.cache[key]
    def fit(s, ch, w0, w1, f0=1., f1=1.):
        """字宽系数和字面宽度近似线性：取两点解出系数，再修两次。"""
        goal = w0+(w1-w0)*s.t; f = (f0+(f1-f0)*s.t)*(CAPS if ch.isupper() and ch not in "ÆŒW" else 1); size = lambda q: (lambda b: b[2]-b[0])(s.at(q, f).g[ch][0].bounds); a, b = .72, .98; x, y = size(a), size(b)
        if abs(y-x) < 1: p = s.at(b, f).g[ch][0]; c = p.bounds; return T(p, goal/(c[2]-c[0]))
        for _ in range(2): q = min(max(round(a+(goal-x)*(b-a)/(y-x), 3), .42), 1.5); a, x, b, y = (b, y, q, size(q)) if abs(q-b) > .002 else (a, x, b, y)
        s.sized[ch] = q, f; return s.at(q, f).g[ch][0]
    def put(s, ch, p, dx=0):
        b = p.bounds; s.g[ch] = (T(p, e=(CELL-b[0]-b[2])/2+dx), CELL)
    def lean(s, ch, p):
        """两侧空白之差的一半，正数表示看上去偏右。"""
        lo, hi = -200 if ch in "gjpqy" else 0, CAP if ch in "bdfhkliıt" or not ch.islower() else XH+OV; z = (optical.YS > lo) & (optical.YS < hi); l, r = optical.sides(polygons(p), CELL, SEAT["slope"])[:2]
        size = lambda d: np.mean((np.maximum(d[z], 0)+SEAT["soft"])**-SEAT["power"])**(-1/SEAT["power"]); return (size(l)-size(r))/2
    def seat(s):
        for ch in [c for c in s.g if len(c) == 1 and c.isalnum() and c not in "ıiQºª"]+["i"]:
            p, b, e = s.g[ch][0], s.g[ch][0].bounds, 0
            if not (ch.isascii() or ch in "æœÆŒßøØ"): continue
            for _ in range(4): e += LEAN.get(ch, 0)-s.lean(ch, T(p, e=e))
            room = max((CELL-b[2]+b[0])/2-4, 0); mid = (b[0]+b[2]-CELL)/2; e = min(max(e, -room-mid), room-mid); s.g[ch] = (T(p, e=e), CELL)
            if ch == "i": s.g["ı"] = (T(s.g["ı"][0], e=e), CELL); s.xi += e
    def middle(s, b, bb): return {"i": s.xi, "a": bb[0]+(bb[2]-bb[0])*.48}.get(b, (bb[0]+bb[2])/2)

    def special(s):
        v, h, t = s.v, s.h, s.t; V, H = s.V*CAPS, s.H*CAPS; hs = h*.95; ri = 58; rx, ry, rk = v/2+ri, h/2+ri, .58; base, tail, fy = h/2, DESC+h/2, ASC-h/2; bar = lambda x0, x1, y: rect(x0, y, x1, y+hs); dot = v*(1.20-.08*t); tittle = lambda x: rect(x-dot/2, DOT+8-dot*.98, x+dot/2, DOT+8)
        xi = s.xi = 318; di = U(rect(xi-v/2, 0, xi+v/2, XH), bar(118-6*t, xi, XH-hs), bar(88-10*t, 532+10*t, 0)); s.g["ı"] = (di, CELL); s.g["i"] = (U(di, tittle(xi)), CELL)
        xl = 270; s.g["l"] = (U(stroke([(xl, ASC, 0, -1), (xl, base+ry, 0, -1), (xl+rx, base, 1, 0), (530+8*t, base, 1, 0)], v, h, rk), bar(84-8*t, xl, ASC-hs)), CELL)
        xj = 384; s.g["j"] = (U(stroke([(xj, XH, 0, -1), (xj, tail+ry, 0, -1), (xj-rx, tail, -1, 0), (112-8*t, tail, -1, 0)], v, h, rk), bar(166-8*t, xj, XH-hs), tittle(xj)), CELL)
        xf = 272; s.g["f"] = (U(stroke([(xf, 0, 0, 1), (xf, fy-ry, 0, 1), (xf+rx, fy, 1, 0), (534+6*t, fy, 1, 0)], v, h, rk), bar(84-8*t, 506+8*t, XH-hs)), CELL)
        xt = 244; s.g["t"] = (U(stroke([(xt, XH+142, 0, -1), (xt, base+ry, 0, -1), (xt+rx, base, 1, 0), (520+8*t, base, 1, 0)], v, h, rk), bar(72-8*t, 506+8*t, XH-hs)), CELL)
        xr, rr = 138-8*t, 352+20*t; top = XH+OV; hr = h*1.05; s.g["r"] = (T(U(rect(0, 0, v, XH), contour((rr, top-hr), (rr, top), ((rr-.46*(rr-v), top), (v+.24*(rr-v)*.8, top-.055*XH), (v-14, top-.255*XH)), (v-14, top-.46*XH), (v, top-.46*XH), (v, top-hr-.205*XH), ((v+.22*(rr-v)*.8, top-hr-.085*XH), (rr-.42*(rr-v), top-hr), (rr, top-hr)))), e=xr), CELL)
        s.put("I", U(rect(200-V/2, 0, 200+V/2, CAP), rect(0, 0, 400, H), rect(0, CAP-H, 400, CAP)))
        nv, nh = v*1.03, h; x1, ux = 308, 196; m1 = .70; tv = nh*(1.05+.02*t)*np.hypot(1, m1); xa = x1-nv/2; yt = CAP-m1*ux; one = contour((xa-ux, yt-tv), (xa, CAP-tv), (xa, 0), (xa+nv, 0), (xa+nv, CAP), (xa, CAP), (xa-ux, yt)); s.g["1"] = (U(one, rect(96-8*t, 0, 528+8*t, nh)), CELL)
        z = s.g["0"][0]; pw, ph = v*(1.02-.10*t), CAP*(.105+.012*t); s.g["0"] = (U(z, rect(CELL/2-pw/2, CAP/2-ph, CELL/2+pw/2, CAP/2+ph)), CELL)
        mw, MV, vy = 470+34*t, V*(1-.08*t), CAP*(.34-.03*t); dm = V*(.96-.13*t); ma = max(MV*.60, half_width(mw/2-MV*.6, CAP-vy, dm)); s.put("M", U(rect(0, 0, MV, CAP), rect(mw-MV, 0, mw, CAP), diag(ma, CAP, mw/2, vy, dm), diag(mw-ma, CAP, mw/2, vy, dm)))

    def symbols(s):
        v, h, t = s.v, s.h, s.t; d = v*1.42-12*t; dot = lambda y=0: rect(-d/2, y, d/2, y+d); com = lambda y=0: T(poly((0, y), (0, y+d), (d, y+d), (d, y+4), (d*.62, y-d*.90), (d*.12, y-d*.90), (d*.44, y)), e=-d/2); up = XH-d-6
        for ch, p in ((".", dot()), (",", com()), (":", U(dot(), dot(up))), (";", U(com(), dot(up)))): s.put(ch, p, 0)
        my, mo = XH*.5, CAP*.46; move = lambda ch, y: s.g.__setitem__(ch, (T(s.g[ch][0], f=y), CELL))
        for ch, w in (("-", 340), ("–", 460), ("—", CELL)): s.put(ch, rect(0, AXIS-h*.5, w, AXIS+h*.5))
        for ch in "×<>~": move(ch, AXIS-mo)
        for ch in "·•‹›«»": b = s.g[ch][0].bounds; move(ch, AXIS-(b[1]+b[3])/2)
        s.put("_", rect(0, -92-h*.9, CELL, -92)); e = v*1.16; s.put("…", U(*[rect(x-e/2, 0, x+e/2, e) for x in (100, 300, 500)])); s.put("|", rect(0, -190, v*.98, CAP+130)); s.put("!", U(rect(-d/2, 0, d/2, d), poly((-v*.5, CAP), (v*.5, CAP), (v*.44, CAP*.30), (-v*.44, CAP*.30)))); s.put("¡", flipy(s.g["!"][0], XH/2)); a = s.g["*"][0]; b = a.bounds; s.put("*", T(a, 1.24, 0, 0, 1.24, 0, AXIS-1.24*(b[1]+b[3])/2)); a = s.g["^"][0]; s.put("^", a)
        for ch in "()[]{}": b = s.g[ch][0].bounds; k = 1.10; s.put(ch, T(s.g[ch][0], k if ch in "()" else 1.16), {"(": 14, ")": -14, "[": 26, "]": -26, "{": 0, "}": 0}[ch])
        for ch in "/\\": p = diag(-190, -110, 190, CAP+70, v*.97); s.put(ch, p if ch == "/" else flipx(p, 0))
        ph = h*1.02; pl = 460+10*t; bar = lambda y: rect(-pl/2, y-ph/2, pl/2, y+ph/2); s.put("+", U(bar(AXIS), rect(-v*.49, AXIS-pl/2, v*.49, AXIS+pl/2))); s.put("−", bar(AXIS)); g = 96+12*t; s.put("=", U(bar(AXIS+g), bar(AXIS-g)))
        a, n = s.at(.95).g["→"][0], 500; b = a.bounds; y = (b[1]+b[3])/2; right = T(a, 1, 0, 0, 1, -(b[0]+b[2])/2, -y); right = right.map(lambda q: (q[0]+(n-(b[2]-b[0]))/2*(1 if q[0] > 0 else -1), q[1]))
        for ch, m in (("→", (1, 0, 0, 1)), ("←", (-1, 0, 0, 1)), ("↑", (0, 1, -1, 0)), ("↓", (0, -1, 1, 0))): s.g[ch] = (T(right, *m, CELL/2, AXIS), CELL)

    def boxes(s):
        """制表线和色块：线画到单元格边缘，相邻格能接上。"""
        up, dn = LINE[0], -LINE[1]; cx, cy = CELL/2, (up+dn)/2; lt, hv = 74, 148; gap = 74; EDGE = 6     # 越过单元格边缘一点，小字号下相邻格之间不露缝
        def arms(l, r, u, d):
            w = {1: lt, 2: hv}; p = []; mid = max([w.get(q, 0) for q in (u, d)]+[0])/2 or 0; mih = max([w.get(q, 0) for q in (l, r)]+[0])/2 or 0
            if l: p.append(rect(-EDGE, cy-w[l]/2, cx+mid, cy+w[l]/2))
            if r: p.append(rect(cx-mid, cy-w[r]/2, CELL+EDGE, cy+w[r]/2))
            if u: p.append(rect(cx-w[u]/2, cy-mih, cx+w[u]/2, up+EDGE))
            if d: p.append(rect(cx-w[d]/2, dn-EDGE, cx+w[d]/2, cy+mih))
            return U(*p)
        line = {0x2500: "1100", 0x2501: "2200", 0x2502: "0011", 0x2503: "0022"}; seq = lambda start, base: [(start+i, a) for i, a in enumerate(base.split())]
        for a, b in seq(0x250c, "0101 0201 0102 0202 1001 2001 1002 2002 0110 0210 0120 0220 1010 2010 1020 2020 0111 0211 0121 0112 0122 0221 0212 0222 1011 2011 1021 1012 1022 2021 2012 2022 1101 2101 1201 2201 1102 2102 1202 2202 1110 2110 1210 2210 1120 2120 1220 2220 1111 2111 1211 2211 1121 1112 1122 2121 1221 2112 1212 2221 2212 2122 1222 2222"): line[a] = b
        for a, b in seq(0x2574, "1000 0010 0100 0001 2000 0020 0200 0002 1200 0012 2100 0021"): line[a] = b
        for u, a in line.items(): s.g[chr(u)] = (arms(*map(int, a)), CELL)
        r = 210
        for ch, sx, sy in (("╭", 1, -1), ("╮", -1, -1), ("╯", -1, 1), ("╰", 1, 1)): s.g[ch] = (stroke([(cx+sx*(300+EDGE), cy, -sx, 0), (cx+sx*r, cy, -sx, 0), (cx, cy+sy*r, 0, sy), (cx, up+EDGE if sy > 0 else dn-EDGE, 0, sy)], lt, lt, .56), CELL)
        for ch, n, vert, w in (("┄", 3, 0, lt), ("┅", 3, 0, hv), ("┈", 4, 0, lt), ("┉", 4, 0, hv), ("╌", 2, 0, lt), ("╍", 2, 0, hv), ("┆", 3, 1, lt), ("┇", 3, 1, hv), ("┊", 4, 1, lt), ("┋", 4, 1, hv), ("╎", 2, 1, lt), ("╏", 2, 1, hv)):
            L, o = (up-dn, dn) if vert else (CELL, 0); g = L/n*.32; s.g[ch] = (U(*[rect(cx-w/2, o+L*i/n+g/2, cx+w/2, o+L*(i+1)/n-g/2) if vert else rect(o+L*i/n+g/2, cy-w/2, o+L*(i+1)/n-g/2, cy+w/2) for i in range(n)]), CELL)
        o, q = gap, lt/2; H = lambda x0, x1, y: rect(x0, y-q, x1, y+q); W = lambda x, y0, y1: rect(x-q, y0, x+q, y1); A, B, C, D = cx-o, cx+o, cy-o, cy+o
        dbl = {"═": (H(0, CELL, D), H(0, CELL, C)), "║": (W(A, dn, up), W(B, dn, up)), "╔": (H(A-q, CELL, D), H(B-q, CELL, C), W(A, dn, D+q), W(B, dn, C+q)), "╗": (H(0, B+q, D), H(0, A+q, C), W(B, dn, D+q), W(A, dn, C+q)), "╚": (H(B-q, CELL, D), H(A-q, CELL, C), W(A, C-q, up), W(B, D-q, up)), "╝": (H(0, A+q, D), H(0, B+q, C), W(B, C-q, up), W(A, D-q, up)),
               "╠": (W(A, dn, up), W(B, D-q, up), W(B, dn, C+q), H(B-q, CELL, D), H(B-q, CELL, C)), "╣": (W(B, dn, up), W(A, D-q, up), W(A, dn, C+q), H(0, A+q, D), H(0, A+q, C)), "╦": (H(0, CELL, D), H(0, A+q, C), H(B-q, CELL, C), W(A, dn, C+q), W(B, dn, C+q)), "╩": (H(0, CELL, C), H(0, A+q, D), H(B-q, CELL, D), W(A, D-q, up), W(B, D-q, up)),
               "╬": (H(0, A+q, D), H(B-q, CELL, D), H(0, A+q, C), H(B-q, CELL, C), W(A, D-q, up), W(B, D-q, up), W(A, dn, C+q), W(B, dn, C+q))}
        for ch, p in dbl.items(): s.g[ch] = (U(*p), CELL)
        Y = lambda f: dn+(up-dn)*f; block = {0x2580: (0, .5, 1, 1), 0x2588: (0, 0, 1, 1), 0x2590: (.5, 0, 1, 1), 0x2594: (0, 7/8, 1, 1), 0x2595: (7/8, 0, 1, 1), **{0x2580+i: (0, 0, 1, i/8) for i in range(1, 8)}, **{0x2590-i: (0, 0, i/8, 1) for i in range(1, 8)}}
        for u, (a, b, c, e) in block.items(): s.g[chr(u)] = (rect(CELL*a-EDGE*(a == 0), Y(b)-EDGE*(b == 0), CELL*c+EDGE*(c == 1), Y(e)+EDGE*(e == 1)), CELL)
        dots = lambda n: [rect(x*50, dn+y*50, x*50+50, dn+y*50+50) for y in range(26) for x in range(12) if n(x, y)]; s.g["░"] = (U(*dots(lambda x, y: y % 2 == 0 and (x+y) % 4 == 0)), CELL); s.g["▒"] = (U(*dots(lambda x, y: (x+y) % 2 == 0)), CELL); s.g["▓"] = (U(rect(0, dn, CELL, up), *[p.hole() for p in dots(lambda x, y: y % 2 == 0 and (x+y//2) % 2 == 0)]), CELL)
        quad = {0x2596: "3", 0x2597: "4", 0x2598: "1", 0x2599: "134", 0x259a: "14", 0x259b: "123", 0x259c: "124", 0x259d: "2", 0x259e: "23", 0x259f: "234"}; cell = {"1": (0, .5), "2": (.5, .5), "3": (0, 0), "4": (.5, 0)}
        for u, a in quad.items(): s.g[chr(u)] = (U(*[rect(CELL*cell[i][0], Y(cell[i][1]), CELL*(cell[i][0]+.5), Y(cell[i][1]+.5)) for i in a]), CELL)
