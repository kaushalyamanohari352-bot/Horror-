import os, sys, time, math, random, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import (VideoClip, AudioFileClip, CompositeAudioClip,
                            CompositeVideoClip, concatenate_videoclips, afx)
from make_video import read_story, speak, make_caption, WIDTH, HEIGHT, FONT_PATH

W, H, FPS = 540, 960, 15
VOICE_REQUESTS = 2
MAX_BYTES = 20_000_000     # never bigger than 20 MB
TARGET_BYTES = 17_000_000  # aim

# first match wins, so the most specific events come first
RULES = [
    ("face",     ["කෑග", "හිනා", "කනට ළං", "දඩාං", "කඩා පැන්න"]),
    ("police",   ["පොලිසි"]),
    ("grave",    ["සොහොන", "මල් පොකුර"]),
    ("photo",    ["ඡායාරූප"]),
    ("cupboard", ["අල්මාරි"]),
    ("files",    ["ලිපිගොනු", "වාර්තා", "ලිපිය", "සාක්ෂි", "ලියා තිබ"]),
    ("morgue",   ["මෘත", "ලාච්චු", "ශීතකරණ", "මංගල මුද්ද"]),
    ("mirror",   ["කැඩපත", "කණ්ණාඩි"]),
    ("phone",    ["දුරකථන", "ඇමතුම", "හෙලෝ", "පණිවිඩ", "කෝල්"]),
    ("family",   ["අම්මේ", "පුතේ", "අම්මා"]),
    ("director", ["පාද බිම", "අධ්‍යක්ෂවරයාගේ රුව", "ළං විය", "පිටිපස්ස"]),
    ("office",   ["අධ්‍යක්ෂ", "කාර්යාල"]),
    ("bed",      ["ඇඳ", "රෝගියා", "තුවාල"]),
    ("door",     ["දොර", "කාමර", "ටං"]),
    ("corridor", ["කොරිඩෝ", "ගොඩනැගිල්ල", "දිව"]),
]

yy, xx = np.mgrid[0:H, 0:W]
VIGNETTE = np.clip(1.15 - np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2) * 1.25, 0.15, 1)[..., None]
GRAIN = [np.random.randint(-5, 6, (H, W, 1)) for _ in range(8)]
TINT = np.array([0.62, 0.74, 0.82], np.float32)  # cold, dim colour
SCARY = ["සීතල අත", "බලන්න එපා", "කෑග", "හිනා", "මරපු", "දඩාං", "නිවී", "අවුරුදු"]

def eyes(d, x, y, s, t):
    if int(t * 10) % 23 == 0:
        return  # blink
    for ex in (-8, 8):
        cx = x + ex * s
        d.ellipse([cx - 9*s, y - 9*s, cx + 9*s, y + 9*s], fill=(255, 0, 0, 60))
        d.ellipse([cx - 3*s, y - 3*s, cx + 3*s, y + 3*s], fill=(255, 50, 30, 255))

def fog(d, t):
    for i in range(9):
        x = (i * 97 + t * (14 + i * 3)) % (W + 300) - 150
        y = 760 + (i % 4) * 45 + math.sin(t + i) * 12
        d.ellipse([x - 150, y - 35, x + 150, y + 35], fill=(150, 165, 175, 20))

def pick_scene(line, last):
    for name, words in RULES:
        if any(w in line for w in words):
            return name
    return last

def person(d, x, y, s, color, t=0, walk=False, woman=False, alpha=255):
    c = color + (alpha,)
    swing = math.sin(t * 5) * 18 * s if walk else 0
    d.ellipse([x - 22*s, y - 190*s, x + 22*s, y - 142*s], fill=c)
    if woman:
        d.polygon([(x - 20*s, y - 145*s), (x + 20*s, y - 145*s),
                   (x + 52*s, y), (x - 52*s, y)], fill=c)
        d.pieslice([x - 27*s, y - 197*s, x + 27*s, y - 143*s], 160, 380, fill=(8, 8, 10, alpha))
        for side in (-1, 1):
            d.polygon([(x + side*12*s, y - 190*s), (x + side*27*s, y - 170*s),
                       (x + side*32*s, y - 100*s), (x + side*13*s, y - 110*s)], fill=(8, 8, 10, alpha))
    else:
        d.rounded_rectangle([x - 28*s, y - 142*s, x + 28*s, y - 65*s], 14*s, fill=c)
        d.line([(x - 12*s, y - 70*s), (x - 14*s + swing, y)], fill=c, width=int(16*s))
        d.line([(x + 12*s, y - 70*s), (x + 14*s - swing, y)], fill=c, width=int(16*s))

