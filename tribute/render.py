"""60 s cinematic birthday tribute for Ms. Rachel Calabio.
Usage: python3 render.py [--preview T1,T2,...]   (preview writes PNG stills instead of the video)
Inputs: photos/p01..p13.jpg, fonts/, music.mp3 (optional, else music_generated.wav from music.py)."""
import math, os, subprocess, sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H, FPS, DUR = 1920, 1080, 30, 60
HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda *a: os.path.join(HERE, *a)
F32 = np.float32


def ss(x):
    x = min(max(float(x), 0.0), 1.0)
    return x * x * (3 - 2 * x)


def arr(img):
    return np.asarray(img, F32) / 255.0


def img(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def gauss(w, h, sx, sy, cx=None, cy=None):
    y, x = np.mgrid[0:h, 0:w].astype(F32)
    cx = w / 2 if cx is None else cx
    cy = h / 2 if cy is None else cy
    return np.exp(-(((x - cx) / sx) ** 2 + ((y - cy) / sy) ** 2) / 2)


def radial_bg(w, h, cx, cy, r, inner, outer, p=1.3):
    y, x = np.mgrid[0:h, 0:w].astype(F32)
    k = np.clip(np.sqrt((x - cx) ** 2 + (y - cy) ** 2) / r, 0, 1)[..., None] ** p
    return np.array(inner, F32) / 255 * (1 - k) + np.array(outer, F32) / 255 * k


def add_sprite(fr, spr, cx, cy, k):
    """Additive blend of float sprite (h,w,3) centered at (cx,cy)."""
    h, w = spr.shape[:2]
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + w, fr.shape[1]), min(y0 + h, fr.shape[0])
    if xa >= xb or ya >= yb:
        return
    fr[ya:yb, xa:xb] += spr[ya - y0:yb - y0, xa - x0:xb - x0] * k


def over(fr, rgba, x0, y0, k=1.0):
    """Alpha-over of float RGBA (h,w,4) at top-left (x0,y0)."""
    h, w = rgba.shape[:2]
    x0, y0 = int(round(x0)), int(round(y0))
    xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + w, fr.shape[1]), min(y0 + h, fr.shape[0])
    if xa >= xb or ya >= yb:
        return
    s = rgba[ya - y0:yb - y0, xa - x0:xb - x0]
    a = s[..., 3:4] * k
    fr[ya:yb, xa:xb] = fr[ya:yb, xa:xb] * (1 - a) + s[..., :3] * a


# ---------------------------------------------------------------- flowers, candles, cake
BLUSH = ((240, 206, 200), (218, 158, 158), (176, 112, 112))
IVORY = ((250, 244, 233), (234, 214, 186), (196, 160, 118))
CHAMP = ((244, 226, 196), (220, 186, 138), (170, 128, 80))
PALS = [BLUSH, IVORY, CHAMP, BLUSH]


