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

# first match wins
RULES = [
    ("morgue", ["මෘත", "ලාච්චු", "ශීතකරණ"]),
    ("mirror", ["කැඩපත", "කණ්ණාඩි", "රුව"]),
    ("phone",  ["දුරකථන", "ඇමතුම", "හෙලෝ", "පණිවිඩ", "කෝල්"]),
    ("grave",  ["සොහොන"]),
    ("door",   ["දොර", "කාමර", "ටං"]),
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

SCENES = dict(corridor=corridor, door=door, phone=phone, mirror=mirror, morgue=morgue, grave=grave)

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
            last = pick_scene(line, last)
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