def corridor(d, t, p):
    d.rectangle([0, 0, W, H], fill=(22, 30, 36, 255))
    d.polygon([(0, H), (W, H), (335, 560), (205, 560)], fill=(38, 42, 44, 255))
    d.rectangle([205, 330, 335, 560], fill=(8, 10, 14, 255))
    for i in range(4):
        k = 1 - i * 0.22
        lw = 90 * k
        y = 90 + i * 75
        on = random.random() > 0.12
        d.rectangle([W/2 - lw, y, W/2 + lw, y + 10*k],
                    fill=(200, 225, 210, 255) if on else (50, 55, 55, 255))
    if p > 0.5:
        eyes(d, W/2, 400, 1.0, t)
    person(d, W/2, 820 - 190*p, 1.5 - 0.7*p, (4, 5, 7), t, walk=True)

def door(d, t, p):
    d.rectangle([0, 0, W, H], fill=(34, 28, 30, 255))
    d.rectangle([0, 760, W, H], fill=(20, 17, 18, 255))
    d.rectangle([150, 250, 390, 760], fill=(2, 2, 3, 255))
    openw = max(0, (p - 0.35) / 0.65)
    if openw > 0.4:
        person(d, 315, 740, 1.4, (190, 190, 200), woman=True, alpha=int(170 * openw))
    if openw > 0.55:
        eyes(d, 315, 508, 1.1, t)
    right = 390 - 190 * openw
    d.polygon([(150, 250), (right, 250 + 35*openw), (right, 760 - 35*openw), (150, 760)],
              fill=(78, 52, 38, 255))
    d.ellipse([right - 35, 505, right - 15, 525], fill=(190, 160, 90, 255))
    d.text((W/2 - 8, 200), "13", fill=(220, 220, 200, 255), font=ImageFont.truetype(FONT_PATH, 30))
    d.line([(152, 758), (388, 758)], fill=(255, 210, 120, 255), width=5)

def phone(d, t, p):
    d.rectangle([0, 0, W, H], fill=(10, 10, 16, 255))
    sx = math.sin(t * 45) * 6 if int(t * 2) % 2 == 0 else 0
    for i in range(3):
        r = 180 + ((t * 120 + i * 70) % 210)
        a = int(max(0, 160 - (r - 180) * 0.75))
        d.ellipse([W/2 - r, 430 - r, W/2 + r, 430 + r], outline=(120, 170, 255, a), width=4)
    d.rounded_rectangle([170 + sx, 230, 370 + sx, 630], 32, fill=(25, 25, 30, 255))
    d.rounded_rectangle([182 + sx, 250, 358 + sx, 610], 22, fill=(45, 75, 120, 255))
    d.ellipse([235 + sx, 310, 305 + sx, 380], fill=(10, 15, 25, 255))
    d.ellipse([200 + sx, 520, 245 + sx, 565], fill=(200, 50, 50, 255))
    d.ellipse([295 + sx, 520, 340 + sx, 565], fill=(50, 180, 80, 255))

def mirror(d, t, p):
    d.rectangle([0, 0, W, H], fill=(30, 26, 32, 255))
    d.ellipse([90, 160, 450, 760], fill=(110, 85, 50, 255))
    d.ellipse([110, 180, 430, 740], fill=(48, 66, 76, 255))
    person(d, 355 - 60*p, 660, 1.2 + 0.5*p, (210, 210, 220), woman=True, alpha=int(230 * p))
    person(d, 240, 730, 1.9, (6, 7, 9))
    if p > 0.75:
        for ex in (-9, 9):
            cx = 355 - 60*p + ex * 1.5
            cy = 660 - 166 * (1.2 + 0.5*p)
            d.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=(255, 40, 30, 255))

