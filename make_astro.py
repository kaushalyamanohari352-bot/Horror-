import os, sys, time, base64, glob, wave, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from google import genai
from moviepy.editor import VideoClip, AudioFileClip, CompositeAudioClip, afx
import scenes_c

sys.stdout.reconfigure(line_buffering=True)

SCENES = dict(scenes_c.SCENES)
KEYWORDS = dict(scenes_c.KEYWORDS)

TTS_MODELS = ['gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts']
VOICE_SEARCH = 'bod'
FALLBACK_VOICE = 'Kore'
GREETING = 'අද දවසේ ජ්‍යොතිෂ පලාපල'
W, H = 720, 1280
FPS = 15
TARGET_MB = 9   # video size; use 18 for better quality
INTRO = 4.0
OUTRO = 3.0
PAUSE = 1.2
GOLD = (212, 175, 90)
client = genai.Client(api_key=os.environ.get('GEMINI_API_KEY', ''), http_options={'api_version': 'v1beta'})

SIGNS = ['මේෂ', 'වෘෂභ', 'මිථුන', 'කටක', 'සිංහ', 'කන්‍යා', 'තුලා', 'වෘශ්චික', 'ධනු', 'මකර', 'කුම්භ', 'මීන']

# ---------- vignette fix ----------
def build_vignette_mask():
    vig = Image.new('L', (W, H), 0)
    vd = ImageDraw.Draw(vig)
    for i in range(60):
        a = int(255 * min(1.0, i / 30))
        vd.rectangle((i * 6, i * 10, W - i * 6, H - i * 10), fill=a)
    vig = vig.filter(ImageFilter.GaussianBlur(40))
    return vig.point(lambda v: 130 - int(v * 130 / 255))

VIGNETTE_MASK = build_vignette_mask()
BLACK = Image.new('RGB', (W, H), (0, 0, 0))
scenes_c.draw_vignette = lambda img: Image.composite(BLACK, img, VIGNETTE_MASK)

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))

# ---------- zodiac symbols (coordinates -1..1) ----------
def arc(cx, cy, rx, ry, a0, a1, n=24):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]

def circle(cx, cy, r):
    return arc(cx, cy, r, r, 0, 360, 36)

HUMPS = [[(-0.7, 0.5), (-0.7, -0.5)], arc(-0.475, -0.3, 0.225, 0.2, 180, 360),
         [(-0.25, -0.3), (-0.25, 0.5)], arc(-0.025, -0.3, 0.225, 0.2, 180, 360)]

SYMBOLS = [
    [[(0, 0.9), (0, -0.35)], arc(-0.4, -0.35, 0.4, 0.45, 0, -210), arc(0.4, -0.35, 0.4, 0.45, 180, 390)],
    [circle(0, 0.3, 0.5), arc(0, -0.7, 0.6, 0.5, 0, 180)],
    [[(-0.3, -0.62), (-0.3, 0.62)], [(0.3, -0.62), (0.3, 0.62)], arc(0, -0.85, 0.8, 0.25, 0, 180), arc(0, 0.85, 0.8, 0.25, 180, 360)],
    [circle(-0.4, -0.25, 0.22), arc(0, -0.1, 0.65, 0.55, 200, 340), circle(0.4, 0.25, 0.22), arc(0, 0.1, 0.65, 0.55, 20, 160)],
    [circle(-0.4, 0.3, 0.25), [(-0.2, 0.15), (-0.25, -0.15)], arc(0.05, -0.35, 0.35, 0.4, 150, 390), [(0.35, -0.15), (0.15, 0.55)], arc(0.38, 0.55, 0.23, 0.25, 180, 0)],
    HUMPS + [[(0.2, -0.3), (0.2, 0.45), (0.7, 0.8)], arc(0.45, 0.15, 0.25, 0.35, 180, 450)],
    [[(-0.8, 0.6), (0.8, 0.6)], [(-0.8, 0.22), (-0.35, 0.22)], arc(0, -0.1, 0.45, 0.5, 140, 400), [(0.35, 0.22), (0.8, 0.22)]],
    HUMPS + [[(0.2, -0.3), (0.2, 0.5), (0.75, 0.5)], [(0.55, 0.3), (0.75, 0.5), (0.55, 0.7)]],
    [[(-0.6, 0.6), (0.6, -0.6)], [(0.1, -0.6), (0.6, -0.6), (0.6, -0.1)], [(-0.45, 0.0), (0.0, 0.45)]],
    [[(-0.75, -0.5), (-0.4, 0.3), (-0.1, -0.4), (0.15, 0.4)], circle(0.42, 0.4, 0.27)],
    [[(-0.75, -0.1), (-0.4, -0.4), (-0.1, -0.1), (0.2, -0.4), (0.5, -0.1), (0.75, -0.4)],
     [(-0.75, 0.45), (-0.4, 0.15), (-0.1, 0.45), (0.2, 0.15), (0.5, 0.45), (0.75, 0.15)]],
    [arc(-0.8, 0, 0.45, 0.75, -70, 70), arc(0.8, 0, 0.45, 0.75, 110, 250), [(-0.6, 0), (0.6, 0)]],
]

