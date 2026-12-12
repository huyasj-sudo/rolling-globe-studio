import json, math, os, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W_DIR = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(W_DIR, "assets")
FPS = 30
WID, HEI = 1080, 1920
VX, VY = 540, 840          # camera center on screen

# ---------------- timing from TTS ----------------
_WP = os.path.join(W_DIR, "tts/words.json")
# placeholder timing lets other episodes import this module as a library before its own TTS exists
WORDS = json.load(open(_WP)) if os.path.exists(_WP) else [{"words": [{"t": 0.0, "d": 1.0, "w": ""}]}] * 12
GAP = [0.30, 0.35, 0.30, 0.08, 0.40, 0.30, 0.35, 0.40, 0.30, 0.45, 0.06, 0.0]
T, DUR = [], []
t = 0.25
for i, ln in enumerate(WORDS):
    w = ln["words"][-1]
    d = w["t"] + w["d"] + 0.12
    T.append(t); DUR.append(d)
    t += d + GAP[i]
END = T[-1] + DUR[-1] + 1.4
NFRAMES = int(END * FPS)

def WT(i, j):  # absolute time of word j in line i
    return T[i] + WORDS[i]["words"][j]["t"]

# subtitle display tokens: (display text, tts word index), * marks keyword
SUBS = [
    "지도를 딱 *180도만 *뒤집어 보세요.",
    "한국이 *완전히 *다른 *나라로 보입니다.",
    "우리가 매일 보는 지도에서 한반도는, 거대한 대륙 끝에 매달린 *작은 *반도죠.",
    "그런데 *남쪽을 *위로 두는 순간,",
    "한반도는 태평양을 향해 뻗어 나간 *대륙의 *최전선이 됩니다.",
    "바다 건너 일본에서 보면 *정반대입니다.",
    "메이지 시대 일본은 한반도를, *일본의 *심장을 *겨눈 *비수라고 불렀습니다.",
    "부산에서 규슈까지는 고작 *200km.",
    "몽골의 일본 원정, 임진왜란, 청일전쟁과 러일전쟁, 그리고 한국전쟁까지.",
    "대륙과 바다의 강대국들은 늘 *이 *땅에서 부딪혔습니다.",
    "결국 한국은 *변방의 *반도가 아니라,",
    "대륙과 태평양을 잇는 *전략의 *심장부입니다.",
]

def sub_tokens(i):
    toks = SUBS[i].split(" ")
    nw = len(WORDS[i]["words"])
    out = []
    for j, tk in enumerate(toks):
        kw = tk.startswith("*")
        tk = tk.lstrip("*")
        wi = min(j, nw - 1)
        out.append((tk, kw, WT(i, wi)))
    return out

# ---------------- fonts ----------------
def noto(size, weight=800):
    f = ImageFont.truetype(os.path.join(A, "NotoSansKR.ttf"), size)
    f.set_variation_by_axes([weight])
    return f
F_TITLE = ImageFont.truetype(os.path.join(A, "BlackHanSans.ttf"), 104)
F_SUB = noto(66, 800)
F_BADGE = noto(54, 900)
F_LABEL = noto(40, 700)
F_LABEL_BIG = noto(50, 800)
F_CHIP = noto(38, 700)
F_CHIP_Y = noto(38, 900)
F_SMALL = noto(30, 700)

YEL = (255, 212, 0)
WHITE = (255, 255, 255)
RED = (255, 72, 72)
BLUE = (64, 170, 255)
GOLD = (255, 196, 64)

# ---------------- map base ----------------
LON0, LON1, LAT0, LAT1 = 85.0, 180.0, 0.0, 72.0
P = 80.0
COSL = math.cos(math.radians(37.5))
MW = int((LON1 - LON0) * COSL * P)
MH = int((LAT1 - LAT0) * P)

def g2m(lon, lat):
    return ((lon - LON0) * COSL * P, (LAT1 - lat) * P)