def morgue(d, t, p):
    d.rectangle([0, 0, W, H], fill=(40, 52, 55, 255))
    for r in range(3):
        for c in range(3):
            x, y = 45 + c * 155, 200 + r * 150
            d.rectangle([x, y, x + 140, y + 135], fill=(110, 125, 128, 255),
                        outline=(30, 35, 38, 255), width=5)
            d.rectangle([x + 45, y + 28, x + 95, y + 40], fill=(35, 40, 42, 255))
    o = min(1, max(0, (p - 0.25) * 1.8))
    d.rectangle([200, 350, 340, 485], fill=(3, 3, 4, 255))
    d.polygon([(200, 485), (340, 485), (340 + 80*o, 485 + 260*o), (200 - 80*o, 485 + 260*o)],
              fill=(150, 162, 165, 255))
    if o > 0.6:
        d.line([(300, 485), (325, 555), (318, 590)], fill=(185, 190, 180, 255), width=15)
    d.rectangle([0, 800, W, H], fill=(18, 22, 24, 255))

def grave(d, t, p):
    d.rectangle([0, 0, W, H], fill=(18, 24, 44, 255))
    d.ellipse([370, 100, 450, 180], fill=(225, 230, 210, 255))
    d.rectangle([0, 700, W, H], fill=(14, 22, 18, 255))
    d.rounded_rectangle([200, 520, 330, 730], 60, fill=(95, 100, 105, 255))
    person(d, 120, 790, 1.4, (3, 4, 6))
    person(d, 420, 720, 1.2, (200, 205, 215), woman=True, alpha=int(200 * p))

def room(d, wall, floor):
    d.rectangle([0, 0, W, H], fill=wall)
    d.rectangle([0, 720, W, H], fill=floor)

def office(d, t, p):
    room(d, (46, 38, 30, 255), (24, 18, 14, 255))
    d.rectangle([300, 140, 490, 380], fill=(20, 30, 60, 255), outline=(90, 70, 50, 255), width=8)
    person(d, 360, 760, 1.9, (12, 10, 10))                       # director
    d.rectangle([150, 600, 520, 660], fill=(86, 56, 36, 255))    # desk
    d.rectangle([180, 660, 490, 800], fill=(60, 38, 26, 255))
    d.rectangle([200, 565, 270, 600], fill=(40, 40, 44, 255))    # telephone
    person(d, 60 + 70*min(1, p*2), 820, 1.8, (3, 3, 5), t, walk=p < 0.5)

def files(d, t, p):
    room(d, (30, 22, 18, 255), (30, 22, 18, 255))
    d.polygon([(50, 240), (490, 210), (500, 720), (40, 740)], fill=(150, 128, 88, 255))
    d.rectangle([85, 270, 455, 690], fill=(205, 198, 175, 255))
    d.rectangle([110, 300, 230, 440], fill=(90, 90, 92, 255))
    person(d, 170, 440, 0.65, (25, 25, 28), woman=True)
    for i in range(9):
        y = 320 + i*32 if i < 4 else 360 + i*32
        d.line([(250 if i < 4 else 110, y), (430, y)], fill=(70, 66, 60, 255), width=7)
    n = int(max(0, p - 0.4) / 0.6 * 300)                         # red ink writes itself
    d.line([(110, 665), (110 + n, 665)], fill=(190, 20, 20, 255), width=12)
    d.ellipse([330 - p*60, 520, 440 - p*60, 630], outline=(30, 20, 15, 255), width=10)

def photo(d, t, p):
    room(d, (16, 12, 10, 255), (16, 12, 10, 255))
    d.rectangle([70, 230, 470, 730], fill=(190, 170, 130, 255))
    d.rectangle([95, 255, 445, 660], fill=(105, 88, 66, 255))
    person(d, 220, 650, 1.8, (45, 34, 26), woman=True)
    person(d, 345, 650, 1.1, (45, 34, 26))
    if p > 0.55:
        person(d, 385, 560, 1.5, (0, 0, 0), alpha=int(220 * min(1, (p - 0.55) * 3)))
        eyes(d, 385, 313, 1.0, t)

