import math, random
import numpy as np
from PIL import Image, ImageDraw

W, H = 720, 1280
HORIZON = int(H * 0.70)

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))

def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)

def mix(c1, c2, t):
    t = clamp(t)
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))

def keyframes(frames, p):
    p = clamp(p)
    for i in range(len(frames) - 1):
        p0, c0 = frames[i]
        p1, c1 = frames[i + 1]
        if p <= p1:
            return mix(c0, c1, (p - p0) / (p1 - p0))
    return frames[-1][1]

RAMP = np.linspace(0, 1, H).reshape(H, 1, 1)

def gradient(top, bot):
    top = np.array(top).reshape(1, 1, 3)
    bot = np.array(bot).reshape(1, 1, 3)
    arr = top * (1 - RAMP) + bot * RAMP
    return Image.fromarray(np.repeat(arr, W, axis=1).astype('uint8'))

def glow_circle(img, cx, cy, r, color):
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    g = ImageDraw.Draw(layer)
    for k, a in ((2.7, 25), (2.0, 40), (1.45, 60)):
        rr = r * k
        g.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=color + (a,))
    out = Image.alpha_composite(img.convert('RGBA'), layer).convert('RGB')
    img.paste(out, (0, 0))
    ImageDraw.Draw(img).ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)

def hill_y(x, base, amp, freq, phase=1.0):
    return base + amp * math.sin(x * freq + phase)

def draw_hill(d, base, amp, freq, color, phase=1.0):
    pts = [(x, hill_y(x, base, amp, freq, phase)) for x in range(0, W + 13, 12)]
    d.polygon(pts + [(W, H), (0, H)], fill=color)

def draw_clouds(d, t, col, ys=(250, 330, 450)):
    speeds = (55, 40, 48)
    scales = (0.9, 0.7, 1.1)
    for k, y in enumerate(ys):
        x = (k * 300 + speeds[k] * t) % (W + 300) - 150
        sc = scales[k]
        for dx, dy, rw, rh in ((0, 0, 90, 34), (45, -18, 70, 36), (-45, -8, 60, 28), (95, 6, 60, 26)):
            cx = x + dx * sc
            cy = y + dy * sc
            d.ellipse((cx - rw * sc / 2, cy - rh * sc / 2, cx + rw * sc / 2, cy + rh * sc / 2), fill=col)

def draw_birds(d, t, count=3, y0=0.30):
    for k in range(count):
        x = (t * (60 + k * 15) + k * 220) % (W + 200) - 100
        y = H * (y0 + 0.05 * k) + 15 * math.sin(t * 1.5 + k)
        f = 9 * math.sin(t * 9 + k)
        d.line((x - 18, y - f, x, y), fill=(40, 40, 60), width=4)
        d.line((x, y, x + 18, y - f), fill=(40, 40, 60), width=4)

def stick_person(d, x, y, t, walk=True, color=(30, 30, 40), s=1.0, arms_up=0.0):
    sw = math.sin(t * 7) * 18 * s if walk else 0
    hip_y = y - 70 * s
    neck_y = y - 120 * s
    w = max(2, int(8 * s))
    d.line((x, hip_y, x - sw, y), fill=color, width=w)
    d.line((x, hip_y, x + sw, y), fill=color, width=w)
    d.line((x, hip_y, x, neck_y), fill=color, width=max(2, int(9 * s)))
    hand_y = y - 85 * s - 45 * s * arms_up
    d.line((x, neck_y + 8 * s, x + sw * 0.8 + 16 * s * arms_up, hand_y), fill=color, width=max(2, int(7 * s)))
    d.line((x, neck_y + 8 * s, x - sw * 0.8 - 16 * s * arms_up, hand_y), fill=color, width=max(2, int(7 * s)))
    d.ellipse((x - 14 * s, y - 150 * s, x + 14 * s, y - 122 * s), fill=color)

SUN_TOP = [(0, (12, 16, 50)), (0.5, (70, 80, 150)), (1, (100, 180, 245))]
SUN_BOT = [(0, (40, 40, 95)), (0.5, (255, 140, 90)), (1, (255, 225, 175))]
random.seed(7)
STARS = [(random.randint(0, W), random.randint(0, int(H * 0.5)), random.randint(1, 2)) for _ in range(60)]

