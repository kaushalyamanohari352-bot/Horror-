import math, random
from PIL import Image, ImageDraw
from scenes_core import *

RAINBOW = [(230, 50, 50), (250, 140, 40), (250, 220, 60), (80, 190, 90), (70, 140, 230), (110, 80, 200), (170, 80, 190)]

def scene_rainbow(t, p, total):
    clear = smooth((p - 0.35) / 0.3)
    img = gradient(mix((60, 70, 90), (110, 190, 250), clear), mix((110, 120, 140), (210, 235, 255), clear))
    r = int(60 * clear)
    if r > 5:
        glow_circle(img, 130, 330, r, (255, 230, 150))
    d = ImageDraw.Draw(img)
    draw_clouds(d, t, mix((70, 75, 90), (255, 255, 255), clear))
    draw_hill(d, HORIZON + 40, 30, 0.012, mix((40, 70, 60), (90, 175, 95), clear))
    k2 = smooth((p - 0.5) / 0.3)
    if k2 > 0:
        cx, cy = W // 2, HORIZON + 30
        for i, c in enumerate(RAINBOW):
            rr = 340 - i * 17
            d.arc((cx - rr, cy - rr, cx + rr, cy + rr), 180, 180 + 180 * k2, fill=c, width=17)
    draw_hill(d, HORIZON + 90, 25, 0.018, mix((30, 55, 50), (70, 150, 80), clear))
    rng = random.Random(3)
    for i in range(int(80 * (1 - clear))):
        x = rng.randint(0, W)
        sp = rng.randint(550, 850)
        y = (t * sp + rng.randint(0, H)) % H
        d.line((x, y, x - 7, y + 26), fill=(170, 190, 220), width=2)
    return img

PATH = [(150, 1000), (330, 900), (210, 800), (360, 710), (265, 625), (380, 545), (365, 470), (396, 392)]

def path_point(prog):
    lens = [math.dist(PATH[i], PATH[i + 1]) for i in range(len(PATH) - 1)]
    target = prog * sum(lens)
    for i, L in enumerate(lens):
        if target <= L:
            f = target / L
            return (PATH[i][0] + (PATH[i + 1][0] - PATH[i][0]) * f, PATH[i][1] + (PATH[i + 1][1] - PATH[i][1]) * f)
        target -= L
    return PATH[-1]

def scene_mountain(t, p, total):
    img = gradient((90, 170, 240), (225, 240, 255))
    glow_circle(img, 590, 250, 55, (255, 235, 150))
    d = ImageDraw.Draw(img)
    draw_clouds(d, t, (255, 255, 255))
    d.rectangle((0, 960, W, H), fill=(70, 140, 80))
    d.polygon([(-60, 976), (200, 650), (470, 976)], fill=(140, 160, 200))
    d.polygon([(60, 976), (396, 380), (800, 976)], fill=(95, 110, 150))
    d.polygon([(396, 380), (319, 510), (360, 490), (396, 525), (440, 490), (488, 510)], fill=(250, 252, 255))
    for i in range(len(PATH) - 1):
        d.line(PATH[i] + PATH[i + 1], fill=(190, 160, 110), width=8)
    prog = smooth(p * 1.15)
    x, y = path_point(prog)
    top = prog > 0.97
    if top:
        d.line((396, 392, 396, 320), fill=(60, 50, 40), width=5)
        d.polygon([(396, 320), (396, 352), (448, 336)], fill=(220, 50, 60))
    stick_person(d, int(x), int(y), t, walk=not top, s=0.5, arms_up=1.0 if top else 0.0)
    draw_hill(d, 1040, 22, 0.02, (60, 125, 70))
    draw_birds(d, t, y0=0.2)
    return img

def scene_flower(t, p, total):
    img = gradient((150, 210, 250), (235, 245, 255))
    glow_circle(img, 570, 230, 60, (255, 230, 140))
    d = ImageDraw.Draw(img)
    draw_clouds(d, t, (255, 255, 255), ys=(330, 440, 540))
    gy = 980
    draw_hill(d, gy, 14, 0.02, (95, 170, 90))
    d.rectangle((0, gy + 10, W, H), fill=(110, 80, 55))
    g = smooth(p / 0.55)
    cx = W // 2
    base_y = gy + 8
    height = 520 * g
    sway = 10 * math.sin(t * 1.5) * g
    pts = [(cx + sway * (i / 20) ** 2, base_y - height * i / 20) for i in range(21)]
    d.line(pts, fill=(60, 150, 70), width=14)
    for frac, side in ((0.3, -1), (0.55, 1), (0.75, -1)):
        if g > frac:
            sz = min(1.0, (g - frac) * 4)
            lx = cx + sway * frac ** 2 + side * 42 * sz
            ly = base_y - height * frac
            d.ellipse((lx - 40 * sz, ly - 16 * sz, lx + 40 * sz, ly + 16 * sz), fill=(75, 170, 85))
    hx, hy = pts[-1]
    b = smooth((p - 0.6) / 0.3)
    if g > 0.05 and b <= 0:
        d.ellipse((hx - 9, hy - 9, hx + 9, hy + 9), fill=(60, 150, 70))
    if b > 0:
        for k in range(8):
            a = k * math.pi / 4 + t * 0.2
            px, py = hx + 46 * b * math.cos(a), hy + 46 * b * math.sin(a)
            pr = 30 * b
            d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(250, 120, 150))
        cr = 26 * b
        d.ellipse((hx - cr, hy - cr, hx + cr, hy + cr), fill=(255, 215, 70))
    return img