def build_base():
    cache = os.path.join(W_DIR, "base.npz")
    if os.path.exists(cache):
        z = np.load(cache)
        return (Image.fromarray(z["base"]), Image.fromarray(z["kor"]), Image.fromarray(z["korg"]),
                Image.fromarray(z["jpn"]))
    d = json.load(open(os.path.join(A, "countries10.geojson")))
    SS = 2
    land = Image.new("L", (MW * SS, MH * SS), 0)
    edge = Image.new("L", (MW * SS, MH * SS), 0)
    kor = Image.new("L", (MW * SS, MH * SS), 0)
    jpn = Image.new("L", (MW * SS, MH * SS), 0)
    dl, de, dk, dj = map(ImageDraw.Draw, (land, edge, kor, jpn))
    for f in d["features"]:
        code = f["properties"]["ADM0_A3"]
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in polys:
            ring = poly[0]
            lons = [p[0] for p in ring]; lats = [p[1] for p in ring]
            if max(lons) < LON0 - 5 or min(lons) > LON1 + 5 or max(lats) < LAT0 - 5 or min(lats) > LAT1 + 5:
                continue
            pts = [(g2m(x, y)[0] * SS, g2m(x, y)[1] * SS) for x, y in ring]
            if len(pts) < 3:
                continue
            dl.polygon(pts, fill=255)
            de.line(pts + [pts[0]], fill=255, width=3)
            if code in ("KOR", "PRK"):
                dk.polygon(pts, fill=255)
            if code == "JPN":
                dj.polygon(pts, fill=255)
    land = land.resize((MW, MH), Image.LANCZOS)
    edge = edge.resize((MW, MH), Image.LANCZOS)
    kor = kor.resize((MW, MH), Image.LANCZOS)
    jpn = jpn.resize((MW, MH), Image.LANCZOS)
    L = np.asarray(land, np.float32)[..., None] / 255
    E = np.asarray(edge, np.float32)[..., None] / 255
    yy, xx = np.mgrid[0:MH, 0:MW].astype(np.float32)
    # ocean: deep navy with soft variation
    ocean = np.empty((MH, MW, 3), np.float32)
    shade = 0.85 + 0.15 * np.sin(xx / 900.0) * np.cos(yy / 1100.0)
    ocean[..., 0] = 10 * shade; ocean[..., 1] = 28 * shade; ocean[..., 2] = 48 * shade
    # shallow-water glow near coasts
    near = np.asarray(land.filter(ImageFilter.GaussianBlur(18)), np.float32)[..., None] / 255
    ocean += near * np.array([10, 40, 62], np.float32)
    rng = np.random.default_rng(1)
    noise = rng.normal(0, 1, (MH // 4 + 1, MW // 4 + 1)).astype(np.float32)
    noise = np.asarray(Image.fromarray(noise).resize((MW, MH), Image.BICUBIC))[..., None]
    landc = np.array([40, 52, 66], np.float32) + noise * 5
    inner = np.asarray(land.filter(ImageFilter.GaussianBlur(30)), np.float32)[..., None] / 255
    landc = landc + (1 - inner) * 8
    img = ocean * (1 - L) + landc * L
    img = img * (1 - E * 0.85) + np.array([120, 160, 200], np.float32) * E * 0.85
    # graticule
    gimg = Image.new("L", (MW, MH), 0); gd = ImageDraw.Draw(gimg)
    for lon in range(int(LON0), int(LON1) + 1, 5):
        x, _ = g2m(lon, 0); gd.line([(x, 0), (x, MH)], fill=255, width=2)
    for lat in range(int(LAT0), int(LAT1) + 1, 5):
        _, y = g2m(0, lat); gd.line([(0, y), (MW, y)], fill=255, width=2)
    G = np.asarray(gimg, np.float32)[..., None] / 255
    img = img * (1 - G * 0.18) + np.array([90, 140, 190], np.float32) * G * 0.18
    base = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    korg = kor.filter(ImageFilter.GaussianBlur(22))
    np.savez(cache, base=np.asarray(base), kor=np.asarray(kor), korg=np.asarray(korg), jpn=np.asarray(jpn))
    return base, kor, korg, jpn

# ---------------- animation helpers ----------------
def ease(x):
    x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def ease_out(x):
    x = min(1, max(0, x)); return 1 - (1 - x) ** 3
def back_out(x):
    x = min(1, max(0, x)); c = 1.9; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
def win(t, a, b, fi=0.25, fo=0.25):
    """visibility 0..1 for window [a,b] with fades"""
    if t < a or t > b + fo: return 0.0
    v = ease((t - a) / fi) if fi > 0 else 1.0
    if t > b: v *= 1 - ease((t - b) / fo)
    return v

# camera keyframes: (time, lon, lat, scale, rot_deg)
def camera_keys():
    k = []
    k.append((0.0, 127.8, 37.0, 0.62, 0))
    k.append((WT(0, 3) - 0.1, 127.8, 37.0, 0.66, 0))
    k.append((WT(0, 3) + 1.4, 127.8, 37.0, 0.72, 180))
    k.append((T[1] + DUR[1], 127.8, 37.0, 0.84, 180))
    k.append((T[2] + 1.2, 121.0, 40.0, 0.36, 360))
    k.append((T[3], 121.0, 40.0, 0.39, 360))
    k.append((T[3] + 2.2, 127.0, 37.0, 0.62, 540))
    k.append((T[5], 127.0, 37.0, 0.68, 540))
    k.append((T[5] + 1.3, 132.0, 36.0, 0.62, 720))
    k.append((T[7], 131.0, 35.5, 0.72, 720))
    k.append((T[7] + 1.0, 129.7, 34.4, 1.45, 720))
    k.append((T[8], 129.7, 34.4, 1.5, 720))
    k.append((T[8] + 1.0, 122.5, 37.5, 0.52, 720))
    k.append((T[9], 122.5, 37.5, 0.55, 720))
    k.append((T[9] + 0.8, 127.8, 37.0, 0.55, 720))
    k.append((T[10], 127.8, 37.0, 0.58, 720))
    k.append((T[10] + 1.6, 127.8, 37.0, 0.5, 900))
    k.append((T[11] + 1.6, 127.8, 37.0, 0.98, 900))
    k.append((END, 127.8, 37.0, 1.05, 900))
    return k
KEYS = None

def camera(t):
    for a, b in zip(KEYS, KEYS[1:]):
        if a[0] <= t <= b[0]:
            u = ease((t - a[0]) / max(1e-6, b[0] - a[0]))
            return tuple(a[i] + (b[i] - a[i]) * u for i in range(1, 5))
    return KEYS[-1][1:]

class Cam:
    def __init__(self, t):
        lon, lat, s, rot = camera(t)
        # gentle continuous drift so nothing is ever static
        lon += 0.15 * math.sin(t * 0.5); lat += 0.1 * math.cos(t * 0.43)
        self.cx, self.cy = g2m(lon, lat)
        self.s = s; self.th = math.radians(rot); self.rot = rot
        self.c, self.si = math.cos(self.th), math.sin(self.th)
    def affine(self):
        a, b = self.c / self.s, self.si / self.s
        d, e = -self.si / self.s, self.c / self.s
        return (a, b, self.cx - (a * VX + b * VY), d, e, self.cy - (d * VX + e * VY))
    def g(self, lon, lat):
        mx, my = g2m(lon, lat)
        dx, dy = (mx - self.cx) * self.s, (my - self.cy) * self.s
        return (VX + self.c * dx - self.si * dy, VY + self.si * dx + self.c * dy)

# ---------------- drawing primitives ----------------
def text_img(txt, font, fill, stroke=0, sfill=(0, 0, 0)):
    bb = font.getbbox(txt, stroke_width=stroke)
    im = Image.new("RGBA", (bb[2] - bb[0] + 4, bb[3] - bb[1] + 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((2 - bb[0], 2 - bb[1]), txt, font=font, fill=fill, stroke_width=stroke, stroke_fill=sfill)
    return im

_cache = {}
def badge(txt, bg, fg=WHITE, font=None):
    key = ("b", txt, bg, fg)
    if key in _cache: return _cache[key]
    font = font or F_BADGE
    ti = text_img(txt, font, fg)
    pw, ph = 36, 20
    w, h = ti.width + pw * 2, ti.height + ph * 2
    im = Image.new("RGBA", (w + 16, h + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 12, w + 8, h + 12), 22, fill=(0, 0, 0, 120))
    d.rounded_rectangle((8, 8, w + 8, h + 8), 22, fill=bg + (255,), outline=WHITE + (255,), width=4)
    im.alpha_composite(ti, (8 + pw, 8 + ph))
    _cache[key] = im
    return im

def label(txt, font=F_LABEL, fill=WHITE):
    key = ("l", txt, id(font), fill)
    if key not in _cache:
        _cache[key] = text_img(txt, font, fill, stroke=5, sfill=(5, 12, 22))
    return _cache[key]

def paste_center(canvas, im, x, y, scale=1.0, alpha=1.0):
    x = min(max(x, im.width * scale / 2 + 24), WID - im.width * scale / 2 - 24)
    y = min(max(y, 380 + im.height * scale / 2), 1300 - im.height * scale / 2)
    if alpha <= 0.01 or scale <= 0.01: return
    if abs(scale - 1) > 0.01:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BICUBIC)
    if alpha < 0.99:
        im = im.copy(); a = im.getchannel("A").point(lambda v: int(v * alpha)); im.putalpha(a)
    canvas.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))

def bez(p0, p1, p2, n=60):
    return [((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0],
             (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1]) for u in (i / n for i in range(n + 1))]

def arrow(d, pts, prog, color, width=16, alpha=1.0):
    if prog <= 0 or alpha <= 0: return
    n = max(2, int(len(pts) * prog))
    seg = pts[:n]
    a = int(255 * alpha)
    d.line(seg, fill=color + (int(70 * alpha),), width=width + 18, joint="curve")
    d.line(seg, fill=color + (a,), width=width, joint="curve")
    (x0, y0), (x1, y1) = seg[-2], seg[-1]
    ang = math.atan2(y1 - y0, x1 - x0)
    L = width * 2.6
    tip = (x1 + math.cos(ang) * L * 0.6, y1 + math.sin(ang) * L * 0.6)
    lft = (x1 + math.cos(ang + 2.5) * L, y1 + math.sin(ang + 2.5) * L)
    rgt = (x1 + math.cos(ang - 2.5) * L, y1 + math.sin(ang - 2.5) * L)
    d.polygon([tip, lft, rgt], fill=color + (a,))

def ring(d, x, y, r, color, alpha, width=6):
    if alpha <= 0: return
    d.ellipse((x - r, y - r, x + r, y + r), outline=color + (int(255 * alpha),), width=width)

# ---------------- static overlays (title, gradients) ----------------
def build_static():
    top = Image.new("RGBA", (WID, HEI), (0, 0, 0, 0))
    g = np.zeros((HEI, WID, 4), np.uint8)
    ys = np.arange(HEI, dtype=np.float32)
    a_top = np.clip(1 - (ys - 300) / 220, 0, 1) * 235
    a_bot = np.clip((ys - 1230) / 260, 0, 1) * 245
    g[..., 3] = np.maximum(a_top, a_bot)[:, None].astype(np.uint8)
    g[..., 0:3] = np.array([4, 9, 16], np.uint8)
    top = Image.fromarray(g, "RGBA")
    t1 = text_img("지도를 거꾸로 뒤집자", F_TITLE, WHITE, stroke=6)
    t2 = text_img("한국의 진짜 모습", F_TITLE, YEL, stroke=6)
    top.alpha_composite(t1, ((WID - t1.width) // 2, 100))
    top.alpha_composite(t2, ((WID - t2.width) // 2, 222))
    return top

# ---------------- subtitles ----------------
MAXW = 900
def layout_sub(i):
    toks = sub_tokens(i)
    space = F_SUB.getlength(" ")
    lines, cur, cw = [], [], 0
    for tk in toks:
        w = F_SUB.getlength(tk[0])
        if cur and cw + space + w > MAXW:
            lines.append(cur); cur, cw = [], 0
        cur.append(tk); cw += (space if cw else 0) + w
    if cur: lines.append(cur)
    pages = [lines[k:k + 2] for k in range(0, len(lines), 2)]
    return pages

SUB_PAGES = None
def draw_sub(canvas, t):
    for i in range(len(SUBS)):
        a, b = T[i], T[i] + DUR[i] + (GAP[i] if i < len(SUBS) - 1 else 1.2)
        if not (a - 0.05 <= t < b): continue
        pages = SUB_PAGES[i]
        pi = 0
        for k, pg in enumerate(pages):
            if t >= pg[0][0][2] - 0.05: pi = k
        pg = pages[pi]
        pop = back_out((t - (pg[0][0][2] - 0.05)) / 0.22)
        layer = Image.new("RGBA", (WID, 260), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        lh = 92
        y0 = 130 - lh * len(pg) / 2
        space = F_SUB.getlength(" ")
        for li, line in enumerate(pg):
            lw = sum(F_SUB.getlength(x[0]) for x in line) + space * (len(line) - 1)
            x = (WID - lw) / 2
            for tk, kw, wt in line:
                spoken = t >= wt - 0.02
                if kw and spoken: col = YEL
                elif spoken: col = WHITE
                else: col = (150, 160, 175)
                d.text((x, y0 + li * lh), tk, font=F_SUB, fill=col, stroke_width=7, stroke_fill=(0, 0, 0))
                x += F_SUB.getlength(tk) + space
        sc = 0.92 + 0.08 * pop
        if abs(sc - 1) > 0.005:
            nl = layer.resize((int(WID * sc), int(260 * sc)), Image.BICUBIC)
            canvas.alpha_composite(nl, (int((WID - nl.width) / 2), int(1500 - nl.height / 2)))
        else:
            canvas.alpha_composite(layer, (0, 1500 - 130))
        return

# ---------------- compass ----------------
def draw_compass(d, cam, alpha=1.0):
    cx, cy, r = 965, 460, 62
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(8, 16, 28, int(200 * alpha)), outline=(255, 255, 255, int(200 * alpha)), width=4)
    ang = cam.th - math.pi / 2  # north direction on screen
    nx, ny = cx + math.cos(ang) * (r - 14), cy + math.sin(ang) * (r - 14)
    sx, sy = cx - math.cos(ang) * (r - 14), cy - math.sin(ang) * (r - 14)
    px, py = math.cos(ang + math.pi / 2) * 13, math.sin(ang + math.pi / 2) * 13
    d.polygon([(nx, ny), (cx + px, cy + py), (cx - px, cy - py)], fill=RED + (int(255 * alpha),))
    d.polygon([(sx, sy), (cx + px, cy + py), (cx - px, cy - py)], fill=(230, 230, 230, int(255 * alpha)))
    lx, ly = cx + math.cos(ang) * (r + 26), cy + math.sin(ang) * (r + 26)
    d.text((lx, ly), "N", font=F_SMALL, fill=WHITE + (int(255 * alpha),), anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))

# ---------------- scene overlays ----------------
def draw_scene(canvas, t, cam):
    ov = Image.new("RGBA", (WID, HEI), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    G = cam.g

    # place labels (upright regardless of rotation)
    lab_a = win(t, T[2] + 0.6, T[4] - 0.3) + win(t, T[10] + 1.2, END)
    for name, lon, lat in (("중국", 114, 37), ("러시아", 133, 51), ("일본", 138.5, 37.3), ("몽골", 104, 46.5)):
        x, y = G(lon, lat)
        paste_center(ov, label(name), x, y, alpha=min(1, lab_a))
    if lab_a or win(t, T[4], T[5]):
        x, y = G(133.5, 40.5); paste_center(ov, label("동해", F_SMALL, (150, 200, 240)), x, y, alpha=min(1, lab_a + win(t, T[4], T[5])))
    pa = win(t, T[4], T[5] - 0.2) + win(t, T[11], END)
    x, y = G(146, 27); paste_center(ov, label("태평양", F_LABEL_BIG, (150, 210, 255)), x, y, alpha=min(1, pa))

    # S0 badge
    b0 = win(t, WT(0, 2) - 0.1, T[1] + 1.0, 0.25, 0.3)
    paste_center(ov, badge("180도 회전!", (30, 110, 220)), 540, 560, back_out((t - WT(0, 2) + 0.1) / 0.35), b0)

    # S2 "작은 반도?" pointer
    a2 = win(t, WT(2, 9) - 0.3, T[3] + 0.3)
    if a2:
        kx, ky = G(127.5, 38.0)
        ring(d, kx, ky, 70 + 8 * math.sin(t * 6), YEL, a2, 6)
        paste_center(ov, badge("작은 반도?", (90, 90, 100)), kx + 40, ky - 170, back_out((t - WT(2, 9) + 0.3) / 0.35), a2)

    # S4 frontier arrow
    a4 = win(t, T[4] - 0.1, T[5] + 0.2)
    if a4:
        pts = bez(G(124.0, 44.0), G(127.0, 38.3), G(130.3, 32.6))
        arrow(d, pts, ease_out((t - T[4]) / 1.4), YEL, 18, a4)
        paste_center(ov, badge("태평양 진출의 최전선", (200, 40, 40)), 540, 560, back_out((t - WT(4, 5)) / 0.35), win(t, WT(4, 5), T[5] + 0.2))

    # S6 dagger arrow toward Japan
    a6 = win(t, T[6] + 0.6, T[7] + 0.2)
    if a6:
        pts = bez(G(126.0, 40.5), G(128.0, 36.5), G(134.5, 34.6))
        arrow(d, pts, ease_out((t - T[6] - 0.6) / 1.3), RED, 18, a6)
        paste_center(ov, badge("일본의 심장을 겨눈 비수", (200, 40, 40)), 540, 560, back_out((t - WT(6, 4)) / 0.35), win(t, WT(6, 4), T[7] + 0.2))
        hx, hy = G(135.5, 34.7); ring(d, hx, hy, 40 + 30 * ((t * 1.5) % 1), RED, a6 * (1 - (t * 1.5) % 1), 5)

    # S7 Busan - Fukuoka distance
    a7 = win(t, T[7] + 0.7, T[8] + 0.2)
    if a7:
        p1, p2 = G(129.04, 35.10), G(130.40, 33.59)
        pr = ease_out((t - T[7] - 0.9) / 1.2)
        mx, my = p1[0] + (p2[0] - p1[0]) * pr, p1[1] + (p2[1] - p1[1]) * pr
        d.line([p1, (mx, my)], fill=YEL + (int(255 * a7),), width=8)
        for p, nm, off in ((p1, "부산", -1), (p2, "후쿠오카", 1)):
            d.ellipse((p[0] - 14, p[1] - 14, p[0] + 14, p[1] + 14), fill=WHITE + (int(255 * a7),), outline=(0, 0, 0, int(255 * a7)), width=4)
            paste_center(ov, label(nm), p[0] + off * 120, p[1] + off * 10, alpha=a7)
        km = int(round(200 * pr))
        cx, cy = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        paste_center(ov, badge(f"약 {km}km", (20, 20, 30), YEL), cx + 130, cy - 120, 1.0, a7 * min(1, pr * 3))

    # S8 history chips
    a8 = win(t, T[8], T[9] + 0.2)
    if a8:
        chips = [("1274·1281", "여몽연합군 일본 원정", 0), ("1592", "임진왜란", 3), ("1894", "청일전쟁", 4),
                 ("1904", "러일전쟁", 5), ("1950", "한국전쟁", 7)]
        y = 520
        for yr, nm, wi in chips:
            ts = WT(8, min(wi, len(WORDS[8]["words"]) - 1)) - 0.05
            if t < ts: break
            p = back_out((t - ts) / 0.3)
            key = ("chip", yr)
            if key not in _cache:
                yi = text_img(yr, F_CHIP_Y, YEL); ni = text_img(nm, F_CHIP, WHITE)
                w = yi.width + ni.width + 70; h = max(yi.height, ni.height) + 34
                im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); dd = ImageDraw.Draw(im)
                dd.rounded_rectangle((0, 0, w - 1, h - 1), 18, fill=(10, 18, 30, 225), outline=(255, 212, 0, 255), width=3)
                im.alpha_composite(yi, (22, (h - yi.height) // 2)); im.alpha_composite(ni, (44 + yi.width, (h - ni.height) // 2))
                _cache[key] = im
            im = _cache[key]
            paste_center(ov, im, 50 + im.width / 2 - (1 - min(1, p)) * 80, y + im.height / 2, 1.0, a8 * min(1, p))
            y += im.height + 18
        kx, ky = G(127.5, 37.5)
        ring(d, kx, ky, 60 + 25 * ((t * 1.2) % 1), YEL, a8 * (1 - (t * 1.2) % 1), 6)

    # S9 continental vs maritime collision
    a9 = win(t, T[9] + 0.5, T[10] + 0.4)
    if a9:
        pr = ease_out((t - T[9] - 0.5) / 1.1)
        arrow(d, bez(G(114, 44), G(120, 41), G(126.3, 38.0)), pr, RED, 20, a9)
        arrow(d, bez(G(142, 28), G(134, 31), G(128.6, 35.6)), pr, BLUE, 20, a9)
        lx, ly = G(115.5, 46.5); paste_center(ov, label("대륙 세력", F_LABEL_BIG, (255, 120, 120)), lx, ly, alpha=a9)
        lx, ly = G(141, 25.5); paste_center(ov, label("해양 세력", F_LABEL_BIG, (120, 190, 255)), lx, ly, alpha=a9)
        if pr > 0.98:
            imp = t - (T[9] + 0.5 + 1.1 * 0.95)
            kx, ky = G(127.4, 36.9)
            for k in range(3):
                u = (imp * 1.1 - k * 0.25)
                if 0 < u < 1: ring(d, kx, ky, 30 + 200 * u, WHITE, a9 * (1 - u), 8)

    # S11 strategic heart
    a11 = win(t, T[11] - 0.1, END)
    if a11:
        pr = ease_out((t - T[11] + 0.1) / 1.2)
        arrow(d, bez(G(118, 45), G(123, 41.5), G(126.6, 38.4)), pr, RED, 18, a11)
        arrow(d, bez(G(136, 29), G(133, 31.5), G(128.8, 35.4)), pr, BLUE, 18, a11)
        kx, ky = G(127.6, 36.8)
        beat = (t * 1.25) % 1
        for k in range(2):
            u = beat - k * 0.18
            if 0 < u < 1: ring(d, kx, ky, 90 + 160 * u, GOLD, a11 * (1 - u), 7)
        paste_center(ov, badge("전략의 심장부", (200, 40, 40)), 540, 560, back_out((t - WT(11, 4)) / 0.35), win(t, WT(11, 4), END))

    draw_compass(d, cam, 1.0)
    canvas.alpha_composite(ov)

# korea highlight strength over time
def kor_level(t):
    v = 0.0
    v = max(v, win(t, T[1] - 0.2, T[2] + 1.0))
    v = max(v, 0.6 * win(t, T[2] + 0.8, T[3]))
    v = max(v, win(t, T[3] + 0.5, T[5]))
    v = max(v, 0.55 * win(t, T[5], T[8]))
    v = max(v, win(t, T[8], END))
    return v

def render_frame(t, base, kor, korg, jpn, static):
    cam = Cam(t)
    aff = cam.affine()
    frame = base.transform((WID, HEI), Image.AFFINE, aff, resample=Image.BILINEAR, fillcolor=(9, 25, 43))
    frame = frame.convert("RGBA")
    kl = kor_level(t)
    if kl > 0.01:
        pulse = 0.85 + 0.15 * math.sin(t * 5)
        km = kor.transform((WID, HEI), Image.AFFINE, aff, resample=Image.BILINEAR, fillcolor=0)
        kg = korg.transform((WID, HEI), Image.AFFINE, aff, resample=Image.BILINEAR, fillcolor=0)
        glow = Image.new("RGBA", (WID, HEI), GOLD + (0,)); glow.putalpha(kg.point(lambda v: int(v * 0.9 * kl * pulse)))
        frame.alpha_composite(glow)
        fill = Image.new("RGBA", (WID, HEI), (255, 186, 60, 0)); fill.putalpha(km.point(lambda v: int(v * 0.72 * kl)))
        frame.alpha_composite(fill)
    jl = win(t, T[5] + 0.3, T[7] + 0.3)
    if jl > 0.01:
        jm = jpn.transform((WID, HEI), Image.AFFINE, aff, resample=Image.BILINEAR, fillcolor=0)
        fill = Image.new("RGBA", (WID, HEI), (90, 170, 255, 0)); fill.putalpha(jm.point(lambda v: int(v * 0.33 * jl)))
        frame.alpha_composite(fill)
    draw_scene(frame, t, cam)
    frame.alpha_composite(static)
    # progress bar
    d = ImageDraw.Draw(frame)
    d.rectangle((0, 0, int(WID * t / END), 10), fill=YEL + (255,))
    draw_sub(frame, t)
    return frame.convert("RGB")

def setup():
    global KEYS, SUB_PAGES
    KEYS = camera_keys()
    SUB_PAGES = [layout_sub(i) for i in range(len(SUBS))]

def worker(args):
    k, a, b, out = args
    setup()
    base, kor, korg, jpn = build_base()
    static = build_static()
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WID}x{HEI}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                          "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for f in range(a, b):
        p.stdin.write(render_frame(f / FPS, base, kor, korg, jpn, static).tobytes())
    p.stdin.close(); p.wait()
    return out

if __name__ == "__main__":
    setup()
    cmd = sys.argv[1]
    if cmd == "info":
        print("T", [round(x, 2) for x in T]); print("END", round(END, 2), NFRAMES)
    elif cmd == "base":
        build_base(); print(MW, MH)
    elif cmd == "preview":
        base, kor, korg, jpn = build_base(); static = build_static()
        for ts in sys.argv[2:]:
            render_frame(float(ts), base, kor, korg, jpn, static).resize((540, 960)).save(os.path.join(W_DIR, f"prev_{ts}.png"))
    elif cmd == "video":
        from multiprocessing import Pool
        n = 4
        cuts = [NFRAMES * k // n for k in range(n + 1)]
        jobs = [(k, cuts[k], cuts[k + 1], os.path.join(W_DIR, f"part{k}.mp4")) for k in range(n)]
        with Pool(n) as pool:
            parts = pool.map(worker, jobs)
        with open(os.path.join(W_DIR, "parts.txt"), "w") as f:
            for p in parts: f.write(f"file '{p}'\n")
        print("done")