def flower(R, pal, seed, petals0=8, layers=6):
    r = np.random.default_rng(seed)
    S = int(R * 2.4)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = S / 2
    outer, inner, core = pal
    for Li in range(layers):
        f = Li / (layers - 1)
        rad = R * (1 - 0.75 * f)
        n = max(4, petals0 - Li // 2)
        col = [outer[i] * (1 - f) + inner[i] * f for i in range(3)]
        off = r.uniform(0, 6.28)
        for p in range(n):
            a = off + p * 2 * math.pi / n + r.uniform(-0.18, 0.18)
            pw = rad * math.sin(math.pi / n) * 1.45
            half = []
            for u in np.linspace(0, 1, 28):
                half.append((rad * (0.1 + 0.9 * u), pw * math.sin(math.pi * (0.08 + 0.92 * u)) ** 0.55))
            poly = half + [(x, -y) for x, y in half[::-1]]
            ca, sa = math.cos(a), math.sin(a)
            pts = [(c + x * ca - y * sa, c + x * sa + y * ca) for x, y in poly]
            sh = r.uniform(0.9, 1.04)
            cc = tuple(min(255, int(v * sh)) for v in col)
            d.polygon(pts, fill=cc + (255,), outline=tuple(int(v * 0.86) for v in cc) + (255,))
    d.ellipse([c - R * 0.1, c - R * 0.1, c + R * 0.1, c + R * 0.1], fill=tuple(core) + (255,))
    a = arr(im.filter(ImageFilter.GaussianBlur(R * 0.01 + 0.7)))
    dist = np.clip(np.sqrt(((np.mgrid[0:S, 0:S][1] - c) ** 2 + (np.mgrid[0:S, 0:S][0] - c) ** 2)) / R, 0, 1)
    a[..., :3] *= (0.78 + 0.25 * dist)[..., None]  # depth: darker toward the heart
    return a


def leaf(L, seed):
    r = np.random.default_rng(seed)
    S = int(L * 1.1)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    half = [(L * u, L * 0.22 * math.sin(math.pi * u) ** 0.8) for u in np.linspace(0, 1, 24)]
    poly = half + [(x, -y) for x, y in half[::-1]]
    col = tuple(int(v * r.uniform(0.9, 1.05)) for v in (156, 164, 136))
    d.polygon([(x + S * 0.05, y + S / 2) for x, y in poly], fill=col + (235,))
    d.line([(S * 0.05, S / 2), (S * 0.05 + L, S / 2)], fill=(200, 200, 175, 160), width=2)
    return im.filter(ImageFilter.GaussianBlur(0.8))


def cluster(w, h, specs, seed, blur=0.0):
    """specs: (x, y, R, palette_index). Leaves behind, flowers front."""
    r = np.random.default_rng(seed)
    cv = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for x, y, R, _ in specs:
        for _ in range(3):
            lf = leaf(int(R * r.uniform(1.4, 2.0)), int(r.integers(1e6))).rotate(r.uniform(0, 360), expand=True, resample=Image.BICUBIC)
            cv.alpha_composite(lf, (int(x - lf.width / 2), int(y - lf.height / 2)))
    for x, y, R, pi in specs:
        fl = img4(flower(R, PALS[pi], int(r.integers(1e6))))
        cv.alpha_composite(fl, (int(x - fl.width / 2), int(y - fl.height / 2)))
    if blur:
        cv = cv.filter(ImageFilter.GaussianBlur(blur))
    return arr(cv)


def img4(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


def cylinder(cv, cx, top, w, h, color, eh, band=None, shine=0.0):
    """Draw a shaded cylinder into float RGBA canvas cv (y down). Returns nothing."""
    Hc, Wc = cv.shape[:2]
    y, x = np.mgrid[0:Hc, 0:Wc].astype(F32)
    u = (x - cx) / (w / 2)
    inside = np.abs(u) <= 1
    curve = eh * np.sqrt(np.clip(1 - u * u, 0, 1))
    shade = 0.74 + 0.26 * np.sqrt(np.clip(1 - (u + 0.25) ** 2, 0, 1))
    col = np.array(color, F32) / 255
    body = inside & (y >= top) & (y <= top + h + curve)
    rgb = col * shade[..., None] + shine * np.exp(-((u + 0.4) / 0.1) ** 2)[..., None]
    if band:
        b0, b1, bc = band
        yy = y - curve
        inb = (yy >= top + h - b1) & (yy <= top + h - b0)
        gold = np.array(bc, F32) / 255 * (shade ** 1.6)[..., None] + 0.45 * np.exp(-((u + 0.38) / 0.1) ** 2)[..., None]
        rgb = np.where(inb[..., None], gold, rgb)
    cap = inside & (np.abs(y - top) <= curve)
    rgb = np.where(cap[..., None], np.minimum(col * 1.06 + 0.02, 1) * (0.92 + 0.08 * (1 - np.abs(u)))[..., None], rgb)
    m = body | cap
    cv[m, :3] = rgb[m]
    cv[m, 3] = 1.0


def candle_scene_layer(cw, ch, positions):
    """Pillar candles in ivory; returns RGBA and flame points."""
    cv = np.zeros((ch, cw, 4), F32)
    flames = []
    for cx, base, w, h in positions:
        cylinder(cv, cx, base - h, w, h, (246, 236, 220), w * 0.13, shine=0.06)
        # warm translucency near the top
        cv[int(base - h):int(base - h + h * 0.3), int(cx - w / 2):int(cx + w / 2), :3] *= 1.0
        flames.append((cx, base - h - w * 0.13 - 30))
        # wick
        cv[int(base - h - 16):int(base - h), int(cx - 1):int(cx + 2)] = (0.15, 0.1, 0.07, 1)
    glow = np.zeros_like(cv)
    for cx, base, w, h in positions:  # inner glow under flame
        g = gauss(cw, ch, w * 0.45, w * 0.5, cx, base - h + w * 0.25)
        cv[..., :3] += (g[..., None] * np.array([0.35, 0.22, 0.08], F32)) * cv[..., 3:4]
    return np.clip(cv, 0, 1), flames


def make_cake():
    S = 2  # supersample
    w, h = 760 * S, 600 * S
    cv = np.zeros((h, w, 4), F32)
    cx = w / 2
    gold = (226, 186, 112)
    # stand
    cylinder(cv, cx, 548 * S, 160 * S, 40 * S, gold, 10 * S, shine=0.4)
    cylinder(cv, cx, 530 * S, 640 * S, 16 * S, gold, 30 * S, shine=0.45)
    tiers = [(560, 160, 370), (430, 140, 230), (300, 120, 110)]  # width, height, top y
    for tw, th, ty in tiers:
        cylinder(cv, cx, ty * S, tw * S, th * S, (250, 244, 232), tw * 0.075 * S, band=(0, 16 * S, gold), shine=0.05)
    im = img4(cv)
    d = ImageDraw.Draw(im)
    for tw, th, ty in tiers:  # pearl strings above each gold band
        eh = tw * 0.075
        for i in range(-18, 19):
            u = i / 19
            px = cx + u * tw / 2 * S * 0.97
            py = (ty + th - 16 - 7 + eh * math.sqrt(max(0, 1 - u * u))) * S
            rr = 4.5 * S
            d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=(236, 226, 210, 255))
            d.ellipse([px - rr * 0.5, py - rr * 0.6, px, py - rr * 0.1], fill=(255, 255, 250, 255))
    # cascading blush roses
    r = np.random.default_rng(11)
    for x, y, R, pi in [(-170, 360, 44, 0), (-120, 392, 34, 1), (-200, 400, 30, 2), (110, 235, 38, 0),
                        (150, 262, 28, 1), (-60, 110, 34, 0), (-20, 98, 26, 1), (170, 510, 40, 0),
                        (215, 520, 30, 2), (-240, 520, 32, 1)]:
        for _ in range(2):
            lf = leaf(int(R * 1.6 * S), int(r.integers(1e6))).rotate(r.uniform(0, 360), expand=True, resample=Image.BICUBIC)
            im.alpha_composite(lf, (int(cx + x * S - lf.width / 2), int(y * S - lf.height / 2)))
        fl = img4(flower(R * S, PALS[pi], int(r.integers(1e6))))
        im.alpha_composite(fl, (int(cx + x * S - fl.width / 2), int(y * S - fl.height / 2)))
    # three tapers on top
    cv = arr(im)
    flames = []
    for dx, th in [(-60, 90), (0, 115), (60, 90)]:
        top = 110 * S - th * S + 8 * S
        cylinder(cv, cx + dx * S, top, 16 * S, th * S, (244, 226, 196), 2 * S, shine=0.12)
        flames.append((cx / S + dx, top / S - 22))
    out = arr(img4(cv).resize((w // S, h // S), Image.LANCZOS))
    return out, flames


def flame_sprite():
    w, h = 120, 160
    core = gauss(w, h, 4.5, 12, w / 2, h / 2 + 6)
    mid = gauss(w, h, 8, 22, w / 2, h / 2)
    halo = gauss(w, h, 34, 40, w / 2, h / 2 + 10)
    return (core[..., None] * np.array([1.0, 0.97, 0.85], F32) + mid[..., None] * np.array([1.0, 0.62, 0.2], F32) * 0.8
            + halo[..., None] * np.array([1.0, 0.6, 0.25], F32) * 0.22)


def glow_sprite(r, col):
    s = int(r * 3)
    return gauss(s, s, r / 2, r / 2)[..., None] * np.array(col, F32)


def bokeh_sprite(r, col, soft):
    s = int(r * 2 + 6)
    y, x = np.mgrid[0:s, 0:s].astype(F32)
    d = np.sqrt((x - s / 2) ** 2 + (y - s / 2) ** 2) / r
    edge = np.clip((1 - d) / max(soft, 0.04), 0, 1)
    disc = edge * (0.75 + 0.3 * np.clip(d, 0, 1) ** 4)
    return disc[..., None] * np.array(col, F32)


# ---------------------------------------------------------------- photos
def cover(im, w, h):
    ar = im.width / im.height
    if ar > w / h:
        nw = int(im.height * w / h)
        im = im.crop(((im.width - nw) // 2, 0, (im.width - nw) // 2 + nw, im.height))
    else:
        nh = int(im.width * h / w)
        im = im.crop((0, (im.height - nh) // 2, im.width, (im.height - nh) // 2 + nh))
    return im.resize((w, h), Image.LANCZOS)


def grade_photo(a):
    """Gentle warm film grade; keeps skin tones natural."""
    lum = a.mean(axis=2, keepdims=True)
    a = lum + (a - lum) * 0.9
    a = 0.5 + (a - 0.5) * 1.03
    a = a * np.array([1.03, 1.0, 0.94], F32) + np.array([0.018, 0.012, 0.0], F32)
    return np.clip(a * 0.97 + 0.02, 0, 1)


def prep_photo(path, scale=1.1, feather=36):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    LW, LH = int(W * scale), int(H * scale)
    ar = im.width / im.height
    bg = arr(cover(im, LW // 4, LH // 4).filter(ImageFilter.GaussianBlur(12)).resize((LW, LH), Image.BILINEAR))
    bg = bg * 0.5 * np.array([1.08, 0.98, 0.85], F32) + np.array([0.06, 0.04, 0.02], F32)
    if 1.45 <= ar <= 1.95:
        out = arr(cover(im, LW, LH))
    else:
        if ar < 1.45:
            h = LH; w = round(h * ar)
        else:
            w = LW; h = round(w / ar)
        fg = arr(im.resize((w, h), Image.LANCZOS))
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).rectangle([feather, feather if h < LH else -10, w - feather, h - feather if h < LH else h + 10], fill=255)
        m = arr(m.filter(ImageFilter.GaussianBlur(feather / 2)))[..., None]
        out = bg.copy()
        x0, y0 = (LW - w) // 2, (LH - h) // 2
        out[y0:y0 + h, x0:x0 + w] = out[y0:y0 + h, x0:x0 + w] * (1 - m) + fg * m
    return img(grade_photo(out))


def kb_view(pimg, u, z0, z1, d0, d1, out=(W, H)):
    """Ken Burns crop of a PIL layout at progress u."""
    e = min(max(u, 0.0), 1.0)  # linear drift reads as slow-motion camera
    z = z0 + (z1 - z0) * e
    LW, LH = pimg.size
    cw, ch = LW / z, LH / z
    cx = LW / 2 + (d0[0] + (d1[0] - d0[0]) * e) * LW
    cy = LH / 2 + (d0[1] + (d1[1] - d0[1]) * e) * LH
    cx = min(max(cx, cw / 2), LW - cw / 2)
    cy = min(max(cy, ch / 2), LH - ch / 2)
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    return arr(pimg.resize(out, Image.BILINEAR, box=box)), box


# ---------------------------------------------------------------- text
FONTS = {
    "serif": (P("fonts", "Cormorant.ttf"), 500),
    "italic": (P("fonts", "CormorantItalic.ttf"), 500),
    "script": (P("fonts", "GreatVibes-Regular.ttf"), None),
    "caps": (P("fonts", "Cinzel.ttf"), 600),
}


def font(kind, size):
    path, wg = FONTS[kind]
    f = ImageFont.truetype(path, size)
    if wg:
        f.set_variation_by_axes([wg])
    return f


GOLD_TOP, GOLD_MID, GOLD_BOT = (255, 246, 222), (236, 206, 146), (250, 230, 188)


def text_layer(s, kind, size, tracking=0, mask=None, gold=True, color=None):
    pad = 50
    if mask is None:
        f = font(kind, size)
        if tracking:
            widths = [f.getlength(ch) + tracking for ch in s]
            tw = int(sum(widths) - tracking)
        else:
            tw = int(f.getlength(s))
        asc, desc = f.getmetrics()
        th = asc + desc
        m = Image.new("L", (tw + 2 * pad, th + 2 * pad), 0)
        d = ImageDraw.Draw(m)
        if tracking:
            x = pad
            for ch, wd in zip(s, widths):
                d.text((x, pad), ch, font=f, fill=255)
                x += wd
        else:
            d.text((pad, pad), s, font=f, fill=255)
    else:
        m = mask
    A = arr(m)[..., None]
    h, w = A.shape[:2]
    yy = np.linspace(0, 1, h, dtype=F32)[:, None, None]
    if gold:
        top, mid, bot = (np.array(c, F32) / 255 for c in (GOLD_TOP, GOLD_MID, GOLD_BOT))
        C = np.where(yy < 0.55, top + (mid - top) * (yy / 0.55), mid + (bot - mid) * ((yy - 0.55) / 0.45))
        C = np.broadcast_to(C, (h, w, 3)).astype(F32)
    else:
        C = np.broadcast_to(np.array(color, F32) / 255, (h, w, 3)).astype(F32)
    G = arr(m.filter(ImageFilter.GaussianBlur(size * 0.28)))[..., None]
    S = np.clip(arr(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(size * 0.16)))[..., None] * 1.6, 0, 1)
    return {"C": C, "A": A, "G": G, "S": S, "w": w, "h": h}


def ornament_mask(width=420):
    S = 3
    m = Image.new("L", (width * S + 100, 60 * S), 0)
    d = ImageDraw.Draw(m)
    cy = 30 * S
    cx = m.width / 2
    d.line([(50, cy), (cx - 26 * S, cy)], fill=255, width=2 * S)
    d.line([(cx + 26 * S, cy), (m.width - 50, cy)], fill=255, width=2 * S)
    d.polygon([(cx, cy - 11 * S), (cx + 11 * S, cy), (cx, cy + 11 * S), (cx - 11 * S, cy)], fill=255)
    for sx in (-1, 1):
        d.ellipse([cx + sx * 19 * S - 3 * S, cy - 3 * S, cx + sx * 19 * S + 3 * S, cy + 3 * S], fill=255)
    return m.resize((m.width // S, m.height // S), Image.LANCZOS)


def put_text(fr, T, cx, cy, t0, t1, now, wipe=1.7, rise=16, glow=0.5, shadow=0.8):
    if now < t0 or now > t1:
        return
    p = (now - t0) / wipe
    fo = ss((t1 - now) / 0.8)
    w, h = T["w"], T["h"]
    fe = 220.0
    xs = np.arange(w, dtype=F32)
    a = np.clip((p * (w + fe) - xs) / fe, 0, 1)
    a = (a * a * (3 - 2 * a))[None, :, None] * fo
    dy = rise * (1 - ss(p))
    x0, y0 = int(cx - w / 2), int(cy - h / 2 + dy)
    xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + w, W), min(y0 + h, H)
    sl = (slice(ya - y0, yb - y0), slice(xa - x0, xb - x0))
    reg = fr[ya:yb, xa:xb]
    aa = a[:, sl[1]]
    reg *= 1 - T["S"][sl] * aa * shadow
    reg += T["G"][sl] * aa * np.array([1.0, 0.78, 0.45], F32) * glow
    A = T["A"][sl] * aa
    reg[:] = reg * (1 - A) + T["C"][sl] * A


# ---------------------------------------------------------------- assets (built once, shared by forked workers)
class A:
    pass


def build_assets():
    r = np.random.default_rng(2026)
    # photos
    A.photo = {i: prep_photo(P("photos", f"p{i:02d}.jpg")) for i in range(1, 14) if i != 2}
    # opening: candles + flowers on a warm dark set
    OS = 1.08
    OW, OH = int(W * OS), int(H * OS)
    bg = radial_bg(OW, OH, OW * 0.5, OH * 0.82, OW * 0.75, (104, 70, 42), (9, 6, 4))
    cand = [(OW * 0.38, OH * 0.95, 70, 200), (OW * 0.44, OH * 0.93, 80, 290), (OW * 0.5, OH * 0.95, 88, 350),
            (OW * 0.56, OH * 0.93, 80, 270), (OW * 0.62, OH * 0.95, 70, 185)]
    cl, flames = candle_scene_layer(OW, OH, cand)
    over(bg, cl, 0, 0)
    bl = cluster(760, 560, [(250, 330, 120, 0), (430, 380, 95, 1), (130, 450, 90, 2), (560, 470, 80, 0), (330, 500, 70, 3)], 1, blur=1.2)
    br = cluster(760, 560, [(500, 330, 120, 1), (320, 390, 100, 0), (640, 450, 85, 3), (190, 470, 75, 2), (420, 510, 70, 1)], 2, blur=1.2)
    tl = cluster(600, 440, [(150, 120, 95, 0), (300, 90, 70, 1), (90, 260, 70, 2)], 3, blur=9)
    tr = cluster(600, 440, [(450, 120, 95, 1), (300, 90, 70, 0), (510, 260, 70, 2)], 4, blur=9)
    over(bg, tl, -60, -90, 0.6)
    over(bg, tr, OW - 540, -90, 0.6)
    over(bg, bl, -120, OH - 470)
    over(bg, br, OW - 640, OH - 470)
    A.open_img, A.open_flames = img(bg), flames
    # reveal: cake on a luminous champagne set
    RS = 1.06
    RW, RH = int(W * RS), int(H * RS)
    bg = radial_bg(RW, RH, RW * 0.5, RH * 0.62, RW * 0.7, (132, 94, 56), (16, 10, 6), p=1.1)
    cake, cfl = make_cake()
    ch, cw = cake.shape[:2]
    ox, oy = RW / 2 - cw / 2, RH - ch - 10
    over(bg, cake, ox, oy)
    over(bg, cluster(760, 560, [(250, 330, 110, 0), (430, 400, 90, 1), (130, 450, 85, 2), (560, 480, 75, 0)], 5, blur=2.5), -80, RH - 480)
    over(bg, cluster(760, 560, [(500, 330, 110, 1), (320, 400, 90, 0), (640, 450, 85, 3), (190, 480, 75, 2)], 6, blur=2.5), RW - 680, RH - 480)
    A.rev_img, A.rev_flames = img(bg), [(ox + x, oy + y) for x, y in cfl]
    # final portrait set
    FS = 1.05
    FW, FH = int(W * FS), int(H * FS)
    src = ImageOps.exif_transpose(Image.open(P("photos", "p02.jpg"))).convert("RGB")
    bg = arr(cover(src, FW // 6, FH // 6).filter(ImageFilter.GaussianBlur(10)).resize((FW, FH), Image.BILINEAR))
    bg = bg * 0.33 * np.array([1.1, 0.95, 0.8], F32) + np.array([0.07, 0.045, 0.02], F32)
    pcx, pcy, ps = FW * 0.31, FH * 0.5, int(FH * 0.84)
    halo = gauss(FW, FH, ps * 0.55, ps * 0.55, pcx, pcy)[..., None]
    bg += halo * np.array([0.42, 0.3, 0.14], F32)
    por = arr(cover(src, ps, ps))
    por = grade_photo(por)
    m = Image.new("L", (ps, ps), 0)
    ImageDraw.Draw(m).rounded_rectangle([18, 18, ps - 18, ps - 18], radius=30, fill=255)
    m = arr(m.filter(ImageFilter.GaussianBlur(10)))[..., None]
    x0, y0 = int(pcx - ps / 2), int(pcy - ps / 2)
    fr = Image.new("L", (FW, FH), 0)  # thin champagne frame line
    ImageDraw.Draw(fr).rounded_rectangle([x0 - 16, y0 - 16, x0 + ps + 16, y0 + ps + 16], radius=40, outline=255, width=3)
    fr = arr(fr.filter(ImageFilter.GaussianBlur(0.8)))[..., None]
    bg = bg * (1 - fr) + np.array([0.92, 0.8, 0.56], F32) * fr
    bg[y0:y0 + ps, x0:x0 + ps] = bg[y0:y0 + ps, x0:x0 + ps] * (1 - m) + por * m
    A.final_img = img(np.clip(bg, 0, 1))
    # tribute flower frames (corners)
    A.fl_tl = cluster(520, 380, [(130, 110, 90, 0), (270, 80, 65, 1), (80, 240, 65, 2), (220, 200, 55, 3)], 7, blur=1.5)
    A.fl_tr = cluster(520, 380, [(390, 110, 90, 1), (250, 80, 65, 0), (440, 240, 65, 2), (300, 200, 55, 0)], 8, blur=1.5)
    A.fl_bl = cluster(420, 320, [(90, 230, 75, 1), (210, 270, 55, 0)], 9, blur=3)
    A.fl_br = cluster(420, 320, [(330, 230, 75, 0), (210, 270, 55, 2)], 10, blur=3)
    # sprites
    A.flame = flame_sprite()
    A.cglow = glow_sprite(240, (0.55, 0.32, 0.12))
    golds = [(1.0, 0.86, 0.6), (1.0, 0.78, 0.48), (1.0, 0.92, 0.78), (0.98, 0.8, 0.7)]
    n = 110
    A.parts = []
    for i in range(n):
        big = r.random() < 0.3
        rad = r.uniform(14, 46) if big else r.uniform(2, 6)
        A.parts.append(dict(
            spr=bokeh_sprite(rad, golds[i % 4], 0.5 if big else 0.9),
            x=r.uniform(0, W), y=r.uniform(0, H + 200), vy=r.uniform(12, 30) if big else r.uniform(25, 70),
            sw=r.uniform(10, 40), fw=r.uniform(0.1, 0.4), ph=r.uniform(0, 6.28), k=r.uniform(0.08, 0.2) if big else r.uniform(0.35, 0.9),
            tw=r.uniform(0.5, 2.0)))
    A.conf = [dict(x=r.uniform(-50, W + 50), y0=r.uniform(-1.3 * H, -20), v=r.uniform(170, 330), sw=r.uniform(20, 70),
                   fw=r.uniform(0.6, 1.6), ph=r.uniform(0, 6.28), spin=r.uniform(2, 7), rot=r.uniform(-2, 2),
                   w=r.uniform(10, 20), h=r.uniform(5, 9), col=[(255, 226, 160), (232, 192, 110), (252, 242, 218), (214, 172, 92), (244, 210, 180)][int(r.integers(5))])
              for _ in range(300)]
    A.petals = [dict(x=r.uniform(0, W), y0=r.uniform(-H, H), v=r.uniform(45, 90), sw=r.uniform(30, 80), fw=r.uniform(0.3, 0.8),
                     ph=r.uniform(0, 6.28), spin=r.uniform(0.6, 2), rot=r.uniform(-1, 1), w=r.uniform(16, 26), h=r.uniform(10, 15),
                     col=[(240, 204, 198), (246, 226, 214), (228, 178, 170)][int(r.integers(3))]) for _ in range(34)]
    # post
    y, x = np.mgrid[0:H, 0:W].astype(F32)
    v = np.sqrt(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.68)) ** 2)
    A.vign = (1 - 0.42 * np.clip(v - 0.45, 0, 1) ** 1.6)[..., None].astype(F32)
    A.scrim = (1 - 0.62 * np.clip((y - H * 0.58) / (H * 0.4), 0, 1) ** 1.3)[..., None].astype(F32)
    A.grain = [r.normal(0, 1, (H, W)).astype(F32)[..., None] for _ in range(6)]
    # text
    A.t1 = [text_layer("Some people make life more beautiful", "italic", 70), text_layer("just by being in it...", "italic", 70)]
    A.t2 = text_layer("Today, we celebrate a wonderful woman...", "script", 96)
    A.t3 = [text_layer("Your kindness, grace, and beautiful spirit", "italic", 62), text_layer("make every moment special.", "italic", 62)]
    A.t4 = [text_layer("May your life continue to bloom with love, happiness,", "italic", 56),
            text_layer("good health, and countless blessings.", "italic", 56)]
    A.t5a = text_layer("HAPPY BIRTHDAY", "caps", 132, tracking=8)
    A.t5o = text_layer("", "caps", 40, mask=ornament_mask(460))
    A.t5b = text_layer("MS. RACHEL CALABIO", "caps", 66, tracking=14)
    A.t6 = [text_layer(s, "italic", 62) for s in ("May every chapter", "of your life be more", "beautiful than the last.")]
    A.t7 = [text_layer(s, "script", 88) for s in ("With love and", "warmest wishes!")]


# ---------------------------------------------------------------- scenes
def flicker(t, i):
    return 0.85 + 0.1 * math.sin(t * 11 + i * 2.1) + 0.05 * math.sin(t * 23.7 + i)


def draw_flames(fr, flames, box, sw, t, k=1.0, scale=1.0):
    s = sw / (box[2] - box[0])
    for i, (fx, fy) in enumerate(flames):
        X, Y = (fx - box[0]) * s, (fy - box[1]) * s
        f = flicker(t, i)
        add_sprite(fr, A.cglow, X, Y + 40, 0.35 * f * k)
        spr = A.flame if scale == 1.0 else A.flame_small
        add_sprite(fr, spr, X + math.sin(t * 3 + i) * 1.2, Y, f * k)


def sc_opening(t):
    u = t / 8.0
    fr, box = kb_view(A.open_img, u, 1.0, 1.07, (0, 0.01), (0, -0.01))
    k = ss((t - 0.6) / 2.6)
    fr *= k
    draw_flames(fr, A.open_flames, box, W, t, ss((t - 0.4) / 1.6))
    return fr


KB = {  # photo: (zoom from, zoom to, pan from, pan to)
    1: (1.0, 1.08, (0, -0.01), (0.01, -0.02)), 11: (1.08, 1.0, (0, -0.02), (0, 0)), 10: (1.0, 1.07, (-0.02, 0), (0.02, -0.01)),
    13: (1.0, 1.06, (0, -0.02), (0, -0.04)), 12: (1.07, 1.0, (0.02, 0), (-0.01, 0)), 6: (1.0, 1.07, (0, 0), (0, -0.02)),
    4: (1.06, 1.0, (0, 0), (0, 0)), 3: (1.0, 1.07, (0, -0.03), (0, -0.01)), 7: (1.07, 1.0, (0, 0), (0, 0)),
    8: (1.0, 1.07, (0, 0), (0, -0.02)), 9: (1.06, 1.0, (0.01, 0), (-0.01, 0)), 5: (1.0, 1.06, (0, 0), (0, -0.01)),
}


def draw_flutter(fr, items, t, t0, alpha, fade=None):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    dt = t - t0
    for c in items:
        y = c["y0"] + c["v"] * dt
        if y < -40 or y > H + 40:
            continue
        x = c["x"] + c["sw"] * math.sin(c["fw"] * dt * 2 + c["ph"])
        flip = math.cos(c["spin"] * dt + c["ph"])
        ang = c["rot"] + dt * c["spin"] * 0.4
        w2, h2 = c["w"] / 2 * max(abs(flip), 0.15), c["h"] / 2
        ca, sa = math.cos(ang), math.sin(ang)
        pts = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in ((-w2, -h2), (w2, -h2), (w2, h2), (-w2, h2))]
        b = 0.65 + 0.45 * abs(math.sin(c["spin"] * dt + c["ph"]))
        col = tuple(min(255, int(v * b)) for v in c["col"]) + (int(255 * alpha),)
        if c["h"] > 9:
            d.ellipse([x - w2 * 1.2, y - h2, x + w2 * 1.2, y + h2], fill=col)
        else:
            d.polygon(pts, fill=col)
    a = arr(ov)
    al = a[..., 3:4]
    fr[:] = fr * (1 - al) + a[..., :3] * al


def sc_photo(i, s, e, tribute=False):
    def f(t):
        u = (t - (s - 0.6)) / (e - s + 1.2)
        z0, z1, d0, d1 = KB[i]
        fr, _ = kb_view(A.photo[i], u, z0, z1, d0, d1)
        fr *= A.scrim
        if tribute:
            sway = math.sin(t * 0.6) * 6
            over(fr, A.fl_tl, -70 + sway, -90)
            over(fr, A.fl_tr, W - 450 - sway, -90)
            over(fr, A.fl_bl, -110, H - 240 + sway)
            over(fr, A.fl_br, W - 310, H - 240 - sway)
            draw_flutter(fr, A.petals, t, 30.0, 0.85)
        return fr
    return f


def sc_reveal(t):
    u = (t - 42.8) / 10.7
    fr, box = kb_view(A.rev_img, u, 1.0, 1.05, (0, 0.01), (0, 0.02))
    draw_flames(fr, A.rev_flames, box, W, t, 0.75)
    draw_flutter(fr, A.conf, t, 42.6, 1.0)
    return fr


def sc_final(t):
    u = (t - 52.5) / 7.5
    fr, _ = kb_view(A.final_img, u, 1.0, 1.04, (-0.01, 0), (-0.015, 0))
    return fr


CUTS = [0, 8, 11.333, 14.667, 18, 21, 24, 27, 30, 32.6, 35.2, 37.8, 40.4, 43, 53, 60]
SCENES = [sc_opening] + [sc_photo(i, CUTS[k + 1], CUTS[k + 2], tribute=30 <= CUTS[k + 1] < 43)
                         for k, i in enumerate([1, 11, 10, 13, 12, 6, 4, 3, 7, 8, 9, 5])] + [sc_reveal, sc_final]
XF = {8: 1.4, 43: 0.5, 53: 1.4}  # crossfade length per cut (default 1.0)


def compose(t):
    k = max(i for i, c in enumerate(CUTS[:-1]) if c <= t)
    fr = SCENES[k](t)
    # crossfade into the next scene, centered on the cut
    for j in (k, k + 1):
        if 0 < j < len(CUTS) - 1:
            b = CUTS[j]
            xf = XF.get(round(b), 1.0)
            if abs(t - b) < xf / 2:
                other = SCENES[j - 1 if j == k else j](t)
                w = ss((t - (b - xf / 2)) / xf)
                fr = other * (1 - w) + fr * w if j == k else fr * (1 - w) + other * w
    return fr


def dens(t):
    return float(np.interp(t, [0, 1.5, 7, 9, 29, 31, 42, 43, 52, 54, 60], [0.6, 1.0, 1.0, 0.4, 0.4, 0.7, 0.7, 1.2, 1.1, 0.8, 0.8]))


def frame(t):
    fr = compose(t)
    # golden particles / bokeh
    pd = dens(t)
    for i, p in enumerate(A.parts):
        if i / len(A.parts) > pd:
            continue
        y = (p["y"] - p["vy"] * t) % (H + 200) - 100
        x = p["x"] + p["sw"] * math.sin(p["fw"] * t + p["ph"])
        tw = 0.6 + 0.4 * math.sin(p["tw"] * t + p["ph"])
        add_sprite(fr, p["spr"], x, y, p["k"] * tw * ss(t / 1.2))
    # light leaks and the dip-to-light on cuts
    leak = float(np.interp(t, [0, 3, 8, 30, 31, 42, 43, 53, 60], [0, 0.15, 0.06, 0.06, 0.14, 0.14, 0.2, 0.2, 0.18]))
    for b in CUTS[1:-1]:
        leak += 0.28 * math.exp(-((t - b) / 0.35) ** 2)
    if leak > 0.01:
        lw, lh = W // 8, H // 8
        g = (gauss(lw, lh, lw * 0.28, lh * 0.9, lw * (0.1 + 0.8 * ((t * 0.045) % 1)), lh * 0.35)[..., None] * np.array([1.0, 0.62, 0.3], F32)
             + gauss(lw, lh, lw * 0.18, lh * 0.6, lw * (0.95 - 0.7 * ((t * 0.03 + 0.4) % 1)), lh * 0.7)[..., None] * np.array([1.0, 0.75, 0.55], F32) * 0.7)
        g = arr(img(g).resize((W, H), Image.BILINEAR))
        fr += g * leak
    # golden flash at the reveal
    if 42.9 <= t < 45:
        fr += math.exp(-max(t - 43.0, 0) / 0.35) * ss((t - 42.9) / 0.1) * np.array([1.0, 0.86, 0.62], F32) * 0.9
    # text
    for i, T in enumerate(A.t1):
        put_text(fr, T, W / 2, 380 + i * 92, 2.4 + i * 0.8, 7.7, t)
    put_text(fr, A.t2, W / 2, H - 150, 9.0, 17.5, t, wipe=2.2)
    for i, T in enumerate(A.t3):
        put_text(fr, T, W / 2, H - 200 + i * 80, 19.0 + i * 0.9, 29.5, t)
    for i, T in enumerate(A.t4):
        put_text(fr, T, W / 2, H - 190 + i * 74, 31.0 + i * 1.1, 42.6, t, wipe=2.0)
    put_text(fr, A.t5a, W / 2, 205, 43.5, 52.8, t, wipe=1.4, glow=0.9, rise=24)
    put_text(fr, A.t5o, W / 2, 310, 44.4, 52.8, t, wipe=1.0, glow=0.8)
    put_text(fr, A.t5b, W / 2, 392, 44.8, 52.8, t, wipe=1.6, glow=0.7)
    cx = W * 0.75
    for i, T in enumerate(A.t6):
        put_text(fr, T, cx, 300 + i * 82, 54.0 + i * 0.6, 61, t)
    for i, T in enumerate(A.t7):
        put_text(fr, T, cx, 640 + i * 100, 56.4 + i * 0.7, 61, t, glow=0.7)
    # bloom (quarter res), grade, vignette, grain, fades
    small = arr(img(fr).resize((W // 4, H // 4), Image.BILINEAR))
    hi = np.clip(small - 0.72, 0, 1)
    bl = arr(img(hi).filter(ImageFilter.GaussianBlur(10)).resize((W, H), Image.BILINEAR))
    fr += bl * np.array([0.6, 0.5, 0.38], F32)
    fr = fr / (1 + 0.18 * np.maximum(fr - 0.8, 0))  # soft highlight roll-off
    fr *= A.vign
    fr += A.grain[int(t * FPS) % 6] * 0.012
    fr *= ss(t / 0.4) * ss((60 - t) / 0.9)
    return fr


def render_frame(n):
    return (np.clip(frame(n / FPS), 0, 1) * 255 + 0.5).astype(np.uint8).tobytes()


def main():
    build_assets()
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        os.makedirs(P("preview"), exist_ok=True)
        for ts in sys.argv[2].split(","):
            img(np.clip(frame(float(ts)), 0, 1)).save(P("preview", f"t{float(ts):05.1f}.jpg"), quality=90)
        return
    music = P("music.mp3") if os.path.exists(P("music.mp3")) else P("music_generated.wav")
    out = P("Rachel_Calabio_Birthday_Tribute.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", music, "-map", "0:v", "-map", "1:a", "-af", "afade=t=in:d=0.5,afade=t=out:st=57.5:d=2.5",
           "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k",
           "-t", str(DUR), "-movflags", "+faststart", out]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for i, buf in enumerate(pool.imap(render_frame, range(FPS * DUR), chunksize=4)):
            enc.stdin.write(buf)
            if i % 150 == 0:
                print(f"frame {i}/{FPS * DUR}", flush=True)
    enc.stdin.close()
    sys.exit(enc.wait())


if __name__ == "__main__":
    main()
