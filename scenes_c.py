import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 720, 1280

def lerp(a, b, t):
    return a + (b - a) * t

def mix(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))

PALETTES = {
    'monday':    {'bg1': (10, 16, 32), 'bg2': (32, 44, 72),  'robe': (150, 160, 185), 'accent': (200, 205, 220)},
    'tuesday':   {'bg1': (28, 8, 10),  'bg2': (70, 18, 24),  'robe': (122, 28, 36),   'accent': (212, 160, 90)},
    'wednesday': {'bg1': (8, 24, 18),  'bg2': (20, 56, 42),  'robe': (36, 96, 70),    'accent': (200, 180, 110)},
    'thursday':  {'bg1': (28, 20, 6),  'bg2': (72, 52, 14),  'robe': (176, 134, 40),  'accent': (230, 200, 120)},
    'friday':    {'bg1': (22, 12, 34), 'bg2': (54, 32, 80),  'robe': (150, 120, 180), 'accent': (225, 205, 235)},
    'saturday':  {'bg1': (6, 8, 22),   'bg2': (16, 22, 56),  'robe': (36, 52, 110),   'accent': (170, 180, 215)},
    'sunday':    {'bg1': (30, 14, 6),  'bg2': (84, 40, 14),  'robe': (190, 100, 32),  'accent': (240, 190, 100)},
}
GOLD = (212, 175, 90)

def gradient_bg(c1, c2):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    for y in range(H):
        arr[y, :, :] = mix(c1, c2, y / (H - 1))
    return Image.fromarray(arr)

def make_stars(n, seed):
    rnd = random.Random(seed)
    return [(rnd.random() * W, rnd.random() * H * 0.8, rnd.random() * 6.28, rnd.uniform(0.8, 2.2)) for _ in range(n)]

def draw_stars(d, stars, t, color=(235, 225, 190)):
    for x, y, ph, r in stars:
        c = mix((20, 20, 30), color, 0.5 + 0.5 * math.sin(t * 2.0 + ph))
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)

def draw_ring(d, cx, cy, r, color, width=2):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=width)

def draw_zodiac_wheel(d, cx, cy, r, t, color, speed=0.15):
    draw_ring(d, cx, cy, r, color, 3)
    draw_ring(d, cx, cy, r * 0.82, color, 2)
    draw_ring(d, cx, cy, r * 0.45, color, 2)
    for i in range(12):
        a = t * speed + i * math.pi / 6
        x1, y1 = cx + math.cos(a) * r * 0.82, cy + math.sin(a) * r * 0.82
        x2, y2 = cx + math.cos(a) * r, cy + math.sin(a) * r
        d.line((x1, y1, x2, y2), fill=color, width=2)
        mx, my = cx + math.cos(a + math.pi / 12) * r * 0.91, cy + math.sin(a + math.pi / 12) * r * 0.91
        d.ellipse((mx - 7, my - 7, mx + 7, my + 7), outline=color, width=2)
        d.ellipse((mx - 2, my - 2, mx + 2, my + 2), fill=color)
        x3, y3 = cx + math.cos(a) * r * 0.45, cy + math.sin(a) * r * 0.45
        d.line((x3, y3, x1, y1), fill=mix((0, 0, 0), color, 0.35), width=1)

def draw_moon(d, cx, cy, r, phase, color):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)
    off = r * 2 * phase
    d.ellipse((cx - r + off, cy - r, cx + r + off, cy + r), fill=(8, 10, 22))

def draw_planet(d, cx, cy, r, color, ring=False):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)
    d.ellipse((cx - r * 0.6, cy - r * 0.7, cx - r * 0.1, cy - r * 0.2), fill=mix(color, (255, 255, 255), 0.25))
    if ring:
        d.ellipse((cx - r * 1.8, cy - r * 0.4, cx + r * 1.8, cy + r * 0.4), outline=GOLD, width=3)

def draw_mandala(d, cx, cy, r, t, color, petals=16):
    for i in range(petals):
        a = t * 0.1 + i * 2 * math.pi / petals
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
        d.ellipse((x - r * 0.28, y - r * 0.28, x + r * 0.28, y + r * 0.28), outline=color, width=1)
    draw_ring(d, cx, cy, r, color, 2)
    draw_ring(d, cx, cy, r * 0.3, color, 2)

def draw_diamond(d, cx, cy, s, color, width=2):
    d.polygon([(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)], outline=color, width=width)

def draw_border(d, color, t):
    pad = 24
    d.rectangle((pad, pad, W - pad, H - pad), outline=color, width=2)
    d.rectangle((pad + 10, pad + 10, W - pad - 10, H - pad - 10), outline=mix((0, 0, 0), color, 0.5), width=1)
    for (x, y) in [(pad, pad), (W - pad, pad), (pad, H - pad), (W - pad, H - pad)]:
        draw_diamond(d, x, y, 14 + 2 * math.sin(t * 2), color)

