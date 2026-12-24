"""Vibe42 字体家族的打包：字距、像素对齐、可变轴和命名。字形在 glyphs.py（Sans）和 mono.py（Mono）。
用法: build.py [输出目录]，一次生成六个文件：Sans、Sans Rounded、Mono，各有正体和斜体。"""
import os, sys, unicodedata
import numpy as np
from fontTools import agl
from fontTools.cu2qu import curves_to_quadratic
from fontTools.designspaceLib import AxisDescriptor, DesignSpaceDocument, InstanceDescriptor, SourceDescriptor
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.otlLib.builder import buildStatTable
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import newTable
from fontTools.ttLib.tables import ttProgram
from fontTools.varLib import build as build_variable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import mono, optical, rounded
from glyphs import ASC, CAP, DESC, DOT, XH, Master, U, bez, polygons, rect, reverse, signed_area, slanted

# 行高数据：不低于苹方 1060/340、雅黑 1058/262、正黑 1076/254，并在 Chrome 取整后让中英混排整体居中
LINE_ASC, LINE_DESC = 1078, 340
VERSION = "1.104"
COPYRIGHT = 'Copyright 2026 The Vibe42 Fonts Project Authors (https://github.com/vibe42-ai/vibe42-fonts), with Reserved Font Names "Vibe42", "Vibe42 Sans" and "Vibe42 Mono".'
LICENSE = "This Font Software is licensed under the SIL Open Font License, Version 1.1. This license is available with a FAQ at: https://openfontlicense.org"
STEMS = {300: 62, 400: 84, 450: 94, 500: 105, 600: 124, 700: 148}
WEIGHT_NAMES = {300: "Light", 400: "Regular", 450: "Text", 500: "Medium", 600: "SemiBold", 700: "Bold"}
WIDTH_NAMES = {100: "Normal", 87.5: "SemiCondensed", 75: "Condensed"}

GLYPH_EXTRA = {f"{d}.tnum": f"{n}.tnum" for d, n in enumerate("zero one two three four five six seven eight nine".split())}
def gname(ch): return GLYPH_EXTRA.get(ch) or agl.UV2AGL.get(ord(ch), "uni%04X" % ord(ch))

def compatible_glyphs(shapes, name):
    """同一字形的各母版 -> 点结构一致的 TrueType 字形"""
    pens = [TTGlyphPen(None) for _ in shapes]
    if len({len(p) for p in shapes}) != 1: raise ValueError(f"{name}: 轮廓数不一致 {[len(p) for p in shapes]}")
    for cs in zip(*shapes):
        flip = [(signed_area(a, b) > 0) != hole for a, b, hole in cs]
        if len(set(flip)) != 1: raise ValueError(f"{name}: 轮廓方向不一致")
        cs = [reverse(a, b) if flip[0] else (a, b) for a, b, _ in cs]
        if len({tuple(len(g) for g in b) for _, b in cs}) != 1: raise ValueError(f"{name}: 线段结构不一致 {[len(b) for _, b in cs]}")
        cur = [np.array(a, float) for a, _ in cs]; closed = all(np.allclose(b[-1][-1], a, atol=.01) for a, b in cs)
        for pen, (a, _) in zip(pens, cs): pen.moveTo(tuple(a))
        for i in range(len(cs[0][1])):
            gs = [b[i] for _, b in cs]; last = i == len(cs[0][1])-1
            if len(gs[0]) == 3:
                ends = [tuple(a) if last and closed else tuple(g[2]) for g, (a, _) in zip(gs, cs)]
                for pen, q in zip(pens, curves_to_quadratic([[tuple(c), tuple(g[0]), tuple(g[1]), e] for c, g, e in zip(cur, gs, ends)], [.7]*len(gs))): pen.qCurveTo(*q[1:])
            elif not (last and closed):
                for pen, g in zip(pens, gs): pen.lineTo(tuple(g[0]))
            cur = [np.array(g[-1], float) for g in gs]
        for pen in pens: pen.closePath()
    return [pen.glyph() for pen in pens]