def bed(d, t, p):
    room(d, (34, 46, 48, 255), (20, 26, 28, 255))
    d.rectangle([60, 640, 480, 700], fill=(170, 180, 185, 255))
    for x in (70, 460):
        d.line([(x, 520), (x, 800)], fill=(90, 95, 100, 255), width=14)
    up = max(0, (p - 0.5) * 2)                                   # patient sits up
    hx, hy = 125 + 60*up, 615 - 130*up
    d.line([(250, 630), (hx, hy + 20)], fill=(8, 8, 10, 255), width=55)
    d.ellipse([hx - 30, hy - 35, hx + 30, hy + 25], fill=(8, 8, 10, 255))
    d.rounded_rectangle([220, 600, 470, 660], 25, fill=(195, 205, 210, 255))
    if up > 0.5:
        eyes(d, hx, hy - 8, 1.0, t)

def family(d, t, p):
    room(d, (20, 28, 44, 255), (10, 14, 22, 255))
    person(d, 340, 780, 2.0, (215, 220, 235), woman=True, alpha=int(90 + 150*p))
    person(d, 110 + 90*p, 790, 1.7, (3, 4, 6), t, walk=p < 0.9)
    d.line([(225 + 90*p, 660), (300, 650)], fill=(215, 220, 235, int(200*p)), width=10)

def cupboard(d, t, p):
    room(d, (30, 24, 22, 255), (16, 12, 10, 255))
    d.rectangle([130, 220, 410, 780], fill=(2, 2, 2, 255))
    o = min(1, p * 1.4)
    for x, sign in ((130, 1), (410, -1)):
        edge = x + sign * (140 - 100*o)
        d.polygon([(x, 220), (edge, 220 + 30*o), (edge, 780 - 30*o), (x, 780)], fill=(72, 46, 30, 255))
    if p > 0.6:
        eyes(d, 270, 420, 2.0, t)

def director(d, t, p):
    corridor_bg = (24, 14, 16, 255)
    room(d, corridor_bg, (10, 8, 10, 255))
    s = 1.2 + 1.6*p                                               # floats closer
    y = 700 + 130*p + math.sin(t*2)*12
    d.ellipse([270 - 70*s, 760, 270 + 70*s, 790], fill=(0, 0, 0, 120))
    person(d, 270, y - 60, s, (2, 2, 3))
    eyes(d, 270, y - 60 - 166*s, s, t)

def face(d, t, p):
    room(d, (3, 2, 4, 255), (3, 2, 4, 255))
    k = 0.6 + 0.7*p
    def E(x, y, rx, ry, c):
        d.ellipse([270 + (x - rx)*k, 470 + (y - ry)*k, 270 + (x + rx)*k, 470 + (y + ry)*k], fill=c)
    E(0, 0, 190, 260, (6, 5, 8, 255))
    E(0, 20, 120, 185, (180, 190, 195, 255))
    for x in (-52, 52):
        E(x, -30, 36, 26, (8, 0, 0, 255))
        E(x, -30, 7, 7, (255, 30, 20, 255))
    E(0, 115, 34, 12 + 60*max(0, p - 0.4), (20, 0, 0, 255))
    for x in (-110, -70, 85):
        d.line([(270 + x*k, 470 - 180*k), (270 + (x + 20)*k, 470 + 250*k)], fill=(4, 4, 6, 255), width=int(22*k))

def police(d, t, p):
    room(d, (28, 36, 60, 255), (14, 16, 22, 255))
    d.rectangle([120, 230, 420, 720], fill=(45, 48, 60, 255))
    for r in range(4):
        for c in range(3):
            d.rectangle([150 + c*90, 270 + r*100, 200 + c*90, 330 + r*100], fill=(12, 14, 22, 255))
    x = -260 + 380*min(1, p*1.5)
    d.rounded_rectangle([x, 730, x + 260, 820], 25, fill=(200, 205, 215, 255))
    d.rounded_rectangle([x + 55, 680, x + 200, 750], 25, fill=(160, 170, 190, 255))
    for wx in (x + 55, x + 205):
        d.ellipse([wx - 30, 790, wx + 30, 850], fill=(5, 5, 6, 255))
    red = int(t*4) % 2 == 0
    d.ellipse([x + 100, 650, x + 160, 690], fill=(255, 40, 40, 255) if red else (40, 90, 255, 255))

SCENES = dict(corridor=corridor, door=door, phone=phone, mirror=mirror, morgue=morgue, grave=grave,
              office=office, files=files, photo=photo, bed=bed, family=family,
              cupboard=cupboard, director=director, face=face, police=police)