# ---------- section animations ----------
def draw_sign(d, idx, age, cx, cy, font):
    for k in range(12):
        a = age * 0.4 + k * math.pi / 6
        x, y = cx + math.cos(a) * 195, cy + math.sin(a) * 195
        r = 7 if k == idx else 3
        d.ellipse((x - r, y - r, x + r, y + r), fill=GOLD)
    r = 170 + 4 * math.sin(age * 2)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(8, 8, 18, 235), outline=GOLD, width=3)
    d.ellipse((cx - 150, cy - 150, cx + 150, cy + 150), outline=(120, 98, 50), width=1)
    strokes = SYMBOLS[idx]
    total = sum(len(s) - 1 for s in strokes)
    left = int(total * clamp(age / 1.8))
    for s in strokes:
        n = min(left, len(s) - 1)
        if n <= 0:
            break
        pts = [(cx + x * 105, cy + y * 105) for x, y in s[:n + 1]]
        d.line(pts, fill=(236, 205, 125), width=11, joint='curve')
        left -= n
    text = SIGNS[idx] + ' ලග්නය'
    w = d.textlength(text, font=font)
    d.text((cx - w / 2, cy + 215), text, font=font, fill=(240, 225, 180))

def draw_rahu(d, age, cx, cy, font):
    d.ellipse((cx - 185, cy - 185, cx + 185, cy + 185), fill=(16, 4, 8, 235), outline=(150, 40, 40), width=3)
    for i in range(24):
        a = age * 0.25 + i * math.pi / 12
        r2 = 150 + 14 * math.sin(age * 3 + i)
        d.line((cx + math.cos(a) * 105, cy + math.sin(a) * 105, cx + math.cos(a) * r2, cy + math.sin(a) * r2), fill=(170, 100, 40), width=3)
    d.ellipse((cx - 95, cy - 95, cx + 95, cy + 95), fill=(196, 128, 48))
    off = 210 * (1 - clamp(age / 5.0)) + 22 * math.sin(age * 0.7)
    d.ellipse((cx - 92 + off, cy - 92, cx + 92 + off, cy + 92), fill=(14, 3, 7), outline=(160, 40, 40), width=3)
    for i in range(26):
        a = age * 0.9 - i * 0.14
        x, y = cx + math.cos(a) * 168, cy + math.sin(a) * 168
        r = 16 - i * 0.5
        d.ellipse((x - r, y - r, x + r, y + r), fill=(70, 100, 62) if i % 2 else (48, 72, 46))
    a = age * 0.9
    x, y = cx + math.cos(a) * 168, cy + math.sin(a) * 168
    d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(225, 50, 40))
    text = 'රාහු කාලය'
    w = d.textlength(text, font=font)
    d.text((cx - w / 2, cy + 215), text, font=font, fill=(235, 150, 130))

def draw_section(img, key, age, remain, font):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    cx, cy = W // 2, 300
    if key == 'rahu':
        draw_rahu(d, age, cx, cy, font)
    else:
        draw_sign(d, key, age, cx, cy, font)
    f = clamp(min(age / 0.6, remain / 0.4))
    if f < 1:
        ov.putalpha(ov.split()[3].point(lambda v: int(v * f)))
    return Image.alpha_composite(img.convert('RGBA'), ov).convert('RGB')

# ---------- story sections ----------
def plain(s):
    return s.replace('\u200d', '')

def group_sections(lines):
    groups, key = [], None
    for line in lines:
        new = key
        sign = [i for i, n in enumerate(SIGNS) if plain(line).startswith(plain(n + ' ලග්නය'))]
        if sign:
            new = sign[0]
        elif 'අවසාන වශයෙන්' in line or 'සූර්යයා' in line or 'ලග්න දොළහ' in line:
            new = None
        elif 'රාහු කාලය' in line and not isinstance(key, int):
            new = 'rahu'
        if not groups or new != key:
            groups.append((new, []))
        groups[-1][1].append(line)
        key = new
    return groups

