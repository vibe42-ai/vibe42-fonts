"""对外下载的安装包：OTF、TTF、WOFF2、Nerd Font 四个 zip。用法: release.py <输出目录>
静态字重先合并重叠轮廓再重做对齐；OTF 用原始三次曲线，不经过 TrueType 转换。需要 fonttools、skia-pathops、brotli、numpy、scipy、afdko、cffsubr。"""
import functools, io, json, os, subprocess, sys, tempfile, zipfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import cffsubr, pathops
from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.removeOverlaps import removeOverlaps
from fontTools.ttLib.tables.ttProgram import Program
from fontTools.varLib.instancer import instantiateVariableFont
import build as B
from glyphs import ASC, CAP, DESC, OV, XH, reverse, signed_area

WIDTH_CLASS = {100: 5, 87.5: 4, 75: 3}
README = """Vibe42 Sans / Vibe42 Sans Rounded / Vibe42 Mono  %s
https://fonts.vibe42.ai

%s
SIL Open Font License 1.1, see OFL.txt. Free for personal and commercial use; the fonts may not be sold on their own.
Vibe42, Vibe42 Sans and Vibe42 Mono are reserved font names. Modified versions must be renamed, unless they were only subset or converted to another format. See RESERVED-FONT-NAMES.txt.
Source: https://github.com/vibe42-ai/vibe42-fonts
"""
NOTES = {
    "OTF": "Static fonts for desktop apps. Install the OTF or the TTF version, not both.\n",
    "TTF": "Variable: one file for all weights and widths. Static: one file per style, for apps without variable font support.\nInstall Variable or Static, not both.\n",
    "Nerd-Font": "Vibe42 Mono with %d icons for terminals, one cell each. Static: one file per style. Variable: one file for all weights.\nIcon sources and licences are in ICON-LICENSES.txt.\n",
    "WOFF2": "Variable fonts for the web. Link vibe42.css, or copy its @font-face rules.\n",
}
CSS = """@font-face { font-family: "Vibe42 Sans"; font-style: normal; font-weight: 300 700; font-stretch: 75% 100%; font-display: swap; src: url("Vibe42Sans-Variable.woff2") format("woff2"); }
@font-face { font-family: "Vibe42 Sans"; font-style: italic; font-weight: 300 700; font-stretch: 75% 100%; font-display: swap; src: url("Vibe42Sans-Italic-Variable.woff2") format("woff2"); }
@font-face { font-family: "Vibe42 Sans Rounded"; font-style: normal; font-weight: 300 700; font-stretch: 75% 100%; font-display: swap; src: url("Vibe42SansRounded-Variable.woff2") format("woff2"); }
@font-face { font-family: "Vibe42 Sans Rounded"; font-style: italic; font-weight: 300 700; font-stretch: 75% 100%; font-display: swap; src: url("Vibe42SansRounded-Italic-Variable.woff2") format("woff2"); }
@font-face { font-family: "Vibe42 Mono"; font-style: normal; font-weight: 300 700; font-display: swap; src: url("Vibe42Mono-Variable.woff2") format("woff2"); }
@font-face { font-family: "Vibe42 Mono"; font-style: italic; font-weight: 300 700; font-display: swap; src: url("Vibe42Mono-Italic-Variable.woff2") format("woff2"); }
"""

# 图标取自官方打好补丁的 Geist Mono Nerd Font（格子同为 600×1300，大小和位置都已是官方结果），只取图标，不取它的字母。
# 目录里要有 geist-mono-regular.otf 和 symbols-regular.ttf，默认找本文件旁边的 icons/。
HERE = os.path.dirname(os.path.abspath(__file__))
ICONS = os.environ.get("VIBE42_ICON_DIR") or os.path.join(HERE, "icons")
NERD = "Vibe42 Mono Nerd Font"
SITE_ICONS = [0xE0A0, 0xE0B0, 0xE0B2, 0xE0B4, 0xE0B6, 0xE5FF, 0xE60B, 0xE628, 0xE65E, 0xE7A8, 0xF00C, 0xF015, 0xF023, 0xF061, 0xF07B, 0xF07C, 0xF0E7, 0xF115, 0xF120, 0xF121, 0xF126, 0xF15B, 0xF15C, 0xF179, 0xF17C, 0xF1C5, 0xF31B, 0xF418, 0xF48A, 0xF4A5, 0xF52A]    # 介绍页终端里用到的

