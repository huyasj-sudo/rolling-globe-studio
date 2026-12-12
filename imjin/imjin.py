import json, math, os, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
sys.path.insert(0, WORK)
_argv = sys.argv; sys.argv = [sys.argv[0], "info"]
import render as R
sys.argv = _argv
from render import (ease, ease_out, back_out, win, text_img, badge, label, paste_center, bez, arrow, ring,
                    noto, F_TITLE, F_LABEL, F_LABEL_BIG, F_SMALL, YEL, WHITE, RED, BLUE, GOLD, WID, HEI, FPS)
from PIL import ImageFont
import clips as CL
CLIPS = []
_cj = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clips.json")
_hook = [c for c in (json.load(open(_cj)) if os.path.exists(_cj) else []) if c["at"] < 0.1]
HOOK = (_hook[0]["at"] + _hook[0]["dur"]) if _hook else 0.7   # map animation starts after an opening clip

# ---------------- timing ----------------
WORDS = json.load(open(os.path.join(HERE, "tts/words.json")))
GAP = [0.35, 0.35, 0.45, 0.05, 0.45, 0.30, 0.40, 0.35, 0.05, 0.55, 0.10, 0.0]
T, DUR = [], []
t = 0.3
for i, ln in enumerate(WORDS):
    w = ln["words"][-1]; d = w["t"] + w["d"] + 0.12
    T.append(t); DUR.append(d); t += d + GAP[i]
END = T[-1] + DUR[-1] + 1.8
NFRAMES = int(END * FPS)
def WT(i, j): return T[i] + WORDS[i]["words"][j]["t"]

SUBS = [
    "1592년, 일본군은 부산에 상륙한 지 단 *20일 *만에 한양을 점령했습니다.",
    "그런데 왜, 끝내 조선을 *무너뜨리지 *못했을까요?",
    "답은 칼이 아니라, 지도 위의 *보급선에 있습니다.",
    "일본의 계획은 *수륙병진. 육군은 북으로 달리고,",
    "수군은 서해를 돌아, *식량과 *병력을 실어 나르는 것이었죠.",
    "하지만 그해 여름, *이순신이 한산도 앞바다에서 *학익진을 펼칩니다.",
    "일본 전선 *59척이 격침되거나 나포됐고, 남해 *바닷길이 *막혔습니다.",
    "바다로 보급을 받지 못한 일본군은, 평양에서 *더 *나아가지 *못했습니다.",
    "길게 늘어진 육로 보급선은 곳곳에서 *의병의 *습격을 받았고,",
    "조선의 곡창, *전라도는 끝까지 *지켜졌습니다.",
    "전쟁의 승패는 칼이 아니라,",
    "쌀이 지나는 길에서 갈립니다.",
]
# share timing with render's subtitle engine
R.WORDS, R.T, R.DUR, R.GAP, R.SUBS = WORDS, T, DUR, GAP, SUBS
R.SUB_PAGES = [R.layout_sub(i) for i in range(len(SUBS))]

# ---------------- map ----------------
LON0, LON1, LAT0, LAT1 = 117.0, 134.0, 31.5, 44.0
P = 360.0
COSL = math.cos(math.radians(37.0))
MW = int((LON1 - LON0) * COSL * P); MH = int((LAT1 - LAT0) * P)
def g2m(lon, lat): return ((lon - LON0) * COSL * P, (LAT1 - lat) * P)
R.g2m = g2m  # Cam uses this

