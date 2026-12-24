"""轮廓检查：合并重叠后找意外折角(7-24°，更大的是设计角)、碎边、碎块、越界；1 个单位以内是可变字体存储的取整误差，不算。圆体的端头弧线小，取整后的角度误差更大，阈值放宽。
默认全部文件都查。用法: check.py [字符] [--face 文件名] [--draw 输出.png 字重 宽度]"""
import math, os, sys, io, pathops
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
L = os.path.dirname(os.path.abspath(__file__)); FACES = ['Vibe42Sans-Variable', 'Vibe42Sans-Italic-Variable', 'Vibe42SansRounded-Variable', 'Vibe42SansRounded-Italic-Variable', 'Vibe42Mono-Variable', 'Vibe42Mono-Italic-Variable']; DIR = os.environ.get('VIBE42_FONT_DIR', L+'/../resources/fonts'); RAW = {}
FIG = '0123456789'; ALPHA = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzßæœøÆŒØàéîõüçñåÇÉÑÖÅ'; SYM = '&?!¿¡@#$€£¥%*(){}[]/\\|<>+−×=~^“”‘’„‚«»‹›"\'.,:;-–—_…·•→←©®™°`'
def instance(w, d=100, face=FACES[0]):
    if face not in RAW: RAW[face] = open(next(p for p in (f'{DIR}/{face}.woff2', f'{DIR}/{face}.ttf') if os.path.exists(p)), 'rb').read()
    return instantiateVariableFont(TTFont(io.BytesIO(RAW[face])), {'wght': w} if 'Mono' in face else {'wght': w, 'wdth': d})
class SegPen(BasePen):
    def __init__(s): super().__init__(None); s.out = []
    def _moveTo(s, p): s.out.append([]); s.a = s.first = p
    def _lineTo(s, p): s.out[-1].append((s.a, p)); s.a = p
    def _qCurveToOne(s, q, p): s.out[-1].append((s.a, q, p)); s.a = p
    def _curveToOne(s, a, b, p): s.out[-1].append((s.a, a, b, p)); s.a = p
    def _closePath(s):
        if s.a != s.first: s._lineTo(s.first)
def segments(path):
    pen = SegPen(); path.draw(pen); out = []
    for segs in pen.out:
        segs = [s for s in segs if math.dist(s[0], s[-1]) > .3]
        if segs: P = [s[0] for s in segs]; out.append((segs, abs(sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(P, P[1:]+P[:1]))/2)))
    return out
def ang(a, b): return math.degrees(math.atan2(b[1]-a[1], b[0]-a[0]))
def tangent(s, end):
    pts = s if not end else s[::-1]; a = pts[0]; b = next((p for p in pts[1:] if math.dist(a, p) > .6), pts[-1]); return ang(a, b) if not end else ang(b, a)