def scene_walk(t, p, total):
    k = smooth(p)
    img = gradient(mix((255, 170, 110), (110, 190, 250), k), mix((255, 225, 170), (220, 240, 255), k))
    glow_circle(img, int(W * 0.72), HORIZON - 160, 70, (255, 230, 150))
    d = ImageDraw.Draw(img)
    draw_clouds(d, t, mix((255, 220, 200), (255, 255, 255), k))
    draw_hill(d, HORIZON - 40, 45, 0.010, mix((120, 130, 150), (110, 170, 140), k), phase=1.0 + t * 20 * 0.010)
    draw_hill(d, HORIZON + 10, 35, 0.015, mix((70, 100, 90), (70, 160, 90), k), phase=1.0 + t * 50 * 0.015)
    road_y = 1000
    d.rectangle((0, road_y - 10, W, H), fill=(95, 165, 85))
    for i in range(6):
        x = (i * 190 - t * 160) % (W + 200) - 100
        d.rectangle((x - 8, road_y - 95, x + 8, road_y - 5), fill=(100, 70, 45))
        d.ellipse((x - 48, road_y - 200, x + 48, road_y - 80), fill=(45, 125, 65))
    d.rectangle((0, road_y, W, road_y + 110), fill=(85, 85, 95))
    off = (t * 260) % 120
    for x in range(-120, W + 120, 120):
        d.rectangle((x - off, road_y + 52, x - off + 60, road_y + 60), fill=(240, 240, 240))
    stick_person(d, int(W * 0.42), road_y + 85, t, s=1.4)
    return img

def scene_ocean(t, p, total):
    k = smooth(p)
    img = gradient(mix((70, 50, 120), (255, 150, 90), k), mix((255, 140, 90), (255, 220, 150), k))
    sea_y = 800
    cy = int(sea_y + 40 - k * 280)
    glow_circle(img, W // 2, cy, 80, (255, 225, 140))
    d = ImageDraw.Draw(img)
    draw_clouds(d, t, mix((120, 90, 130), (255, 235, 220), k), ys=(300, 420, 520))
    d.rectangle((0, sea_y, W, H), fill=(40, 90, 150))
    if cy < sea_y - 10:
        for j in range(8):
            w = int((90 - j * 8) * (0.6 + 0.4 * math.sin(t * 3 + j)))
            yy = sea_y + 18 + j * 38
            d.ellipse((W // 2 - w, yy, W // 2 + w, yy + 10), fill=(255, 225, 160))
    boat_x = W // 2 + 60 * math.sin(t * 0.4)
    boat_y = 905 + 8 * math.sin(t * 1.4)
    for i in range(5):
        col = mix((50, 110, 170), (20, 50, 110), i / 4)
        draw_hill(d, sea_y + 20 + i * 90, 10 + i * 4, 0.02 - i * 0.002, col, phase=t * (1.0 + i * 0.3))
        if i == 1:
            x, y = boat_x, boat_y
            d.polygon([(x - 50, y), (x + 50, y), (x + 34, y + 24), (x - 34, y + 24)], fill=(90, 50, 30))
            d.line((x, y, x, y - 110), fill=(70, 50, 40), width=5)
            d.polygon([(x + 6, y - 105), (x + 6, y - 10), (x + 64, y - 10)], fill=(250, 250, 250))
            d.polygon([(x - 6, y - 90), (x - 6, y - 10), (x - 44, y - 10)], fill=(240, 220, 200))
    draw_birds(d, t, y0=0.22)
    return img

SCENES = {'sunrise': scene_sunrise, 'rainbow': scene_rainbow, 'mountain': scene_mountain,
          'flower': scene_flower, 'walk': scene_walk, 'ocean': scene_ocean}

KEYWORDS = {
    'sunrise': ['උදෑසන', 'හිරු', 'අලුත් දවස', 'පාන්දර'],
    'rainbow': ['වැස්ස', 'කුණාටු', 'දේදුන්න', 'අඳුර', 'දුක'],
    'mountain': ['කන්ද', 'උත්සාහ', 'අභියෝග', 'ඉහළට', 'මුදුන'],
    'flower': ['මල', 'ඉවසී', 'වැඩෙ', 'පැළ', 'බලාපොරොත්තු'],
    'walk': ['ගමන', 'පාර', 'පියවර', 'ඇවිද'],
    'ocean': ['මුහුද', 'රැල්ල', 'සාගර', 'නැව', 'සන්සුන්'],
}