def build_base():
    cache = os.path.join(HERE, "base.npz")
    if os.path.exists(cache):
        z = np.load(cache); return [Image.fromarray(z[k]) for k in ("b0", "b1", "b2")], z["landmask"]
    d = json.load(open(os.path.join(WORK, "assets/countries10.geojson")))
    SS = 2
    land = Image.new("L", (MW * SS, MH * SS), 0); dl = ImageDraw.Draw(land)
    for f in d["features"]:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in polys:
            ring_ = poly[0]
            lons = [p[0] for p in ring_]; lats = [p[1] for p in ring_]
            if max(lons) < LON0 - 3 or min(lons) > LON1 + 3 or max(lats) < LAT0 - 3 or min(lats) > LAT1 + 3: continue
            pts = [(g2m(x, y)[0] * SS, g2m(x, y)[1] * SS) for x, y in ring_]
            if len(pts) >= 3: dl.polygon(pts, fill=255)
    land = land.resize((MW, MH), Image.LANCZOS)
    L = np.asarray(land, np.float32)[..., None] / 255
    # coastline only: mask minus eroded mask (no political borders)
    ero = land.filter(ImageFilter.MinFilter(5))
    E = np.clip((np.asarray(land, np.float32) - np.asarray(ero, np.float32)) / 255, 0, 1)[..., None]
    yy, xx = np.mgrid[0:MH, 0:MW].astype(np.float32)
    shade = 0.85 + 0.15 * np.sin(xx / 1500.0) * np.cos(yy / 1700.0)
    ocean = np.stack([10 * shade, 26 * shade, 44 * shade], -1)
    near = np.asarray(land.filter(ImageFilter.GaussianBlur(40)), np.float32)[..., None] / 255
    ocean = ocean + near * np.array([12, 42, 64], np.float32)
    rng = np.random.default_rng(2)
    nz = rng.normal(0, 1, (MH // 6 + 1, MW // 6 + 1)).astype(np.float32)
    nz = np.asarray(Image.fromarray(nz).resize((MW, MH), Image.BICUBIC))[..., None]
    inner = np.asarray(land.filter(ImageFilter.GaussianBlur(60)), np.float32)[..., None] / 255
    landc = np.array([58, 66, 78], np.float32) + nz * 6 + (1 - inner) * 10
    img = ocean * (1 - L) + landc * L
    img = img * (1 - E * 0.8) + np.array([150, 175, 205], np.float32) * E * 0.8
    b0 = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    b1 = b0.resize((MW // 2, MH // 2), Image.LANCZOS); b2 = b0.resize((MW // 4, MH // 4), Image.LANCZOS)
    lm = (np.asarray(land) > 127)
    np.savez(cache, b0=np.asarray(b0), b1=np.asarray(b1), b2=np.asarray(b2), landmask=lm)
    return [b0, b1, b2], lm

# ---------------- places & routes ----------------
PL = {"부산": (129.04, 35.10), "한양": (126.98, 37.57), "평양": (125.75, 39.03), "한산도": (128.48, 34.78),
      "나고야성": (129.87, 33.54), "대구": (128.60, 35.87), "충주": (127.93, 36.99), "개성": (126.55, 37.97)}
ARMY1 = [PL["부산"], PL["대구"], PL["충주"], PL["한양"]]
ARMY2 = [PL["한양"], PL["개성"], (126.1, 38.5), PL["평양"]]
SUPPLY = [PL["나고야성"], (129.75, 33.85), (129.62, 34.3), (129.35, 34.85), PL["부산"]]
NAVY = [PL["부산"], (128.75, 34.85), (128.3, 34.6), (127.75, 34.45), (127.2, 34.25), (126.6, 34.15), (125.95, 34.35),
        (125.9, 35.2), (126.05, 36.1), (125.95, 36.85), (126.2, 37.4), (125.75, 37.6), (124.6, 38.2), (124.95, 38.65),
        (125.25, 38.72), PL["평양"]]
HAN_X = (128.62, 34.72)  # block point on the naval route near Hansan

def smooth(pts, n=12):
    """Catmull-Rom through geo waypoints -> dense geo polyline"""
    out = []
    P_ = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(P_) - 2):
        p0, p1, p2, p3 = P_[i - 1], P_[i], P_[i + 1], P_[i + 2]
        for k in range(n):
            u = k / n; u2, u3 = u * u, u * u * u
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * u + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * u2 +
                                    (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * u3) for j in range(2)))
    out.append(pts[-1]); return out
A1, A2, SUP, NAV = smooth(ARMY1), smooth(ARMY2), smooth(SUPPLY), smooth(NAVY, 10)

def scr(cam, geo): return [cam.g(*p) for p in geo]
def cumlen(pts):
    c = [0.0]
    for a, b in zip(pts, pts[1:]): c.append(c[-1] + math.dist(a, b))
    return c
def partial(pts, prog):
    if prog >= 1: return pts
    c = cumlen(pts); L = c[-1] * max(0, prog); out = [pts[0]]
    for i in range(1, len(pts)):
        if c[i] <= L: out.append(pts[i])
        else:
            u = (L - c[i - 1]) / max(1e-6, c[i] - c[i - 1])
            out.append((pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * u, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * u)); break
    return out
def point_at(pts, u):
    seg = partial(pts, u); return seg[-1], (seg[-2] if len(seg) > 1 else pts[0])
def dashes(d, pts, phase, color, alpha, width=7, dash=26, gap=18):
    c = cumlen(pts); L = c[-1]; s = -phase % (dash + gap) - (dash + gap)
    while s < L:
        a, b = max(0, s), min(L, s + dash)
        if b > a:
            seg = partial(pts, b / L); seg2 = [p for p, cl in zip(pts, c) if cl >= a and cl <= b]
            pa = partial(pts, a / L)[-1]; pb = seg[-1]
            d.line([pa] + seg2 + [pb], fill=color + (int(255 * alpha),), width=width)
        s += dash + gap

def ship(d, x, y, ang, color, alpha=1.0, size=16):
    if alpha <= 0.02: return
    ca, sa = math.cos(ang), math.sin(ang)
    pts = [(size * 1.2, 0), (size * 0.2, size * 0.55), (-size, size * 0.45), (-size, -size * 0.45), (size * 0.2, -size * 0.55)]
    pp = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts]
    d.polygon(pp, fill=color + (int(255 * alpha),), outline=(255, 255, 255, int(220 * alpha)), width=2)

