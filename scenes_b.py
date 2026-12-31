import math, random
from PIL import Image, ImageDraw
from scenes_core import *

def dot(d, x, y, r, c):
    d.ellipse((x - r, y - r, x + r, y + r), fill=c)

def scene_night(t, p, total):
    img = gradient((8, 10, 40), (50, 45, 100))
    glow_circle(img, 540, int(420 - 100 * p), 60, (245, 240, 200))
    d = ImageDraw.Draw(img)
    rng = random.Random(5)
    for i in range(90):
        x, y = rng.randint(0, W), rng.randint(0, 700)
        dot(d, x, y, 2 + math.sin(t * 2 + i), (255, 255, 230))
    s = (t % 5) / 0.8
    if s < 1:
        x, y = 80 + 450 * s, 300 + 200 * s
        d.line((x - 70, y - 31, x, y), fill=(255, 255, 255), width=4)
    draw_hill(d, 930, 40, 0.012, (20, 30, 60))
    draw_hill(d, 1030, 30, 0.017, (10, 18, 38))
    return img

def scene_home(t, p, total):
    img = gradient((120, 190, 250), (255, 225, 185))
    glow_circle(img, 130, 340, 60, (255, 225, 130))
    d = ImageDraw.Draw(img)
    draw_clouds(d, t, (255, 255, 255))
    d.rectangle((0, 940, W, H), fill=(95, 170, 90))
    d.rectangle((300, 700, 640, 960), fill=(245, 215, 165))
    d.polygon([(270, 710), (470, 540), (670, 710)], fill=(180, 70, 55))
    d.rectangle((440, 830, 510, 960), fill=(120, 75, 45))
    for x in (335, 545):
        d.rectangle((x, 760, x + 65, 825), fill=(255, 235, 120))
    for k in range(4):
        a = (t * 0.25 + k / 4) % 1
        dot(d, 580 + 50 * a, 590 - 190 * a, 14 + 22 * a, (235, 235, 240))
    d.rectangle((560, 580, 600, 660), fill=(130, 60, 50))
    wave = 0.5 + 0.5 * math.sin(t * 3)
    stick_person(d, 110, 1040, t, walk=False, s=1.2, arms_up=wave)
    stick_person(d, 190, 1040, t, walk=False, s=1.1)
    stick_person(d, 255, 1040, t, walk=False, s=0.7, arms_up=1 - wave)
    return img

def scene_tree(t, p, total):
    img = gradient((140, 205, 250), (240, 248, 255))
    d = ImageDraw.Draw(img)
    draw_clouds(d, t, (255, 255, 255))
    draw_hill(d, 990, 18, 0.014, (90, 165, 85))
    g = 0.15 + 0.85 * smooth(p)
    top = 1000 - 430 * g
    d.line((360, 1005, 360, top), fill=(115, 80, 50), width=int(12 + 45 * g))
    for dx, dy, r in ((-110, 40, 100), (110, 40, 100), (-60, -60, 110), (60, -60, 110), (0, 10, 130)):
        sway = 6 * math.sin(t * 1.4 + dx)
        dot(d, 360 + dx * g + sway, top + dy * g, r * g, (60, 145 + dx // 8, 75))
    if p > 0.7:
        for dx, dy in ((-130, 20), (-50, -90), (80, -40), (140, 60), (10, 50)):
            dot(d, 360 + dx * g, top + dy * g, 16 * smooth((p - 0.7) / 0.2), (230, 70, 60))
    draw_birds(d, t, y0=0.22)
    return img

def scene_butterfly(t, p, total):
    img = gradient((170, 215, 255), (255, 235, 240))
    d = ImageDraw.Draw(img)
    draw_clouds(d, t, (255, 255, 255))
    draw_hill(d, 990, 20, 0.02, (100, 175, 95))
    for i in range(9):
        x, y = 40 + i * 80, 1010 + (i % 3) * 45
        d.line((x, y, x, y + 60), fill=(60, 130, 60), width=6)
        dot(d, x, y, 24, [(250, 110, 140), (255, 190, 60), (170, 110, 220)][i % 3])
        dot(d, x, y, 9, (255, 240, 150))
    for k, c in enumerate(((245, 130, 40), (90, 120, 230), (220, 80, 170))):
        x = (t * (45 + 12 * k) + 230 * k) % (W + 160) - 80
        y = 800 - 250 * p + 110 * k + 50 * math.sin(t * 2 + k)
        w = 12 + 34 * abs(math.sin(t * 8 + k))
        for side in (-1, 1):
            cx = x + side * w / 2
            d.ellipse((cx - w / 2, y - 42, cx + w / 2, y), fill=c)
            d.ellipse((cx - w / 2, y - 4, cx + w / 2, y + 28), fill=c)
        d.line((x, y - 35, x, y + 24), fill=(40, 30, 30), width=7)
    return img

def scene_candle(t, p, total):
    img = gradient((10, 8, 25), mix((25, 18, 40), (90, 55, 50), smooth(p)))
    flick = math.sin(t * 11) * 4 + math.sin(t * 17) * 3
    glow_circle(img, 360, 690, int(70 + 50 * p + flick), (150, 95, 40))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 1040, W, H), fill=(55, 35, 30))
    d.rectangle((315, 770, 405, 1045), fill=(240, 230, 205))
    d.line((360, 770, 360, 735), fill=(40, 30, 20), width=5)
    d.ellipse((333 + flick / 2, 645 - flick * 2, 387 + flick / 2, 748), fill=(255, 150, 40))
    d.ellipse((345, 685 - flick, 375, 742), fill=(255, 240, 160))
    return img