# 字距分组：同一组在那一侧的轮廓相同。带音标的字自动跟随原字母
FIRST = "HIMN JU DO Q A B C E F G K L P R S T VW X Y Z a bop c e dgqu hnm i j k l r f s t vw x y z ß 7 ., :; -– '\" ‘“ ’” ([{ )]} / ? ! *".split(" ")
SECOND = "HBDEFIKLMNPRU CGOQ A J S T VW X Y Z a cdegoq bhkl nmrp i u f t s vw x y z j 4 ., :; -– '\" ‘“ ’” ([{ )]} / ? ! *".split(" ")
ALIAS = {"æ": ("a", "e"), "œ": ("o", "e"), "ø": ("o", "o"), "Æ": ("A", "E"), "Œ": ("O", "E"), "Ø": ("O", "O"), "…": (".", "."), "‚": (",", ","), "„": (",", ","), "—": ("–", "–")}
FIGS, OPEN, CLOSE, DIAG = "0123456789", "([{", ")]}", "AVWTYLX"
KERN = dict(slope=1.2, power=3., soft=0.)
STEADY = [set("HIMN JU DO bop dgqu hnm i".split()), set("HBDEFIKLMNPRU CGOQ cdegoq bhkl nmrp i u".split())]
def kern_rule(a, b):
    """返回 (折减, 最小值, 最大值)；None 表示这一对不调。"""
    A, B = a[0], b[0]
    if a in STEADY[0] and b in STEADY[1]: return None                            # 直笔与圆弧之间是节奏基准，靠留白，不靠字距
    if A == "7" and B == "4": return (.43, -45, 0)
    if A in "7" and B not in ".,-/" or B == "4" and A != "/": return None        # 数字之间不调，计数和时间不会跳
    if a == "r" and b in ("nmrp", "i", "bhkl", "u") or a in "cf" and b == "bhkl": return (.43, 0, 40)   # rn 不能像 m，cl 不能像 d
    if A in ".," or B in ".,": return (.43, -84, 30)
    if A in "'‘’" and B.islower(): return (.35, -44, 40)
    if B in "'‘’" and A.islower(): return (.25, -16, 40)
    if B in ":;" or A in ":;": return (.3, 0, 30) if A in "f" else None
    if A in "-–" or B in "-–": q = B if A in "-–" else A; return (.41, -90, 10) if q in "TVWYXZJ7" or A in "LKFPr" else (.25, -14, 0) if q in "vwyxz" else None
    if A in OPEN or B in CLOSE: return (.35, -14, 60)
    if A in CLOSE or B in OPEN: return (.3, -30, 40)
    if B in "?!" or A in "?!": return (.3, -24, 40)
    if A in "*" or B in "*": return (.35, -60, 20)
    if A in "/" or B in "/": return (.41, -70, 60)
    if A.isalpha() and B.isalpha() and A in DIAG and B in DIAG: return (.56, -130, 40)
    if B.islower() and A in "TVWYFA": return ({"T": .52, "W": .54, "Y": .56, "A": .74}.get(A, .68), -135, 60)     # 大写斜边和悬空横笔后面的小写，空得明显，收紧一些
    return (.43, -125, 60)