def burst(d, x, y, r, alpha, color=YEL):
    if alpha <= 0.02: return
    for k in range(8):
        a = k * math.pi / 4
        d.line([(x + math.cos(a) * r * 0.35, y + math.sin(a) * r * 0.35), (x + math.cos(a) * r, y + math.sin(a) * r)],
               fill=color + (int(255 * alpha),), width=5)

# ---------------- camera ----------------
def camera_keys():
    K = []
    K.append((0.0, 128.2, 36.4, 0.30, 0))
    K.append((T[1], 127.9, 36.6, 0.33, 0))
    K.append((T[2], 128.4, 36.0, 0.28, 0))
    K.append((T[3], 127.6, 37.0, 0.26, 0))
    K.append((T[4] + 0.3, 127.0, 36.8, 0.25, 0))
    K.append((T[5] + 0.2, 127.0, 36.8, 0.26, 0))
    K.append((T[5] + 1.6, 128.50, 34.76, 2.6, 0))   # zoom to Hansan
    K.append((T[6] + 0.3, 128.50, 34.76, 2.75, 0))
    K.append((WT(6, 5), 128.50, 34.76, 2.8, 0))
    K.append((WT(6, 6) + 1.0, 128.1, 35.3, 0.42, 0))
    K.append((T[7], 127.6, 36.3, 0.30, 0))
    K.append((T[7] + 1.2, 126.4, 38.2, 0.42, 0))      # north, Pyongyang
    K.append((T[8], 126.4, 38.2, 0.44, 0))
    K.append((T[8] + 1.0, 127.6, 36.8, 0.30, 0))
    K.append((T[9] + 0.3, 127.2, 35.6, 0.42, 0))      # Jeolla
    K.append((T[10], 127.4, 36.3, 0.30, 0))
    K.append((END, 127.5, 36.4, 0.27, 0))
    return K
R.KEYS = camera_keys()