def draw_rooster(d, t, cx, cy):
    s = 1.7
    crowing = 0.5 < t < 3.3
    lift = 1.0 if crowing else 0.0
    open_ = (0.5 + 0.5 * math.sin(t * 10)) if crowing else 0.1
    by = cy + 3 * math.sin(t * 2.5)
    for dx, top, col in ((-66, 105, (190, 60, 40)), (-56, 120, (40, 130, 100)), (-74, 90, (225, 150, 40))):
        d.ellipse((cx + (dx - 14) * s, by - top * s, cx + (dx + 14) * s, by - 40 * s), fill=col)
    d.ellipse((cx - 50 * s, by - 85 * s, cx + 48 * s, by - 8 * s), fill=(214, 120, 50))
    d.ellipse((cx - 32 * s, by - 68 * s, cx + 20 * s, by - 28 * s), fill=(170, 85, 35))
    hx = cx + (44 - 6 * lift) * s
    hy = by - (108 + 14 * lift) * s
    d.line((cx + 30 * s, by - 60 * s, hx, hy), fill=(230, 140, 60), width=int(26 * s))
    d.ellipse((hx - 22 * s, hy - 22 * s, hx + 22 * s, hy + 22 * s), fill=(230, 140, 60))
    for ox in (-10, 0, 10):
        d.ellipse((hx + (ox - 7) * s, hy - 34 * s, hx + (ox + 7) * s, hy - 18 * s), fill=(220, 40, 50))
    d.polygon([(hx + 16 * s, hy - 8 * s), (hx + 46 * s, hy - (4 + open_ * 8) * s), (hx + 16 * s, hy)], fill=(250, 200, 40))
    d.polygon([(hx + 16 * s, hy), (hx + 42 * s, hy + (4 + open_ * 12) * s), (hx + 16 * s, hy + 8 * s)], fill=(250, 200, 40))
    d.ellipse((hx + 12 * s, hy + 10 * s, hx + 24 * s, hy + 26 * s), fill=(220, 40, 50))
    d.ellipse((hx + 3 * s, hy - 9 * s, hx + 11 * s, hy - 1 * s), fill=(20, 20, 20))
    d.line((cx - 10 * s, by - 12 * s, cx - 10 * s, by + 20 * s), fill=(230, 170, 40), width=int(5 * s))
    d.line((cx + 14 * s, by - 12 * s, cx + 14 * s, by + 20 * s), fill=(230, 170, 40), width=int(5 * s))
    if crowing:
        tx, ty = hx + 48 * s, hy
        for k in range(3):
            r = (15 + (t * 70 + k * 28) % 84) * s
            d.arc((tx - r, ty - r, tx + r, ty + r), -40, 40, fill=(255, 255, 255), width=3)

def scene_sunrise(t, p, total):
    img = gradient(keyframes(SUN_TOP, p), keyframes(SUN_BOT, p))
    d = ImageDraw.Draw(img)
    if p < 0.45:
        v = int(255 * (1 - p / 0.45))
        for x, y, r in STARS:
            d.ellipse((x - r, y - r, x + r, y + r), fill=(v, v, v))
    prog = smooth(p * 1.25)
    cy = int(HORIZON + 120 - prog * (HORIZON - H * 0.22))
    glow_circle(img, int(W * 0.66), cy, 85, (255, 224, 130))
    d = ImageDraw.Draw(img)
    k = smooth(p)
    draw_clouds(d, t, mix((55, 60, 100), (255, 255, 255), k))
    draw_hill(d, HORIZON - 10, 40, 0.012, mix((25, 45, 80), (80, 170, 100), k))
    draw_hill(d, HORIZON + 70, 30, 0.017, mix((15, 35, 55), (50, 135, 75), k))
    if p > 0.35:
        draw_birds(d, t)
    cx = int(W * 0.27)
    draw_rooster(d, t, cx, int(hill_y(cx, HORIZON + 70, 30, 0.017)) + 10)
    return img
