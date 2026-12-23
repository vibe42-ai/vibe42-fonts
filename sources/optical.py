"""光学字距模型：量两个字之间每个高度上的空白，越近的地方权重越大，让每一对的疏密接近 nn / HH。
参数由 fit 过程在多款成熟字体上校准（只校准模型，不取用它们的字距值）。"""
import numpy as np
Y0, Y1, DY = -240, 840, 8; YS = np.arange(Y0, Y1, DY)+.5; FAR = 900.
PARAM = dict(slope=1.0, power=2.0, soft=40., damp=.8)
def profile(polys):
    lo, hi = np.full(len(YS), np.inf), np.full(len(YS), -np.inf)
    for q in polys:
        a, b = q, np.roll(q, -1, 0); y0, y1 = np.minimum(a[:, 1], b[:, 1]), np.maximum(a[:, 1], b[:, 1])
        i, j = np.nonzero((y0[:, None] <= YS) & (YS < y1[:, None]))
        if len(i): x = a[i, 0]+(YS[j]-a[i, 1])/(b[i, 1]-a[i, 1])*(b[i, 0]-a[i, 0]); np.minimum.at(lo, j, x); np.maximum.at(hi, j, x)
    return lo, hi
def widen(d, slope):
    """缺口按斜率收口：很深的凹处不会被当成真空白，横笔末端也能影响到上下方。"""
    D = np.abs(YS[:, None]-YS[None])*slope; return np.minimum((np.where(np.isfinite(d), d, FAR)[None]+D).min(1), FAR)
def sides(polys, adv, slope): lo, hi = profile(polys); return widen(lo, slope), widen(adv-hi, slope), lo, adv-hi
def force(gap, top, P): z = (YS > 0) & (YS < top); return np.mean(1/np.maximum(gap[..., z]+P['soft'], 8)**P['power'], -1)
def solve(gap, target, top, P):
    a, b = np.full(gap.shape[:-1], -260.), np.full(gap.shape[:-1], 260.)
    for _ in range(18): m = (a+b)/2; tight = force(gap+m[..., None], top, P) > target; a = np.where(tight, m, a); b = np.where(tight, b, m)
    return (a+b)/2