def kerning(ms):
    names = [c for c in ms[0].g if len(c) == 1 and c not in " \u00a0"]; base = lambda c, side: ALIAS[c][side] if c in ALIAS else unicodedata.normalize("NFD", c)[0]
    members = [{}, {}]; group = [{c: g for g in gs for c in g} for gs in (FIRST, SECOND)]
    for c in names:
        for side in (0, 1):
            g = group[side].get(base(c, 1-side))
            if g: members[side].setdefault(g, []).append(c)
    pairs = [(a, b, r) for a in FIRST for b in SECOND for r in [kern_rule(a, b)] if r and a in members[0] and b in members[1]]; vals, clash = [], []
    for m in ms:
        W = {c: optical.sides(polygons(m.g[c][0]), m.g[c][1], KERN["slope"]) for c in names}
        ref = {(u, w, top): np.mean([optical.force(W[x][1]+W[y][0], top, KERN) for x in ("HO" if u else "no") for y in ("HO" if w else "no")]) for u in (0, 1) for w in (0, 1) for top in (XH, CAP)}
        tall = lambda g: g[0].isupper() or g[0] in FIGS+"'‘’([{)]}/?!*"; low = lambda g: g[0] in ".,"
        room = .50*min((W["o"][1]+W["o"][0])[(optical.YS > 0) & (optical.YS < XH)]); row = []
        rep = lambda g, k: np.mean([W[c][k] for c in g if c in W], 0)
        G = np.array([rep(a, 1)+rep(b, 0) for a, b, _ in pairs]); keys = []
        for a, b, _ in pairs: u, w = tall(a), tall(b); u, w = (w if low(a) else u), (u if low(b) else w); keys.append((int(u), int(w), CAP if tall(a) or tall(b) else XH))
        k = np.zeros(len(pairs))
        for key in set(keys): z = np.array([q == key for q in keys]); k[z] = optical.solve(G[z], ref[key], key[2], KERN)
        for (a, b, (d, lo, hi)), v, g in zip(pairs, k, G): row.append(max(min(max(d*v, lo*(.35+.65*m.P["ws"]/.985)), hi), min(room-g.min(), 60)))
        vals.append(row); hit = {}
        for (a, b, _), v in zip(pairs, row):                                    # 音标、点和前一个字的横笔碰撞：逐字例外
            if a[0] not in "TVWYFPf7rK'‘’([{/" : continue
            for x in members[0][a]:
                for y in members[1][b]:
                    if unicodedata.normalize("NFD", y)[0] == y and y not in "ijßfbhkl": continue
                    need = room-(W[x][1]+W[y][0]).min()
                    if need > v+3: hit[x, y] = need
        clash.append(hit)
    V = np.array(vals); keep = np.abs(V).max(0) >= 6; cid = lambda p, g, gs: f"@{p}{gs.index(g)}"; exc = sorted(set().union(*clash)); look = {(a, b): i for i, (a, b, _) in enumerate(pairs)}
    heads = ["languagesystem DFLT dflt;languagesystem latn dflt;"]+[f"{cid(p, g, gs)}=[{' '.join(gname(c) for c in members[k][g])}];" for k, (p, gs) in enumerate((("L", FIRST), ("R", SECOND))) for g in gs if g in members[k]]
    gl = [{c: g for g, cs in members[k].items() for c in cs} for k in (0, 1)]; out = []
    for i in range(len(ms)):
        r = [f"pos {gname(x)} {gname(y)} {round(max(clash[i].get((x, y), -999), V[i][look[gl[0][x], gl[1][y]]]))};" for x, y in exc]
        r += [f"pos {cid('L', a, FIRST)} {cid('R', b, SECOND)} {round(V[i][q])};" for q, (a, b, _) in enumerate(pairs) if keep[q]]
        out.append("\n".join(heads)+"\nfeature kern {\n"+"\n".join(r)+"\n} kern;\nfeature tnum { "+" ".join(f"sub {n[:-5]} by {n};" for n in GLYPH_EXTRA.values())+" } tnum;")
    print("字距", int(keep.sum()), "组，例外", len(exc), "对"); return out

