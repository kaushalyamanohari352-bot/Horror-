import os, sys, re, time, math, random, subprocess
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from moviepy.editor import (VideoClip, AudioFileClip, CompositeAudioClip,
                            CompositeVideoClip, concatenate_videoclips, afx)
from make_video import speak, make_caption, WIDTH, HEIGHT

W, H, FPS, K = 720, 1280, 15, 2          # K = anti-aliasing factor
VOICE_REQUESTS = 2
MAX_BYTES, TARGET_BYTES = 20_000_000, 17_000_000

# ---------------------------------------------------------------- drawing tools
class Pen:
    """Draws in 720x1280 coordinates on a 2x canvas, so edges are smooth."""
    def __init__(self):
        self.img = Image.new("RGBA", (W*K, H*K), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
    def poly(self, pts, c):
        self.d.polygon([(x*K, y*K) for x, y in pts], fill=c)
    def oval(self, x, y, rx, ry, c):
        self.d.ellipse([(x-rx)*K, (y-ry)*K, (x+rx)*K, (y+ry)*K], fill=c)
    def rect(self, x0, y0, x1, y1, c, r=0):
        self.d.rounded_rectangle([x0*K, y0*K, x1*K, y1*K], r*K, fill=c)
    def limb(self, pts, w, c):
        self.d.line([(x*K, y*K) for x, y in pts], fill=c, width=max(1, int(w*K)), joint="curve")
        for x, y in (pts[0], pts[-1]):
            self.oval(x, y, w/2, w/2, c)
    def done(self):
        return self.img.reduce(K)

def rim(canvas, layer, colour, dx=5, dy=3):
    """Paste a silhouette and add a thin light along one edge."""
    canvas.alpha_composite(layer)
    a = layer.getchannel("A")
    moved = Image.new("L", a.size, 0)
    moved.paste(a, (dx, dy))
    edge = np.clip(np.asarray(a, np.int16) - np.asarray(moved, np.int16), 0, 255).astype(np.uint8)
    glow = Image.new("RGBA", a.size, colour + (0,))
    glow.putalpha(Image.fromarray(edge).filter(ImageFilter.GaussianBlur(1)))
    canvas.alpha_composite(glow)

@lru_cache(maxsize=64)
def blob(r, colour, power=100):
    y, x = np.mgrid[-r:r, -r:r]
    a = np.clip(1 - np.sqrt(x*x + y*y) / r, 0, 1) ** 2 * power
    img = np.zeros((2*r, 2*r, 4), np.uint8)
    img[..., :3] = colour
    img[..., 3] = np.clip(a, 0, 255)
    return Image.fromarray(img, "RGBA")

def light(canvas, x, y, r, colour, power=100):
    sprite = blob(int(r), colour, int(power))
    canvas.alpha_composite(sprite, dest=(int(x - r), int(y - r))) if x >= r and y >= r else \
        canvas.paste(sprite, (int(x - r), int(y - r)), sprite)

def gradient(top, bottom):
    k = np.linspace(0, 1, H)[:, None, None]
    a = np.array(top)*(1 - k) + np.array(bottom)*k
    return Image.fromarray(np.repeat(a, W, 1).astype(np.uint8)).convert("RGBA")

def make_fog():
    rnd = np.random.default_rng(3)
    small = Image.fromarray((rnd.random((9, 7))*255).astype(np.uint8))
    a = np.asarray(small.resize((W, 500), Image.BICUBIC), np.float32) / 255
    a = np.clip(a - 0.2, 0, 1) * np.sin(np.linspace(0, math.pi, 500))[:, None]
    img = np.zeros((500, W, 4), np.uint8)
    img[..., :3] = (140, 165, 185)
    img[..., 3] = (a*95).astype(np.uint8)
    return Image.fromarray(np.concatenate([img, img[:, ::-1]], 1), "RGBA").filter(ImageFilter.GaussianBlur(14))

FOG = make_fog()

def fog(canvas, t, y, speed=25):
    x = int(t*speed) % (W*2)
    strip = Image.new("RGBA", (W, 500))
    strip.paste(FOG.crop((x, 0, min(x+W, W*2), 500)), (0, 0))
    if x + W > W*2:
        strip.paste(FOG.crop((0, 0, x + W - W*2, 500)), (W*2 - x, 0))
    canvas.alpha_composite(strip, (0, int(y)))

# ---------------------------------------------------------------- characters
def man(canvas, x, y, s, t=0, walk=False, run=False, old=False, shade=(9, 10, 16), edge=(120, 170, 210)):
    p = Pen(); c = shade + (255,)
    speed = 9 if run else 5
    step = math.sin(t*speed) if walk or run else 0
    lean = (28 if run else 0) + (18 if old else 0)
    hip = (x, y - 125*s - abs(step)*6*s)
    neck = (x + lean*s, hip[1] - 105*s)
    for side in (1, -1):
        a = step*side
        knee = (x + a*34*s, y - 64*s)
        foot = (x + a*58*s, y - max(0, a)*22*s)
        p.limb([hip, knee, foot], 27*s, c)
        elbow = (neck[0] - a*30*s + side*30*s, neck[1] + 62*s)
        hand = (elbow[0] - a*26*s + side*3*s, elbow[1] + 52*s)
        p.limb([(neck[0] + side*22*s, neck[1] + 14*s), elbow, hand], 19*s, c)
    p.poly([(neck[0]-36*s, neck[1]+6*s), (neck[0]+36*s, neck[1]+6*s), (hip[0]+24*s, hip[1]+8*s), (hip[0]-24*s, hip[1]+8*s)], c)
    p.oval(neck[0] + 4*s, neck[1] - 30*s, 26*s, 31*s, c)
    if old:
        p.limb([(x + 62*s, neck[1] + 100*s), (x + 78*s, y)], 7*s, c)
    rim(canvas, p.done(), edge)

def eyes(canvas, x, y, s, t):
    if int(t*10) % 29 == 0:
        return
    for side in (-1, 1):
        light(canvas, x + side*13*s, y, max(6, 30*s), (255, 30, 10), 210)
        light(canvas, x + side*13*s, y, max(3, 7*s), (255, 220, 160), 255)

def creature(canvas, x, y, s, t, walk=False, glow=True):
    """Stone being: wide shoulders, long arms, glowing cracks, no mouth."""
    p = Pen(); c = (8, 7, 9, 255)
    step = math.sin(t*3.2) if walk else 0
    bob = abs(step)*10*s
    top = y - 330*s - bob
    for side in (-1, 1):
        a = step*side
        p.limb([(x + side*34*s, y - 140*s - bob), (x + side*52*s, y - 70*s), (x + side*54*s + a*30*s, y - max(0, a)*25*s)], 52*s, c)
        hand = (x + side*128*s - a*30*s, y - 75*s - bob)
        p.limb([(x + side*80*s, top + 80*s), (x + side*125*s, top + 175*s), hand], 40*s, c)
        for f in (-1, 0, 1):
            p.limb([hand, (hand[0] + f*17*s + side*8*s, hand[1] + 52*s)], 9*s, c)
    p.poly([(x-105*s, top+62*s), (x-55*s, top+35*s), (x+55*s, top+35*s), (x+105*s, top+62*s),
            (x+55*s, y-125*s-bob), (x-55*s, y-125*s-bob)], c)
    p.poly([(x-38*s, top-22*s), (x-12*s, top-38*s), (x+26*s, top-30*s), (x+42*s, top+12*s),
            (x+26*s, top+58*s), (x-26*s, top+58*s), (x-43*s, top+10*s)], c)
    for side in (-1, 1):
        p.oval(x + side*17*s, top + 10*s, 11*s, 14*s, (0, 0, 0, 255))
    rim(canvas, p.done(), (190, 60, 50))
    if glow:
        cr = Pen()
        rnd = random.Random(5)
        pulse = int(120 + 100*math.sin(t*3))
        for _ in range(9):
            px, py = x + rnd.uniform(-55, 55)*s, top + rnd.uniform(75, 190)*s
            pts = [(px, py)]
            for _ in range(3):
                px += rnd.uniform(-13, 13)*s; py += rnd.uniform(6, 20)*s
                pts.append((px, py))
            cr.limb(pts, 2.2*s, (255, 70, 30, pulse))
        canvas.alpha_composite(cr.done())
        eyes(canvas, x, top + 10*s, s*1.25, t)

def idol(canvas, x, y, s, hidden=True, t=0, red=False, cracks=True):
    """Small kneeling metal statue. hidden=True means hands cover the face."""
    p = Pen(); c = (24, 25, 30, 255)
    p.rect(x-70*s, y-16*s, x+70*s, y+8*s, c, 6*s)
    p.limb([(x-48*s, y-28*s), (x+30*s, y-34*s)], 40*s, c)
    p.poly([(x-40*s, y-30*s), (x-30*s, y-135*s), (x+30*s, y-135*s), (x+44*s, y-30*s)], c)
    p.oval(x, y - 165*s, 34*s, 38*s, c)
    if hidden:
        for side in (-1, 1):
            p.limb([(x + side*32*s, y-125*s), (x + side*52*s, y-88*s), (x + side*13*s, y-150*s)], 17*s, c)
            p.oval(x + side*13*s, y - 162*s, 15*s, 21*s, (42, 44, 52, 255))
    else:
        for side in (-1, 1):
            p.limb([(x + side*32*s, y-125*s), (x + side*56*s, y-78*s), (x + side*50*s, y-28*s)], 17*s, c)
            p.oval(x + side*13*s, y - 170*s, 9*s, 11*s, (0, 0, 0, 255))
    rim(canvas, p.done(), (120, 190, 200) if not red else (220, 80, 60))
    if cracks:
        cr = Pen()
        for pts in ([(-20, -120), (-6, -95), (-16, -70), (2, -45)], [(22, -110), (10, -86), (26, -60)]):
            cr.limb([(x + a*s, y + b*s) for a, b in pts], 1.6*s, (140, 160, 170, 170))
        canvas.alpha_composite(cr.done())
    if red:
        eyes(canvas, x, y - 170*s, s, t)

def smoke(canvas, t, x, y, spread=1.0, n=22):
    for i in range(n):
        k = (t*0.22 + i/n) % 1
        px = x + math.sin(i*2.1 + t*1.3 + k*5)*80*k*spread
        light(canvas, px, y - 420*k, 25 + 85*k, (3, 2, 5), 230*(1 - k))

# ---------------------------------------------------------------- backgrounds (painted once)
def ridge(p, base, amp, colour, seed):
    rnd = random.Random(seed)
    pts = [(0, H)] + [(x, base - rnd.random()*amp) for x in range(0, W + 90, 90)] + [(W, H)]
    p.poly(pts, colour)

def tree(p, x, y, h, colour):
    p.limb([(x, y), (x, y - h*0.3)], h*0.06, colour)
    for i in range(5):
        top = y - h + i*h*0.15
        w = h*(0.09 + i*0.045)
        p.poly([(x, top), (x - w, top + h*0.25), (x - w*0.3, top + h*0.2), (x + w*0.4, top + h*0.23), (x + w, top + h*0.25)], colour)

@lru_cache(maxsize=16)
def backdrop(kind):
    if kind in ("village", "dig", "forest"):
        img = gradient((5, 9, 26), (48, 76, 96))
        rnd = random.Random(1)
        p = Pen()
        for _ in range(110):
            p.oval(rnd.uniform(0, W), rnd.uniform(0, 500), 1.2, 1.2, (220, 230, 255, rnd.randint(60, 200)))
        img.alpha_composite(p.done())
        light(img, 540, 220, 220, (150, 190, 230), 120)
        m = Pen(); m.oval(540, 220, 66, 66, (232, 238, 225, 255))
        m.oval(522, 205, 14, 12, (200, 208, 200, 255)); m.oval(565, 240, 10, 9, (205, 212, 204, 255))
        img.alpha_composite(m.done())
        for base, amp, col, seed in ((690, 270, (34, 55, 76, 255), 2), (800, 180, (22, 37, 52, 255), 4), (900, 90, (12, 22, 30, 255), 9)):
            p = Pen(); ridge(p, base, amp, col, seed); img.alpha_composite(p.done())
        p = Pen()
        if kind == "village":
            for x, y, w in ((70, 900, 130), (260, 860, 110), (470, 915, 150)):
                p.rect(x, y - 70, x + w, y, (8, 10, 14, 255))
                p.poly([(x - 20, y - 68), (x + w/2, y - 135), (x + w + 20, y - 68)], (5, 7, 10, 255))
                p.rect(x + w*0.4, y - 48, x + w*0.4 + 24, y - 22, (255, 185, 80, 255))
        if kind == "forest":
            for i in range(16):
                tree(p, i*50 + rnd.randint(-20, 20), 930, rnd.randint(260, 430), (7, 14, 18, 255))
        p.rect(0, 925, W, H, (6, 9, 12, 255))
        if kind == "dig":
            p.poly([(120, 925), (220, 1080), (560, 1080), (660, 925)], (2, 3, 4, 255))
            p.limb([(80, 925), (80, 780), (190, 720)], 10, (10, 12, 14, 255))
        img.alpha_composite(p.done())
        return img
    # inside the bungalow
    img = gradient((30, 24, 30), (14, 10, 14))
    p = Pen()
    for x in range(0, W, 72):
        p.rect(x, 0, x + 3, 900, (10, 8, 10, 90))
    p.poly([(0, 900), (W, 900), (W, H), (0, H)], (26, 17, 12, 255))
    for x in range(-600, W + 600, 130):
        p.limb([(W/2 + (x - W/2)*0.45, 900), (x, H)], 3, (10, 6, 4, 255))
    p.rect(60, 250, 270, 560, (60, 40, 28, 255), 6)              # window
    p.rect(74, 264, 256, 546, (26, 46, 76, 255))
    p.rect(161, 264, 169, 546, (60, 40, 28, 255)); p.rect(74, 400, 256, 408, (60, 40, 28, 255))
    img.alpha_composite(p.done())
    light(img, 165, 400, 260, (90, 140, 200), 70)
    return img

# ---------------------------------------------------------------- scenes
def lamp(c, t, unstable=False):
    on = not unstable or (math.sin(t*23) + math.sin(t*37) > -0.6)
    p = Pen()
    p.limb([(520, 0), (520, 210)], 3, (10, 8, 8, 255))
    p.poly([(480, 250), (505, 205), (535, 205), (560, 250)], (60, 44, 30, 255))
    p.oval(520, 256, 16, 14, (255, 225, 150, 255) if on else (70, 60, 50, 255))
    c.alpha_composite(p.done())
    if on:
        light(c, 520, 280, 430, (255, 170, 80), 80)
        light(c, 520, 260, 60, (255, 230, 170), 200)

def table(c, y=850):
    p = Pen()
    p.rect(150, y, 590, y + 34, (70, 45, 30, 255), 8)
    for x in (180, 540):
        p.rect(x, y + 34, x + 24, y + 220, (40, 26, 18, 255))
    rim(c, p.done(), (200, 140, 90), 0, 4)

def chest(c, y, opened=0.0, s=1.0, t=0):
    p = Pen(); wood, metal = (58, 44, 34, 255), (132, 112, 70, 255)
    if opened:
        light(c, 360, y - 140*s, 260*s, (255, 60, 30), 140*opened)
    p.rect(360-170*s, y-130*s, 360+170*s, y, wood, 10)
    for dx in (-120, 0, 120):
        p.rect(360+(dx-9)*s, y-130*s, 360+(dx+9)*s, y, metal)
    for i in range(9):
        x = 360 + (-150 + i*36)*s
        p.limb([(x, y-82*s), (x+13*s, y-58*s), (x+3*s, y-36*s)], 4*s, (175, 150, 90, 255))
    lift = opened*120*s
    p.poly([(360-178*s, y-130*s-lift*0.2), (360-150*s, y-175*s-lift), (360+150*s, y-175*s-lift), (360+178*s, y-130*s-lift*0.2)], wood)
    rim(c, p.done(), (150, 190, 210))

def door(c, broken):
    p = Pen()
    p.rect(225, 330, 495, 910, (52, 36, 26, 255), 4)
    p.rect(243, 350, 477, 905, (4, 4, 8, 255) if broken else (86, 58, 38, 255))
    if not broken:
        for y in (385, 640):
            p.rect(275, y, 445, y + 200, (66, 44, 30, 255), 6)
        p.oval(450, 640, 11, 11, (190, 160, 90, 255))
    c.alpha_composite(p.done())
    if broken:
        light(c, 360, 650, 320, (90, 140, 200), 90)

def splinters(c, k):
    p = Pen(); rnd = random.Random(11)
    for _ in range(34):
        a, v = rnd.uniform(0, 6.3), rnd.uniform(80, 420)
        x, y = 360 + math.cos(a)*v*k, 620 + math.sin(a)*v*k + 380*k*k
        p.limb([(x, y), (x + math.cos(a*3 + k*6)*38, y + math.sin(a*3 + k*6)*38)], rnd.uniform(3, 9), (100, 68, 42, 255))
    c.alpha_composite(p.done())

BG = dict(village="village", warning="dig", dig="dig", chest="dig", open="dig", carry="village",
          forest="forest", follow="forest", rise="forest", walk="forest", run="forest")

def draw(name, t, k):
    c = backdrop(BG.get(name, "room")).copy()
    if name == "village":
        fog(c, t, 620, 14); man(c, 120 + 120*k, 1010, 0.8, t, walk=True); fog(c, t, 780, 30)
    elif name == "dig":
        man(c, 190, 940, 1.15, t); man(c, 540 + math.sin(t*4)*8, 940, 1.1, t, edge=(220, 170, 100))
        light(c, 360, 1000, 240, (255, 170, 70), 100); fog(c, t, 700)
    elif name == "warning":
        chest(c, 930, s=0.75)
        man(c, 110 - 40*k, 960, 1.45, t, old=True); man(c, 610, 960, 1.5); fog(c, t, 780)
    elif name == "chest":
        chest(c, 920, s=1.3); light(c, 360, 830, 300, (255, 180, 80), 60); fog(c, t, 760, 18)
    elif name == "open":
        o = min(1, k*1.6); chest(c, 930, o, 1.3); smoke(c, t, 360, 760, o, 14); fog(c, t, 780)
    elif name == "statue":
        light(c, 360, 560, 420, (80, 130, 150), 110); table(c); idol(c, 360, 845, 1.6 + 0.2*k, True)
    elif name == "carry":
        x = 80 + 380*k; man(c, x, 1000, 1.25, t, walk=True); idol(c, x + 52, 845, 0.35); fog(c, t, 780)
    elif name in ("desk", "flicker"):
        lamp(c, t, name == "flicker"); man(c, 130, 1060, 2.0, t); table(c); idol(c, 420, 845, 1.05)
    elif name == "smoke":
        lamp(c, t, True); table(c); smoke(c, t, 360, 760); idol(c, 360, 845, 1.6); smoke(c, t + 2, 360, 830, 0.5, 9)
    elif name == "face":
        c = gradient((2, 1, 4), (12, 3, 5))
        s = 2.9 + 1.6*k
        idol(c, 360, 560 + 170*s, s, False, t, True)
        smoke(c, t, 360, 1150, 2.5, 12)
    elif name == "books":
        lamp(c, t); table(c); chest(c, 852, s=0.8)
        p = Pen()
        for i in range(int(min(1, k*1.5)*5) + 1):
            p.rect(255 + (i % 2)*22, 680 - i*34, 445 + (i % 2)*22, 710 - i*34, ((110, 42, 40), (40, 70, 60), (80, 66, 40))[i % 3] + (255,), 4)
        c.alpha_composite(p.done()); man(c, 110 - 260*max(0, k - 0.6), 1060, 1.8, t, walk=k > 0.6)
    elif name == "sofa":
        p = Pen()
        p.rect(120, 700, 600, 900, (74, 34, 34, 255), 40); p.rect(90, 820, 630, 960, (88, 42, 40, 255), 30)
        rim(c, p.done(), (120, 170, 210))
        man(c, 360, 1050, 1.5, t)
        p = Pen(); p.rect(160, 930, 560, 985, (66, 30, 30, 255), 20); c.alpha_composite(p.done())
        light(c, 165, 400, 420, (220, 170, 110), 130*k)
    elif name == "empty":
        table(c); chest(c, 852, 1.0, 0.8)
        p = Pen()
        for i, (x, y) in enumerate(((90, 1010), (200, 1060), (520, 1030), (600, 1080), (380, 1100))):
            p.rect(x, y, x + 110, y + 28, ((110, 42, 40), (40, 70, 60), (80, 66, 40))[i % 3] + (255,), 4)
        c.alpha_composite(p.done())
    elif name == "cupboard":
        p = Pen()
        p.rect(200, 430, 520, 960, (52, 34, 24, 255), 8)
        p.rect(214, 450, 356, 940, (66, 43, 30, 255)); p.rect(364, 450, 506, 940, (66, 43, 30, 255))
        rim(c, p.done(), (120, 170, 210))
        idol(c, 360, 425, 0.95 + 0.25*k, False, t, k > 0.35)
        light(c, 360, 260, 250, (255, 30, 10), 70*k)
    elif name == "follow":
        man(c, 300 + 60*k, 1030, 1.3, t, walk=True)
        p = Pen(); p.oval(318 + 60*k, 820 + math.sin(t*5)*4, 58, 70, (48, 38, 26, 255)); rim(c, p.done(), (160, 190, 200))
        if k > 0.55:
            light(c, 325 + 60*k, 820, 120, (255, 40, 20), 120)
        fog(c, t, 520, 40); eyes(c, 90, 680, 0.9, t) if k > 0.3 else None; fog(c, t, 760, 60)
    elif name == "rise":
        up = min(1, k*1.4)
        creature(c, 430, 990 + 150*(1 - up), 0.4 + 0.45*up, t)
        man(c, 130 - 50*k, 1000, 1.3, t, edge=(200, 120, 100)); fog(c, t, 770); smoke(c, t, 430, 960, 1.5, 10)
    elif name == "walk":
        creature(c, 360, 960 + 90*k, 0.9 + 0.65*k, t, walk=True); fog(c, t, 800, 45)
    elif name == "run":
        creature(c, 170, 900, 0.6 + 0.3*k, t, walk=True)
        man(c, 330 + 250*k, 1020, 1.4, t, run=True)
        p = Pen()
        for i in range(4):
            x = W - ((t*420 + i*260) % (W + 200)) + 100
            p.limb([(x, 0), (x - 12, H)], 46, (2, 5, 7, 255))
            p.limb([(x, 480 + i*70), (x - 110, 400 + i*70)], 10, (2, 5, 7, 255))
        c.alpha_composite(p.done()); fog(c, t, 800, 90)
    elif name == "window":
        p = Pen(); p.rect(60, 180, 660, 880, (60, 40, 28, 255), 10); p.rect(84, 204, 636, 856, (24, 42, 70, 255))
        c.alpha_composite(p.done())
        creature(c, 390, 760 + 100*k, 0.4 + 0.7*k, t, walk=True); fog(c, t, 460, 30)
        p = Pen(); p.rect(352, 204, 368, 856, (60, 40, 28, 255)); p.rect(84, 520, 636, 536, (60, 40, 28, 255))
        c.alpha_composite(p.done()); man(c, 130, 1150, 2.2, t, edge=(90, 140, 220))
    elif name == "smash":
        hit = int(k*6) % 2 == 1
        door(c, k > 0.65)
        if k > 0.65:
            creature(c, 360, 900, 0.9, t); splinters(c, (k - 0.65)*2.8)
        elif hit:
            light(c, 360, 620, 300, (255, 200, 150), 90); splinters(c, 0.12)
    elif name in ("enter", "broken"):
        door(c, True)
        if name == "enter":
            creature(c, 360, 930 + 80*k, 1.0 + 0.4*k, t, walk=True); smoke(c, t, 360, 1050, 2.5, 12)
        else:
            man(c, 120 + 90*k, 1040, 1.6, t, walk=True); man(c, 610 - 60*k, 1060, 1.5, t, walk=True, edge=(220, 180, 110))
        splinters(c, 0.9)
    elif name == "kitchen":
        p = Pen()
        p.rect(30, 760, 280, 960, (46, 34, 28, 255))
        for x, r in ((80, 34), (170, 45), (245, 25)):
            p.oval(x, 750, r, r*0.6, (60, 62, 68, 255))
        c.alpha_composite(p.done())
        creature(c, 500, 990, 1.05 + 0.15*k, t, walk=True); man(c, 160 - 50*k, 1030, 1.45, t, edge=(200, 120, 100))
        p = Pen(); p.limb([(190 - 50*k, 850), (262 - 50*k, 815)], 7, (200, 215, 225, 255)); c.alpha_composite(p.done())
    elif name == "grab":
        creature(c, 440, 1040, 1.5, t)
        man(c, 190 - 30*k, 930 - 110*min(1, k*2), 1.25, t, run=True, edge=(220, 90, 70))
        p = Pen(); p.limb([(345, 800), (270, 700), (195 - 30*k, 700 - 100*min(1, k*2))], 40, (8, 7, 9, 255))
        rim(c, p.done(), (190, 60, 50))
    elif name == "possess":
        creature(c, 520, 1060, 1.45, t)
        man(c, 190, 1030, 1.9, t, shade=(int(9 + 45*k), int(10 + 45*k), int(16 + 50*k)))
        for i in range(26):
            u = (t*0.5 + i/26) % 1
            light(c, 505 - 300*u, 570 + math.sin(u*9 + i)*45 + 60*u, 20 + 25*(1 - u), (2, 1, 3), 240)
    else:
        fog(c, t, 700)
    return c

SCENES = ["village", "dig", "warning", "chest", "open", "statue", "carry", "desk", "flicker", "smoke", "face",
          "books", "sofa", "empty", "cupboard", "forest", "follow", "rise", "walk", "run", "window", "smash",
          "enter", "kitchen", "grab", "possess", "broken"]

# ---------------------------------------------------------------- video
yy, xx = np.mgrid[0:H, 0:W]
VIGNETTE = np.clip(1.18 - ((xx - W/2)**2/(W*0.78)**2 + (yy - H/2)**2/(H*0.66)**2), 0.12, 1)[..., None].astype(np.float32)
GRAIN = [np.random.randint(-4, 5, (H, W, 1)).astype(np.float32) for _ in range(6)]
SHAKE = {"smash", "walk", "grab", "run"}

def render(name, t, k):
    a = np.asarray(draw(name, t, k).convert("RGB"), np.float32) * VIGNETTE + GRAIN[int(t*FPS) % 6]
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    z = 1.02 + 0.07*k                                   # slow camera push
    cw, ch = W/z, H/z
    dx = dy = 0.0
    if name in SHAKE:
        hit = max(0.0, math.sin(t*6.4)) ** 10 * 7
        dx, dy = random.uniform(-1, 1)*hit, random.uniform(-1, 1)*hit
    x0 = min(max((W - cw)/2 + dx, 0), W - cw)
    y0 = min(max((H - ch)/2 + dy, 0), H - ch)
    return np.asarray(img.resize((WIDTH, HEIGHT), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch)))