def scene_balloon(t, p, total):
    img = gradient((85, 160, 240), (230, 245, 255))
    d = ImageDraw.Draw(img)
    draw_clouds(d, t, (255, 255, 255), ys=(400, 620, 850))
    draw_hill(d, 1110 + 80 * p, 30, 0.012, (85, 165, 90))
    for bx, by, s, c in ((360, 960, 1.0, (230, 70, 70)), (150, 1100, 0.5, (250, 180, 50)), (590, 1180, 0.65, (130, 90, 210))):
        x = bx + 30 * math.sin(t * 0.7 + bx)
        y = by - 560 * smooth(p)
        d.ellipse((x - 110 * s, y - 250 * s, x + 110 * s, y), fill=c)
        d.ellipse((x - 40 * s, y - 250 * s, x + 40 * s, y), fill=(255, 235, 190))
        for side in (-1, 1):
            d.line((x + side * 70 * s, y - 30 * s, x + side * 30 * s, y + 60 * s), fill=(80, 60, 40), width=3)
        d.rectangle((x - 34 * s, y + 60 * s, x + 34 * s, y + 110 * s), fill=(140, 90, 50))
    return img

SCENES = {'night': scene_night, 'home': scene_home, 'tree': scene_tree,
          'butterfly': scene_butterfly, 'candle': scene_candle, 'balloon': scene_balloon}

KEYWORDS = {
    'night': ['රාත්‍රි', 'තරු', 'හීන', 'සිහින'],
    'home': ['අම්මා', 'තාත්තා', 'පවුල', 'ගෙදර', 'දරුව'],
    'tree': ['ගස', 'මුල්', 'ශක්තිය', 'වර්ධන'],
    'butterfly': ['සමනල', 'වෙනස', 'සතුට', 'ලස්සන'],
    'candle': ['පහන', 'ආලෝක', 'එළිය', 'තනිකම'],
    'balloon': ['අහස', 'නිදහස', 'පියාඹ', 'ජයග්‍රහණ'],
from PIL import ImageFont

def scene_newyear(t, p, total):
    dawn = smooth((p - 0.3) / 0.5)
    img = gradient(mix((8, 8, 35), (95, 165, 240), dawn), mix((45, 30, 80), (255, 205, 140), dawn))
    glow_circle(img, 500, int(1050 - 560 * dawn), 85, (255, 220, 120))
    d = ImageDraw.Draw(img)
    if p < 0.45:
        for k in range(5):
            a = (t * 0.55 + k * 0.37) % 1
            rng = random.Random(k * 31 + int(t * 0.55 + k * 0.37))
            x, y = rng.randint(100, 620), rng.randint(380, 700)
            c = rng.choice([(255, 90, 90), (255, 215, 80), (110, 220, 255), (200, 130, 255)])
            for i in range(16):
                an = i * math.pi / 8
                r1, r2 = 130 * a * 0.6, 130 * a
                g = 60 * a * a
                d.line((x + r1 * math.cos(an), y + r1 * math.sin(an) + g,
                        x + r2 * math.cos(an), y + r2 * math.sin(an) + g), fill=c, width=max(1, int(6 * (1 - a))))
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 150)
    except Exception:
        font = ImageFont.load_default()
    glow = 0.6 + 0.4 * math.sin(t * 2)
    d.text((364, 604), '2027', font=font, fill=(90, 50, 20), anchor='mm')
    d.text((360, 600), '2027', font=font, fill=mix((255, 200, 60), (255, 245, 190), glow), anchor='mm')
    draw_hill(d, 930, 35, 0.011, mix((25, 35, 65), (85, 155, 95), dawn))
    draw_hill(d, 1050, 22, 0.017, mix((14, 22, 45), (55, 130, 75), dawn))
    x = int(60 + 560 * smooth(p))
    y = 1120
    ink = mix((235, 235, 250), (30, 30, 40), dawn)
    if 0.36 < p < 0.44:
        d.line((x - 60, y - 12, x + 30, y - 22), fill=ink, width=11)
        d.line((x - 60, y - 12, x - 100, y), fill=ink, width=10)
        d.ellipse((x + 30, y - 46, x + 66, y - 10), fill=ink)
    else:
        stick_person(d, x, y, t, walk=p < 0.95, color=ink, s=1.3, arms_up=smooth((p - 0.9) / 0.08))
    if p > 0.5:
        draw_birds(d, t)
    return img

SCENES['newyear'] = scene_newyear
KEYWORDS['newyear'] = ['අලුත් අවුරුද්ද', '2027']