def assemble(glyphs, metrics, chars, features, face):
    fb = FontBuilder(1000, isTTF=True); fb.setupGlyphOrder([".notdef"]+[gname(c) for c in chars]); fb.setupCharacterMap({ord(c): gname(c) for c in chars if len(c) == 1}); fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({n: (round(a), getattr(glyphs[n], "xMin", 0) or 0) for n, a in metrics.items()}); up, down = face["line"]; it, style = face["italic"], "Italic" if face["italic"] else "Regular"; ps = face["ps"]
    fb.setupHorizontalHeader(ascent=up, descent=-down, caretSlopeRise=1000 if it else 1, caretSlopeRun=round(1000*np.tan(np.radians(ANGLE))) if it else 0)
    fb.setupNameTable(dict(copyright=COPYRIGHT, familyName=face["family"], styleName=style, uniqueFontIdentifier=f"{VERSION};{ps}-{style}-VF", fullName=face["family"]+(" Italic" if it else ""), psName=f"{ps}-{style}", version=f"Version {VERSION}", manufacturer="Vibe42", vendorURL="https://fonts.vibe42.ai", licenseDescription=LICENSE, licenseInfoURL="https://openfontlicense.org"))
    fb.font["head"].fontRevision = float(VERSION)
    fb.setupOS2(fsType=0, sTypoAscender=up, sTypoDescender=-down, sTypoLineGap=0, usWinAscent=up, usWinDescent=down, sxHeight=XH, sCapHeight=CAP, usWeightClass=400, usWidthClass=5, fsSelection=(0x01 if it else 0x40) | 0x80, version=4); fb.setupPost(italicAngle=-ANGLE if it else 0, isFixedPitch=int(face["fixed"]))
    if it: fb.font["head"].macStyle = 2
    if face["fixed"]: fb.font["OS/2"].panose.bFamilyType, fb.font["OS/2"].panose.bProportion = 2, 9
    if features: addOpenTypeFeaturesFromString(fb.font, features)
    return fb.font

def add_hints(font):
    """纵向对齐：把基线、x 高、大写高、上伸部、下伸部贴到像素；各母版这些高度相同，所以可变字体也成立。"""
    zones = [0, XH, CAP, ASC, DESC, DOT, XH+132]; cvt = font["cvt "] = newTable("cvt "); from array import array; cvt.values = array("h", zones)
    prep = font["prep"] = newTable("prep"); prep.program = ttProgram.Program(); prep.program.fromAssembly(["PUSHW[ ] 511", "SCANCTRL[ ]", "PUSHB[ ] 4", "SCANTYPE[ ]"]); gasp = font["gasp"] = newTable("gasp"); gasp.gaspRange = {0xFFFF: 0x000F}; gasp.version = 1
    glyf = font["glyf"]; rev = {n: chr(u) for u, n in font.getBestCmap().items()}; deepest = 0; longest = 0
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.numberOfContours <= 0: continue
        ch = unicodedata.normalize("NFD", rev.get(name, "1"))[0]; use = [0]
        if ch in "bdfhklß": use += [1, 3]
        elif ch in "ij": use += [1, 5]+([4] if ch == "j" else [])
        elif ch == "t": use += [1, 6]
        elif ch in "gpqy": use += [1, 4]
        elif ch in "aceımnorsuvwxzøœæ": use += [1]
        elif ch.isupper() or ch.isdigit() or ch in "?!&€£¥ØÆŒ": use += [2]
        else: continue
        co, ends, fl = g.getCoordinates(glyf); start = 0; asm = ["SVTCA[0]"]; outer = {}; todo = []
        for end in ends:
            idx = range(start, end+1); ys = [co[i][1] for i in idx]; area = .5*sum(co[i][0]*co[j][1]-co[j][0]*co[i][1] for i, j in zip(idx, list(idx)[1:]+[start])); hit = []
            if area < 0:
                for i in idx:
                    if not fl[i] & 1: continue
                    y = co[i][1]; prv, nxt = co[i-1 if i > start else end], co[i+1 if i < end else start]
                    for z in use:
                        over = 14 if z in (0, 1, 2, 3) else 16 if z == 4 else 3
                        if abs(y-zones[z]) <= over and (abs(prv[1]-y) <= 1.5 or abs(nxt[1]-y) <= 1.5 or y in (min(ys), max(ys))): hit.append(i); asm += [f"PUSHW[ ] {i} {z}", "MIAP[1]"]; outer.setdefault(z, []).append(i); break
                if not hit and end-start == 3 and max(ys)-min(ys) < 170 and len({round(y) for y in ys}) == 2: todo.append(("bar", list(idx), ys))
            else: todo.append(("hole", list(idx), ys))
            start = end+1
        for kind, idx, ys in todo:
            if kind == "bar":
                lo = [i for i, y in zip(idx, ys) if y == min(ys)]; hi = [i for i, y in zip(idx, ys) if y == max(ys)]
                for i in lo: asm += [f"PUSHW[ ] {i}", "MDAP[1]"]
                asm += [f"PUSHW[ ] {hi[0]} {hi[1]}", "MDRP[00000]", "MDRP[00000]"]
            else:
                for lim, sign in ((max(ys), 1), (min(ys), -1)):
                    cand = [z for z in outer if 20 < (zones[z]-lim)*sign < 190]; pts = [i for i, y in zip(idx, ys) if y == lim and fl[i] & 1]
                    if cand and pts:
                        z = min(cand, key=lambda q: abs(zones[q]-lim)); asm += [f"PUSHW[ ] {outer[z][0]}", "SRP0[ ]"]
                        for i in pts: asm += [f"PUSHW[ ] {i}", "MDRP[00000]"]
        if len(asm) > 1: g.program = ttProgram.Program(); g.program.fromAssembly(asm+["IUP[0]"]); longest = max(longest, len(g.program.getBytecode()))
    m = font["maxp"]; m.maxZones, m.maxTwilightPoints, m.maxStorage, m.maxFunctionDefs, m.maxInstructionDefs, m.maxStackElements, m.maxSizeOfInstructions = 2, 0, 0, 0, 0, 16, longest; font["head"].flags |= 0b1000