def icons(have):
    src = TTFont(f"{ICONS}/geist-mono-regular.otf"); want = [u for u in sorted(TTFont(f"{ICONS}/symbols-regular.ttf").getBestCmap()) if u not in have]
    gs, cmap, lift, out = src.getGlyphSet(), src.getBestCmap(), (B.mono.LINE[0]-B.mono.LINE[1]-1005+295)/2, {}
    for u in want: pen = TTGlyphPen(None); gs[cmap[u]].draw(TransformPen(Cu2QuPen(pen, .8, reverse_direction=True), (1, 0, 0, 1, 0, lift))); out[u] = pen.glyph()
    return out

def nerd(job):
    src, dst, name = job; font = TTFont(src); font.ensureDecompiled(); add = icons(set(font.getBestCmap())); glyf, hmtx = font["glyf"], font["hmtx"]; order = font.getGlyphOrder()+[f"icon{u:05X}" for u in add]
    for u, g in add.items(): glyf.glyphs[f"icon{u:05X}"] = g; g.recalcBounds(glyf); hmtx[f"icon{u:05X}"] = (B.mono.CELL, getattr(g, "xMin", 0) or 0)
    font.setGlyphOrder(order); glyf.glyphOrder = order; cmap = {**font.getBestCmap(), **{u: f"icon{u:05X}" for u in add}}; fb = FontBuilder(font=font); fb.setupCharacterMap(cmap); font["post"].formatType = 3
    if "gvar" in font: font["gvar"].variations.update({f"icon{u:05X}": [] for u in add})
    if "HVAR" in font: del font["HVAR"]                       # 字宽恒为 600，不需要
    table = font["name"]
    for r in table.names:
        s = r.toUnicode()
        if r.nameID in (1, 3, 4, 16): r.string = s.replace("Vibe42 Mono", NERD).replace("Vibe42Mono", "Vibe42MonoNF")
        elif r.nameID in (6, 25) or s.startswith("Vibe42Mono"): r.string = s.replace("Vibe42Mono", "Vibe42MonoNF")
    o = font["OS/2"]; o.recalcUnicodeRanges(font); o.xAvgCharWidth = B.mono.CELL; font.save(dst)
    if name:
        font = TTFont(dst); font.flavor = "woff2"; font.save(name)
    return len(add)

def site_icons(src, dst):
    o = subset.Options(); o.flavor, o.layout_features, o.hinting, o.notdef_outline = "woff2", [], False, True; font = TTFont(src); s = subset.Subsetter(o); s.populate(unicodes=SITE_ICONS); missing = set(SITE_ICONS)-set(font.getBestCmap())
    if missing: raise ValueError(f"介绍页要用的图标不在字体里: {[hex(u) for u in sorted(missing)]}")
    s.subset(font); font.flavor = "woff2"; font.save(dst)

def styles(face):
    f = B.FACES[face]
    for wd, wn in ({100: "Normal"} if f["fixed"] else B.WIDTH_NAMES).items():
        for wt, n in B.WEIGHT_NAMES.items():
            parts = ["" if wd == 100 else wn, "" if n == "Regular" and (wd != 100 or f["italic"]) else n, "Italic" if f["italic"] else ""]
            yield wd, wt, " ".join(p for p in parts if p)

def rename(font, face, wd, wt, style):
    f = B.FACES[face]; bold = wt == 700; group = " ".join(p for p in (f["family"], "" if wd == 100 else B.WIDTH_NAMES[wd], "" if wt in (400, 700) else B.WEIGHT_NAMES[wt]) if p)
    link = {(0, 0): "Regular", (1, 0): "Bold", (0, 1): "Italic", (1, 1): "Bold Italic"}[bold, f["italic"]]; ps = f"{f['ps']}-{style.replace(' ', '')}"; name = font["name"]; keep = {i: name.getDebugName(i) for i in (0, 5, 8, 11, 13, 14)}; name.names = []
    table = {**keep, 1: group, 2: link, 3: f"{B.VERSION};{ps}", 4: f"{f['family']} {style}", 6: ps}
    if (group, link) != (f["family"], style): table.update({16: f["family"], 17: style})
    for i, s in sorted(table.items()): name.setName(s, i, 3, 1, 0x409)
    o = font["OS/2"]; o.usWeightClass, o.usWidthClass = wt, WIDTH_CLASS[wd]; o.fsSelection = 0x80 | (0x20 if bold else 0) | (0x01 if f["italic"] else 0) | (0x40 if link == "Regular" else 0); font["head"].macStyle = int(bold) | (2 if f["italic"] else 0)
    return ps