def split_parts(groups):
    size = [sum(len(l) for l in g[1]) for g in groups]
    if len(groups) < 2:
        return [groups]
    cut = min(range(1, len(groups)), key=lambda i: abs(sum(size[:i]) - sum(size) / 2))
    return [groups[:cut], groups[cut:]]

def tts_text(part):
    out = []
    for key, ls in part:
        t = '\n'.join(ls)
        if isinstance(key, int):
            t = t.replace('ලග්නය.', 'ලග්නය. <short pause>', 1)
        out.append(t)
    return '\n<long pause>\n'.join(out)

def find_silences(path):
    with wave.open(path, 'rb') as w:
        sr, ch = w.getframerate(), w.getnchannels()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)
    if ch > 1:
        data = data[::ch]
    step = int(sr * 0.02)
    rms = np.array([np.sqrt(np.mean(data[i:i + step] ** 2)) for i in range(0, len(data) - step, step)])
    quiet = rms < 0.04 * np.percentile(rms, 95)
    res, start = [], None
    for i, q in enumerate(list(quiet) + [False]):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if (i - start) * 0.02 >= 0.35:
                res.append(((start + i) * 0.01, (i - start) * 0.02))
            start = None
    return res

def find_cuts(path, part, D):
    weights = [sum(len(l) + 8 for l in g[1]) for g in part]
    silences = find_silences(path)
    cuts, acc, prev = [0.0], 0, 0.0
    for w in weights[:-1]:
        acc += w
        guess = D * acc / sum(weights)
        near = [s for s in silences if s[0] > prev + 1.0 and abs(s[0] - guess) < 9]
        if near:
            prev = min(near, key=lambda s: abs(s[0] - guess) - 5 * s[1])[0]
        else:
            print('No pause found near', round(guess, 1))
            prev = max(prev + 0.5, min(guess, D - 0.5))
        cuts.append(prev)
    return cuts + [D]

# ---------- voice, music, captions ----------
def pick_scene(text):
    best, score = 'monday', 0
    for name, words in KEYWORDS.items():
        s = sum(text.count(w) for w in words)
        if s > score:
            best, score = name, s
    return best

def find_voice():
    try:
        voices = list(client.voices.list(search=VOICE_SEARCH, page_size=50).voices or [])
        for v in voices:
            if VOICE_SEARCH in (v.display_name or '').lower() and str(v.language_code or '').startswith('si'):
                return v.id
        for v in voices:
            if VOICE_SEARCH in (v.display_name or '').lower():
                return v.id
    except Exception as e:
        print('voice lookup failed:', e)
    print('Using fallback voice', FALLBACK_VOICE)
    return FALLBACK_VOICE

def speak(text, out_path, voice):
    for model in TTS_MODELS:
        for attempt in range(2):
            try:
                it = client.interactions.create(
                    model=model,
                    input=[{'type': 'user_input', 'content': [{'type': 'text', 'text': text}]}],
                    response_format={'type': 'audio'},
                    generation_config={'speech_config': [{'voice': voice}]},
                )
                with open(out_path, 'wb') as f:
                    f.write(base64.b64decode(it.output_audio.data))
                print('Voice made with', model)
                return
            except Exception as e:
                msg = str(e)
                print('TTS error with', model, ':', msg[:200])
                if '429' in msg or 'RESOURCE_EXHAUSTED' in msg or 'quota' in msg.lower():
                    break
                time.sleep(15)
    raise RuntimeError('All voice models failed. The daily limit may be used up. Try again tomorrow.')

def make_music(path, seconds=60, sr=22050):
    n = int(seconds * sr)
    out = np.zeros(n)
    sa = 110.0
    def add(f, at, length, decay, vol, harmonics):
        s = int(at * sr)
        e = min(n, s + int(length * sr))
        tt = np.arange(e - s) / sr
        tone = sum(np.sin(2 * np.pi * f * h * tt) / h for h in range(1, harmonics + 1))
        out[s:e] += vol * np.minimum(1, tt / 0.02) * np.exp(-tt * decay) * tone
    for k in range(int(seconds / 1.5)):
        add([sa * 1.5, sa * 2, sa * 2, sa][k % 4], k * 1.5, 4.0, 0.9, 0.18, 6)
    notes = [sa * 4, sa * 4.5, sa * 5, sa * 4.5, sa * 4, sa * 3.375, sa * 3, sa * 4]
    for k in range(int(seconds / 3.0)):
        add(notes[k % len(notes)], k * 3.0 + 0.5, 2.8, 1.6, 0.09, 3)
    pcm = (out / (np.max(np.abs(out)) + 1e-9) * 0.8 * 32767).astype(np.int16)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())