ANGLE = 10
UPRIGHT = set("+=\u2212\u00d7<>~^_*#\u2190\u2191\u2192\u2193\u2022\u00b7\u00b0\u00a9\u00ae\u2122")     # 运算符、箭头和标记在斜体里不倾斜
FACES = {
    "Vibe42Sans-Variable": dict(family="Vibe42 Sans", ps="Vibe42Sans", italic=False, fixed=False, line=(LINE_ASC, LINE_DESC)),
    "Vibe42Sans-Italic-Variable": dict(family="Vibe42 Sans", ps="Vibe42Sans", italic=True, fixed=False, line=(LINE_ASC, LINE_DESC)),
    "Vibe42SansRounded-Variable": dict(family="Vibe42 Sans Rounded", ps="Vibe42SansRounded", italic=False, fixed=False, round=True, line=(LINE_ASC, LINE_DESC)),
    "Vibe42SansRounded-Italic-Variable": dict(family="Vibe42 Sans Rounded", ps="Vibe42SansRounded", italic=True, fixed=False, round=True, line=(LINE_ASC, LINE_DESC)),
    "Vibe42Mono-Variable": dict(family="Vibe42 Mono", ps="Vibe42Mono", italic=False, fixed=True, line=mono.LINE),
    "Vibe42Mono-Italic-Variable": dict(family="Vibe42 Mono", ps="Vibe42Mono", italic=True, fixed=True, line=mono.LINE),
}
def masters(face):
    fixed = face["fixed"]; stems = mono.STEMS if fixed else STEMS; locs = [(wd, st) for wd in ((100,) if fixed else WIDTH_NAMES) for st in (stems[300], stems[400], stems[700])]
    return stems, locs, rounded.place([rounded.Soft(wd, st) for wd, st in locs]) if face.get("round") else [mono.Mono(st) if fixed else Master(wd, st) for wd, st in locs]