@functools.lru_cache(None)
def family(face): return B.masters(B.FACES[face])
def blend(face, wd, wt):
    """按母版线性插值出三次曲线，和可变字体的插值一致。"""
    f = B.FACES[face]; stems, locs, ms = family(face); s = stems[wt]; hat = lambda x, axis, k: float(np.interp(x, axis, [float(a == k) for a in axis]))
    sx, wx = sorted({b for _, b in locs}), sorted({a for a, _ in locs}); mix = [(hat(s, sx, b)*(hat(wd, wx, a) if len(wx) > 1 else 1)) for a, b in locs]
    def one(shapes):
        lerp = lambda ps: tuple(sum(k*np.array(p, float) for k, p in zip(mix, ps))); out = pathops.Path(); pen = out.getPen(glyphSet=None)
        for cs in zip(*shapes):
            c = [(a, b) if (signed_area(a, b) > 0) != hole else reverse(a, b) for a, b, hole in cs]; pen.moveTo(lerp([a for a, _ in c]))
            for gs in zip(*[b for _, b in c]): pts = [lerp(q) for q in zip(*gs)]; pen.curveTo(*pts) if len(pts) == 3 else pen.lineTo(*pts)
            pen.closePath()
        out.simplify(fix_winding=True, keep_starting_points=False, clockwise=False); return out
    return {".notdef": one([B.notdef()]*len(ms)), **{B.gname(ch): one(B.outlines(ch, ms, f)) for ch in ms[0].g}}

def to_otf(ttf, face, wd, wt, ps, path):
    font = TTFont(io.BytesIO(ttf)); paths = blend(face, wd, wt); order = font.getGlyphOrder(); hmtx = font["hmtx"].metrics; stem = family(face)[0][wt]; chars = {}
    for n in order:
        pen = T2CharStringPen(hmtx[n][0], None); paths[n].draw(pen); chars[n] = pen.getCharString(); box = BoundsPen(None); paths[n].draw(box); hmtx[n] = (hmtx[n][0], round(box.bounds[0]) if box.bounds else 0)
    for t in ("glyf", "loca", "cvt ", "prep", "fpgm", "gasp"):
        if t in font: del font[t]
    font.sfntVersion = "OTTO"; font["head"].glyphDataFormat = 0; font["head"].flags &= ~0b1000; fb = FontBuilder(font=font); fb.isTTF = False; o = font["name"]
    fb.setupCFF(ps, dict(FullName=o.getDebugName(4), FamilyName=o.getDebugName(16) or o.getDebugName(1), Weight=B.WEIGHT_NAMES[wt], version=B.VERSION, Copyright=o.getDebugName(0), isFixedPitch=B.FACES[face]["fixed"], ItalicAngle=-B.ANGLE if B.FACES[face]["italic"] else 0), chars,
                dict(BlueValues=[-OV, 0, XH, XH+OV, CAP, CAP+OV, ASC, ASC+OV], OtherBlues=[DESC-8, DESC+8], StdHW=round(stem*.86), StdVW=round(stem)))
    font["CFF "].cff.topDictIndex[0].FontBBox = [min(b[i] for b in [p.bounds for p in paths.values() if len(list(p.segments))]) if i < 2 else max(b[i] for b in [p.bounds for p in paths.values() if len(list(p.segments))]) for i in range(4)]
    fb.setupMaxp(); font["post"].formatType = 3
    with tempfile.TemporaryDirectory() as d:
        raw, hinted = d+"/a.otf", d+"/b.otf"; font.save(raw); r = subprocess.run([os.path.join(os.path.dirname(sys.executable), "otfautohint"), "-o", hinted, raw], capture_output=True, text=True)
        if r.returncode or not os.path.exists(hinted): raise RuntimeError(f"{ps}: otfautohint 失败\n{r.stderr[-800:]}")
        font = TTFont(hinted); cffsubr.subroutinize(font); font.save(path)