def read_story(path):
    scene, out = "village", []
    with open(path, encoding="utf-8-sig") as f:
        for line in (l.strip() for l in f):
            if line.startswith("@"):
                scene = line[1:].strip() if line[1:].strip() in SCENES else scene
            elif line and not line.upper().startswith("KEYWORDS:"):
                out.append((scene, line))
    return out

def captions(text):
    """Split long lines so that only a little text is on screen at once."""
    parts, cur = [], ""
    for piece in re.split(r"(?<=[.!?,])\s+", text):
        if cur and len(cur) + len(piece) > 70:
            parts.append(cur); cur = piece
        else:
            cur = (cur + " " + piece).strip()
    return parts + [cur]

def main(story_path, out_path):
    story = read_story(story_path)
    os.makedirs("build", exist_ok=True)
    size = max(1, -(-len(story) // VOICE_REQUESTS))
    groups = [story[i:i+size] for i in range(0, len(story), size)]
    clips, audios, t = [], [], 0.0
    for i, group in enumerate(groups):
        ap = f"build/part{i}.wav"
        speak("\n".join(line for _, line in group), ap)
        a = AudioFileClip(ap)
        audios.append(a.set_start(t))
        total = sum(len(line) for _, line in group)
        j = 0
        while j < len(group):                          # one shot per scene tag
            scene, shot = group[j][0], []
            while j < len(group) and group[j][0] == scene:
                shot.append(group[j][1]); j += 1
            dur = a.duration * sum(map(len, shot)) / total
            texts = [c for line in shot for c in captions(line)]
            chars = sum(map(len, texts))
            base = VideoClip(lambda u, s=scene, d=dur: render(s, u, min(1, u/d)), duration=dur)
            layers, start = [base], 0.0
            for text in texts:
                d = dur * len(text) / chars
                layers.append(make_caption(text, d).set_start(start).set_position(("center", int(HEIGHT*0.77))))
                start += d
            clips.append(CompositeVideoClip(layers, size=(WIDTH, HEIGHT)).set_duration(dur).fadein(0.35))
            t += dur
        if i < len(groups) - 1:
            time.sleep(25)
    video = concatenate_videoclips(clips)
    track = CompositeAudioClip(audios)
    if os.path.exists("music/bg.mp3"):
        bg = afx.audio_loop(AudioFileClip("music/bg.mp3").volumex(0.12), duration=video.duration)
        track = CompositeAudioClip([track, bg])
    video = video.set_audio(track)
    video.write_videofile("build/raw.mp4", fps=FPS, codec="libx264", audio_codec="aac",
                          preset="veryfast", ffmpeg_params=["-crf", "18"])
    compress("build/raw.mp4", out_path, video.duration)

def compress(raw, out_path, seconds):
    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        ffmpeg = "ffmpeg"
    audio = 96_000
    rate = int(TARGET_BYTES*8/seconds) - audio
    for _ in range(4):
        rate = min(max(rate, 100_000), 2_500_000)
        width = 1080 if rate > 600_000 else 720
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", raw, "-vf", f"scale={width}:-2",
                        "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p",
                        "-b:v", str(rate), "-maxrate", str(rate), "-bufsize", str(rate*2),
                        "-c:a", "aac", "-b:a", str(audio), "-ac", "1", "-movflags", "+faststart", out_path], check=True)
        size = os.path.getsize(out_path)
        print(f"Video size: {size/1e6:.1f} MB, {seconds:.0f} seconds")
        if size <= MAX_BYTES:
            return
        rate = int(rate*0.8)
    raise RuntimeError("Story too long for 20 MB.")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "output.mp4")