def draw_vignette(img):
    vig = Image.new('L', (W, H), 0)
    vd = ImageDraw.Draw(vig)
    for i in range(60):
        vd.rectangle((i * 6, i * 10, W - i * 6, H - i * 10), fill=int(255 * min(1.0, i / 30)))
    vig = vig.filter(ImageFilter.GaussianBlur(40))
    mask = vig.point(lambda v: 130 - int(v * 130 / 255))
    return Image.composite(Image.new('RGB', (W, H), (0, 0, 0)), img, mask)

def draw_astrologer(d, cx, cy, t, robe, accent, scale=1.0):
    s = scale
    skin = (196, 150, 112)
    skin_dark = (160, 118, 86)
    beard = (205, 205, 210)
    sway = math.sin(t * 1.4) * 4 * s
    nod = math.sin(t * 1.1) * 3 * s
    d.polygon([(cx - 190 * s, cy + 420 * s), (cx - 120 * s, cy + 90 * s), (cx + 120 * s, cy + 90 * s), (cx + 190 * s, cy + 420 * s)], fill=robe)
    d.polygon([(cx - 40 * s, cy + 90 * s), (cx, cy + 190 * s), (cx + 40 * s, cy + 90 * s)], fill=mix(robe, (0, 0, 0), 0.45))
    d.line((cx - 120 * s, cy + 100 * s, cx + 120 * s, cy + 100 * s), fill=accent, width=4)
    d.rectangle((cx - 28 * s, cy + 50 * s, cx + 28 * s, cy + 100 * s), fill=skin_dark)
    for side in (-1, 1):
        ph = 0 if side < 0 else 1.7
        lift = (math.sin(t * 1.8 + ph) * 0.5 + 0.5) * 40 * s
        sx, sy = cx + side * 115 * s, cy + 130 * s
        hx, hy = cx + side * (170 * s + 20 * math.sin(t * 1.5 + ph) * s), cy + 290 * s - lift
        d.line((sx, sy, hx, hy), fill=mix(robe, (0, 0, 0), 0.25), width=int(46 * s))
        d.ellipse((hx - 24 * s, hy - 24 * s, hx + 24 * s, hy + 24 * s), fill=skin)
    hx0, hy0 = cx + sway * 0.4, cy - 60 * s + nod
    d.ellipse((hx0 - 80 * s, hy0 - 100 * s, hx0 + 80 * s, hy0 + 100 * s), fill=skin)
    d.ellipse((hx0 - 92 * s, hy0 - 15 * s, hx0 - 68 * s, hy0 + 35 * s), fill=skin_dark)
    d.ellipse((hx0 + 68 * s, hy0 - 15 * s, hx0 + 92 * s, hy0 + 35 * s), fill=skin_dark)
    d.arc((hx0 - 82 * s, hy0 - 40 * s, hx0 - 50 * s, hy0 + 30 * s), 90, 270, fill=beard, width=int(8 * s))
    d.arc((hx0 + 50 * s, hy0 - 40 * s, hx0 + 82 * s, hy0 + 30 * s), 270, 90, fill=beard, width=int(8 * s))
    d.ellipse((hx0 - 30 * s, hy0 - 92 * s, hx0 + 10 * s, hy0 - 68 * s), fill=mix(skin, (255, 235, 210), 0.35))
    d.line((hx0 - 55 * s, hy0 - 38 * s, hx0 - 18 * s, hy0 - 42 * s), fill=beard, width=int(6 * s))
    d.line((hx0 + 18 * s, hy0 - 42 * s, hx0 + 55 * s, hy0 - 38 * s), fill=beard, width=int(6 * s))
    blinking = (t % 4.0) > 3.85
    for ex in (-36 * s, 36 * s):
        ecx, ecy = hx0 + ex, hy0 - 15 * s
        if blinking:
            d.line((ecx - 12 * s, ecy, ecx + 12 * s, ecy), fill=(40, 28, 20), width=int(3 * s))
        else:
            d.ellipse((ecx - 12 * s, ecy - 8 * s, ecx + 12 * s, ecy + 8 * s), fill=(240, 235, 225))
            d.ellipse((ecx - 5 * s, ecy - 5 * s, ecx + 5 * s, ecy + 5 * s), fill=(40, 28, 20))
        d.ellipse((ecx - 24 * s, ecy - 20 * s, ecx + 24 * s, ecy + 20 * s), outline=GOLD, width=int(4 * s))
    d.line((hx0 - 12 * s, hy0 - 15 * s, hx0 + 12 * s, hy0 - 15 * s), fill=GOLD, width=int(4 * s))
    d.line((hx0 - 60 * s, hy0 - 15 * s, hx0 - 80 * s, hy0 - 8 * s), fill=GOLD, width=int(3 * s))
    d.line((hx0 + 60 * s, hy0 - 15 * s, hx0 + 80 * s, hy0 - 8 * s), fill=GOLD, width=int(3 * s))
    d.polygon([(hx0, hy0 - 10 * s), (hx0 - 12 * s, hy0 + 25 * s), (hx0 + 12 * s, hy0 + 25 * s)], fill=skin_dark)
    d.pieslice((hx0 - 78 * s, hy0 - 10 * s, hx0 + 78 * s, hy0 + 150 * s), 0, 180, fill=beard)
    d.ellipse((hx0 - 48 * s, hy0 + 28 * s, hx0 - 2 * s, hy0 + 52 * s), fill=beard)
    d.ellipse((hx0 + 2 * s, hy0 + 28 * s, hx0 + 48 * s, hy0 + 52 * s), fill=beard)
    talk = abs(math.sin(t * 9.0)) * (0.5 + 0.5 * math.sin(t * 2.3))
    d.ellipse((hx0 - 20 * s, hy0 + 55 * s, hx0 + 20 * s, hy0 + 55 * s + (4 + 16 * talk) * s), fill=(70, 20, 24))
    d.ellipse((hx0 - 5 * s, hy0 - 62 * s, hx0 + 5 * s, hy0 - 52 * s), fill=(150, 30, 30))