def scene_clip(name, dur, scary=False):
    def frame(t):
        img = Image.new("RGB", (W, H))
        p = min(1, t / dur)
        d = ImageDraw.Draw(img, "RGBA")
        SCENES[name](d, t, p)
        if name != "phone":
            fog(d, t)
        a = np.asarray(img).astype(np.float32)
        r = random.random()
        flicker = 0.15 if r < 0.025 else 0.6 if r < 0.08 else 1.0
        beat = max(0, math.sin(t * 7)) ** 8  # heartbeat pulse
        a = a * TINT * VIGNETTE * VIGNETTE * flicker * 1.25
        a[..., 0] += beat * 22 * (1 - VIGNETTE[..., 0])
        jump = scary and 0.55 < p < 0.55 + 0.35 / dur
        if jump:
            a = a * np.array([2.2, 0.5, 0.5], np.float32) + np.array([50, 0, 0], np.float32)
        a = a + GRAIN[int(t * FPS) % len(GRAIN)]
        out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        z = 1 + 0.14 * p + 0.012 * beat + (0.18 if jump else 0)
        cw, ch = W / z, H / z
        sx = random.uniform(-1, 1) * min(14, (W - cw) / 2) if jump else 0
        box = ((W - cw) / 2 + sx, (H - ch) / 2, (W + cw) / 2 + sx, (H + ch) / 2)
        return np.asarray(out.resize((WIDTH, HEIGHT), Image.BILINEAR, box=box))
    return VideoClip(frame, duration=dur)

def main(story_path, out_path):
    _, lines = read_story(story_path)
    os.makedirs("build", exist_ok=True)
    forced, spoken, tag = [], [], None
    for line in lines:
        if line.startswith("@") and line[1:].strip() in SCENES:
            tag = line[1:].strip()
        else:
            spoken.append(line)
            forced.append(tag)
            tag = None
    lines = spoken
    size = max(1, -(-len(lines) // VOICE_REQUESTS))
    groups = [lines[i:i + size] for i in range(0, len(lines), size)]
    clips, audios, t, last = [], [], 0.0, "corridor"
    for i, group in enumerate(groups):
        ap = f"build/part{i}.wav"
        speak("\n".join(group), ap)
        a = AudioFileClip(ap)
        audios.append(a.set_start(t))
        total = sum(len(l) for l in group)
        for line in group:
            dur = a.duration * len(line) / total
            last = forced[len(clips)] or pick_scene(line, last)
            clip = CompositeVideoClip([scene_clip(last, dur, any(w in line for w in SCARY)), make_caption(line, dur)],
                                      size=(WIDTH, HEIGHT)).set_duration(dur)
            clips.append(clip)
            t += dur
        if i < len(groups) - 1:
            time.sleep(25)
    video = concatenate_videoclips(clips)
    track = CompositeAudioClip(audios)
    if os.path.exists("music/bg.mp3"):
        bg = afx.audio_loop(AudioFileClip("music/bg.mp3").volumex(0.12), duration=video.duration)
        track = CompositeAudioClip([track, bg])
    save_small(video.set_audio(track), out_path)

def save_small(video, out_path):
    raw = "build/raw.mp4"
    video.write_videofile(raw, fps=FPS, codec="libx264", audio_codec="aac", preset="veryfast")
    compress(raw, out_path, video.duration)

def compress(raw, out_path, seconds):
    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        ffmpeg = "ffmpeg"
    audio = 96_000
    rate = int(TARGET_BYTES * 8 / seconds) - audio
    for _ in range(4):
        rate = min(max(rate, 100_000), 2_500_000)
        width = 1080 if rate > 600_000 else 720
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", raw,
                        "-vf", f"scale={width}:-2", "-c:v", "libx264", "-preset", "medium",
                        "-pix_fmt", "yuv420p", "-b:v", str(rate), "-maxrate", str(rate),
                        "-bufsize", str(rate * 2), "-c:a", "aac", "-b:a", str(audio),
                        "-ac", "1", "-movflags", "+faststart", out_path], check=True)
        size = os.path.getsize(out_path)
        print(f"Video size: {size / 1e6:.1f} MB, {seconds:.0f} seconds, width {width}")
        if size <= MAX_BYTES:
            return
        rate = int(rate * 0.8)
    raise RuntimeError("Story too long for 20 MB. Split it into more parts.")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "output.mp4")