TITLE1, TITLE2 = "임진왜란, 일본이", "못 이긴 진짜 이유"
def build_static():
    g = np.zeros((HEI, WID, 4), np.uint8)
    ys = np.arange(HEI, dtype=np.float32)
    a = np.maximum(np.clip(1 - (ys - 300) / 220, 0, 1) * 235, np.clip((ys - 1230) / 260, 0, 1) * 245)
    g[..., 3] = a[:, None].astype(np.uint8); g[..., 0:3] = np.array([4, 9, 16], np.uint8)
    top = Image.fromarray(g, "RGBA")
    t1 = text_img(TITLE1, F_TITLE, WHITE, stroke=6); t2 = text_img(TITLE2, F_TITLE, YEL, stroke=6)
    top.alpha_composite(t1, ((WID - t1.width) // 2, 100)); top.alpha_composite(t2, ((WID - t2.width) // 2, 222))
    return top

F_END = noto(84, 900); F_END2 = noto(96, 900); F_CHIP = noto(36, 800)
def chip(ov, txt, alpha):
    if alpha <= 0.01: return
    im = badge(txt, (25, 35, 55), YEL, F_CHIP)
    paste_center(ov, im, 60 + im.width / 2, 420 + im.height / 2, 1.0, alpha)

def draw_scene(frame, t, cam):
    ov = Image.new("RGBA", (WID, HEI), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    G = cam.g
    endfade = 1 - 0.75 * ease((t - T[10] + 0.2) / 0.8)   # dim map overlays at the end card

    # --- supply sea lane Japan -> Busan (always flowing once introduced)
    sa = win(t, T[2] + 0.3, T[10]) * endfade
    if sa:
        dashes(d, scr(cam, SUP), t * 60, (255, 170, 60), sa, 6)
        x, y = G(*PL["나고야성"])
        if not (0 < x < WID and 330 < y < 1350): sa = 0
        d.ellipse((x - 10, y - 10, x + 10, y + 10), fill=(255, 170, 60, int(255 * sa)))
        paste_center(ov, label("나고야성 (일본 본진)", F_SMALL, (255, 200, 140)), x + 10, y + 34, alpha=sa)

    # --- army route Busan -> Hanyang -> Pyongyang
    p1 = ease_out((t - HOOK) / max(1.2, WT(0, 8) + 0.5 - HOOK))
    p2 = ease_out((t - WT(3, 3)) / 2.2)
    if p1 > 0:
        col = RED
        stop = win(t, T[7] + 1.2, T[10])
        d.line(partial(scr(cam, A1), p1), fill=col + (int(80 * endfade),), width=26, joint="curve")
        d.line(partial(scr(cam, A1), p1), fill=col + (int(255 * endfade),), width=10, joint="curve")
        if p2 > 0:
            d.line(partial(scr(cam, A2), p2), fill=col + (int(80 * endfade),), width=26, joint="curve")
            d.line(partial(scr(cam, A2), p2), fill=col + (int(255 * endfade),), width=10, joint="curve")
        head_pts = scr(cam, A2) if p2 > 0 else scr(cam, A1)
        (hx, hy), (px_, py_) = point_at(head_pts, p2 if p2 > 0 else p1)
        ang = math.atan2(hy - py_, hx - px_)
        if stop < 0.5:
            L = 30; d.polygon([(hx + math.cos(ang) * L, hy + math.sin(ang) * L), (hx + math.cos(ang + 2.4) * L, hy + math.sin(ang + 2.4) * L),
                               (hx + math.cos(ang - 2.4) * L, hy + math.sin(ang - 2.4) * L)], fill=col + (int(255 * endfade),))
        # marching dots on land supply line (later)
        if t > T[8]:
            pts = scr(cam, A1 + A2[1:])
            for k in range(14):
                u = ((t * 0.08) + k / 14) % 1
                (mx, my), _ = point_at(pts, u)
                d.ellipse((mx - 6, my - 6, mx + 6, my + 6), fill=(255, 230, 200, int(230 * endfade)))
        # D+ counter
        if t < T[1] + 1.0:
            dd = 1 + int(19 * min(1, p1 / 0.98))
            paste_center(ov, badge(f"상륙 D+{dd}", (200, 40, 40)), 540, 560, back_out((t - HOOK) / 0.35), win(t, HOOK, T[1] + 1.0))
        # Pyongyang halt
        if stop:
            x, y = G(*PL["평양"])
            d.line([(x - 50, y - 40), (x + 50, y - 40)], fill=(255, 255, 255, int(255 * stop * endfade)), width=10)
            paste_center(ov, badge("진격 정지", (200, 40, 40)), x + 230, y - 10, back_out((t - T[7] - 1.2) / 0.35), stop * endfade)

    # --- place markers
    pm = (1 if t > T[0] else 0) * endfade
    for nm in ("부산", "한양", "평양"):
        if nm == "평양" and t < WT(3, 3): continue
        x, y = G(*PL[nm])
        if not (-20 < x < WID + 20 and 330 < y < 1350): continue
        d.ellipse((x - 11, y - 11, x + 11, y + 11), fill=(255, 255, 255, int(255 * pm)), outline=(0, 0, 0, int(255 * pm)), width=4)
        paste_center(ov, label(nm), x + 70, y, alpha=pm)

    # "why" badge
    paste_center(ov, badge("왜 못 이겼을까?", (60, 60, 75)), 540, 560, back_out((t - T[1]) / 0.35), win(t, T[1], T[2] - 0.1))
    paste_center(ov, badge("핵심: 보급선", (30, 110, 220)), 540, 560, back_out((t - WT(2, 5)) / 0.35), win(t, WT(2, 5), T[3] - 0.1))
    paste_center(ov, badge("일본의 계획: 수륙병진", (200, 40, 40)), 540, 560, back_out((t - WT(3, 2)) / 0.35), win(t, WT(3, 2), T[5] - 0.1))

    # --- naval route around the west coast
    na = ease_out((t - T[4]) / 3.0)
    if na > 0:
        blocked = t > WT(6, 6)
        pts = scr(cam, NAV)
        if not blocked:
            seg = partial(pts, na)
            dashes(d, seg, t * 50, (255, 120, 120), endfade, 7)
            (sx, sy), (qx, qy) = point_at(pts, na)
            ship(d, sx, sy, math.atan2(sy - qy, sx - qx), RED, endfade, 18)
        else:
            # part before Hansan stays, after is greyed out
            cut = 0.035
            dashes(d, partial(pts, cut), t * 50, (255, 120, 120), endfade, 7)
            dashes(d, pts, 0, (140, 150, 165), 0.45 * endfade, 5)
        if blocked:
            bx, by = G(*HAN_X); pr = back_out((t - WT(6, 6)) / 0.35); r = 34 * min(1.3, pr)
            d.line([(bx - r, by - r), (bx + r, by + r)], fill=YEL + (int(255 * endfade),), width=14)
            d.line([(bx - r, by + r), (bx + r, by - r)], fill=YEL + (int(255 * endfade),), width=14)
            paste_center(ov, badge("남해 바닷길 차단", (200, 40, 40)), 540, 560, pr, win(t, WT(6, 6), T[7] + 0.4))

    # --- Hansan battle (zoomed, screen-space formation)
    hb = win(t, T[5] + 1.0, WT(6, 5) + 0.1, 0.4, 0.4)
    if hb:
        chip(ov, "1592년 7월 · 한산도", hb)
        cx, cy = G(128.49, 34.70)
        sx0, sy0 = G(128.58, 34.84)
        u = ease((t - (T[5] + 1.1)) / 2.4)
        sink = ease((t - WT(6, 3)) / 1.2)
        tx, ty = cx, cy - 60
        for k in range(12):
            row, colk = divmod(k, 3)
            x = sx0 + (tx - sx0) * u + (colk - 1) * 46
            y = sy0 + (ty - sy0) * u + (row - 1.5) * 40
            cap = (k % 4 == 0)
            a = hb * (1 - sink * (0.0 if cap else 0.92))
            col = BLUE if (cap and sink > 0.5) else RED
            ship(d, x, y, math.atan2(ty - sy0, tx - sx0), col, a, 20)
            if 0 < sink < 1 and not cap: burst(d, x, y, 34, 1 - sink)
        w = ease((t - WT(5, 6) + 0.4) / 1.4)
        for k in range(11):
            th = math.radians(10 + 160 * k / 10)
            fx, fy = tx + 250 * math.cos(th), ty + 30 + 210 * math.sin(th)
            lx0, ly0 = cx + (k - 5) * 44, cy + 190
            x, y = lx0 + (fx - lx0) * w, ly0 + (fy - ly0) * w
            ship(d, x, y, math.atan2(ty - y, tx - x), BLUE, hb, 21)
        if w > 0.05:
            paste_center(ov, badge("학익진", (30, 110, 220)), 540, 560, back_out(w * 1.5), win(t, WT(5, 6) - 0.2, T[6] - 0.1))
        paste_center(ov, badge("격침 47 · 나포 12 = 59척", (200, 40, 40)), 540, 560, back_out((t - WT(6, 2)) / 0.35), win(t, WT(6, 2), WT(6, 6) - 0.1))
        paste_center(ov, label("조선 수군", F_LABEL_BIG, (140, 200, 255)), cx, cy + 300, alpha=hb)
        paste_center(ov, label("일본 수군", F_LABEL_BIG, (255, 140, 140)), sx0 + 170, sy0 - 40, alpha=hb * (1 - sink))
        hx, hy = G(*PL["한산도"]); paste_center(ov, label("한산도", F_SMALL, (200, 220, 240)), hx - 120, hy + 40, alpha=hb * 0.9)

    # --- militia ambushes
    ma = win(t, T[8] + 0.6, T[9] + 0.3) * endfade
    if ma:
        spots = [(128.85, 35.5), (128.3, 36.3), (127.6, 37.2), (126.75, 37.8), (126.3, 38.3), (128.0, 36.65)]
        for k, (lon, lat) in enumerate(spots):
            ts = T[8] + 0.7 + k * 0.38
            if t < ts: continue
            x, y = G(lon, lat); ph = (t - ts) * 2.2
            burst(d, x, y, 30 + 10 * math.sin(ph * 3), ma)
        x, y = G(128.9, 36.6); paste_center(ov, label("의병", F_LABEL_BIG, YEL), x + 30, y, alpha=ma)

    # --- Jeolla granary
    ja = win(t, T[9] - 0.2, T[10] + 0.2) * endfade + 0.25 * win(t, T[10] + 0.2, END) * 0
    if ja:
        x, y = G(126.95, 35.2)
        rr = 150 * cam.s / 0.42
        for k in range(6, 0, -1):
            d.ellipse((x - rr * k / 6, y - rr * k / 6 * 1.1, x + rr * k / 6, y + rr * k / 6 * 1.1), fill=GOLD + (int(30 * ja),))
        paste_center(ov, badge("곡창 전라도", (180, 130, 20)), x, y, back_out((t - T[9]) / 0.4), ja)

    # --- date chips
    chip(ov, "1592년 4월 · 부산 상륙", win(t, HOOK, T[1] - 0.2) * 1.0)

    frame.alpha_composite(ov)

    # --- end card
    if t > T[10] - 0.2:
        a1 = ease((t - T[10]) / 0.5); a2 = ease((t - T[11]) / 0.5)
        lines = [("전쟁의 승패는", F_END, WHITE, a1, WT(10, 0)), ("칼이 아니라", F_END, (190, 195, 205), a1, WT(10, 2)),
                 ("쌀이 지나는 길에서", F_END2, YEL, a2, WT(11, 0)), ("갈립니다", F_END2, YEL, a2, WT(11, 3))]
        y = 700
        for txt, f, col, a, ts in lines:
            aa = ease((t - ts + 0.1) / 0.35)
            im = text_img(txt, f, col, stroke=8)
            paste_center(frame, im, 540, y + im.height / 2 + (1 - aa) * 30, 1.0, aa)
            y += im.height + 34

def render_frame(t, bases, static):
    cam = R.Cam(t)
    s = cam.s
    lvl = 0 if s >= 0.7 else (1 if s >= 0.35 else 2)
    k = 2 ** lvl
    a, b, c, dd, e, f = cam.affine()
    aff = (a / k, b / k, c / k, dd / k, e / k, f / k)
    frame = bases[lvl].transform((WID, HEI), Image.AFFINE, aff, resample=Image.BILINEAR, fillcolor=(9, 24, 40)).convert("RGBA")
    draw_scene(frame, t, cam)
    cf = CL.frame_at(CLIPS, t)
    if cf:
        im, al = cf
        frame = Image.blend(frame, im, al) if al < 0.999 else im
    frame.alpha_composite(static)
    ImageDraw.Draw(frame).rectangle((0, 0, int(WID * t / END), 10), fill=YEL + (255,))
    if t < T[10] - 0.1:
        R.draw_sub(frame, t)
    return frame.convert("RGB")

def worker(args):
    global CLIPS
    k, a, b, out = args
    CLIPS = CL.load(HERE)
    bases, _ = build_base(); static = build_static()
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WID}x{HEI}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for fr in range(a, b): p.stdin.write(render_frame(fr / FPS, bases, static).tobytes())
    p.stdin.close(); p.wait(); return out

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "info":
        print("T", [round(x, 2) for x in T], "END", round(END, 2))
    elif cmd == "check":
        _, lm = build_base()
        for name, pts in (("NAVY", NAVY), ("SUPPLY", SUPPLY[1:-1])):
            for p in pts:
                x, y = g2m(*p); print(name, p, "LAND" if lm[int(y), int(x)] else "sea")
        for nm, p in PL.items():
            x, y = g2m(*p); print(nm, "LAND" if lm[int(y), int(x)] else "sea")
    elif cmd == "preview":
        CLIPS = CL.load(HERE)
        bases, _ = build_base(); static = build_static()
        ims = [render_frame(float(ts), bases, static).resize((360, 640)) for ts in sys.argv[2:]]
        sheet = Image.new("RGB", (360 * len(ims), 640))
        for i, im in enumerate(ims): sheet.paste(im, (i * 360, 0))
        sheet.save(os.path.join(HERE, "prev.jpg"), quality=88)
    elif cmd == "video":
        CL.load(HERE)  # extract clip frames once before the workers start
        from multiprocessing import Pool
        n = 4; cuts = [NFRAMES * k // n for k in range(n + 1)]
        jobs = [(k, cuts[k], cuts[k + 1], os.path.join(HERE, f"part{k}.mp4")) for k in range(n)]
        with Pool(n) as pool: parts = pool.map(worker, jobs)
        with open(os.path.join(HERE, "parts.txt"), "w") as fh:
            for p in parts: fh.write(f"file '{p}'\n")
        print("done")