def build_scene(day):
    pal = PALETTES[day]
    stars = make_stars(110, len(day) * 37)
    base_bg = gradient_bg(pal['bg1'], pal['bg2'])
    acc = pal['accent']

    def scene(t, p, total):
        img = base_bg.copy()
        d = ImageDraw.Draw(img)
        draw_stars(d, stars, t)
        cx, cy = W * 0.5, H * 0.33

        if day == 'monday':
            draw_moon(d, cx, H * 0.34, 150, 0.35 + 0.25 * math.sin(t * 0.3), (225, 228, 238))
            for i in range(3):
                draw_ring(d, cx, H * 0.34, 190 + i * 30 + 6 * math.sin(t + i), mix(pal['bg2'], acc, 0.5), 1)
        elif day == 'tuesday':
            draw_planet(d, cx, cy, 120, (150, 40, 40))
            for i in range(14):
                a = t * 0.5 + i * 0.45
                r = 190 + 15 * math.sin(t + i)
                x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
                d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(220, 120, 60))
            draw_diamond(d, cx, cy, 230, mix(pal['bg2'], acc, 0.6), 2)
        elif day == 'wednesday':
            draw_zodiac_wheel(d, cx, cy, 230, t, mix(pal['bg2'], acc, 0.7), 0.1)
            draw_planet(d, cx, cy, 70, (40, 110, 80))
        elif day == 'thursday':
            draw_planet(d, cx, cy, 130, (190, 140, 60))
            for k in range(4):
                a = t * (0.6 + k * 0.15) + k * 1.6
                x = cx + math.cos(a) * (200 + k * 18)
                y = cy + math.sin(a) * (80 + k * 10)
                d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(230, 200, 130))
            draw_mandala(d, cx, cy, 250, t, mix(pal['bg2'], acc, 0.5))
        elif day == 'friday':
            draw_mandala(d, cx, cy, 210, t, mix(pal['bg2'], acc, 0.7), 12)
            draw_planet(d, cx, cy, 75, (225, 205, 235))
            draw_diamond(d, cx, cy, 110 + 10 * math.sin(t), acc, 2)
        elif day == 'saturday':
            draw_planet(d, cx, cy, 120, (46, 62, 130), ring=True)
            for k in range(5):
                r = 170 + k * 22
                draw_ring(d, cx, cy, r, mix(pal['bg2'], acc, 0.4), 1)
                a = t * (0.4 + k * 0.1) + k
                x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
                d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=acc)
        else:
            r = 120 + 5 * math.sin(t * 1.5)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(200, 110, 36))
            for i in range(24):
                a = t * 0.2 + i * math.pi / 12
                r2 = r + 60 + 15 * math.sin(t * 2 + i)
                d.line((cx + math.cos(a) * (r + 15), cy + math.sin(a) * (r + 15),
                        cx + math.cos(a) * r2, cy + math.sin(a) * r2), fill=(210, 150, 70), width=3)

        draw_zodiac_wheel(d, cx, H * 0.74, 300, t, mix(pal['bg2'], acc, 0.35), 0.06)
        draw_astrologer(d, cx, H * 0.66, t, pal['robe'], acc, 1.0)
        draw_border(d, GOLD, t)
        return draw_vignette(img)

    return scene

DAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
SCENES = {d: build_scene(d) for d in DAYS}

KEYWORDS = {
    'monday':    ['සඳුදා', 'සඳු'],
    'tuesday':   ['අඟහරුවාදා', 'අඟහරු'],
    'wednesday': ['බදාදා', 'බුධ'],
    'thursday':  ['බ්‍රහස්පතින්දා', 'ගුරු'],
    'friday':    ['සිකුරාදා', 'සිකුරු'],
    'saturday':  ['සෙනසුරාදා', 'සෙනසුරු'],
    'sunday':    ['ඉරිදා', 'රවි'],
}