def export(job):
    vf, face, wd, wt, style, out = job; font = TTFont(vf); font = instantiateVariableFont(font, {"wght": wt} if "wdth" not in {a.axisTag for a in font["fvar"].axes} else {"wght": wt, "wdth": wd}, inplace=True)
    for t in ("STAT", "cvt ", "prep", "gasp"):
        if t in font: del font[t]
    removeOverlaps(font, removeHinting=True)
    for n in font.getGlyphOrder():
        g = font["glyf"][n]
        if g.numberOfContours > 0: g.program = Program(); g.program.fromBytecode(b"")
    B.add_hints(font); ps = rename(font, face, wd, wt, style); data = io.BytesIO(); font.save(data); open(f"{out}/ttf/{ps}.ttf", "wb").write(data.getvalue()); to_otf(data.getvalue(), face, wd, wt, ps, f"{out}/otf/{ps}.otf"); return ps

def variable(job):
    face, out = job; vf, _ = B.build(face); vf.save(f"{out}/var/{face}.ttf"); vf.flavor = "woff2"; vf.save(f"{out}/web/{face}.woff2"); return face

def pack(path, kind, files, args=()):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in [("README.txt", (README % (B.VERSION, NOTES[kind] % args)).encode()), *[(n, open(os.path.join(HERE, n), "rb").read()) for n in ("OFL.txt", "RESERVED-FONT-NAMES.txt")], *files]:
            info = zipfile.ZipInfo(f"Vibe42-{kind}/{name}", (2026, 1, 1, 0, 0, 0)); info.compress_type = zipfile.ZIP_DEFLATED; info.external_attr = 0o644 << 16; z.writestr(info, data)

if __name__ == "__main__":
    out = os.path.abspath(sys.argv[1]); [os.makedirs(f"{out}/{d}", exist_ok=True) for d in ("ttf", "otf", "var", "web", "nerd")]; read = lambda p: open(p, "rb").read()
    with ProcessPoolExecutor(max(2, (os.cpu_count() or 4)-2)) as pool:
        list(pool.map(variable, [(f, out) for f in B.FACES])); done = list(pool.map(export, [(f"{out}/var/{f}.ttf", f, *s, out) for f in B.FACES for s in styles(f)]))
        monos = [n for n in done if n.startswith("Vibe42Mono")]; nf = lambda n: n.replace("Vibe42Mono", "Vibe42MonoNerdFont")
        count = set(pool.map(nerd, [(f"{out}/ttf/{n}.ttf", f"{out}/nerd/{nf(n)}.ttf", "") for n in monos]+[(f"{out}/var/{f}.ttf", f"{out}/nerd/{nf(f)}.ttf", f"{out}/nerd/{nf(f)}.woff2") for f in B.FACES if "Mono" in f]))
    if len(count) != 1: raise ValueError(f"各款的图标数不一致: {count}")
    icon_count = count.pop(); site_icons(f"{out}/nerd/Vibe42MonoNerdFont-Variable.ttf", f"{out}/web/site-icons.woff2")
    pack(f"{out}/Vibe42-OTF.zip", "OTF", [(f"{n}.otf", read(f"{out}/otf/{n}.otf")) for n in done])
    pack(f"{out}/Vibe42-TTF.zip", "TTF", [(f"Variable/{f}.ttf", read(f"{out}/var/{f}.ttf")) for f in B.FACES]+[(f"Static/{n}.ttf", read(f"{out}/ttf/{n}.ttf")) for n in done])
    pack(f"{out}/Vibe42-WOFF2.zip", "WOFF2", [(f"{f}.woff2", read(f"{out}/web/{f}.woff2")) for f in B.FACES]+[("vibe42.css", CSS.encode())])
    licenses = read(os.path.join(HERE, "icon-licenses.txt"))
    pack(f"{out}/Vibe42-Nerd-Font.zip", "Nerd-Font", [("ICON-LICENSES.txt", licenses)]+[(f"Static/{nf(n)}.ttf", read(f"{out}/nerd/{nf(n)}.ttf")) for n in monos]+[(f"Variable/{nf(f)}.{e}", read(f"{out}/nerd/{nf(f)}.{e}")) for f in B.FACES if "Mono" in f for e in ("ttf", "woff2")], icon_count)
    info = {k: os.path.getsize(f"{out}/Vibe42-{k}.zip") for k in NOTES}; json.dump(dict(version=B.VERSION, styles=len(done), icons=icon_count, bytes=info), open(f"{out}/release.json", "w"), indent=2); print(len(done), "款", info)