def length(s): return sum(math.dist(a, b) for a, b in zip(s, s[1:]))
def examine(font, ch, soft=False):
    n = font.getBestCmap().get(ord(ch)); p = pathops.Path(); font.getGlyphSet()[n].draw(p.getPen(glyphSet=font.getGlyphSet())); p.simplify(fix_winding=True, keep_starting_points=False); bad = []
    it = font['post'].italicAngle != 0     # 斜体的坐标取整后，极短的线段角度不准；内角推斜后也更急一点
    joint = ch in 'bdgpqnhmruùúûüñyýÿ75{}'  # 弧线接竖笔、横笔接斜笔，本来就是角
    for segs, area in segments(p):
        if area < 3: continue
        if area < 500: bad.append(('碎块', *segs[0][0], area)); continue
        k = len(segs); turn = [(tangent(segs[(i+1) % k], False)-tangent(segs[i], True)+180) % 360-180 for i in range(k)]
        for i in range(k):
            s, t = segs[i], segs[(i+1) % k]; a = abs(turn[i]); x, y = s[-1]
            if (12 if soft else 10 if it else 7) < a < (12 if joint else 24) and (len(s) > 2 or len(t) > 2) and min(length(s), length(t)) > (9 if it else 4): bad.append(('折角', x, y, a))
            if 1.5 < length(s) < 13 and min(length(segs[i-1]), length(t)) > 1.5 and abs(turn[i-1]) > 25 and a > 25 and ch not in '®Œ':     # ® 里 R 的腿、Œ 里 E 的角本来就贴得近
                bad.append(('碎边', x, y, length(s)))
        dirs = []
        for i, s in enumerate(segs):
            if abs(turn[i-1]) > 7: dirs.append((None, s[0], 0))
            if len(s) == 2: dirs.append((None, s[0], length(s))); continue
            for q in range(6):
                u = (q+.5)/6; d0 = [((1-u)*(b_[0]-a_[0])+u*(c_[0]-b_[0]), (1-u)*(b_[1]-a_[1])+u*(c_[1]-b_[1])) for a_, b_, c_ in [s[:3]]][0]
                P = lambda u: tuple((1-u)**2*s[0][m]+2*u*(1-u)*s[1][m]+u*u*s[2][m] for m in (0, 1)); dirs.append((math.degrees(math.atan2(d0[1], d0[0])), P(u), math.dist(P(q/6), P((q+1)/6))))
        N = len(dirs)
        for i in range(N):
            acc = run = 0; j = i
            while dirs[j % N][0] is not None and dirs[(j+1) % N][0] is not None and run < 14 and j < i+N:
                step = (dirs[(j+1) % N][0]-dirs[j % N][0]+180) % 360-180; run += (dirs[j % N][2]+dirs[(j+1) % N][2])/2
                if run > 14: break
                acc += step; j += 1
            if abs(acc) > ((100 if acc > 0 else 150) if soft else 72 if it else 62 if ch in '@~' else 55): bad.append(('急弯', *dirs[(i+j)//2 % N][1], abs(acc))); break     # 圆体里弧线接竖笔的凹弧是有意画的小弧
    b = p.bounds
    if ch in FIG and (b[1] < -13.5 or b[3] > 753.5): bad.append(('越界', b[0], b[3] if b[3] > 753 else b[1], b[3]))
    adv = font['hmtx'][n][0]; lean = 100 if font['post'].italicAngle else 4
    if b[0] < -lean and ch not in 'fjJtyT_—' or b[2] > adv+lean and ch not in 'fjQ_—': bad.append(('越界', b[0] if b[0] < -4 else b[2], (b[1]+b[3])/2, b[2]-adv))
    return p, bad
if __name__ == '__main__':
    chars = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else FIG+SYM+ALPHA; one = sys.argv[sys.argv.index('--face')+1] if '--face' in sys.argv else None
    if '--draw' in sys.argv:
        from PIL import Image, ImageDraw, ImageFont
        i = sys.argv.index('--draw'); out, w, d = sys.argv[i+1], float(sys.argv[i+2]), float(sys.argv[i+3]); f = instance(w, d, one or FACES[0]); z = .30; cw, ch_ = int((720 if d > 90 else 560)*z), int(1130*z); cols = int(1880//cw); im = Image.new('RGB', (cols*cw, ch_*math.ceil(len(chars)/cols)), 'white'); dr = ImageDraw.Draw(im); bio = io.BytesIO(); f.save(bio); bio.seek(0); pf = ImageFont.truetype(bio, int(1000*z))
        for j, c in enumerate(chars):
            x0, y0 = (j % cols)*cw+12, (j//cols)*ch_+int(860*z); dr.text((x0, y0), c, font=pf, fill='#222', anchor='ls')
            for kind, x, y, v in examine(f, c, 'Rounded' in (one or ''))[1]: X, Y = x0+x*z, y0-y*z; col = {'折角': '#e00', '碎边': '#06f', '碎块': '#0a0', '越界': '#f80', '急弯': '#c0c'}[kind]; dr.ellipse((X-7, Y-7, X+7, Y+7), outline=col, width=2)
        im.save(out)
    else:
        for face in [one] if one else FACES:
            tot = {}
            for d in (100,) if 'Mono' in face else (100, 87.5, 75):
                for w in (300, 400, 550, 700):
                    f = instance(w, d, face)
                    for c in chars:
                        for kind, x, y, v in examine(f, c, 'Rounded' in face)[1]: tot.setdefault(c, {}).setdefault(kind, []).append((w, d, round(x), round(y), round(v)))
            for c, k in tot.items(): print(c, {a: f'{len(b)}处 例:{b[-1]}' for a, b in k.items()})
            print(face, '有问题的字', len(tot), '/', len(chars))