def load_font(size):
    paths = glob.glob('/usr/share/fonts/**/NotoSansSinhala*Bold*.ttf', recursive=True)
    paths += glob.glob('/usr/share/fonts/**/NotoSansSinhala*.ttf', recursive=True)
    paths += glob.glob('/usr/share/fonts/**/*lklug*.ttf', recursive=True)
    for c in paths:
        try:
            return ImageFont.truetype(c, size, layout_engine=ImageFont.Layout.RAQM)
        except Exception:
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    print('No Sinhala font found')
    return ImageFont.load_default()

def wrap(d, text, font, maxw):
    lines, cur = [], ''
    for w in text.split():
        trial = (cur + ' ' + w).strip()
        if d.textlength(trial, font=font) <= maxw:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def make_caption(text, font):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    lines = wrap(d, text, font, W - 120)
    lh = int(getattr(font, 'size', 40) * 1.5)
    y0 = H - (lh * len(lines) + 50) - 40
    d.rounded_rectangle((40, y0, W - 40, y0 + lh * len(lines) + 50), radius=30, fill=(0, 0, 0, 140))
    y = y0 + 25
    for ln in lines:
        w = d.textlength(ln, font=font)
        d.text(((W - w) / 2, y), ln, font=font, fill=(240, 225, 180, 255))
        y += lh
    return ov

def compose_frame(t, total, scene, caps, sections, title_font):
    p = clamp((t - 0.3) / (total * 0.85))
    img = scene(t, p, total)
    for s0, s1, key in sections:
        if s0 <= t < s1:
            img = draw_section(img, key, t - s0, s1 - t, title_font)
    for s0, s1, ov in caps:
        if s0 <= t <= s1:
            f = clamp(min((t - s0) / 0.4, (s1 - t) / 0.4))
            if f < 1:
                ov = ov.copy()
                ov.putalpha(ov.split()[3].point(lambda v: int(v * f)))
            img = Image.alpha_composite(img.convert('RGBA'), ov).convert('RGB')
    return np.array(img)

def main(story_path, out_path):
    lines = [l.strip() for l in open(story_path, encoding='utf-8-sig') if l.strip()]
    scene_name = None
    if lines and lines[0].upper().startswith('SCENE:'):
        scene_name = lines[0].split(':', 1)[1].strip().lower()
        lines = lines[1:]
    if scene_name not in SCENES:
        scene_name = pick_scene(' '.join(lines))
    print('Scene:', scene_name)
    scene = SCENES[scene_name]
    os.makedirs('build', exist_ok=True)
    voice = find_voice()

    font, title_font = load_font(46), load_font(54)
    caps = [(0.4, INTRO - 0.4, make_caption(GREETING, font))]
    audios, sections = [], []
    pos = INTRO
    for n, part in enumerate(split_parts(group_sections(lines)), 1):
        ap = 'build/astro_%d.wav' % n
        print('Making voice part', n)
        speak(tts_text(part), ap, voice)
        a = AudioFileClip(ap)
        cuts = find_cuts(ap, part, a.duration)
        for (key, ls), c0, c1 in zip(part, cuts, cuts[1:]):
            audios.append(a.subclip(c0, c1).set_start(pos))
            D = c1 - c0
            if key is not None:
                sections.append((pos - PAUSE * 0.6, pos + D, key))
            tot = sum(len(l) + 8 for l in ls)
            acc = 0
            for line in ls:
                w = len(line) + 8
                caps.append((pos + D * acc / tot, pos + D * (acc + w) / tot, make_caption(line, font)))
                acc += w
            pos += D + PAUSE

    total = pos - PAUSE + OUTRO
    print('Video seconds:', total)
    if os.path.exists('music/astro_bg.mp3'):
        music_path = 'music/astro_bg.mp3'
    else:
        music_path = 'music/astro_bg.wav'
        if not os.path.exists(music_path):
            make_music(music_path)
    bg = AudioFileClip(music_path).volumex(0.25)
    audios.append(afx.audio_loop(bg, duration=total))
    video = VideoClip(lambda tt: compose_frame(tt, total, scene, caps, sections, title_font), duration=total)
    video = video.set_audio(CompositeAudioClip(audios))
    kbps = max(80, int(TARGET_MB * 8192 / total) - 48)
    video.write_videofile(out_path, fps=FPS, codec='libx264', audio_codec='aac',
                          bitrate='%dk' % kbps, audio_bitrate='48k',
                          preset='veryfast', threads=2,
                          ffmpeg_params=['-pix_fmt', 'yuv420p', '-movflags', '+faststart'])
    print('Size MB:', round(os.path.getsize(out_path) / 1048576, 1))

if __name__ == '__main__':
    story = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else 'astro.mp4'
    main(story, out)