def notdef(): return U(rect(60, 0, 440, CAP), rect(110, 50, 390, CAP-50).hole())
def outlines(ch, ms, face):
    if face.get("round") and not face["italic"]: return [m.done[ch][0] for m in ms]
    shapes = [m.g[ch][0] for m in ms]
    if face["italic"] and ch not in UPRIGHT and not (len(ch) == 1 and 0x2500 <= ord(ch) < 0x25a0): k = .75 if ch in "@%" else 1; shapes = [slanted(p, m.v*k, m.h*k, ANGLE) for p, m in zip(shapes, ms)]
    return rounded.soften(shapes, [m.v for m in ms], ch) if face.get("round") else shapes

def build(face="Vibe42Sans-Variable"):
    face = FACES[face]; fixed, italic = face["fixed"], face["italic"]; stems, locs, ms = masters(face); chars = list(ms[0].g); glyphs = [{} for _ in ms]; metrics = [{} for _ in ms]
    for i, g in enumerate(compatible_glyphs([notdef()]*len(ms), ".notdef")): glyphs[i][".notdef"] = g; metrics[i][".notdef"] = mono.CELL if fixed else 500
    for ch in chars:
        for i, g in enumerate(compatible_glyphs(outlines(ch, ms, face), gname(ch))): glyphs[i][gname(ch)] = g; metrics[i][gname(ch)] = ms[i].g[ch][1]
    ds = DesignSpaceDocument(); ds.addAxis(AxisDescriptor(tag="wght", name="Weight", minimum=300, default=400, maximum=700, map=[(a, b) for a, b in stems.items()]))
    if not fixed: ds.addAxis(AxisDescriptor(tag="wdth", name="Width", minimum=75, default=100, maximum=100))
    place = lambda wd, st: dict(Weight=st) if fixed else dict(Weight=st, Width=wd); feats = [None]*len(ms) if fixed else kerning([m.plain for m in ms] if face.get("round") else ms); widths = {100: "Normal"} if fixed else WIDTH_NAMES
    for i, (wd, st) in enumerate(locs): ds.addSource(SourceDescriptor(name=f"m{i}", font=assemble(glyphs[i], metrics[i], chars, feats[i], face), location=place(wd, st)))
    for wd, wn in widths.items():
        for wt, n in WEIGHT_NAMES.items(): st = " ".join(x for x in ("" if wd == 100 else wn, "" if n == "Regular" and (wd != 100 or italic) else n, "Italic" if italic else "") if x); ds.addInstance(InstanceDescriptor(familyName=face["family"], styleName=st, postScriptFontName=face["ps"]+"-"+st.replace(" ", ""), location=place(wd, stems[wt])))
    vf, _, _ = build_variable(ds); axes = [] if fixed else [dict(tag="wdth", name="Width", ordering=0, values=[dict(value=wd, name=n, flags=2 if wd == 100 else 0) for wd, n in WIDTH_NAMES.items()])]
    axes.append(dict(tag="wght", name="Weight", ordering=len(axes), values=[dict(value=wt, name=n, flags=2 if wt == 400 else 0) for wt, n in WEIGHT_NAMES.items()])); axes.append(dict(tag="ital", name="Italic", ordering=len(axes), values=[dict(value=1, name="Italic") if italic else dict(value=0, name="Roman", flags=2, linkedValue=1)]))
    buildStatTable(vf, axes, elidedFallbackName=2); add_hints(vf); glyf = vf["glyf"]
    for n in vf.getGlyphOrder():
        g = glyf[n]
        if g.numberOfContours > 0: g.flags[0] |= 0x40
    return vf, chars

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "../resources/fonts")
    for name in FACES: vf, chars = build(name); p = os.path.join(out, name+".woff2"); vf.flavor = "woff2"; vf.save(p); print(name, len(chars), "字符", os.path.getsize(p)//1024, "KB")
